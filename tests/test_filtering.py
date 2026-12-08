"""Тесты фильтрации и сортировки (modules/filtering.py)."""
import pandas as pd
import pytest

from modules import filtering


def _df():
    dates = pd.date_range("2025-01-01", periods=5)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 100.0), ("ETH", 50.0)):
            for i, d in enumerate(dates):
                p = base + i
                rows.append({"date": d, "source": source, "coin": coin,
                             "open": p, "high": p, "low": p, "close": p,
                             "volume": 10, "quote_volume": p * 10})
    return pd.DataFrame(rows)


def test_filter_by_coin():
    out = filtering.filter_data(_df(), coin="btc")
    assert set(out["coin"]) == {"BTC"}
    assert len(out) == 10


def test_filter_by_source():
    out = filtering.filter_data(_df(), source="Binance")
    assert set(out["source"]) == {"binance"}


def test_filter_by_date_range():
    out = filtering.filter_data(_df(), date_from="2025-01-02", date_to="2025-01-03")
    assert out["date"].min() == pd.Timestamp("2025-01-02")
    assert out["date"].max() == pd.Timestamp("2025-01-03")


def test_filter_by_price():
    out = filtering.filter_data(_df(), price_min=101, price_max=102)
    assert (out["close"] >= 101).all() and (out["close"] <= 102).all()


def test_filter_combined_empty():
    out = filtering.filter_data(_df(), coin="BTC", source="bitstamp", price_min=1000)
    assert out.empty


def test_sort_ascending_descending():
    a = filtering.sort_data(_df(), by="close", ascending=True)
    assert a["close"].is_monotonic_increasing
    d = filtering.sort_data(_df(), by="quote_volume", ascending=False)
    assert d["quote_volume"].is_monotonic_decreasing


def test_sort_by_date_and_coin():
    assert filtering.sort_data(_df(), by="date")["date"].is_monotonic_increasing
    assert set(filtering.sort_data(_df(), by="coin")["coin"]) == {"BTC", "ETH"}


def test_sort_invalid_raises():
    with pytest.raises(ValueError):
        filtering.sort_data(_df(), by="unknown")


def test_parse_date_and_number():
    assert filtering.parse_date("2025-01-05") == pd.Timestamp("2025-01-05")
    assert filtering.parse_date("") is None
    assert filtering.parse_number("123.5") == 123.5
    assert filtering.parse_number("12,5") == 12.5
    with pytest.raises(ValueError):
        filtering.parse_date("not-a-date")
    with pytest.raises(ValueError):
        filtering.parse_number("abc")
