"""Параметры консольного скрипта сравнительного анализа криптовалют."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
CHARTS_DIR = RESULTS_DIR / "charts"

# Сырые данные (как получено от бирж, без изменений) и очищенный датасет.
RAW_DIR = DATA_DIR / "raw"
RAW_BINANCE_FILE = RAW_DIR / "binance_raw.csv"
RAW_BITSTAMP_FILE = RAW_DIR / "bitstamp_raw.csv"
# Очищенный и подготовленный датасет (основной источник для анализа, офлайн).
DATASET_FILE = DATA_DIR / "market_data.csv"

# --- Источники данных (публичные, без API-ключа) ---
BINANCE_BASE_URL = "https://data-api.binance.vision"
BITSTAMP_BASE_URL = "https://www.bitstamp.net/api/v2"

HISTORY_DAYS = 365          # глубина истории при обновлении, дней
REQUEST_TIMEOUT = 25        # таймаут одного запроса, сек
MAX_RETRIES = 4             # повторы при временных сетевых ошибках
RETRY_DELAY = 2.0           # базовая задержка между повторами, сек

# Десять ликвидных активов, доступных на обеих биржах.
# binance_symbol — пара к USDT, bitstamp_symbol — пара к USD.
COINS = {
    "BTC":  {"name": "Bitcoin",      "binance_symbol": "BTCUSDT",  "bitstamp_symbol": "btcusd"},
    "ETH":  {"name": "Ethereum",     "binance_symbol": "ETHUSDT",  "bitstamp_symbol": "ethusd"},
    "SOL":  {"name": "Solana",       "binance_symbol": "SOLUSDT",  "bitstamp_symbol": "solusd"},
    "XRP":  {"name": "XRP",          "binance_symbol": "XRPUSDT",  "bitstamp_symbol": "xrpusd"},
    "ADA":  {"name": "Cardano",      "binance_symbol": "ADAUSDT",  "bitstamp_symbol": "adausd"},
    "DOGE": {"name": "Dogecoin",     "binance_symbol": "DOGEUSDT", "bitstamp_symbol": "dogeusd"},
    "LTC":  {"name": "Litecoin",     "binance_symbol": "LTCUSDT",  "bitstamp_symbol": "ltcusd"},
    "LINK": {"name": "Chainlink",    "binance_symbol": "LINKUSDT", "bitstamp_symbol": "linkusd"},
    "AVAX": {"name": "Avalanche",    "binance_symbol": "AVAXUSDT", "bitstamp_symbol": "avaxusd"},
    "DOT":  {"name": "Polkadot",     "binance_symbol": "DOTUSDT",  "bitstamp_symbol": "dotusd"},
}

SOURCE_LABELS = {"binance": "Binance", "bitstamp": "Bitstamp"}
