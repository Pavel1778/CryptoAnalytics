"""Тесты загрузки данных: моки сети, пагинация, повторы, атомарное сохранение."""
from unittest.mock import patch, MagicMock

import pandas as pd
import requests

from modules import data_sources as ds
import config


def _resp(status=200, json_data=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = json_data if json_data is not None else {}
    r.text = ""
    return r


def _klines(n=3):
    return [[1700000000000 + i * 86400000, "100", "110", "90", "105", "10",
             0, "1050", "5", "5", "500", "0"] for i in range(n)]


def test_validate_frame_ohlcv():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02"], "source": ["binance"] * 2,
        "coin": ["BTC"] * 2, "open": [100, 100], "high": [90, 120], "low": [80, 95],
        "close": [100, 110], "volume": [1, 1], "quote_volume": [100, 100]})
    clean, problems = ds.validate_frame(df)
    assert len(clean) == 2


def test_validate_frame_drops_duplicates_and_invalid():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-01", "2025-01-02"], "source": ["binance"] * 3,
        "coin": ["BTC"] * 3, "open": [100, 100, 100], "high": [101, 101, 101],
        "low": [99, 99, 99], "close": [100, 100, -5], "volume": [1, 1, 1],
        "quote_volume": [100, 100, 100]})
    clean, _ = ds.validate_frame(df)
    assert len(clean) == 1  # дубликат и отрицательная цена убраны


def test_binance_pagination():
    """Первая страница полная (1000) → второй запрос; проверяем склейку."""
    page1 = _klines(1000)
    page2 = _klines(5)
    calls = {"n": 0}

    def fake_get(url, params=None, timeout=None):
        calls["n"] += 1
        return _resp(200, page1 if calls["n"] == 1 else page2)

    with patch("modules.data_sources.requests.get", side_effect=fake_get), \
         patch("modules.data_sources.time.sleep"):
        part, err = ds._fetch_binance_pair("BTC", config.COINS["BTC"], 365)
    assert err is None
    assert calls["n"] == 2
    assert len(part) >= 1000


def test_retries_on_timeout_then_success():
    import requests
    seq = [requests.exceptions.Timeout(), _resp(200, _klines(3))]
    with patch("modules.data_sources.requests.get", side_effect=seq), \
         patch("modules.data_sources.time.sleep"):
        payload, err = ds._get_with_retries("http://x", {}, "t")
    assert err is None and payload


def test_retries_exhausted_returns_error():
    import requests
    with patch("modules.data_sources.requests.get",
               side_effect=requests.exceptions.ConnectionError()), \
         patch("modules.data_sources.time.sleep"):
        payload, err = ds._get_with_retries("http://x", {}, "t")
    assert payload is None and err


def test_bitstamp_404_no_retry():
    with patch("modules.data_sources.requests.get", return_value=_resp(404, {})):
        payload, err = ds._get_with_retries("http://x", {}, "t")
    assert payload is None and "404" in err


def test_bitstamp_parse():
    body = {"data": {"ohlc": [
        {"timestamp": "1700000000", "open": "1", "high": "2", "low": "0.5", "close": "1.5", "volume": "10"}]}}
    with patch("modules.data_sources.requests.get", return_value=_resp(200, body)):
        part, err = ds._fetch_bitstamp_pair("BTC", config.COINS["BTC"], 365)
    assert err is None
    assert part["quote_volume"].iloc[0] == 15.0  # close*volume


def test_atomic_save(tmp_path):
    target = tmp_path / "market_data.csv"
    df = pd.DataFrame({"date": pd.to_datetime(["2025-01-01"]), "source": ["binance"],
                       "coin": ["BTC"], "open": [1], "high": [1], "low": [1],
                       "close": [1], "volume": [1], "quote_volume": [1]})
    ds.save_dataset_atomic(df, target)
    assert target.exists()
    assert not (tmp_path / "market_data.csv.tmp").exists()


def test_update_keeps_old_on_total_failure(tmp_path, monkeypatch):
    """При полном провале сети рабочий CSV не теряется."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "RAW_BINANCE_FILE", tmp_path / "raw" / "binance_raw.csv")
    monkeypatch.setattr(config, "RAW_BITSTAMP_FILE", tmp_path / "raw" / "bitstamp_raw.csv")
    target = tmp_path / "market_data.csv"
    old = pd.DataFrame({"date": pd.to_datetime(["2025-01-01"]), "source": ["binance"],
                        "coin": ["BTC"], "open": [1], "high": [1], "low": [1],
                        "close": [1], "volume": [1], "quote_volume": [1]})
    ds.save_dataset_atomic(old, target)
    import requests
    with patch("modules.data_sources.requests.get",
               side_effect=requests.exceptions.ConnectionError()), \
         patch("modules.data_sources.time.sleep"):
        res = ds.update_dataset(config.COINS, 30, target)
    assert res["saved"] is False
    assert len(ds.load_dataset(target)) == 1  # старые данные целы


def test_partial_source_failure_reported(tmp_path, monkeypatch):
    """Один источник падает — второй сохраняется, сбои перечислены."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "RAW_BINANCE_FILE", tmp_path / "raw" / "binance_raw.csv")
    monkeypatch.setattr(config, "RAW_BITSTAMP_FILE", tmp_path / "raw" / "bitstamp_raw.csv")
    target = tmp_path / "market_data.csv"

    def fake_get(url, params=None, timeout=None):
        if "binance" in url:
            return _resp(200, _klines(3))
        return _resp(500, {})  # bitstamp всегда ошибка

    with patch("modules.data_sources.requests.get", side_effect=fake_get), \
         patch("modules.data_sources.time.sleep"):
        res = ds.update_dataset({"BTC": config.COINS["BTC"]}, 30, target)
    assert res["saved"] is True
    assert any(src == "bitstamp" for src, _c, _e in res["failures"])
    assert len(ds.load_dataset(target)) >= 1


def test_save_raw_and_load_raw(tmp_path, monkeypatch):
    """Сырые данные сохраняются в data/raw/ и читаются обратно без изменений."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "RAW_BINANCE_FILE", tmp_path / "raw" / "binance_raw.csv")
    monkeypatch.setattr(config, "RAW_BITSTAMP_FILE", tmp_path / "raw" / "bitstamp_raw.csv")
    frames = {"binance": pd.DataFrame({"date": ["2025-01-01"], "source": ["binance"],
                                       "coin": ["BTC"], "open": [1], "high": [1], "low": [1],
                                       "close": [1], "volume": [1], "quote_volume": [1]}),
              "bitstamp": pd.DataFrame({"date": ["2025-01-01"], "source": ["bitstamp"],
                                        "coin": ["BTC"], "open": [2], "high": [2], "low": [2],
                                        "close": [2], "volume": [2], "quote_volume": [4]})}
    paths = ds.save_raw(frames)
    assert set(paths) == {"binance", "bitstamp"}
    assert all(p.exists() for p in paths.values())
    loaded = ds.load_raw()
    assert len(loaded) == 2
    assert set(loaded["source"]) == {"binance", "bitstamp"}


def test_clean_and_save(tmp_path):
    raw = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02"], "source": ["binance", "binance"],
        "coin": ["BTC", "BTC"], "open": [100, 101], "high": [110, 112], "low": [90, 95],
        "close": [105, 110], "volume": [1, 1], "quote_volume": [100, 100]})
    target = tmp_path / "market_data.csv"
    clean, stats, saved = ds.clean_and_save(raw, target)
    assert saved and target.exists()
    assert stats["final_rows"] == 2
    reloaded = ds.load_dataset(target)
    assert len(reloaded) == 2


def test_clean_and_save_skips_when_all_invalid(tmp_path):
    """Если все строки некорректны — файл не создаётся/не перезаписывается."""
    raw = pd.DataFrame({"date": ["bad"], "source": ["binance"], "coin": ["BTC"],
                        "open": [-1], "high": [-1], "low": [-1], "close": [-1],
                        "volume": [-1], "quote_volume": [-1]})
    target = tmp_path / "market_data.csv"
    clean, stats, saved = ds.clean_and_save(raw, target)
    assert not saved
    assert not target.exists()


def test_check_sources_reports_availability(monkeypatch):
    def fake_get(url, timeout=None):
        if "binance" in url:
            return _resp(200, {})
        raise requests.exceptions.ConnectionError()

    monkeypatch.setattr(ds.requests, "get", fake_get)
    status = ds.check_sources()
    assert status["binance"]["available"] is True
    assert status["bitstamp"]["available"] is False
    assert status["bitstamp"]["error"] == "ConnectionError"


def _frame(source, coin, dates):
    return pd.DataFrame({
        "date": pd.to_datetime(dates), "source": source, "coin": coin,
        "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0,
        "volume": 10.0, "quote_volume": 1000.0})


def test_update_dataset_combined_stats_and_deduplication(tmp_path, monkeypatch):
    """История сохраняется, пересечение дат удаляется, итоговые счётчики согласованы."""
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "RAW_BINANCE_FILE", tmp_path / "raw" / "binance_raw.csv")
    monkeypatch.setattr(config, "RAW_BITSTAMP_FILE", tmp_path / "raw" / "bitstamp_raw.csv")
    target = tmp_path / "market_data.csv"

    previous = pd.concat([
        _frame("binance", "BTC", ["2025-01-01", "2025-01-02"]),
        _frame("bitstamp", "BTC", ["2025-01-01", "2025-01-02"]),
    ], ignore_index=True)
    ds.save_dataset_atomic(previous, target)

    fresh = _frame("binance", "BTC", ["2025-01-02", "2025-01-03", "2025-01-04"])
    monkeypatch.setattr(ds, "fetch_by_source", lambda *a, **k: (
        {"binance": fresh}, [], {"binance": len(fresh), "bitstamp": 0}))

    res = ds.update_dataset({"BTC": config.COINS["BTC"]}, 30, target, sources=["binance"])
    assert res["saved"] is True
    assert res["previous_rows"] == 4
    assert res["new_rows"] == 3
    assert res["combined_rows"] == 6
    assert len(res["data"]) == 6
    assert res["combined_stats"]["duplicates"] == 1
    assert set(res["data"]["source"]) == {"binance", "bitstamp"}
    assert res["data"]["date"].min().date().isoformat() == "2025-01-01"
    assert res["data"]["date"].max().date().isoformat() == "2025-01-04"


def test_update_dataset_both_sources_unavailable_uses_previous(tmp_path):
    target = tmp_path / "market_data.csv"
    previous = pd.concat([
        _frame("binance", "BTC", ["2025-01-01", "2025-01-02"]),
        _frame("bitstamp", "BTC", ["2025-01-01", "2025-01-02"]),
    ], ignore_index=True)
    ds.save_dataset_atomic(previous, target)

    res = ds.update_dataset({"BTC": config.COINS["BTC"]}, 30, target, sources=[])
    assert res["saved"] is False
    assert res["previous_rows"] == 4
    assert res["combined_rows"] == 4
    assert len(res["data"]) == 4
    assert set(res["data"]["source"]) == {"binance", "bitstamp"}
