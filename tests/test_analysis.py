"""Аналитические расчёты."""
import numpy as np
import pandas as pd

from modules.processing import process_data
from modules.analysis import (build_summary, calculate_drawdowns, calculate_volume_dynamics,
                              compare_sources, key_insights, SUMMARY_COLUMNS)


def _df():
    dates = pd.date_range("2025-01-01", periods=20)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 100.0), ("ETH", 50.0)):
            for i, d in enumerate(dates):
                p = base + i
                rows.append({"date": d, "source": source, "coin": coin, "open": p,
                             "high": p, "low": p, "close": p, "volume": 100 + i,
                             "quote_volume": p * 1000})
    return process_data(pd.DataFrame(rows))


def test_summary_columns_and_values():
    s = build_summary(_df())
    assert list(s.columns) == SUMMARY_COLUMNS
    assert len(s) == 4
    assert set(s["quote_currency"]) == {"USDT", "USD"}
    assert s[s["source"] == "binance"]["quote_currency"].iloc[0] == "USDT"
    assert s[s["source"] == "bitstamp"]["quote_currency"].iloc[0] == "USD"
    btc = s[(s["coin"] == "BTC") & (s["source"] == "binance")].iloc[0]
    assert np.isclose(btc["change_period_pct"], 19.0)
    assert np.isclose(btc["absolute_return_usd"], 19.0)
    assert btc["total_quote_volume_usd"] > btc["average_quote_volume_usd"]


def test_annual_volatility_formula():
    s = build_summary(_df())
    row = s.iloc[0]
    assert np.isclose(row["annual_volatility_pct"], row["std_daily_return_pct"] * np.sqrt(365))


def test_max_min_daily_return():
    s = build_summary(_df())
    row = s.iloc[0]
    assert row["max_daily_return_pct"] >= row["average_daily_return_pct"] >= row["min_daily_return_pct"]


def test_drawdowns_volume_compare():
    df = _df()
    assert len(calculate_drawdowns(df)) == 4
    assert len(calculate_volume_dynamics(df)) == 4
    comp = compare_sources(df)
    assert set(comp.columns) == {"coin", "common_days", "avg_diff_pct", "max_diff_pct"}
    assert (comp["avg_diff_pct"] == 0).all()


def test_key_insights_and_empty():
    ins = key_insights(build_summary(_df()))
    assert "best_return" in ins
    empty = pd.DataFrame(columns=["date", "source", "coin", "close"])
    assert build_summary(empty).empty
    assert compare_sources(empty).empty
