"""Источники исторических дневных данных: Binance и Bitstamp.

Оба источника — публичные, без API-ключа:
- Binance: /api/v3/klines (дневные свечи).
- Bitstamp: /api/v2/ohlc (дневные свечи), данные другой биржи для сверки.

Основной режим работы — автономный: программа читает подготовленный
локальный датасет data/market_data.csv. Интернет нужен только для
необязательного обновления данных.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

import config

# Колонки локального датасета (длинный формат: строка = день × источник × монета).
DATASET_COLUMNS = ["date", "source", "coin", "open", "high", "low", "close",
                   "volume", "quote_volume"]


# ---------------------------------------------------------------------------
# Binance
# ---------------------------------------------------------------------------
def fetch_binance(coins, days=None):
    """Дневные свечи Binance по публичному endpoint (без ключа)."""
    days = days or config.HISTORY_DAYS
    frames = []
    for code, info in coins.items():
        symbol = info["binance_symbol"]
        try:
            resp = requests.get(
                f"{config.BINANCE_BASE_URL}/api/v3/klines",
                params={"symbol": symbol, "interval": "1d", "limit": min(days + 1, 1000)},
                timeout=config.REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            print(f"  [Binance] {symbol}: не удалось получить данные ({type(exc).__name__})")
            continue

        df = pd.DataFrame(payload, columns=[
            "open_time", "open", "high", "low", "close", "volume",
            "close_time", "quote_volume", "trades",
            "taker_buy_base", "taker_buy_quote", "ignore"])
        if len(df) > 1:
            df = df.iloc[:-1]  # последняя свеча ещё не закрыта
        out = pd.DataFrame({
            "date": pd.to_datetime(df["open_time"], unit="ms", utc=True).dt.tz_localize(None).dt.normalize(),
            "source": "binance",
            "coin": code,
            "open": pd.to_numeric(df["open"], errors="coerce"),
            "high": pd.to_numeric(df["high"], errors="coerce"),
            "low": pd.to_numeric(df["low"], errors="coerce"),
            "close": pd.to_numeric(df["close"], errors="coerce"),
            "volume": pd.to_numeric(df["volume"], errors="coerce"),
            "quote_volume": pd.to_numeric(df["quote_volume"], errors="coerce"),
        })
        frames.append(out)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=DATASET_COLUMNS)


# ---------------------------------------------------------------------------
# Bitstamp
# ---------------------------------------------------------------------------
def fetch_bitstamp(coins, days=None):
    """Дневные свечи Bitstamp по публичному endpoint (без ключа).

    Bitstamp отдаёт open/high/low/close/volume в USD; оборот считаем как
    close × volume (оценка оборота в USD).
    """
    days = days or config.HISTORY_DAYS
    frames = []
    for code, info in coins.items():
        symbol = info.get("bitstamp_symbol")
        if not symbol:
            continue
        try:
            resp = requests.get(
                f"{config.BITSTAMP_BASE_URL}/ohlc/{symbol}/",
                params={"step": 86400, "limit": min(days, 1000)},
                timeout=config.REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            rows = resp.json()["data"]["ohlc"]
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"  [Bitstamp] {symbol}: не удалось получить данные ({type(exc).__name__})")
            continue

        df = pd.DataFrame(rows)
        if df.empty:
            continue
        close = pd.to_numeric(df["close"], errors="coerce")
        volume = pd.to_numeric(df["volume"], errors="coerce")
        out = pd.DataFrame({
            "date": pd.to_datetime(df["timestamp"].astype("int64"), unit="s", utc=True).dt.tz_localize(None).dt.normalize(),
            "source": "bitstamp",
            "coin": code,
            "open": pd.to_numeric(df["open"], errors="coerce"),
            "high": pd.to_numeric(df["high"], errors="coerce"),
            "low": pd.to_numeric(df["low"], errors="coerce"),
            "close": close,
            "volume": volume,
            "quote_volume": close * volume,
        })
        frames.append(out)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=DATASET_COLUMNS)


# ---------------------------------------------------------------------------
# Локальный датасет
# ---------------------------------------------------------------------------
def save_dataset(df, path=None):
    """Сохранить объединённый датасет в CSV (длинный формат)."""
    path = Path(path or config.DATASET_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    df[DATASET_COLUMNS].to_csv(path, index=False)
    return path


def load_dataset(path=None):
    """Прочитать локальный датасет. Возвращает DataFrame или пустой при ошибке."""
    path = Path(path or config.DATASET_FILE)
    if not path.exists():
        return pd.DataFrame(columns=DATASET_COLUMNS)
    try:
        df = pd.read_csv(path, parse_dates=["date"])
    except Exception:
        return pd.DataFrame(columns=DATASET_COLUMNS)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    return df.dropna(subset=["date", "coin", "close"]).reset_index(drop=True)


def build_dataset(coins=None, days=None):
    """Скачать оба источника и объединить в один датасет (для обновления)."""
    coins = coins or config.COINS
    days = days or config.HISTORY_DAYS
    frames = []
    for name, fetcher in (("Binance", fetch_binance), ("Bitstamp", fetch_bitstamp)):
        print(f"  Источник: {name}...")
        part = fetcher(coins, days)
        if not part.empty:
            print(f"    получено записей: {len(part)}")
            frames.append(part)
    if not frames:
        return pd.DataFrame(columns=DATASET_COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["source", "coin", "date"]).reset_index(drop=True)


def by_source(df, source):
    """Подмножество датасета по одному источнику."""
    if df is None or df.empty or "source" not in df.columns:
        return df
    return df[df["source"] == source].reset_index(drop=True)


def available_sources(df):
    if df is None or df.empty or "source" not in df.columns:
        return []
    return sorted(df["source"].dropna().unique())
