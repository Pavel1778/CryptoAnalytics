"""Параметры консольного скрипта сравнительного анализа криптовалют."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"

# Локальный подготовленный датасет (основной источник данных, работает офлайн).
DATASET_FILE = DATA_DIR / "market_data.csv"

# --- Источник 1: Binance (публичный, без API-ключа) ---
BINANCE_BASE_URL = "https://data-api.binance.vision"
# --- Источник 2: Bitstamp (публичный, без API-ключа; другая биржа для сверки) ---
BITSTAMP_BASE_URL = "https://www.bitstamp.net/api/v2"

HISTORY_DAYS = 60          # глубина истории при обновлении данных
REQUEST_TIMEOUT = 20       # таймаут запроса, сек

# Анализируемые активы: тикер, пара на Binance и пара на Bitstamp.
COINS = {
    "BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT", "bitstamp_symbol": "btcusd"},
    "ETH": {"name": "Ethereum", "binance_symbol": "ETHUSDT", "bitstamp_symbol": "ethusd"},
    "SOL": {"name": "Solana", "binance_symbol": "SOLUSDT", "bitstamp_symbol": "solusd"},
}

SOURCE_LABELS = {"binance": "Binance", "bitstamp": "Bitstamp"}
