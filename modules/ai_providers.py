"""Единый интерфейс к нескольким независимым ИИ-провайдерам.

Каждый провайдер — отдельный адаптер с общей сигнатурой `complete(system, user)`.
Возвращается стандартизированный результат AIResult.

Ошибки классифицируются единообразно: NO_KEY, NO_MODEL, TIMEOUT, CONNECTION,
AUTH, RATE_LIMIT, MODEL_NOT_FOUND, SERVER, HTTP_ERROR, EMPTY_CONTENT, BAD_RESPONSE.

Ключи берутся только из config (переменные окружения/.env) и никогда не
логируются и не возвращаются в тексте ошибок.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

import requests

import config


@dataclass
class AIResult:
    provider: str
    model: str
    ok: bool
    text: str = ""
    error_kind: str | None = None
    error_message: str = ""
    latency_s: float = 0.0
    raw: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "provider": self.provider,
            "model": self.model,
            "ok": self.ok,
            "text": self.text,
            "error_kind": self.error_kind,
            "error_message": self.error_message,
            "latency_s": round(self.latency_s, 2),
        }


def classify_http(status_code: int) -> tuple[str, str]:
    if status_code == 400:
        return "BAD_REQUEST", "Некорректный запрос"
    if status_code in (401, 403):
        return "AUTH", "Ошибка авторизации: неверный или недействительный ключ"
    if status_code == 402:
        return "BILLING", "Недостаточно средств/лимитов"
    if status_code == 404:
        return "MODEL_NOT_FOUND", "Модель или endpoint не найдены"
    if status_code == 429:
        return "RATE_LIMIT", "Превышен лимит запросов"
    if status_code >= 500:
        return "SERVER", f"Сервер провайдера недоступен (HTTP {status_code})"
    return "HTTP_ERROR", f"HTTP ошибка {status_code}"


def _network_error(exc, timeout) -> tuple[str, str]:
    if isinstance(exc, requests.exceptions.Timeout):
        return "TIMEOUT", f"Превышен таймаут {timeout} сек"
    # TLS-ошибка: сертификат не проходит проверку (например, нет корневого CA Сбера).
    if isinstance(exc, requests.exceptions.SSLError):
        return "TLS", ("Ошибка TLS: сертификат сервера не прошёл проверку. "
                       "Для GigaChat укажите GIGACHAT_CA_BUNDLE (путь к корневому "
                       "сертификату Сбера). Проверку TLS отключать нельзя.")
    if isinstance(exc, requests.exceptions.ConnectionError):
        return "CONNECTION", "Сеть недоступна или провайдер отклоняет соединение"
    return "REQUEST", f"Ошибка запроса: {type(exc).__name__}"


def _scrub(text: str, *secrets: str) -> str:
    out = str(text)
    for s in secrets:
        if s:
            out = out.replace(s, "<KEY_HIDDEN>")
    return out[:400]


class BaseProvider:
    name = "base"

    def __init__(self, model: str, api_key: str = ""):
        self.model = model
        self.api_key = api_key
        self.timeout = config.AI_TIMEOUT

    def is_configured(self) -> bool:
        return bool(self.api_key) and bool(self.model)

    def complete(self, system: str, user: str) -> AIResult:
        raise NotImplementedError


class OpenAICompatibleProvider(BaseProvider):
    """Общая логика для провайдеров с /chat/completions в стиле OpenAI."""

    base_url = ""
    extra_headers: dict = {}

    def _url(self) -> str:
        return f"{self.base_url}/chat/completions"

    def complete(self, system, user) -> AIResult:
        start = time.time()
        if not self.api_key:
            return AIResult(self.name, self.model, False,
                            error_kind="NO_KEY", error_message="Не задан API-ключ")
        if not self.model:
            return AIResult(self.name, self.model, False,
                            error_kind="NO_MODEL", error_message="Не задано имя модели")

        headers = {"Authorization": f"Bearer {self.api_key}",
                   "Content-Type": "application/json"}
        headers.update(self.extra_headers)
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": config.AI_MAX_TOKENS,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
        }
        try:
            resp = requests.post(self._url(), headers=headers, json=payload,
                                 timeout=self.timeout)
        except requests.exceptions.RequestException as exc:
            kind, msg = _network_error(exc, self.timeout)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=time.time() - start)

        latency = time.time() - start
        if resp.status_code != 200:
            kind, msg = classify_http(resp.status_code)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=latency,
                            raw={"body": _scrub(resp.text, self.api_key)})
        try:
            body = resp.json()
        except ValueError:
            return AIResult(self.name, self.model, False, error_kind="BAD_RESPONSE",
                            error_message="Ответ не является JSON", latency_s=latency)

        if isinstance(body, dict) and body.get("error"):
            err = body["error"]
            return AIResult(self.name, self.model, False, error_kind="API_ERROR",
                            error_message=str(err.get("message", err))[:300],
                            latency_s=latency)
        try:
            text = body["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, TypeError):
            return AIResult(self.name, self.model, False, error_kind="BAD_RESPONSE",
                            error_message="Нет choices[0].message", latency_s=latency)
        if not text.strip():
            return AIResult(self.name, self.model, False, error_kind="EMPTY_CONTENT",
                            error_message="Модель вернула пустой ответ", latency_s=latency)
        return AIResult(self.name, self.model, True, text=text, latency_s=latency,
                        raw={"usage": body.get("usage", {})})


class OpenRouterProvider(OpenAICompatibleProvider):
    name = "openrouter"

    def __init__(self, model=None, api_key=None):
        super().__init__(model or config.OPENROUTER_MODEL,
                         config.OPENROUTER_API_KEY if api_key is None else api_key)
        self.base_url = config.OPENROUTER_BASE_URL
        self.extra_headers = {"HTTP-Referer": "https://localhost/cryptoanalytics",
                              "X-Title": "CryptoAnalytics"}


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"

    def __init__(self, model=None, api_key=None):
        super().__init__(model or config.GROQ_MODEL,
                         config.GROQ_API_KEY if api_key is None else api_key)
        self.base_url = config.GROQ_BASE_URL


class GigaChatProvider(BaseProvider):
    """GigaChat: OAuth-токен + собственный формат chat/completions."""

    name = "gigachat"

    def __init__(self, model=None, auth_key=None):
        super().__init__(model or config.GIGACHAT_MODEL,
                         config.GIGACHAT_AUTH_KEY if auth_key is None else auth_key)
        self._access_token = None
        self._token_exp = 0.0

    def _verify(self):
        """TLS всегда проверяется: либо системные корни (True), либо указанный CA-файл."""
        return config.GIGACHAT_CA_BUNDLE or True

    def _credential_hint(self) -> str:
        """Понятная диагностика формата ключа без раскрытия самого ключа."""
        key = self.api_key or ""
        import base64 as _b64
        hint = ("GIGACHAT_AUTH_KEY должен быть base64 от строки 'client_id:client_secret' "
                "(получается в личном кабинете GigaChat Studio).")
        if not key:
            return "Ключ не задан. " + hint
        try:
            decoded = _b64.b64decode(key, validate=True).decode("utf-8", "ignore")
            if ":" not in decoded:
                return ("Ключ декодируется, но не содержит ':' — ожидается base64 "
                        "от 'client_id:client_secret'. " + hint)
        except Exception:
            return "Ключ не является корректным base64. " + hint
        return ""

    def _get_token(self) -> tuple[str | None, AIResult | None]:
        now = time.time()
        if self._access_token and now < self._token_exp - 30:
            return self._access_token, None
        start = time.time()
        try:
            resp = requests.post(
                config.GIGACHAT_AUTH_URL,
                headers={"Authorization": f"Basic {self.api_key}",
                         "RqUID": str(uuid.uuid4()),
                         "Content-Type": "application/x-www-form-urlencoded",
                         "Accept": "application/json"},
                data={"scope": config.GIGACHAT_SCOPE},
                timeout=self.timeout,
                verify=self._verify(),
            )
        except requests.exceptions.RequestException as exc:
            kind, msg = _network_error(exc, self.timeout)
            return None, AIResult(self.name, self.model, False, error_kind=kind,
                                  error_message=msg, latency_s=time.time() - start)
        if resp.status_code != 200:
            kind, msg = classify_http(resp.status_code)
            if kind == "AUTH":
                hint = self._credential_hint()
                if hint:
                    msg = f"{msg}. {hint}"
                else:
                    msg = (f"{msg}. Сервер отклонил ключ (credentials doesn't match db data) — "
                           "проверьте, что ключ активен и относится к выбранному scope "
                           f"({config.GIGACHAT_SCOPE}).")
            return None, AIResult(self.name, self.model, False, error_kind=kind,
                                  error_message=msg, latency_s=time.time() - start,
                                  raw={"body": _scrub(resp.text, self.api_key)})
        data = resp.json()
        self._access_token = data.get("access_token")
        exp = data.get("expires_at")
        self._token_exp = exp / 1000.0 if exp else now + 1500
        if not self._access_token:
            return None, AIResult(self.name, self.model, False, error_kind="BAD_RESPONSE",
                                  error_message="OAuth не вернул access_token")
        return self._access_token, None

    def complete(self, system, user) -> AIResult:
        start = time.time()
        if not self.api_key:
            return AIResult(self.name, self.model, False, error_kind="NO_KEY",
                            error_message="Не задан GIGACHAT_AUTH_KEY")
        if not self.model:
            return AIResult(self.name, self.model, False, error_kind="NO_MODEL",
                            error_message="Не задано имя модели")
        token, err = self._get_token()
        if err:
            return err
        try:
            resp = requests.post(
                f"{config.GIGACHAT_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {token}",
                         "Content-Type": "application/json"},
                json={"model": self.model,
                      "temperature": 0.2,
                      "max_tokens": config.AI_MAX_TOKENS,
                      "messages": [{"role": "system", "content": system},
                                   {"role": "user", "content": user}]},
                timeout=self.timeout, verify=self._verify(),
            )
        except requests.exceptions.RequestException as exc:
            kind, msg = _network_error(exc, self.timeout)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=time.time() - start)
        latency = time.time() - start
        if resp.status_code != 200:
            kind, msg = classify_http(resp.status_code)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=latency,
                            raw={"body": _scrub(resp.text, self.api_key, token)})
        try:
            text = resp.json()["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, TypeError, ValueError):
            return AIResult(self.name, self.model, False, error_kind="BAD_RESPONSE",
                            error_message="Некорректная структура ответа", latency_s=latency)
        if not text.strip():
            return AIResult(self.name, self.model, False, error_kind="EMPTY_CONTENT",
                            error_message="Модель вернула пустой ответ", latency_s=latency)
        return AIResult(self.name, self.model, True, text=text, latency_s=latency)


class GeminiProvider(BaseProvider):
    """Google Gemini REST API (generateContent)."""

    name = "gemini"

    def __init__(self, model=None, api_key=None):
        super().__init__(model or config.GEMINI_MODEL,
                         config.GEMINI_API_KEY if api_key is None else api_key)

    def complete(self, system, user) -> AIResult:
        start = time.time()
        if not self.api_key:
            return AIResult(self.name, self.model, False, error_kind="NO_KEY",
                            error_message="Не задан GEMINI_API_KEY")
        if not self.model:
            return AIResult(self.name, self.model, False, error_kind="NO_MODEL",
                            error_message="Не задано имя модели")
        url = f"{config.GEMINI_BASE_URL}/models/{self.model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.2,
                                 "maxOutputTokens": config.AI_MAX_TOKENS},
        }
        try:
            resp = requests.post(url, params={"key": self.api_key},
                                 json=payload, timeout=self.timeout)
        except requests.exceptions.RequestException as exc:
            kind, msg = _network_error(exc, self.timeout)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=time.time() - start)
        latency = time.time() - start
        if resp.status_code != 200:
            kind, msg = classify_http(resp.status_code)
            return AIResult(self.name, self.model, False, error_kind=kind,
                            error_message=msg, latency_s=latency,
                            raw={"body": _scrub(resp.text, self.api_key)})
        try:
            candidates = resp.json().get("candidates", [])
            parts = candidates[0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError, ValueError):
            return AIResult(self.name, self.model, False, error_kind="BAD_RESPONSE",
                            error_message="Некорректная структура ответа", latency_s=latency)
        if not text.strip():
            return AIResult(self.name, self.model, False, error_kind="EMPTY_CONTENT",
                            error_message="Модель вернула пустой ответ", latency_s=latency)
        return AIResult(self.name, self.model, True, text=text, latency_s=latency)


PROVIDER_CLASSES = {
    "openrouter": OpenRouterProvider,
    "groq": GroqProvider,
    "gigachat": GigaChatProvider,
    "gemini": GeminiProvider,
}


def get_provider(name: str, model: str | None = None) -> BaseProvider:
    """Создать адаптер провайдера по имени. Неизвестное имя → ValueError."""
    key = (name or "").strip().lower()
    cls = PROVIDER_CLASSES.get(key)
    if cls is None:
        raise ValueError(f"Неизвестный провайдер '{name}'. "
                         f"Доступны: {', '.join(PROVIDER_CLASSES)}")
    return cls(model=model) if model else cls()


def all_providers() -> dict[str, BaseProvider]:
    return {name: cls() for name, cls in PROVIDER_CLASSES.items()}
