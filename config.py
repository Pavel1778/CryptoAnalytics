"""Параметры проекта и чтение переменных окружения из .env."""
from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Binance — единственный внешний источник рыночных данных.
# Публичные endpoints (/api/v3/klines) не требуют API-ключа.
BINANCE_BASE_URL = os.getenv("BINANCE_BASE_URL", "https://data-api.binance.vision").rstrip("/")
BINANCE_FALLBACK_URL = os.getenv("BINANCE_FALLBACK_URL", "https://api.binance.com").rstrip("/")

HISTORY_DAYS = max(7, min(int(os.getenv("HISTORY_DAYS", "90")), 1000))
REQUEST_TIMEOUT = max(5, int(os.getenv("REQUEST_TIMEOUT", "25")))

# ---------------------------------------------------------------------------
# ИИ: несколько независимых провайдеров за единым интерфейсом.
# ТЗ требует применение ИИ минимум на двух этапах. Этап 1 — анализ показателей,
# этап 2 — независимая проверка выводов другим провайдером.
# ---------------------------------------------------------------------------
AI_MAX_TOKENS = max(256, int(os.getenv("AI_MAX_TOKENS", "1500")))
AI_TIMEOUT = max(20, int(os.getenv("AI_TIMEOUT", "120")))
AI_RETRIES = max(0, min(int(os.getenv("AI_RETRIES", "2")), 5))

# OpenRouter (агрегатор моделей)
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct").strip()

# Groq (OpenAI-совместимый endpoint)
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()

# GigaChat (OAuth + собственный формат). GIGACHAT_AUTH_KEY — base64 client_id:secret.
GIGACHAT_AUTH_URL = os.getenv("GIGACHAT_AUTH_URL", "https://ngw.devices.sberbank.ru:9443/api/v2/oauth").strip()
GIGACHAT_BASE_URL = os.getenv("GIGACHAT_BASE_URL", "https://gigachat.devices.sberbank.ru/api/v1").rstrip("/")
GIGACHAT_AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY", "").strip()
GIGACHAT_SCOPE = os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip()
# Путь к CA-сертификату для GigaChat. TLS НЕ отключается: проверка всегда включена.
# По умолчанию — встроенный бандл «Русский доверенный корневой/промежуточный CA»
# (certs/russian_trusted_ca.pem). Можно переопределить через GIGACHAT_CA_BUNDLE.
_DEFAULT_CA = BASE_DIR / "certs" / "russian_trusted_ca.pem"
GIGACHAT_CA_BUNDLE = os.getenv("GIGACHAT_CA_BUNDLE", "").strip() or (
    str(_DEFAULT_CA) if _DEFAULT_CA.exists() else "")
GIGACHAT_MODEL = os.getenv("GIGACHAT_MODEL", "GigaChat").strip()

# Google Gemini
GEMINI_BASE_URL = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

# Выбор провайдеров для двух этапов ИИ (имена: openrouter, groq, gigachat, gemini).
# По умолчанию — две независимые интеграции, как требовало ТЗ.
AI_STAGE1_PROVIDER = os.getenv("AI_STAGE1_PROVIDER", "groq").strip().lower()
AI_STAGE2_PROVIDER = os.getenv("AI_STAGE2_PROVIDER", "gemini").strip().lower()

# Список анализируемых криптовалют (торговые пары Binance USDT).
COINS = {
    "BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"},
    "ETH": {"name": "Ethereum", "binance_symbol": "ETHUSDT"},
    "SOL": {"name": "Solana", "binance_symbol": "SOLUSDT"},
    "BNB": {"name": "BNB", "binance_symbol": "BNBUSDT"},
    "XRP": {"name": "XRP", "binance_symbol": "XRPUSDT"},
}
