"""Тесты очистки и подготовки данных (modules/processing.py)."""
import numpy as np
import pandas as pd

from modules.processing import process_data, validate_structure, data_quality_report


def _raw():
    dates = pd.date_range("2025-01-01", periods=20)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 100.0), ("ETH", 50.0)):
            for i, d in enumerate(dates):
                p = base + i
                rows.append({"date": d, "source": source, "coin": coin,
                             "open": p, "high": p + 1, "low": p - 1, "close": p,
                             "volume": 10, "quote_volume": p * 10})
    return pd.DataFrame(rows)


def test_validate_structure():
    assert validate_structure(pd.DataFrame(columns=["date", "coin", "close"])) == []
    assert len(validate_structure(pd.DataFrame(columns=["date"]))) >= 1


def test_derived_columns():
    df = process_data(_raw())
    for col in ("daily_return_pct", "cumulative_max", "drawdown_pct"):
        assert col in df.columns
    assert "rsi" not in " ".join(df.columns).lower()


def test_series_isolated_by_source_and_coin():
    """Первая дневная доходность каждой серии — NaN (нет предыдущего дня)."""
    df = process_data(_raw())
    for _, g in df.groupby(["source", "coin"]):
        g = g.sort_values("date")
        assert pd.isna(g["daily_return_pct"].iloc[0])


def test_daily_return_formula():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=3), "source": "binance",
        "coin": "BTC", "close": [100, 110, 99], "open": 100, "high": 110,
        "low": 99, "volume": 1, "quote_volume": 100}))
    r = df["daily_return_pct"].tolist()
    assert pd.isna(r[0])
    assert np.isclose(r[1], 10.0)
    assert np.isclose(r[2], -10.0)


def test_drawdown_formula():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=4), "source": "binance",
        "coin": "BTC", "close": [100, 120, 90, 130], "open": 100, "high": 130,
        "low": 90, "volume": 1, "quote_volume": 100}))
    dd = df["drawdown_pct"].round(4).tolist()
    assert dd == [0.0, 0.0, -25.0, 0.0]


def test_dedup_and_bad_values():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-02", "2025-01-03"],
        "source": ["binance"] * 4, "coin": ["BTC"] * 4,
        "close": [100, np.nan, 101, -5], "open": 100, "high": 101, "low": 99,
        "volume": 1, "quote_volume": 100})
    out = process_data(df)
    assert out["close"].min() > 0
    assert not out.duplicated(["date", "source", "coin"]).any()


def test_empty():
    assert process_data(pd.DataFrame()).empty


def test_quality_report():
    rep = data_quality_report(process_data(_raw()))
    assert "Записей всего" in rep and "binance" in rep
