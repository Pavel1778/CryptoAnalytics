"""Тесты аналитических расчётов (modules/analysis.py)."""
import numpy as np
import pandas as pd

from modules.processing import process_data
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, compare_sources,
                              key_insights, SUMMARY_COLUMNS)


def _df():
    dates = pd.date_range("2025-01-01", periods=20)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 100.0), ("ETH", 50.0)):
            for i, d in enumerate(dates):
                p = base + i
                rows.append({"date": d, "source": source, "coin": coin,
                             "open": p, "high": p, "low": p, "close": p,
                             "volume": 100 + i, "quote_volume": p * 1000})
    return process_data(pd.DataFrame(rows))


def test_summary_per_series():
    s = build_summary(_df())
    assert list(s.columns) == SUMMARY_COLUMNS
    assert len(s) == 4  # 2 источника × 2 монеты
    btc = s[(s["coin"] == "BTC") & (s["source"] == "binance")].iloc[0]
    assert np.isclose(btc["change_period_pct"], 19.0)  # 119/100 - 1


def test_change_formula():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=3), "source": "binance",
        "coin": "BTC", "close": [100, 150, 80], "open": 100, "high": 150,
        "low": 80, "volume": 1, "quote_volume": 100}))
    assert np.isclose(build_summary(df)["change_period_pct"].iloc[0], -20.0)


def test_volatility_ddof1():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=5), "source": "binance",
        "coin": "BTC", "close": [100, 110, 99, 121, 100], "open": 100,
        "high": 121, "low": 99, "volume": 1, "quote_volume": 100}))
    returns = df.sort_values("date")["daily_return_pct"].dropna()
    assert np.isclose(build_summary(df)["volatility_pct"].iloc[0], returns.std(ddof=1))


def test_drawdowns_and_volume():
    df = _df()
    assert len(calculate_drawdowns(df)) == 4
    assert (calculate_drawdowns(df)["max_drawdown_pct"] <= 0).all()
    assert len(calculate_volume_dynamics(df)) == 4


def test_compare_sources():
    comp = compare_sources(_df())
    assert set(comp.columns) == {"coin", "common_days", "avg_diff_pct", "max_diff_pct"}
    assert len(comp) == 2  # BTC, ETH
    # Идентичные данные в тесте → нулевое расхождение
    assert (comp["avg_diff_pct"] == 0).all()


def test_key_insights():
    ins = key_insights(build_summary(_df()))
    assert ins["best_return"].startswith("ETH")  # +38% (50→69)


def test_empty():
    empty = pd.DataFrame(columns=["date", "source", "coin", "close"])
    assert build_summary(empty).empty
    assert compare_sources(empty).empty
