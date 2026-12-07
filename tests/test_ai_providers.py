"""Тесты провайдеров ИИ и двухэтапного пайплайна — с моками HTTP (без сети)."""
import json
from unittest.mock import patch, MagicMock

import pandas as pd
import pytest

from modules import ai_providers as ap
from modules import ai_analysis as aa


# ----------------------------- helpers -----------------------------
def _resp(status=200, json_data=None, text=""):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = json_data if json_data is not None else {}
    r.text = text or json.dumps(json_data or {})
    return r


def _openai_body(content):
    return {"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 10}}


def _summary():
    return pd.DataFrame({
        "coin": ["BNB", "SOL", "BTC", "ETH", "XRP"],
        "change_period_pct": [-39.0, -40.8, -40.8, -42.4, -45.7],
        "volatility_pct": [3.0, 3.5, 2.9, 3.0, 3.5],
        "max_drawdown_pct": [-46.8, -53.6, -50.3, -52.1, -53.2],
    })


def _stage1_json():
    return json.dumps({"summary": "все упали", "strongest_asset": "BNB",
                       "weakest_asset": "XRP", "highest_volatility_asset": "SOL",
                       "risks": ["падение"], "confidence": "средняя"})


def _stage2_json():
    return json.dumps({"verdict": "подтверждаю", "strongest_asset_agree": True,
                       "weakest_asset_agree": True, "volatility_agree": True,
                       "comment": "ок", "confidence": "высокая"})


# ----------------------------- providers: registry -----------------------------
def test_all_providers_registered():
    assert set(ap.PROVIDER_CLASSES) == {"openrouter", "groq", "gigachat", "gemini"}
    assert len(ap.all_providers()) == 4


def test_unknown_provider_raises():
    with pytest.raises(ValueError):
        ap.get_provider("does-not-exist")


def test_classify_http():
    assert ap.classify_http(401)[0] == "AUTH"
    assert ap.classify_http(403)[0] == "AUTH"
    assert ap.classify_http(404)[0] == "MODEL_NOT_FOUND"
    assert ap.classify_http(429)[0] == "RATE_LIMIT"
    assert ap.classify_http(500)[0] == "SERVER"
    assert ap.classify_http(418)[0] == "HTTP_ERROR"


# ----------------------------- OpenRouter -----------------------------
def test_openrouter_success():
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               return_value=_resp(200, _openai_body("привет"))):
        r = p.complete("sys", "user")
    assert r.ok and r.text == "привет" and r.provider == "openrouter"


def test_openrouter_no_key():
    r = ap.OpenRouterProvider(api_key="").complete("s", "u")
    assert not r.ok and r.error_kind == "NO_KEY"


def test_openrouter_auth_error():
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               return_value=_resp(401, {"error": {"message": "bad"}})):
        r = p.complete("s", "u")
    assert r.error_kind == "AUTH"


def test_openrouter_rate_limit():
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post", return_value=_resp(429, {})):
        assert p.complete("s", "u").error_kind == "RATE_LIMIT"


def test_openrouter_server_error():
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post", return_value=_resp(503, {})):
        assert p.complete("s", "u").error_kind == "SERVER"


def test_openrouter_timeout():
    import requests
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               side_effect=requests.exceptions.Timeout()):
        assert p.complete("s", "u").error_kind == "TIMEOUT"


def test_openrouter_connection_error():
    import requests
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               side_effect=requests.exceptions.ConnectionError()):
        assert p.complete("s", "u").error_kind == "CONNECTION"


def test_openrouter_empty_content():
    p = ap.OpenRouterProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               return_value=_resp(200, _openai_body("   "))):
        assert p.complete("s", "u").error_kind == "EMPTY_CONTENT"


def test_openrouter_key_not_leaked_in_error():
    secret = "sk-or-v1-SECRET"
    p = ap.OpenRouterProvider(api_key=secret)
    with patch("modules.ai_providers.requests.post",
               return_value=_resp(401, {}, text=f"bad key {secret}")):
        r = p.complete("s", "u")
    assert secret not in json.dumps(r.as_dict())


# ----------------------------- Groq -----------------------------
def test_groq_success():
    p = ap.GroqProvider(api_key="k")
    with patch("modules.ai_providers.requests.post",
               return_value=_resp(200, _openai_body("ok"))):
        r = p.complete("s", "u")
    assert r.ok and r.provider == "groq"


def test_groq_model_not_found():
    p = ap.GroqProvider(api_key="k")
    with patch("modules.ai_providers.requests.post", return_value=_resp(404, {})):
        assert p.complete("s", "u").error_kind == "MODEL_NOT_FOUND"


def test_groq_no_key():
    assert ap.GroqProvider(api_key="").complete("s", "u").error_kind == "NO_KEY"


# ----------------------------- GigaChat -----------------------------
def test_gigachat_success():
    p = ap.GigaChatProvider(auth_key="auth")
    oauth = _resp(200, {"access_token": "tok", "expires_at": 9999999999999})
    chat = _resp(200, _openai_body("гига"))
    with patch("modules.ai_providers.requests.post", side_effect=[oauth, chat]):
        r = p.complete("s", "u")
    assert r.ok and r.text == "гига" and r.provider == "gigachat"


def test_gigachat_auth_failure():
    p = ap.GigaChatProvider(auth_key="auth")
    oauth = _resp(401, {"message": "credentials doesn't match db data"})
    with patch("modules.ai_providers.requests.post", return_value=oauth):
        r = p.complete("s", "u")
    assert r.error_kind == "AUTH"


def test_gigachat_no_key():
    assert ap.GigaChatProvider(auth_key="").complete("s", "u").error_kind == "NO_KEY"


# ----------------------------- Gemini -----------------------------
def test_gemini_success():
    p = ap.GeminiProvider(api_key="k")
    body = {"candidates": [{"content": {"parts": [{"text": "гемини"}]}}]}
    with patch("modules.ai_providers.requests.post", return_value=_resp(200, body)):
        r = p.complete("s", "u")
    assert r.ok and r.text == "гемини" and r.provider == "gemini"


def test_gemini_auth_error():
    p = ap.GeminiProvider(api_key="k")
    with patch("modules.ai_providers.requests.post", return_value=_resp(401, {})):
        assert p.complete("s", "u").error_kind == "AUTH"


def test_gemini_bad_structure():
    p = ap.GeminiProvider(api_key="k")
    with patch("modules.ai_providers.requests.post", return_value=_resp(200, {"x": 1})):
        assert p.complete("s", "u").error_kind == "BAD_RESPONSE"


def test_gemini_no_key():
    assert ap.GeminiProvider(api_key="").complete("s", "u").error_kind == "NO_KEY"


# ----------------------------- ai_analysis helpers -----------------------------
def test_extract_json_variants():
    assert aa.extract_json('{"a": 1}') == {"a": 1}
    assert aa.extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert aa.extract_json('текст {"a": 1} хвост') == {"a": 1}
    with pytest.raises(ValueError):
        aa.extract_json("нет json")


def test_validate_stage1():
    checks = aa.validate_stage1({"strongest_asset": "BNB", "weakest_asset": "XRP",
                                 "highest_volatility_asset": "SOL"}, _summary())
    statuses = {c["field"]: c["status"] for c in checks}
    assert statuses == {"strongest_asset": "СОВПАДАЕТ",
                        "weakest_asset": "СОВПАДАЕТ",
                        "highest_volatility_asset": "СОВПАДАЕТ"}


def test_validate_stage1_mismatch():
    checks = aa.validate_stage1({"strongest_asset": "BTC", "weakest_asset": None,
                                 "highest_volatility_asset": "SOL"}, _summary())
    statuses = {c["field"]: c["status"] for c in checks}
    assert statuses["strongest_asset"] == "РАСХОЖДЕНИЕ"
    assert statuses["weakest_asset"] == "НЕ УКАЗАНО"


# ----------------------------- two-stage pipeline -----------------------------
class _FakeProvider:
    def __init__(self, name, replies):
        self.name = name
        self.model = f"{name}-model"
        self.api_key = "k"
        self._replies = list(replies)

    def complete(self, system, user):
        text = self._replies.pop(0) if self._replies else ""
        return ap.AIResult(self.name, self.model, bool(text), text=text, latency_s=0.1)


def test_two_stage_pipeline_mocked(tmp_path):
    p1 = _FakeProvider("groq", [_stage1_json()])
    p2 = _FakeProvider("gemini", [_stage2_json()])
    fake = {"groq": p1, "gemini": p2}
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: fake[n]):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="gemini")
    assert res["stages"]["stage1"]["status"] == "ok"
    assert res["stages"]["stage2"]["status"] == "ok"
    assert res["stages"]["stage1"]["answer"]["strongest_asset"] == "BNB"
    assert res["comparison"]["stage2_verdict"] == "подтверждаю"
    assert all(v["status"] == "СОВПАДАЕТ" for v in res["validation"])
    # история сохранена
    saved = json.loads(open(res["history_file"], encoding="utf-8").read())
    assert saved["architecture"] == "two-stage"
    assert saved["stages"]["stage1"]["prompt"]


def test_two_stage_stage1_fails_skips_stage2(tmp_path):
    p1 = _FakeProvider("groq", [""])  # пустой ответ
    p2 = _FakeProvider("gemini", [_stage2_json()])
    fake = {"groq": p1, "gemini": p2}
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: fake[n]):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="gemini")
    assert res["stages"]["stage1"]["status"] == "error"
    assert res["stages"]["stage2"]["status"] == "skipped"
    assert res["stages"]["stage2"]["error"]["kind"] == "STAGE1_FAILED"


def test_two_stage_stage2_bad_json(tmp_path):
    p1 = _FakeProvider("groq", [_stage1_json()])
    p2 = _FakeProvider("gemini", ["не json вовсе"])
    fake = {"groq": p1, "gemini": p2}
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: fake[n]):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="gemini")
    assert res["stages"]["stage1"]["status"] == "ok"
    assert res["stages"]["stage2"]["status"] == "error"
    assert res["stages"]["stage2"]["error"]["kind"] == "JSON_PARSE"


def test_two_stage_unknown_provider(tmp_path):
    res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                           stage1_provider="nope", stage2_provider="gemini")
    assert res is None


def test_call_with_retry_recovers():
    p = _FakeProvider("groq", [])
    seq = [ap.AIResult("groq", "m", False, error_kind="SERVER", error_message="x"),
           ap.AIResult("groq", "m", True, text="ok")]
    with patch.object(p, "complete", side_effect=seq), \
         patch("modules.ai_analysis.time.sleep"):
        r = aa._call_with_retry(p, "s", "u", retries=2)
    assert r.ok


def test_call_with_retry_no_retry_on_auth():
    p = _FakeProvider("groq", [])
    auth = ap.AIResult("groq", "m", False, error_kind="AUTH", error_message="x")
    with patch.object(p, "complete", return_value=auth) as m:
        aa._call_with_retry(p, "s", "u", retries=3)
    assert m.call_count == 1


# ----------------------------- provider comparison -----------------------------
def test_provider_comparison(tmp_path):
    good1 = _FakeProvider("groq", [_stage1_json()])
    good2 = _FakeProvider("gemini", [_stage1_json()])
    bad = _FakeProvider("gigachat", [""])
    fake = {"groq": good1, "gemini": good2, "gigachat": bad}

    def getp(name, model=None):
        return fake[name]

    with patch.object(aa, "get_provider", side_effect=getp):
        res = aa.run_provider_comparison(_summary(), pd.DataFrame(), tmp_path,
                                         providers=["groq", "gemini", "gigachat"])
    rows = {r["provider"]: r for r in res["results"]}
    assert rows["groq"]["status"] == "ok"
    assert rows["gemini"]["status"] == "ok"
    assert rows["gigachat"]["status"] == "error"
    assert rows["groq"]["answer"]["strongest_asset"] == "BNB"
    assert (tmp_path / res["history_file"].split("/")[-1]).exists()


# ----------------------------- independence & review verdicts -----------------------------
def test_two_stage_same_provider_rejected(tmp_path):
    """Этапы 1 и 2 не могут быть у одного провайдера — иначе нет независимости."""
    p = _FakeProvider("groq", [_stage1_json()])
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: p):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="groq")
    assert res is None


def _stage2_json_with(**kwargs):
    base = {"verdict": "подтверждаю", "strongest_asset_agree": True,
            "weakest_asset_agree": True, "volatility_agree": True,
            "comment": "ок", "confidence": "высокая"}
    base.update(kwargs)
    return json.dumps(base)


def test_two_stage_disagreement_verdict(tmp_path):
    """Если ревьюер не подтверждает — вердикт сохраняется как расхождение."""
    p1 = _FakeProvider("groq", [_stage1_json()])
    p2 = _FakeProvider("gemini", [_stage2_json_with(verdict="не подтверждаю",
                                                    strongest_asset_agree=False)])
    fake = {"groq": p1, "gemini": p2}
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: fake[n]):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="gemini")
    assert res["stages"]["stage2"]["status"] == "ok"
    assert res["comparison"]["agreements"]["strongest_asset"] == "РАСХОЖДЕНИЕ"
    assert res["comparison"]["stage2_verdict"] == "не подтверждаю"


def test_two_stage_stage2_provider_error(tmp_path):
    """Ошибка второго провайдера фиксируется, результат первого сохраняется."""
    p1 = _FakeProvider("groq", [_stage1_json()])
    p2 = _FakeProvider("gemini", [])  # пустой ответ → ошибка
    fake = {"groq": p1, "gemini": p2}
    with patch.object(aa, "get_provider", side_effect=lambda n, m=None: fake[n]):
        res = aa.run_two_stage(_summary(), pd.DataFrame(), tmp_path,
                               stage1_provider="groq", stage2_provider="gemini")
    assert res["stages"]["stage1"]["status"] == "ok"
    assert res["stages"]["stage2"]["status"] == "error"
    assert "note" in res["comparison"]


def test_gigachat_credential_hint_base64():
    p = ap.GigaChatProvider(auth_key="not-base64!!")
    hint = p._credential_hint()
    assert "base64" in hint


def test_gigachat_credential_hint_no_colon():
    import base64
    key = base64.b64encode(b"nocolonhere").decode()
    p = ap.GigaChatProvider(auth_key=key)
    assert ":" in p._credential_hint()


def test_gigachat_credential_hint_ok():
    import base64
    key = base64.b64encode(b"client:secret").decode()
    p = ap.GigaChatProvider(auth_key=key)
    assert p._credential_hint() == ""


def test_gigachat_auth_message_has_guidance():
    p = ap.GigaChatProvider(auth_key="MDE5")
    oauth = _resp(401, {"message": "credentials doesn't match db data"})
    with patch("modules.ai_providers.requests.post", return_value=oauth):
        r = p.complete("s", "u")
    assert r.error_kind == "AUTH"
    assert "base64" in r.error_message.lower() or "credentials" in r.error_message.lower()


def test_network_error_classifies_tls():
    import requests
    kind, msg = ap._network_error(requests.exceptions.SSLError("cert"), 30)
    assert kind == "TLS"
    assert "GIGACHAT_CA_BUNDLE" in msg


def test_gigachat_tls_error_reported():
    p = ap.GigaChatProvider(auth_key="MDE5")
    import requests
    with patch("modules.ai_providers.requests.post",
               side_effect=requests.exceptions.SSLError("cert verify failed")):
        r = p.complete("s", "u")
    assert r.error_kind == "TLS"
    assert "CA_BUNDLE" in r.error_message
