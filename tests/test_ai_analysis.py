"""Тесты модуля ai_analysis.py — с моками HTTP (без реальных вызовов)."""
import json
from unittest.mock import patch, MagicMock
import pandas as pd
from modules import ai_analysis


def _mock_response(status=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = json_data
    resp.text = text or json.dumps(json_data or {})
    return resp


def _valid_answer():
    return {
        "summary": "BTC сильнее", "strongest_asset": "BTC", "weakest_asset": "ETH",
        "highest_volatility_asset": "ETH", "most_promising": "BTC", "riskiest_asset": "ETH",
        "key_observations": ["BTC растёт"], "risks": ["волатильность"],
        "confidence": "средняя", "evidence": [],
    }


def _sample_summary():
    return pd.DataFrame({
        "coin": ["BTC", "ETH"],
        "change_period_pct": [10.0, -5.0],
        "volatility_pct": [2.0, 4.0],
    })


def _success_response():
    return _mock_response(200, {
        "choices": [{"message": {"content": json.dumps(_valid_answer())}}],
        "usage": {"total_tokens": 100},
    })


def test_extract_json_plain():
    assert ai_analysis._extract_json('{"a": 1}') == {"a": 1}


def test_extract_json_markdown():
    assert ai_analysis._extract_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_embedded():
    assert ai_analysis._extract_json('Ответ: {"a": 1} конец') == {"a": 1}


def test_extract_json_invalid():
    try:
        ai_analysis._extract_json("нет json")
        assert False
    except ValueError:
        pass


def test_classify_error():
    assert ai_analysis._classify_error(401)[0] == "AUTH"
    assert ai_analysis._classify_error(404)[0] == "MODEL_NOT_FOUND"
    assert ai_analysis._classify_error(429)[0] == "RATE_LIMIT"
    assert ai_analysis._classify_error(402)[0] == "BILLING"


def test_call_model_success():
    with patch("modules.ai_analysis.requests.post", return_value=_success_response()):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error is None
    assert parsed["strongest_asset"] == "BTC"
    assert parsed["_model"] == "test/model:free"


def test_call_model_no_key():
    with patch.object(ai_analysis, "OPENROUTER_API_KEY", ""):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert parsed is None
    assert error["kind"] == "NO_KEY"


def test_call_model_http_404():
    with patch("modules.ai_analysis.requests.post",
               return_value=_mock_response(404, {"error": {"message": "not found"}})):
        parsed, error = ai_analysis.call_model("bad/model", "prompt")
    assert parsed is None
    assert error["kind"] == "MODEL_NOT_FOUND"
    assert error["status_code"] == 404


def test_call_model_http_429():
    with patch("modules.ai_analysis.requests.post",
               return_value=_mock_response(429, {"error": {"message": "rate"}})):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error["kind"] == "RATE_LIMIT"


def test_call_model_http_402():
    with patch("modules.ai_analysis.requests.post",
               return_value=_mock_response(402, {"error": {"message": "credits"}})):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error["kind"] == "BILLING"


def test_call_model_connection_error():
    import requests
    with patch("modules.ai_analysis.requests.post",
               side_effect=requests.exceptions.ConnectionError()):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error["kind"] == "CONNECTION"


def test_call_model_invalid_json():
    resp = _mock_response(200, None, text="не json")
    resp.json.side_effect = ValueError()
    with patch("modules.ai_analysis.requests.post", return_value=resp):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error["kind"] == "INVALID_JSON"


def test_call_model_json_parse_error():
    resp = _mock_response(200, {
        "choices": [{"message": {"content": "просто текст без json"}}],
    })
    with patch("modules.ai_analysis.requests.post", return_value=resp):
        parsed, error = ai_analysis.call_model("test/model:free", "prompt")
    assert error["kind"] == "JSON_PARSE"


def test_api_key_not_leaked():
    """Тело ответа с ключом не должно попадать в error."""
    secret = "sk-or-v1-SECRETKEY"
    with patch.object(ai_analysis, "OPENROUTER_API_KEY", secret):
        resp = _mock_response(401, {"error": {"message": f"bad key {secret}"}},
                              text=f"bad key {secret}")
        with patch("modules.ai_analysis.requests.post", return_value=resp):
            _, error = ai_analysis.call_model("test/model:free", "prompt")
    assert secret not in json.dumps(error)


def test_run_two_models_both_success(tmp_path):
    with patch("modules.ai_analysis.requests.post", return_value=_success_response()):
        result = ai_analysis.run_two_model_analysis(
            _sample_summary(), pd.DataFrame(), pd.DataFrame(), tmp_path)
    assert result is not None
    assert len(result["models"]) == 2
    assert result["comparison"]["available_models"]
    assert (tmp_path / "ai_analysis_" ).parent.exists()


def test_run_two_models_one_fails(tmp_path):
    responses = [_success_response(), _mock_response(500, {"error": {"message": "err"}})]
    with patch("modules.ai_analysis.requests.post", side_effect=responses):
        result = ai_analysis.run_two_model_analysis(
            _sample_summary(), pd.DataFrame(), pd.DataFrame(), tmp_path)
    assert result is not None
    assert len(result["models"]) == 1
    assert result["errors"]
    assert "note" in result["comparison"]


def test_run_two_models_all_fail(tmp_path):
    with patch("modules.ai_analysis.requests.post",
               return_value=_mock_response(500, {"error": {"message": "err"}})):
        result = ai_analysis.run_two_model_analysis(
            _sample_summary(), pd.DataFrame(), pd.DataFrame(), tmp_path)
    assert result is None


def test_validate_model_fields():
    checks = ai_analysis._validate_model_fields("m", _valid_answer(), _sample_summary())
    assert len(checks) == 3
    statuses = {c["field"]: c["status"] for c in checks}
    assert statuses["strongest_asset"] == "СОВПАДАЕТ"
    assert statuses["weakest_asset"] == "СОВПАДАЕТ"
