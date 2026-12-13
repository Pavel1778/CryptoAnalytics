"""Источники исторических дневных данных: Binance и Bitstamp.

Оба источника — публичные, без API-ключа:
- Binance: /api/v3/klines (дневные свечи, пагинация по времени).
- Bitstamp: /api/v2/ohlc (дневные свечи).

Основной режим — автономный: программа читает локальный датасет
data/market_data.csv. Интернет нужен только для необязательного обновления.

Обновление безопасное: новые данные собираются во временную структуру,
проверяются, объединяются с прежним датасетом, дедуплицируются и только
после проверки атомарно заменяют основной файл. Частично загруженные данные
никогда не перезаписывают рабочий CSV.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

import config

DATASET_COLUMNS = ["date", "source", "coin", "open", "high", "low", "close",
                   "volume", "quote_volume"]


# ---------------------------------------------------------------------------
# Сетевые помощники
# ---------------------------------------------------------------------------
def _get_with_retries(url, params, label, timeout=None):
    """GET с повторами при временных ошибках. Возвращает (json, error)."""
    timeout = timeout or config.REQUEST_TIMEOUT
    last_error = None
    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp.json(), None
            if resp.status_code in (418, 429):
                last_error = f"HTTP {resp.status_code} (rate limit)"
            elif resp.status_code == 404:
                return None, "HTTP 404 (пара не найдена)"
            else:
                last_error = f"HTTP {resp.status_code}"
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            last_error = type(exc).__name__
        except (requests.exceptions.RequestException, ValueError) as exc:
            last_error = type(exc).__name__
        if attempt < config.MAX_RETRIES:
            time.sleep(config.RETRY_DELAY * attempt)
    return None, last_error or "unknown"


def check_sources(timeout=5):
    """Быстро проверить доступность Binance и Bitstamp (без длинных повторов)."""
    checks = {
        "binance": f"{config.BINANCE_BASE_URL}/api/v3/ping",
        "bitstamp": f"{config.BITSTAMP_BASE_URL}/ticker/btcusd/",
    }
    status = {}
    for source, url in checks.items():
        try:
            resp = requests.get(url, timeout=timeout)
            if resp.status_code == 200:
                status[source] = {"available": True, "error": None}
            else:
                status[source] = {"available": False, "error": f"HTTP {resp.status_code}"}
        except (requests.exceptions.RequestException, ValueError) as exc:
            status[source] = {"available": False, "error": type(exc).__name__}
    return status


# ---------------------------------------------------------------------------
# Binance
# ---------------------------------------------------------------------------
def _fetch_binance_pair(code, info, days):
    """Дневные свечи Binance с пагинацией (endpoint отдаёт максимум 1000 свечей)."""
    symbol = info["binance_symbol"]
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_ms = end_ms - days * 86400 * 1000
    rows, cursor = [], start_ms
    while cursor < end_ms:
        payload, error = _get_with_retries(
            f"{config.BINANCE_BASE_URL}/api/v3/klines",
            {"symbol": symbol, "interval": "1d", "startTime": cursor,
             "endTime": end_ms, "limit": 1000},
            f"Binance {symbol}")
        if error or not payload:
            return None, error or "empty"
        rows.extend(payload)
        last_open = payload[-1][0]
        if len(payload) < 1000:
            break
        cursor = last_open + 86400 * 1000
    if not rows:
        return None, "no data"
    df = pd.DataFrame(rows, columns=[
        "open_time", "open", "high", "low", "close", "volume", "close_time",
        "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"])
    # Последняя свеча может быть незакрытой — убираем её, если она сегодняшняя.
    df["dt"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    today = pd.Timestamp(datetime.now(timezone.utc)).normalize()
    df = df[df["dt"] < today]
    return pd.DataFrame({
        "date": df["dt"].dt.tz_localize(None).dt.normalize(),
        "source": "binance", "coin": code,
        "open": pd.to_numeric(df["open"], errors="coerce"),
        "high": pd.to_numeric(df["high"], errors="coerce"),
        "low": pd.to_numeric(df["low"], errors="coerce"),
        "close": pd.to_numeric(df["close"], errors="coerce"),
        "volume": pd.to_numeric(df["volume"], errors="coerce"),
        "quote_volume": pd.to_numeric(df["quote_volume"], errors="coerce"),
    }), None


# ---------------------------------------------------------------------------
# Bitstamp
# ---------------------------------------------------------------------------
def _fetch_bitstamp_pair(code, info, days):
    """Дневные свечи Bitstamp (публичный OHLC, без ключа)."""
    symbol = info.get("bitstamp_symbol")
    if not symbol:
        return None, "no pair"
    payload, error = _get_with_retries(
        f"{config.BITSTAMP_BASE_URL}/ohlc/{symbol}/",
        {"step": 86400, "limit": min(days, 1000)},
        f"Bitstamp {symbol}")
    if error or not payload:
        return None, error or "empty"
    rows = payload.get("data", {}).get("ohlc", []) if isinstance(payload, dict) else []
    if not rows:
        return None, "no data"
    df = pd.DataFrame(rows)
    close = pd.to_numeric(df["close"], errors="coerce")
    volume = pd.to_numeric(df["volume"], errors="coerce")
    return pd.DataFrame({
        "date": pd.to_datetime(df["timestamp"].astype("int64"), unit="s", utc=True)
                  .dt.tz_localize(None).dt.normalize(),
        "source": "bitstamp", "coin": code,
        "open": pd.to_numeric(df["open"], errors="coerce"),
        "high": pd.to_numeric(df["high"], errors="coerce"),
        "low": pd.to_numeric(df["low"], errors="coerce"),
        "close": close, "volume": volume,
        "quote_volume": close * volume,   # оборот в USD
    }), None


# ---------------------------------------------------------------------------
# Проверка данных
# ---------------------------------------------------------------------------
def validate_frame(df):
    """Проверить корректность OHLCV. Вернуть (clean_df, list_of_problems)."""
    problems = []
    if df is None or df.empty:
        return pd.DataFrame(columns=DATASET_COLUMNS), ["нет данных"]
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    before = len(df)
    df = df.dropna(subset=["date", "source", "coin", "close"])
    if len(df) < before:
        problems.append(f"удалено строк с пустыми ключами: {before - len(df)}")
    for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    neg = (df[["open", "high", "low", "close", "volume", "quote_volume"]] < 0).sum().sum()
    if neg:
        problems.append(f"отрицательных значений: {int(neg)}")
    df = df[(df["close"] > 0) & (df["high"] > 0) & (df["low"] > 0)]
    # high >= max(open, close), low <= min(open, close), high >= low
    bad_hl = int((df["high"] < df["low"]).sum())
    if bad_hl:
        problems.append(f"high < low: {bad_hl}")
    df = df.drop_duplicates(["date", "source", "coin"], keep="last")
    return df[DATASET_COLUMNS].reset_index(drop=True), problems


# ---------------------------------------------------------------------------
# Локальный датасет
# ---------------------------------------------------------------------------
def load_dataset(path=None):
    """Прочитать локальный датасет. Пустой DataFrame при отсутствии/ошибке."""
    path = Path(path or config.DATASET_FILE)
    if not path.exists():
        return pd.DataFrame(columns=DATASET_COLUMNS)
    try:
        df = pd.read_csv(path, parse_dates=["date"])
    except Exception:
        return pd.DataFrame(columns=DATASET_COLUMNS)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    return df.dropna(subset=["date", "coin", "close"]).reset_index(drop=True)


def save_dataset_atomic(df, path=None):
    """Атомарно сохранить датасет: запись во временный файл, затем замена."""
    path = Path(path or config.DATASET_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    df[DATASET_COLUMNS].to_csv(tmp, index=False)
    os.replace(tmp, path)
    return path


def save_raw(frames_by_source):
    """Сохранить сырые данные по источникам в data/raw/ (без очистки)."""
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    paths = {}
    for source, df in frames_by_source.items():
        if df is None or df.empty:
            continue
        path = config.RAW_BINANCE_FILE if source == "binance" else config.RAW_BITSTAMP_FILE
        df.to_csv(path, index=False)
        paths[source] = path
    return paths


def load_raw():
    """Прочитать сырые данные из data/raw/ (оба источника). Пустой DF, если нет."""
    frames = []
    for path in (config.RAW_BINANCE_FILE, config.RAW_BITSTAMP_FILE):
        if path.exists():
            try:
                frames.append(pd.read_csv(path))
            except Exception:
                continue
    if not frames:
        return pd.DataFrame(columns=DATASET_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def fetch_all(coins=None, days=None):
    """Скачать данные обоих источников. Вернуть (df, failures, per_source_counts)."""
    coins = coins or config.COINS
    days = days or config.HISTORY_DAYS
    frames, failures = [], []
    per_source = {"binance": 0, "bitstamp": 0}

    for source, fetcher in (("binance", _fetch_binance_pair),
                            ("bitstamp", _fetch_bitstamp_pair)):
        print(f"  Источник: {source}...")
        for code, info in coins.items():
            part, error = fetcher(code, info, days)
            if error or part is None or part.empty:
                failures.append((source, code, error))
                print(f"    {code}: не получено ({error})")
                continue
            frames.append(part)
            per_source[source] += len(part)
        print(f"    {source}: {per_source[source]} записей")

    if not frames:
        return pd.DataFrame(columns=DATASET_COLUMNS), failures, per_source
    return pd.concat(frames, ignore_index=True), failures, per_source


def fetch_by_source(coins=None, days=None, sources=None):
    """Скачать данные и вернуть (dict по источникам, failures, per_source)."""
    coins = coins or config.COINS
    days = days or config.HISTORY_DAYS
    sources = list(sources) if sources is not None else ["binance", "bitstamp"]
    fetchers = {"binance": _fetch_binance_pair, "bitstamp": _fetch_bitstamp_pair}
    by_source, failures = {}, []
    per_source = {"binance": 0, "bitstamp": 0}
    for source in sources:
        fetcher = fetchers.get(source)
        if fetcher is None:
            continue
        print(f"  Источник: {source}...")
        parts = []
        for code, info in coins.items():
            part, error = fetcher(code, info, days)
            if error or part is None or part.empty:
                failures.append((source, code, error))
                print(f"    {code}: не получено ({error})")
                continue
            parts.append(part)
            per_source[source] += len(part)
        by_source[source] = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=DATASET_COLUMNS)
        print(f"    {source}: {per_source[source]} записей")
    return by_source, failures, per_source


def clean_and_save(raw_df, path=None):
    """Очистить сырые данные и атомарно сохранить подготовленный CSV.

    Возвращает (stats, saved). Рабочий файл не перезаписывается, если очистка
    не дала ни одной корректной записи.
    """
    from modules.processing import clean_data
    clean, stats = clean_data(raw_df)
    saved = False
    if len(clean) > 0:
        save_dataset_atomic(clean, path)
        saved = True
    return clean, stats, saved


def update_dataset(coins=None, days=None, path=None, sources=None):
    """Безопасно обновить данные: сырые → data/raw/, затем очистка → market_data.csv.

    sources ограничивает набор источников (например, только доступные API).
    Возвращает dict со статистикой загрузки и итогового объединённого датасета.
    При полном сбое сети очищенный CSV не меняется, но в data возвращается
    последний локальный датасет.
    """
    path = Path(path or config.DATASET_FILE)
    previous = load_dataset(path)
    by_source, failures, per_source = fetch_by_source(coins, days, sources)
    raw_all = pd.concat([d for d in by_source.values() if not d.empty], ignore_index=True) \
        if any(not d.empty for d in by_source.values()) else pd.DataFrame(columns=DATASET_COLUMNS)

    # Сохраняем сырые данные только по фактически загруженным источникам.
    raw_paths = save_raw(by_source)

    # Статистика именно свежих данных (для контроля загрузки).
    from modules.processing import clean_data
    new_clean, new_stats = clean_data(raw_all)

    # Объединяем с прежним датасетом и нормализуем; дубликаты пересечения дат
    # удаляются по ключу (date, source, coin). Исторические данные сохраняются.
    parts = [frame for frame in (previous, new_clean) if not frame.empty]
    combined = pd.concat(parts, ignore_index=True) if len(parts) > 1 else (parts[0] if parts else new_clean)
    combined_clean, combined_stats = clean_data(combined)

    result = {
        "fetched_rows": len(raw_all),
        "raw_paths": {k: str(v) for k, v in raw_paths.items()},
        "previous_rows": len(previous),
        "new_rows": len(new_clean),
        "combined_rows": len(combined_clean),
        "clean_rows": len(combined_clean),
        "total_rows": len(combined_clean),
        "failures": failures,
        "per_source": per_source,
        "stats": new_stats,
        "new_stats": new_stats,
        "combined_stats": combined_stats,
        "data": combined_clean,
        "saved": False,
    }
    if len(new_clean) > 0 and len(combined_clean) >= len(previous):
        save_dataset_atomic(combined_clean, path)
        result["saved"] = True
    return result


def by_source(df, source):
    if df is None or df.empty or "source" not in df.columns:
        return df
    return df[df["source"] == source].reset_index(drop=True)


def available_sources(df):
    if df is None or df.empty or "source" not in df.columns:
        return []
    return sorted(df["source"].dropna().unique())


def source_status(df):
    """Краткая сводка по источникам: число записей и число монет."""
    status = {}
    if df is None or df.empty:
        return status
    for src, g in df.groupby("source"):
        status[src] = {"rows": len(g), "coins": int(g["coin"].nunique())}
    return status
