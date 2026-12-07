"""Тесты modules/analysis.py — сводные показатели без смешивания активов."""
import numpy as np
import pandas as pd

from modules.processing import process_data
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, SUMMARY_COLUMNS)


def _sample():
    dates = pd.date_range("2025-01-01", periods=20).date
    rows = []
    for coin, prices in [("BTC", [100 + i for i in range(20)]),
                         ("ETH", [50 + i * 0.5 for i in range(20)])]:
        for i, (d, p) in enumerate(zip(dates, prices)):
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p, "high": p, "low": p, "close": p,
                         "volume": 100 + i, "quote_volume": p * 1000, "trades": 50})
    return process_data(pd.DataFrame(rows))


def test_build_summary_columns_and_values():
    summary = build_summary(_sample())
    assert set(summary["coin"]) == {"BTC", "ETH"}
    assert list(summary.columns) == SUMMARY_COLUMNS
    btc = summary[summary["coin"] == "BTC"].iloc[0]
    # Доходность BTC: 119/100 - 1 = 19%
    assert np.isclose(btc["change_period_pct"], 19.0)
    assert btc["records"] == 20
    assert "max_drawdown_pct" in summary.columns


def test_change_period_formula():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=3), "coin": ["BTC"] * 3,
        "close": [100, 150, 80], "open": 100, "high": 150, "low": 80,
        "volume": 1, "quote_volume": 100, "trades": 1}))
    summary = build_summary(df)
    assert np.isclose(summary["change_period_pct"].iloc[0], -20.0)


def test_volatility_is_std_ddof1():
    df = process_data(pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=5), "coin": ["BTC"] * 5,
        "close": [100, 110, 99, 121, 100], "open": 100, "high": 121, "low": 99,
        "volume": 1, "quote_volume": 100, "trades": 1}))
    summary = build_summary(df)
    returns = df.sort_values("date")["daily_return_pct"].dropna()
    assert np.isclose(summary["volatility_pct"].iloc[0], returns.std(ddof=1))


def test_quote_volume_used_for_turnover():
    summary = build_summary(_sample())
    assert "average_quote_volume_usd" in summary.columns
    assert "average_volume_usd" not in summary.columns
    assert summary["average_quote_volume_usd"].notna().all()


def test_drawdowns_per_coin():
    dd = calculate_drawdowns(_sample())
    assert len(dd) == 2
    assert (dd["max_drawdown_pct"] <= 0).all()
    # ETH растёт монотонно → просадка 0
    eth = dd[dd["coin"] == "ETH"].iloc[0]
    assert np.isclose(eth["max_drawdown_pct"], 0.0)


def test_volume_dynamics():
    vd = calculate_volume_dynamics(_sample())
    assert len(vd) == 2
    assert {"first_half_avg_usd", "second_half_avg_usd", "trend_pct"} <= set(vd.columns)


def test_volume_trend_consistent_with_halves():
    """Знак trend_pct должен совпадать с направлением второй половины к первой."""
    import numpy as np
    vd = calculate_volume_dynamics(_sample())
    for _, r in vd.iterrows():
        if r["first_half_avg_usd"] and r["second_half_avg_usd"] != r["first_half_avg_usd"]:
            expected_sign = np.sign(r["second_half_avg_usd"] - r["first_half_avg_usd"])
            assert np.sign(r["trend_pct"]) == expected_sign


def test_summary_volume_change_matches_dynamics():
    """quote_volume_change_pct в сводке = trend_pct в динамике оборота."""
    df = _sample()
    s = build_summary(df)
    vd = calculate_volume_dynamics(df)
    merged = s[["coin", "quote_volume_change_pct"]].merge(
        vd[["coin", "trend_pct"]], on="coin")
    for r in merged.itertuples():
        assert np.isclose(r.quote_volume_change_pct, r.trend_pct)


def test_empty_dataframe():
    empty = pd.DataFrame(columns=["date", "coin", "close"])
    assert build_summary(empty).empty
    assert calculate_drawdowns(empty).empty
    assert calculate_volume_dynamics(empty).empty
