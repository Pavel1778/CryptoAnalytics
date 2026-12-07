"""Загрузка рыночных данных из Binance публичных endpoints.

Binance выбран единственным внешним источником: его публичные методы
не требуют регистрации и API-ключа.

Используемые endpoints:
- GET /api/v3/klines      — дневные свечи OHLCV (история)
- GET /api/v3/ticker/24hr — сводка за последние 24 часа

Ошибки разделяются по типу (сеть / лимиты / недоступность пары) и
выводятся в консоль без раскрытия секретов.
"""
import time
import requests
import pandas as pd
from config import BINANCE_BASE_URL, HISTORY_DAYS, REQUEST_TIMEOUT

KLINES_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "trades",
    "taker_buy_base", "taker_buy_quote", "ignore",
]


def _get_json(url, params, label):
    """Выполнить GET и вернуть (payload, error_kind).

    error_kind: None | "connection" | "timeout" | "rate_limit" | "not_found"
    | "http" | "invalid_json".
    """
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.Timeout:
        print(f"  [{label}] Ошибка подключения: превышен таймаут {REQUEST_TIMEOUT} сек")
        return None, "timeout"
    except requests.exceptions.ConnectionError:
        print(f"  [{label}] Ошибка подключения: сеть недоступна")
        return None, "connection"
    except requests.exceptions.RequestException as exc:
        print(f"  [{label}] Ошибка запроса: {exc}")
        return None, "connection"

    if response.status_code == 429 or response.status_code == 418:
        print(f"  [{label}] Превышен лимит запросов Binance (HTTP {response.status_code})")
        return None, "rate_limit"
    if response.status_code == 400:
        print(f"  [{label}] Недоступен запрос (HTTP 400): {response.text[:200]}")
        return None, "not_found"
    if response.status_code != 200:
        print(f"  [{label}] Ошибка API (HTTP {response.status_code}): {response.text[:200]}")
        return None, "http"

    try:
        return response.json(), None
    except ValueError:
        print(f"  [{label}] Ответ не является корректным JSON")
        return None, "invalid_json"


def fetch_binance_klines(symbol, days=None):
    """Дневные свечи одной торговой пары. Пустой DataFrame при ошибке."""
    if days is None:
        days = HISTORY_DAYS
    payload, _ = _get_json(
        f"{BINANCE_BASE_URL}/api/v3/klines",
        {"symbol": symbol, "interval": "1d", "limit": min(days + 1, 1000)},
        f"klines {symbol}",
    )
    if not payload:
        return pd.DataFrame()

    frame = pd.DataFrame(payload, columns=KLINES_COLUMNS)
    frame["date"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True).dt.normalize().dt.date
    for col in ["open", "high", "low", "close", "volume", "quote_volume", "trades"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    # Отбрасываем текущую (ещё не закрытую) свечу: она неполная.
    if len(frame) > 1:
        frame = frame.iloc[:-1]
    return frame[["date", "open", "high", "low", "close", "volume", "quote_volume", "trades"]]


def fetch_binance_24hr(symbol):
    """Сводка за 24 часа для одной пары. Пустой dict при ошибке."""
    payload, _ = _get_json(
        f"{BINANCE_BASE_URL}/api/v3/ticker/24hr",
        {"symbol": symbol},
        f"ticker24h {symbol}",
    )
    if not isinstance(payload, dict):
        return {}
    result = {}
    for src, dst in [("lastPrice", "last_price"), ("volume", "volume_24h"),
                     ("quoteVolume", "quote_volume_24h"), ("priceChangePercent", "change_24h_pct"),
                     ("highPrice", "high_24h"), ("lowPrice", "low_24h"), ("count", "trades_24h")]:
        value = payload.get(src)
        result[dst] = float(value) if value not in (None, "") else None
    return result


def collect_market_data(coins, days=None):
    """Собрать исторические свечи и 24h-сводку по всем активам.

    Возвращает «сырой» DataFrame со столбцами:
        date, coin, coin_name, open, high, low, close, volume, quote_volume,
        trades, last_price, change_24h_pct, volume_24h, quote_volume_24h,
        high_24h, low_24h, trades_24h
    """
    frames = []
    failures = []
    for code, info in coins.items():
        symbol = info["binance_symbol"]
        print(f"\n[{code}] Binance: дневные свечи {symbol}...")
        klines = fetch_binance_klines(symbol, days)
        if klines.empty:
            failures.append(code)
            continue
        klines["coin"] = code
        klines["coin_name"] = info["name"]

        print(f"[{code}] Binance: сводка за 24 часа {symbol}...")
        ticker = fetch_binance_24hr(symbol)
        for key, value in ticker.items():
            klines[key] = value

        frames.append(klines)
        print(f"[{code}] Получено дневных записей: {len(klines)}")
        time.sleep(0.4)

    if failures:
        print(f"\nНе удалось получить данные по активам: {', '.join(failures)}")
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)
