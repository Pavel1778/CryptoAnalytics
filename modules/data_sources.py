
"""Получение исторических данных Binance и Bitstamp."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

from config import (
    COINS, HISTORY_DAYS, REQUEST_TIMEOUT,
    BINANCE_URL, BITSTAMP_URL, DATASET_FILE,
    RAW_BINANCE_FILE, RAW_BITSTAMP_FILE
)
from modules.processing import clean_data


COLUMNS = [
    "date", "source", "coin", "open", "high",
    "low", "close", "volume", "quote_volume"
]

KEY_COLUMNS = ["date", "source", "coin"]


def normalize_frame(frame):
    """Приводит ключевые поля к единому типу перед объединением."""
    frame = frame.copy()
    frame["date"] = pd.to_datetime(
        frame["date"], errors="coerce"
    ).dt.normalize()
    frame["coin"] = frame["coin"].astype("string").str.strip().str.upper()
    frame["source"] = frame["source"].astype("string").str.strip().str.lower()
    return frame


def fetch_binance(coin, symbol):
    url = f"{BINANCE_URL}/api/v3/klines"
    params = {
        "symbol": symbol,
        "interval": "1d",
        "limit": HISTORY_DAYS
    }

    response = requests.get(
        url, params=params, timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    rows = []
    for item in response.json():
        rows.append({
            "date": pd.to_datetime(item[0], unit="ms", utc=True).date(),
            "source": "binance",
            "coin": coin,
            "open": float(item[1]),
            "high": float(item[2]),
            "low": float(item[3]),
            "close": float(item[4]),
            "volume": float(item[5]),
            "quote_volume": float(item[7])
        })

    return pd.DataFrame(rows, columns=COLUMNS)


def fetch_bitstamp(coin, symbol):
    url = f"{BITSTAMP_URL}/ohlc/{symbol}/"

    now = datetime.now(timezone.utc)
    start = int((now - timedelta(days=HISTORY_DAYS)).timestamp())

    params = {
        "step": 86400,
        "limit": HISTORY_DAYS,
        "start": start,
        "end": int(now.timestamp())
    }

    response = requests.get(
        url, params=params, timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    candles = response.json()["data"]["ohlc"]
    rows = []

    for item in candles:
        close = float(item["close"])
        volume = float(item["volume"])

        rows.append({
            "date": datetime.fromtimestamp(
                int(item["timestamp"]), timezone.utc
            ).date(),
            "source": "bitstamp",
            "coin": coin,
            "open": float(item["open"]),
            "high": float(item["high"]),
            "low": float(item["low"]),
            "close": close,
            "volume": volume,
            "quote_volume": close * volume
        })

    return pd.DataFrame(rows, columns=COLUMNS)


def update_dataset():
    RAW_BINANCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATASET_FILE.parent.mkdir(parents=True, exist_ok=True)

    binance_data = []
    bitstamp_data = []

    for coin, symbols in COINS.items():
        for source, function, symbol, storage in [
            ("Binance", fetch_binance, symbols[0], binance_data),
            ("Bitstamp", fetch_bitstamp, symbols[1], bitstamp_data)
        ]:
            try:
                result = function(coin, symbol)
                if not result.empty:
                    storage.append(result)
                print(f"{source} / {coin}: получено {len(result)} записей")
            except (requests.RequestException, ValueError, KeyError) as error:
                print(f"{source} / {coin}: ошибка загрузки — {error}")

    frames = binance_data + bitstamp_data

    if not frames:
        raise RuntimeError("Не удалось получить данные ни из одного источника.")

    new_data = normalize_frame(pd.concat(frames, ignore_index=True))
    new_data, _ = clean_data(new_data, verbose=False)
    new_data["_priority"] = 1

    if binance_data:
        pd.concat(binance_data).to_csv(RAW_BINANCE_FILE, index=False)

    if bitstamp_data:
        pd.concat(bitstamp_data).to_csv(RAW_BITSTAMP_FILE, index=False)

    if DATASET_FILE.exists():
        old_data = normalize_frame(pd.read_csv(DATASET_FILE))
        old_data, _ = clean_data(old_data, verbose=False)
        old_data["_priority"] = 0
        new_data = pd.concat([old_data, new_data], ignore_index=True)

    new_data = new_data.dropna(subset=KEY_COLUMNS)

    if new_data.empty:
        raise RuntimeError(
            "После объединения не осталось корректных записей."
        )

    # Новые строки важнее старых; среди дублей старого файла остаётся
    # строка с максимальным quote_volume — как в clean_data.
    new_data = new_data.sort_values(
        ["_priority", "quote_volume"], na_position="first"
    )
    new_data = new_data.drop_duplicates(KEY_COLUMNS, keep="last")
    new_data = new_data.drop(columns="_priority")
    new_data = new_data.sort_values(["coin", "source", "date"])

    new_data.to_csv(DATASET_FILE, index=False)
    return new_data
