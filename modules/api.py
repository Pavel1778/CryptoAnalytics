"""Загрузка исторических дневных свечей Binance.

Binance — единственный внешний источник рыночных данных. Публичный
endpoint /api/v3/klines не требует API-ключа.

Используется официальный публичный адрес data-api.binance.vision, а при
его недоступности — резервный api.binance.com.
"""
import time

import pandas as pd
import requests

from config import BINANCE_BASE_URL, BINANCE_FALLBACK_URL, HISTORY_DAYS, REQUEST_TIMEOUT

KLINES_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades",
    "taker_buy_base", "taker_buy_quote", "ignore",
]

RAW_COLUMNS = ["date", "coin", "coin_name", "open", "high", "low",
               "close", "volume", "quote_volume", "trades"]


def _get_json(url, params, label):
    """GET-запрос. Возвращает (payload, error_kind)."""
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.Timeout:
        print(f"  [{label}] таймаут {REQUEST_TIMEOUT} сек")
        return None, "timeout"
    except requests.exceptions.ConnectionError:
        print(f"  [{label}] сеть недоступна")
        return None, "connection"
    except requests.exceptions.RequestException as exc:
        print(f"  [{label}] ошибка запроса: {exc}")
        return None, "connection"

    if response.status_code in (429, 418):
        print(f"  [{label}] превышен лимит запросов (HTTP {response.status_code})")
        return None, "rate_limit"
    if response.status_code != 200:
        print(f"  [{label}] ошибка API (HTTP {response.status_code}): {response.text[:200]}")
        return None, "http"

    try:
        return response.json(), None
    except ValueError:
        print(f"  [{label}] ответ не является корректным JSON")
        return None, "invalid_json"


def _fetch_from(base_url, symbol, days, label):
    payload, error = _get_json(
        f"{base_url}/api/v3/klines",
        {"symbol": symbol, "interval": "1d", "limit": min(days + 1, 1000)},
        label,
    )
    if error or not payload:
        return pd.DataFrame(), error
    return _parse_klines(payload), None


def _parse_klines(payload):
    frame = pd.DataFrame(payload, columns=KLINES_COLUMNS)
    frame["date"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True).dt.normalize()
    for col in ["open", "high", "low", "close", "volume", "quote_volume", "trades"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    # Последняя свеча ещё не закрыта — она неполная и в анализ не идёт.
    if len(frame) > 1:
        frame = frame.iloc[:-1]
    return frame[["date", "open", "high", "low", "close",
                  "volume", "quote_volume", "trades"]]


def fetch_klines(symbol, days=None):
    """Дневные свечи одной торговой пары. Пустой DataFrame при ошибке."""
    if days is None:
        days = HISTORY_DAYS
    frame, error = _fetch_from(BINANCE_BASE_URL, symbol, days, f"klines {symbol}")
    if error and BINANCE_FALLBACK_URL and BINANCE_FALLBACK_URL != BINANCE_BASE_URL:
        print(f"  [{symbol}] повтор через резервный адрес {BINANCE_FALLBACK_URL}")
        frame, error = _fetch_from(BINANCE_FALLBACK_URL, symbol, days, f"klines {symbol}")
    return frame


def collect_market_data(coins, days=None):
    """Собрать «сырые» дневные свечи по всем активам.

    Возвращает DataFrame со столбцами:
        date, coin, coin_name, open, high, low, close, volume, quote_volume, trades
    Никакие производные показатели здесь не считаются.
    """
    frames, failures = [], []
    for code, info in coins.items():
        symbol = info["binance_symbol"]
        print(f"[{code}] Binance: дневные свечи {symbol}...")
        klines = fetch_klines(symbol, days)
        if klines.empty:
            failures.append(code)
            continue
        klines.insert(1, "coin", code)
        klines.insert(2, "coin_name", info["name"])
        frames.append(klines)
        print(f"[{code}] получено записей: {len(klines)}")
        time.sleep(0.3)

    if failures:
        print(f"\nНе удалось получить данные по активам: {', '.join(failures)}")
    if not frames:
        return pd.DataFrame(columns=RAW_COLUMNS)
    return pd.concat(frames, ignore_index=True)[RAW_COLUMNS]
