"""Тесты модуля analysis.py"""
import pandas as pd
import numpy as np
from modules.processing import process_data
from modules.analysis import (
    build_summary, calculate_correlations, calculate_drawdowns,
    calculate_volume_dynamics, calculate_rolling_metrics, compare_api_sources,
)


def _sample():
    dates = pd.date_range("2025-01-01", periods=20, tz="UTC").normalize().date
    rows = []
    for coin, prices in [("BTC", [100+i for i in range(20)]),
                         ("ETH", [50+i*0.5 for i in range(20)])]:
        for idx, (d, p) in enumerate(zip(dates, prices)):
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p, "high": p, "low": p, "close": p,
                         "volume": 100+idx, "quote_volume": p*100, "trades": 50})
    return process_data(pd.DataFrame(rows))


def test_build_summary():
    summary = build_summary(_sample())
    assert set(summary["coin"]) == {"BTC", "ETH"}
    assert "change_period_pct" in summary.columns
    assert "volatility_pct" in summary.columns
    assert "max_drawdown_pct" in summary.columns
    # BTC растёт монотонно → change > 0
    btc = summary[summary["coin"] == "BTC"].iloc[0]
    assert btc["change_period_pct"] > 0


def test_correlations():
    corr = calculate_correlations(_sample())
    assert corr.shape == (2, 2)
    # Диагональ = 1
    assert np.isclose(corr.loc["BTC", "BTC"], 1.0)


def test_drawdowns():
    dd = calculate_drawdowns(_sample())
    assert len(dd) == 2
    assert (dd["max_drawdown_pct"] <= 0).all()


def test_volume_dynamics():
    vd = calculate_volume_dynamics(_sample())
    assert len(vd) == 2
    assert "volume_trend_pct" in vd.columns


def test_rolling_metrics_insufficient():
    """Меньше 30 наблюдений → пустой DataFrame."""
    rm = calculate_rolling_metrics(_sample(), window=30)
    assert rm.empty


def test_compare_api_sources_empty():
    result = compare_api_sources(_sample())
    assert isinstance(result, pd.DataFrame)


def test_empty_dataframe():
    empty = pd.DataFrame(columns=["date", "coin", "close"])
    assert build_summary(empty).empty
    assert calculate_drawdowns(empty).empty
