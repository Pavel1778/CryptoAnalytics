"""Тесты модуля api.py — с моками requests (без реальной сети)."""
from unittest.mock import patch, MagicMock
import pandas as pd
from modules import api


def _mock_response(status=200, json_data=None, text=""):
    resp = MagicMock()
    resp.status_code = status
    resp.json.return_value = json_data if json_data is not None else []
    resp.text = text
    return resp


def test_parse_klines_ok():
    payload = [
        [1700000000000, "100", "105", "99", "102", "10", "1700086399999",
         "1020", "50", "5", "510", "0"],
        [1700086400000, "102", "106", "101", "104", "11", "1700172799999",
         "1144", "55", "6", "620", "0"],
    ]
    with patch("modules.api.requests.get", return_value=_mock_response(200, payload)):
        df = api.fetch_binance_klines("BTCUSDT", days=2)
    assert len(df) == 1  # последняя незакрытая свеча отброшена
    assert "close" in df.columns


def test_parse_klines_http_error():
    with patch("modules.api.requests.get", return_value=_mock_response(404, {}, "Not found")):
        df = api.fetch_binance_klines("XXXUSDT", days=2)
    assert df.empty


def test_parse_klines_rate_limit():
    with patch("modules.api.requests.get", return_value=_mock_response(429, {}, "Rate limit")):
        df = api.fetch_binance_klines("BTCUSDT", days=2)
    assert df.empty


def test_parse_klines_connection_error():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.ConnectionError()):
        df = api.fetch_binance_klines("BTCUSDT", days=2)
    assert df.empty


def test_parse_klines_timeout():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.Timeout()):
        df = api.fetch_binance_klines("BTCUSDT", days=2)
    assert df.empty


def test_fetch_24hr_ok():
    payload = {"lastPrice": "50000", "volume": "1234", "quoteVolume": "60000000",
               "priceChangePercent": "2.5", "highPrice": "51000", "lowPrice": "49000",
               "count": "100"}
    with patch("modules.api.requests.get", return_value=_mock_response(200, payload)):
        result = api.fetch_binance_24hr("BTCUSDT")
    assert result["last_price"] == 50000
    assert result["change_24h_pct"] == 2.5


def test_fetch_24hr_error():
    with patch("modules.api.requests.get", return_value=_mock_response(500, {}, "err")):
        result = api.fetch_binance_24hr("BTCUSDT")
    assert result == {}


def test_collect_market_data():
    klines = [
        [1700000000000, "100", "105", "99", "102", "10", "1700086399999", "1020", "50", "5", "510", "0"],
        [1700086400000, "102", "106", "101", "104", "11", "1700172799999", "1144", "55", "6", "620", "0"],
    ]
    ticker = {"lastPrice": "104", "volume": "11", "quoteVolume": "1144",
              "priceChangePercent": "1.9", "highPrice": "106", "lowPrice": "101", "count": "55"}

    def fake_get(url, params=None, timeout=None):
        if "klines" in url:
            return _mock_response(200, klines)
        return _mock_response(200, ticker)

    with patch("modules.api.requests.get", side_effect=fake_get), \
         patch("modules.api.time.sleep"):
        df = api.collect_market_data({"BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"}}, days=2)
    assert not df.empty
    assert "close" in df.columns
    assert df["coin"].iloc[0] == "BTC"


def test_collect_market_data_all_fail():
    import requests
    with patch("modules.api.requests.get", side_effect=requests.exceptions.ConnectionError()), \
         patch("modules.api.time.sleep"):
        df = api.collect_market_data({"BTC": {"name": "Bitcoin", "binance_symbol": "BTCUSDT"}}, days=2)
    assert df.empty
