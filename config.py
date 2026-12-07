"""Параметры проекта и чтение переменных окружения из .env."""
from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Binance — единственный внешний источник рыночных данных.
# Публичные endpoints (/api/v3/klines, /api/v3/ticker/24hr) не требуют API-ключа.
BINANCE_BASE_URL = os.getenv("BINANCE_BASE_URL", "https://api.binance.com").rstrip("/")

HISTORY_DAYS = max(7, min(int(os.getenv("HISTORY_DAYS", "90")), 1000))
REQUEST_TIMEOUT = max(5, int(os.getenv("REQUEST_TIMEOUT", "25")))

# Две независимые бесплатные модели через единый OpenRouter API.
# Названия моделей задаются в .env и не требуют изменения кода.
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL_1 = os.getenv("OPENROUTER_MODEL_1", "nvidia/nemotron-3-ultra-550b-a55b:free").strip()
OPENROUTER_MODEL_2 = os.getenv("OPENROUTER_MODEL_2", "particle-ai/particle-1:free").strip()
OPENROUTER_MAX_TOKENS = max(512, int(os.getenv("OPENROUTER_MAX_TOKENS", "4000")))

# Список анализируемых криптовалют (торговые пары Binance USDT).
COINS = {
    "BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"},
    "ETH": {"name": "Ethereum", "binance_symbol": "ETHUSDT"},
    "SOL": {"name": "Solana", "binance_symbol": "SOLUSDT"},
    "BNB": {"name": "BNB", "binance_symbol": "BNBUSDT"},
    "XRP": {"name": "XRP", "binance_symbol": "XRPUSDT"},
}
