"""Тесты modules/api.py — с моками requests (без реальной сети)."""
from unittest.mock import patch, MagicMock

import pandas as pd

from modules import api


def _mock_response(status=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = json_data if json_data is not None else []
    resp.text = text
    return resp


_KLINES = [
    [1700000000000, "100", "105", "99", "102", "10", "1700086399999", "1020", "50", "5", "510", "0"],
    [1700086400000, "102", "106", "101", "104", "11", "1700172799999", "1144", "55", "6", "620", "0"],
]


def test_parse_klines_drops_unclosed_candle():
    with patch("modules.api.requests.get", return_value=_mock_response(200, _KLINES)):
        df = api.fetch_klines("BTCUSDT", days=2)
    assert len(df) == 1
    assert {"date", "close", "quote_volume", "trades"} <= set(df.columns)
    assert df["quote_volume"].iloc[0] == 1020


def test_fetch_klines_http_error_returns_empty():
    with patch("modules.api.requests.get", return_value=_mock_response(404, {}, "Not found")):
        df = api.fetch_klines("XXXUSDT", days=2)
    assert df.empty


def test_fetch_klines_rate_limit_returns_empty():
    with patch("modules.api.requests.get", return_value=_mock_response(429, {}, "Rate limit")):
        df = api.fetch_klines("BTCUSDT", days=2)
    assert df.empty


def test_fetch_klines_connection_error_returns_empty():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.ConnectionError()):
        df = api.fetch_klines("BTCUSDT", days=2)
    assert df.empty


def test_fetch_klines_timeout_returns_empty():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.Timeout()):
        df = api.fetch_klines("BTCUSDT", days=2)
    assert df.empty


def test_fetch_klines_fallback_used_on_error():
    def fake_get(url, params=None, timeout=None):
        if "data-api.binance.vision" in url:
            return _mock_response(500, {}, "err")
        return _mock_response(200, _KLINES)

    with patch("modules.api.requests.get", side_effect=fake_get):
        df = api.fetch_klines("BTCUSDT", days=2)
    assert len(df) == 1


def test_collect_market_data_raw_columns():
    def fake_get(url, params=None, timeout=None):
        return _mock_response(200, _KLINES)

    with patch("modules.api.requests.get", side_effect=fake_get), \
         patch("modules.api.time.sleep"):
        df = api.collect_market_data(
            {"BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"}}, days=2)
    assert not df.empty
    assert list(df.columns) == api.RAW_COLUMNS
    assert df["coin"].iloc[0] == "BTC"
    # Сырые данные не содержат производных показателей
    assert "daily_return_pct" not in df.columns


def test_collect_market_data_all_fail():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.ConnectionError()), \
         patch("modules.api.time.sleep"):
        df = api.collect_market_data(
            {"BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"}}, days=2)
    assert df.empty
