"""Двухэтапный ИИ-анализ через независимых провайдеров (OpenRouter, Groq, GigaChat, Gemini).

ТЗ требует применения ИИ минимум на двух этапах. Здесь это именно два этапа,
а не две модели на одной задаче:

  Этап 1 — АНАЛИЗ.  Провайдер AI_STAGE1_PROVIDER получает рассчитанные программой
            показатели и формирует структурированные выводы (JSON).
  Этап 2 — ПРОВЕРКА. Провайдер AI_STAGE2_PROVIDER получает ТЕ ЖЕ показатели и
            выводы первого этапа и независимо подтверждает/оспаривает их.

Программа сверяет ответы с фактическими расчётами и сохраняет полную историю:
провайдер, модель, промпт, ответ, время, статус, ошибки, результат проверки.

Никакие ответы не имитируются: если провайдер не ответил — это фиксируется.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import config
from modules.ai_providers import get_provider

SYSTEM_PROMPT = """Ты — аналитик данных криптовалютного рынка.
Тебе передают ТОЛЬКО рассчитанные программой показатели (доходность за период,
средняя дневная доходность, волатильность, максимальная просадка, средние и
минимальные/максимальные цены, оборот торгов в USDT).
СТРОГО ЗАПРЕЩЕНО придумывать числа, цены, объёмы, события или факты.
Используй исключительно числа из переданных данных. Если показателя нет — скажи об этом.
Не давай финансовых рекомендаций и не обещай доходность.

Верни ТОЛЬКО корректный JSON без Markdown-обрамления с полями:
{
  "summary": "краткий аналитический вывод",
  "strongest_asset": "тикер или null",
  "weakest_asset": "тикер или null",
  "highest_volatility_asset": "тикер или null",
  "risks": ["риск 1", "..."],
  "confidence": "низкая | средняя | высокая"
}"""

REVIEW_SYSTEM_PROMPT = """Ты — независимый ревьюер аналитических выводов.
Тебе передают рассчитанные программой показатели и выводы другой модели.
Проверь, согласуются ли эти выводы с фактическими числами. Не придумывай числа.
Верни ТОЛЬКО корректный JSON без Markdown-обрамления с полями:
{
  "verdict": "подтверждаю | частично | не подтверждаю",
  "strongest_asset_agree": true/false/null,
  "weakest_asset_agree": true/false/null,
  "volatility_agree": true/false/null,
  "comment": "краткое обоснование",
  "confidence": "низкая | средняя | высокая"
}"""

TRANSIENT_KINDS = {"TIMEOUT", "CONNECTION", "REQUEST", "RATE_LIMIT", "SERVER",
                   "EMPTY_CONTENT"}

PROVIDER_NAMES = ["openrouter", "groq", "gigachat", "gemini"]


def _records(obj):
    if obj is None:
        return []
    if isinstance(obj, dict):
        return [{k: (None if isinstance(v, float) and v != v else v) for k, v in obj.items()}]
    try:
        rounded = obj.round(5)
        return rounded.where(rounded.notna(), None).to_dict(orient="records")
    except Exception:
        return obj.to_dict(orient="records")


def build_stage1_prompt(summary, drawdowns=None, volume_dynamics=None):
    data = {"summary": _records(summary)}
    if drawdowns is not None and not drawdowns.empty:
        data["max_drawdown"] = _records(drawdowns)
    if volume_dynamics is not None and not volume_dynamics.empty:
        data["volume_dynamics_usdt"] = _records(volume_dynamics)
    return (
        "Проанализируй рассчитанные показатели. Опирайся только на эти числа. "
        "Сравни активы, отметь ограничения выборки.\n\nДАННЫЕ:\n"
        + json.dumps(data, ensure_ascii=False, default=str, indent=2)
    )


def build_stage2_prompt(summary, stage1_text, drawdowns=None, volume_dynamics=None):
    data = {"summary": _records(summary)}
    if drawdowns is not None and not drawdowns.empty:
        data["max_drawdown"] = _records(drawdowns)
    if volume_dynamics is not None and not volume_dynamics.empty:
        data["volume_dynamics_usdt"] = _records(volume_dynamics)
    return (
        "Ниже — рассчитанные программой показатели и выводы другой модели. "
        "Проверь их соответствие фактическим числам.\n\nПОКАЗАТЕЛИ:\n"
        + json.dumps(data, ensure_ascii=False, default=str, indent=2)
        + "\n\nВЫВОДЫ ДРУГОЙ МОДЕЛИ:\n" + (stage1_text or "<нет>")
    )


def extract_json(text):
    if isinstance(text, dict):
        return text
    s = str(text or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.I)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", s, re.S)
        if not m:
            raise ValueError("Ответ не содержит JSON")
        return json.loads(m.group(0))


def _computed_truth(summary):
    if summary is None or summary.empty:
        return {}
    best = summary.loc[summary["change_period_pct"].idxmax(), "coin"]
    worst = summary.loc[summary["change_period_pct"].idxmin(), "coin"]
    vol = summary.dropna(subset=["volatility_pct"])
    highest_vol = vol.loc[vol["volatility_pct"].idxmax(), "coin"] if not vol.empty else None
    return {"strongest_asset": best, "weakest_asset": worst,
            "highest_volatility_asset": highest_vol}


def validate_stage1(answer, summary):
    """Сверить поля ответа этапа 1 с расчётами программы."""
    truth = _computed_truth(summary)
    checks = []
    for field, actual in truth.items():
        stated = (answer or {}).get(field)
        if stated is None:
            status = "НЕ УКАЗАНО"
        elif str(stated).upper() == str(actual).upper():
            status = "СОВПАДАЕТ"
        else:
            status = "РАСХОЖДЕНИЕ"
        checks.append({"field": field, "model_value": stated,
                       "computed_value": actual, "status": status})
    return checks


def _call_with_retry(provider, system, user, retries=None):
    retries = config.AI_RETRIES if retries is None else retries
    attempt = 0
    while True:
        result = provider.complete(system, user)
        if result.ok or result.error_kind not in TRANSIENT_KINDS or attempt >= retries:
            return result
        attempt += 1
        wait = 3 * attempt
        print(f"  ⟳ {provider.name}: {result.error_kind}, повтор через {wait} с...")
        time.sleep(wait)


def _parse_or_flag(result):
    if not result.ok:
        return None, {"kind": result.error_kind, "message": result.error_message}
    try:
        parsed = extract_json(result.text)
    except (ValueError, json.JSONDecodeError) as exc:
        return None, {"kind": "JSON_PARSE", "message": str(exc), "raw": result.text[:400]}
    if not isinstance(parsed, dict):
        return None, {"kind": "JSON_SHAPE",
                      "message": "Ответ не является JSON-объектом",
                      "raw": result.text[:400]}
    return parsed, None


def run_two_stage(summary, drawdowns, history_dir, volume_dynamics=None,
                  stage1_provider=None, stage2_provider=None, meta=None):
    """Этап 1 (анализ) + этап 2 (проверка). Возвращает dict или None."""
    stage1_provider = stage1_provider or config.AI_STAGE1_PROVIDER
    stage2_provider = stage2_provider or config.AI_STAGE2_PROVIDER

    try:
        p1 = get_provider(stage1_provider)
        p2 = get_provider(stage2_provider)
    except ValueError as exc:
        print(f"Ошибка конфигурации ИИ: {exc}")
        return None

    # Требование независимой проверки: этапы 1 и 2 должны быть у РАЗНЫХ
    # провайдеров. Один и тот же провайдер на обоих этапах не даёт независимости.
    if p1.name == p2.name:
        print(f"Независимая проверка невозможна: этап 1 и этап 2 назначены на одного "
              f"провайдера ({p1.name}). Задайте AI_STAGE2_PROVIDER отличным от "
              f"AI_STAGE1_PROVIDER в .env.")
        return None

    stage1_prompt = build_stage1_prompt(summary, drawdowns, volume_dynamics)
    stages = {}

    print(f"\n[Этап 1 / анализ] {p1.name} ({p1.model})...")
    r1 = _call_with_retry(p1, SYSTEM_PROMPT, stage1_prompt)
    answer1, err1 = _parse_or_flag(r1)
    stages["stage1"] = {
        "role": "analysis", "provider": p1.name, "model": p1.model,
        "system_prompt": SYSTEM_PROMPT, "prompt": stage1_prompt,
        "status": "ok" if answer1 is not None else "error",
        "latency_s": round(r1.latency_s, 2),
        "raw_text": r1.text, "answer": answer1, "error": err1,
    }
    if err1:
        print(f"  ✗ этап 1: {err1['kind']}: {err1.get('message', '')}")

    if answer1 is not None:
        stage2_prompt = build_stage2_prompt(summary, r1.text, drawdowns, volume_dynamics)
        print(f"[Этап 2 / проверка] {p2.name} ({p2.model})...")
        r2 = _call_with_retry(p2, REVIEW_SYSTEM_PROMPT, stage2_prompt)
        answer2, err2 = _parse_or_flag(r2)
        stages["stage2"] = {
            "role": "review", "provider": p2.name, "model": p2.model,
            "system_prompt": REVIEW_SYSTEM_PROMPT, "prompt": stage2_prompt,
            "status": "ok" if answer2 is not None else "error",
            "latency_s": round(r2.latency_s, 2),
            "raw_text": r2.text, "answer": answer2, "error": err2,
        }
        if err2:
            print(f"  ✗ этап 2: {err2['kind']}: {err2.get('message', '')}")
    else:
        stages["stage2"] = {
            "role": "review", "provider": p2.name, "model": p2.model,
            "status": "skipped",
            "error": {"kind": "STAGE1_FAILED",
                      "message": "Проверка пропущена: этап 1 не дал корректного ответа"},
        }

    if stages["stage1"]["status"] != "ok":
        print("\nЭтап 1 не дал корректного ответа — сохраняю историю ошибки.")

    validation = validate_stage1(answer1, summary)
    stage2_verdict = (stages["stage2"].get("answer") or {}) \
        if stages["stage2"].get("status") == "ok" else {}

    result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "architecture": "two-stage",
        "stage1_provider": p1.name,
        "stage2_provider": p2.name,
        "stages": stages,
        "validation": validation,
        "stage2_verdict": stage2_verdict,
        "meta": meta or {},
        "provider": f"{p1.name}+{p2.name}",
        "configured_models": [p1.model, p2.model],
        "models": _compat_models(stages),
        "comparison": _compat_comparison(stages),
        "errors": _compat_errors(stages),
    }

    history_dir = Path(history_dir)
    history_dir.mkdir(parents=True, exist_ok=True)
    fname = history_dir / f"ai_analysis_{datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')}.json"
    fname.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str),
                     encoding="utf-8")
    result["history_file"] = str(fname)
    return result


def _compat_models(stages):
    out = {}
    for key in ("stage1", "stage2"):
        st = stages.get(key, {})
        if st.get("status") == "ok" and st.get("answer") is not None:
            label = f"{st['provider']} · {st['model']} ({st['role']})"
            out[label] = st["answer"]
    return out


def _compat_comparison(stages):
    s2 = stages.get("stage2", {}).get("answer") or {}
    agreements = {}
    for field, key in (("strongest_asset", "strongest_asset_agree"),
                       ("weakest_asset", "weakest_asset_agree"),
                       ("highest_volatility_asset", "volatility_agree")):
        agree = s2.get(key)
        agreements[field] = ("СОВПАДАЕТ" if agree is True else
                             "РАСХОЖДЕНИЕ" if agree is False else "нет данных")
    comp = {
        "available_models": list(_compat_models(stages)),
        "agreements": agreements,
        "stage2_verdict": s2.get("verdict"),
        "stage2_comment": s2.get("comment"),
    }
    if stages.get("stage2", {}).get("status") != "ok":
        comp["note"] = "Этап 2 (независимая проверка) не дал корректного ответа."
    return comp


def _compat_errors(stages):
    errors = {}
    for key in ("stage1", "stage2"):
        st = stages.get(key, {})
        if st.get("status") == "error" and st.get("error"):
            errors[f"{st['provider']} · {st['model']} ({st['role']})"] = st["error"]
    return errors


def run_provider_comparison(summary, drawdowns, history_dir, volume_dynamics=None,
                            providers=None, meta=None):
    """Один и тот же запрос ко всем доступным провайдерам. Сохраняет историю."""
    prompt = build_stage1_prompt(summary, drawdowns, volume_dynamics)
    names = providers or PROVIDER_NAMES

    rows = []
    for name in names:
        try:
            provider = get_provider(name)
        except ValueError as exc:
            rows.append({"provider": name, "model": "-", "key_present": False,
                         "status": "error", "error_kind": "UNKNOWN_PROVIDER",
                         "error_message": str(exc), "latency_s": 0.0,
                         "answer": None, "validation": []})
            continue
        print(f"\n[{name}] {provider.model}...")
        res = _call_with_retry(provider, SYSTEM_PROMPT, prompt)
        answer, err = _parse_or_flag(res)
        checks = validate_stage1(answer, summary) if answer else []
        row = {
            "provider": name,
            "model": provider.model,
            "key_present": bool(provider.api_key),
            "status": "ok" if answer is not None else "error",
            "latency_s": round(res.latency_s, 2),
            "error_kind": None if answer is not None else (err or {}).get("kind"),
            "error_message": None if answer is not None else (err or {}).get("message"),
            "answer": answer,
            "raw_text": res.text[:2000],
            "validation": checks,
        }
        rows.append(row)
        if answer is not None:
            print(f"  ✓ {res.latency_s:.1f}s strongest={answer.get('strongest_asset')}")
        else:
            print(f"  ✗ {row['error_kind']}: {row['error_message']}")

    result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "kind": "provider_comparison",
        "prompt": prompt,
        "system_prompt": SYSTEM_PROMPT,
        "results": rows,
        "meta": meta or {},
    }
    history_dir = Path(history_dir)
    history_dir.mkdir(parents=True, exist_ok=True)
    fname = history_dir / f"ai_providers_{datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')}.json"
    fname.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str),
                     encoding="utf-8")
    result["history_file"] = str(fname)
    return result
