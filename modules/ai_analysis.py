"""ИИ-анализ: две независимые модели через единый OpenRouter API.

Особенности:
- обе модели получают один и тот же подготовленный набор рассчитанных
  показателей (только фактические данные программы);
- модели сами не придумывают числа — системный промпт это запрещает;
- подробная диагностика HTTP-ошибок: код, тело ответа, провайдер, этап;
- ключ API не выводится в консоль/логи;
- ошибка первой модели не блокирует вторую;
- сравнение ответов двух моделей и проверка ключевых полей.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import requests

from config import (
    OPENROUTER_BASE_URL, OPENROUTER_API_KEY,
    OPENROUTER_MODEL_1, OPENROUTER_MODEL_2,
    OPENROUTER_MAX_TOKENS, REQUEST_TIMEOUT,
)

SYSTEM_PROMPT = """Ты — аналитик данных криптовалютного рынка.
Тебе передают ТОЛЬКО рассчитанные программой показатели (доходность, волатильность,
просадки, корреляции, RSI, скользящие средние, объёмы).
СТРОГО ЗАПРЕЩЕНО придумывать любые числа, цены, объёмы, события или факты.
Используй исключительно числа из переданных данных. Если показатель отсутствует — скажи об этом.
Не давай финансовых рекомендаций и не обещай доходность.

Верни ТОЛЬКО корректный JSON без Markdown-обрамления с полями:
{
  "summary": "краткий аналитический вывод (строка)",
  "strongest_asset": "тикер из данных или null",
  "weakest_asset": "тикер из данных или null",
  "highest_volatility_asset": "тикер из данных или null",
  "most_promising": "тикер, который модель считает наиболее перспективным, или null",
  "riskiest_asset": "тикер с повышенным риском, или null",
  "key_observations": ["наблюдение 1", "..."],
  "risks": ["риск 1", "..."],
  "confidence": "низкая | средняя | высокая",
  "evidence": [{"claim": "утверждение", "data_basis": "какой показатель подтверждает"}]
}
Если данных недостаточно, прямо укажи это и используй null для неопределённых полей."""


def _classify_error(status_code):
    if status_code == 400:
        return "BAD_REQUEST", "Некорректный запрос (проверьте формат/модель)"
    if status_code == 401:
        return "AUTH", "Ошибка авторизации: неверный API-ключ"
    if status_code == 402:
        return "BILLING", "Недостаточно кредитов/лимитов на OpenRouter"
    if status_code == 403:
        return "FORBIDDEN", "Доступ запрещён"
    if status_code == 404:
        return "MODEL_NOT_FOUND", "Модель не найдена (устаревший model ID)"
    if status_code == 429:
        return "RATE_LIMIT", "Превышен лимит запросов (rate limit)"
    if status_code in (500, 502, 503, 504):
        return "SERVER", "Провайдер недоступен (временная ошибка сервера)"
    return "HTTP_ERROR", f"HTTP ошибка {status_code}"


def _safe_body(response):
    """Тело ответа без утечки ключей."""
    try:
        body = response.text
    except Exception:
        return "<недоступно>"
    if OPENROUTER_API_KEY:
        body = body.replace(OPENROUTER_API_KEY, "<API_KEY_HIDDEN>")
    # Обрезаем до разумного размера
    return body[:800] if len(body) > 800 else body


def _extract_json(content):
    if isinstance(content, dict):
        return content
    text = str(content or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("Ответ модели не содержит JSON")
        return json.loads(match.group(0))


def call_model(model_id, user_prompt):
    """Вызвать одну модель через OpenRouter.

    Возвращает (parsed_dict, None) при успехе или (None, error_dict) при ошибке.
    """
    stage = "initialization"
    if not OPENROUTER_API_KEY:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "NO_KEY", "message": "Не задан OPENROUTER_API_KEY в .env"}

    url = f"{OPENROUTER_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://localhost/cryptoanalytics",
        "X-Title": "CryptoAnalytics 2.0",
    }
    payload = {
        "model": model_id,
        "temperature": 0.2,
        "max_tokens": OPENROUTER_MAX_TOKENS,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }

    stage = "network request"
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=REQUEST_TIMEOUT)
    except requests.exceptions.Timeout:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "TIMEOUT", "message": f"Превышен таймаут {REQUEST_TIMEOUT} сек"}
    except requests.exceptions.ConnectionError as exc:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "CONNECTION", "message": f"Нет подключения: {exc}"}
    except requests.exceptions.RequestException as exc:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "REQUEST", "message": str(exc)}

    stage = "HTTP response"
    if response.status_code != 200:
        kind, message = _classify_error(response.status_code)
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": kind, "status_code": response.status_code,
                      "message": message, "body": _safe_body(response)}

    stage = "response parsing"
    try:
        body = response.json()
    except ValueError:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "INVALID_JSON", "message": "Ответ не является JSON",
                      "body": _safe_body(response)}

    if "error" in body:
        err = body["error"]
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "API_ERROR", "message": str(err.get("message", err)),
                      "status_code": err.get("code")}

    stage = "extract content"
    try:
        message = body["choices"][0]["message"]
        content = message.get("content")
        if not content and message.get("reasoning"):
            # некоторые reasoning-модели кладут ответ в reasoning
            content = message["reasoning"]
    except (KeyError, IndexError, TypeError) as exc:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "MISSING_CONTENT", "message": f"Нет choices[0].message: {exc}",
                      "body": _safe_body(response)}

    if not content:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "EMPTY_CONTENT", "message": "Модель вернула пустой ответ"}

    stage = "JSON parsing"
    try:
        parsed = _extract_json(content)
    except (ValueError, json.JSONDecodeError) as exc:
        return None, {"stage": stage, "provider": "OpenRouter", "model": model_id,
                      "kind": "JSON_PARSE", "message": f"Не удалось разобрать JSON: {exc}",
                      "raw_content": str(content)[:500]}

    parsed["_provider"] = "OpenRouter"
    parsed["_model"] = model_id
    parsed["_usage"] = body.get("usage", {})
    return parsed, None


def _build_user_prompt(summary, correlations, drawdowns, volume_dynamics=None):
    """Собрать компактную сводку фактических расчётов для моделей."""
    data = {"summary": _to_records(summary), "correlations": _to_records(correlations),
            "drawdowns": _to_records(drawdowns)}
    if volume_dynamics is not None and not volume_dynamics.empty:
        data["volume_dynamics"] = _to_records(volume_dynamics)
    return (
        "Проанализируй переданные рассчитанные показатели. "
        "Опирайся только на эти числа, не придумывай других. "
        "Сравни активы, отметь ограничения выборки.\n\n"
        "ДАННЫЕ:\n" + json.dumps(data, ensure_ascii=False, default=str, indent=2)
    )


def _to_records(obj):
    if isinstance(obj, dict):
        return {k: (None if isinstance(v, float) and v != v else v) for k, v in obj.items()}
    try:
        rounded = obj.round(5)
        return rounded.where(rounded.notna(), None).to_dict(orient="records")
    except Exception:
        return obj.to_dict()


def _validate_model_fields(model_name, answer, summary):
    checks = []
    if summary.empty:
        return checks
    best = summary.loc[summary["change_period_pct"].idxmax(), "coin"]
    worst = summary.loc[summary["change_period_pct"].idxmin(), "coin"]
    volatile = summary.dropna(subset=["volatility_pct"])
    highest_vol = volatile.loc[volatile["volatility_pct"].idxmax(), "coin"] if not volatile.empty else None
    expected = {"strongest_asset": best, "weakest_asset": worst, "highest_volatility_asset": highest_vol}
    for field, actual in expected.items():
        stated = answer.get(field)
        if stated is None:
            status = "НЕ УКАЗАНО"
            detail = f"Ожидалось {actual}, модель не назвала актив"
        elif str(stated).upper() == str(actual).upper():
            status = "СОВПАДАЕТ"
            detail = f"Модель указала {stated}; расчёт показывает {actual}"
        else:
            status = "РАСХОЖДЕНИЕ"
            detail = f"Модель указала {stated}; расчёт показывает {actual}"
        checks.append({"model": model_name, "field": field, "status": status, "detail": detail})
    return checks


def run_two_model_analysis(summary, correlations, drawdowns, history_dir, volume_dynamics=None):
    """Запустить обе модели, сравнить и сохранить историю.

    Возвращает dict с результатами или None, если обе модели недоступны.
    """
    prompt = _build_user_prompt(summary, correlations, drawdowns, volume_dynamics)
    models = {}
    errors = {}

    for model_id in (OPENROUTER_MODEL_1, OPENROUTER_MODEL_2):
        print(f"\nЗапрос к OpenRouter ({model_id})...")
        parsed, error = call_model(model_id, prompt)
        if error:
            errors[model_id] = error
            print(f"  ✗ {error.get('kind')}: {error.get('message')}")
            if error.get("status_code"):
                print(f"    HTTP {error['status_code']}")
            if error.get("body"):
                print(f"    Тело ответа: {error['body'][:400]}")
            if error.get("stage"):
                print(f"    Этап: {error['stage']}")
        else:
            models[model_id] = parsed
            print(f"  ✓ Получен ответ модели")

    if not models:
        print("\nНи одна модель не вернула ответ.")
        return None

    # Сравнение двух моделей
    comparison = _compare_models(models)
    validation = []
    for model_name, answer in models.items():
        validation.extend(_validate_model_fields(model_name, answer, summary))

    result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "models": models,
        "comparison": comparison,
        "validation": validation,
        "errors": errors,
    }

    history_dir = Path(history_dir)
    history_dir.mkdir(parents=True, exist_ok=True)
    filename = history_dir / f"ai_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    filename.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    result["history_file"] = str(filename)
    return result


def _compare_models(models):
    """Сравнить ответы двух моделей по ключевым полям."""
    names = list(models)
    if len(names) < 2:
        return {
            "note": "Доступна только одна модель — сравнение невозможно",
            "available_models": names,
        }
    a, b = models[names[0]], models[names[1]]
    fields = ["strongest_asset", "weakest_asset", "highest_volatility_asset",
              "most_promising", "riskiest_asset"]
    agreements = {}
    for field in fields:
        va, vb = a.get(field), b.get(field)
        if va is None or vb is None:
            agreements[field] = "недостаточно данных"
        else:
            agreements[field] = "СОВПАДАЕТ" if str(va).upper() == str(vb).upper() else "РАСХОЖДЕНИЕ"
    return {
        "available_models": names,
        "agreements": agreements,
        "model_1_summary": a.get("summary"),
        "model_2_summary": b.get("summary"),
        "model_1_arguments": a.get("key_observations", []),
        "model_2_arguments": b.get("key_observations", []),
    }
