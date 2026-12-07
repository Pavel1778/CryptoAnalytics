"""Тесты модуля processing.py"""
import pandas as pd
import numpy as np
from modules.processing import process_data, validate_structure, data_quality_report


def _sample_raw():
    dates = pd.date_range("2025-01-01", periods=20, tz="UTC").normalize().date
    rows = []
    for coin, prices in [("BTC", [100+i for i in range(20)]),
                         ("ETH", [50+i for i in range(20)])]:
        for idx, (d, p) in enumerate(zip(dates, prices)):
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p-1, "high": p+2, "low": p-2, "close": p,
                         "volume": 100+idx, "quote_volume": (p-1)*100, "trades": 50+idx})
    return pd.DataFrame(rows)


def test_validate_structure():
    df = pd.DataFrame(columns=["date", "coin", "close"])
    assert validate_structure(df) == []
    assert len(validate_structure(pd.DataFrame(columns=["date"]))) >= 1


def test_process_data_adds_returns_and_drawdowns():
    df = process_data(_sample_raw())
    assert len(df) == 40
    assert "daily_return_pct" in df.columns
    assert "drawdown_pct" in df.columns
    assert "sma_7" in df.columns
    assert "sma_30" in df.columns
    assert "rsi_14" in df.columns
    assert "volume_sma_7" in df.columns


def test_process_data_cleaning():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-01"],
        "coin": ["BTC", "BTC", "BTC", "BTC"],
        "close": [100, np.nan, 102, 100],
        "open": [100, 100, 100, 100], "high": [101, 101, 101, 101],
        "low": [99, 99, 99, 99], "volume": [10, 10, 10, 10],
        "quote_volume": [1000, 1000, 1000, 1000], "trades": [5, 5, 5, 5],
    })
    result = process_data(df)
    assert not result["close"].isna().any()
    assert len(result) == 2


def test_process_data_negative_prices():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-03"],
        "coin": ["BTC", "BTC", "BTC"],
        "close": [-10, 100, 101], "open": [100, 100, 100], "high": [101, 101, 101],
        "low": [99, 99, 99], "volume": [10, 10, 10], "quote_volume": [1000, 1000, 1000],
        "trades": [5, 5, 5],
    })
    result = process_data(df)
    assert result["close"].min() > 0


def test_data_quality_report():
    df = process_data(_sample_raw())
    report = data_quality_report(df)
    assert "Записей всего" in report
    assert "BTC" in report


def test_process_data_empty():
    df = process_data(pd.DataFrame())
    assert df.empty


def test_process_data_insufficient_data():
    """Менее 2 наблюдений на монету — должно быть отфильтровано."""
    df = pd.DataFrame({
        "date": ["2025-01-01"],
        "coin": ["BTC"],
        "close": [100], "open": [100], "high": [101],
        "low": [99], "volume": [10], "quote_volume": [1000],
        "trades": [5],
    })
    result = process_data(df)
    assert result.empty
