
"""Настройки проекта CryptoAnalytics."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
RESULTS_DIR = BASE_DIR / "results"
CHARTS_DIR = RESULTS_DIR / "charts"

DATASET_FILE = DATA_DIR / "market_data.csv"
RAW_BINANCE_FILE = RAW_DIR / "binance_raw.csv"
RAW_BITSTAMP_FILE = RAW_DIR / "bitstamp_raw.csv"

BINANCE_URL = "https://data-api.binance.vision"
BITSTAMP_URL = "https://www.bitstamp.net/api/v2"

HISTORY_DAYS = 365
REQUEST_TIMEOUT = 25

COINS = {
    "BTC": ("BTCUSDT", "btcusd"),
    "ETH": ("ETHUSDT", "ethusd"),
    "SOL": ("SOLUSDT", "solusd"),
    "XRP": ("XRPUSDT", "xrpusd"),
    "ADA": ("ADAUSDT", "adausd"),
    "DOGE": ("DOGEUSDT", "dogeusd"),
    "LTC": ("LTCUSDT", "ltcusd"),
    "LINK": ("LINKUSDT", "linkusd"),
    "AVAX": ("AVAXUSDT", "avaxusd"),
    "DOT": ("DOTUSDT", "dotusd"),
}

REQUIRED_COLUMNS = [
    "date", "source", "coin", "open", "high",
    "low", "close", "volume", "quote_volume"
]
