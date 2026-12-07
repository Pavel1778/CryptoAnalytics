"""Тесты modules/processing.py — очистка и производные показатели."""
import numpy as np
import pandas as pd

from modules.processing import process_data, validate_structure, data_quality_report


def _raw_frame():
    dates = pd.date_range("2025-01-01", periods=20).date
    rows = []
    for coin, prices in [("BTC", [100 + i for i in range(20)]),
                         ("ETH", [50 + i for i in range(20)])]:
        for i, (d, p) in enumerate(zip(dates, prices)):
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p - 1, "high": p + 2, "low": p - 2, "close": p,
                         "volume": 100 + i, "quote_volume": (p - 1) * 100, "trades": 50 + i})
    return pd.DataFrame(rows)


def test_validate_structure():
    assert validate_structure(pd.DataFrame(columns=["date", "coin", "close"])) == []
    assert len(validate_structure(pd.DataFrame(columns=["date"]))) >= 1


def test_process_data_adds_derived_columns():
    df = process_data(_raw_frame())
    assert len(df) == 40
    for col in ["daily_return_pct", "drawdown_pct", "cumulative_max"]:
        assert col in df.columns
    # Устаревшие индикаторы не должны возвращаться в пайплайн
    for legacy in ["sma_7", "sma_30", "quote_volume_sma_7", "rsi_14"]:
        assert legacy not in df.columns


def test_process_data_cleaning_drops_nan_close_and_duplicates():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-01"],
        "coin": ["BTC", "BTC", "BTC", "BTC"],
        "close": [100, np.nan, 102, 100],
        "open": 100, "high": 101, "low": 99,
        "volume": 10, "quote_volume": 1000, "trades": 5,
    })
    result = process_data(df)
    assert not result["close"].isna().any()
    assert len(result) == 2  # NaN-строка и дубликат (date,coin) удалены
    assert not result.duplicated(["date", "coin"]).any()


def test_process_data_negative_and_zero_prices_removed():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"],
        "coin": ["BTC"] * 4,
        "close": [-10, 0, 100, 101], "open": 100, "high": 101, "low": 99,
        "volume": 10, "quote_volume": 1000, "trades": 5,
    })
    result = process_data(df)
    assert result["close"].min() > 0
    assert len(result) == 2


def test_process_data_sorted_by_coin_date():
    result = process_data(_raw_frame().sample(frac=1, random_state=1))
    assert result[["coin", "date"]].equals(
        result.sort_values(["coin", "date"])[["coin", "date"]].reset_index(drop=True))


def test_daily_return_formula_and_no_cross_coin_leak():
    """Первая дневная доходность каждой монеты — NaN; значения не «перетекают» между монетами."""
    result = process_data(_raw_frame())
    expected = {"BTC": 1.0, "ETH": 2.0}  # (101/100-1)*100 и (51/50-1)*100
    for coin, group in result.groupby("coin"):
        group = group.sort_values("date")
        assert pd.isna(group["daily_return_pct"].iloc[0])
        assert np.isclose(group["daily_return_pct"].iloc[1], expected[coin])


def test_drawdown_formula():
    """Просадка = (цена / накопленный максимум - 1) * 100."""
    df = pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=4),
        "coin": ["BTC"] * 4,
        "close": [100, 120, 90, 130],
        "open": 100, "high": 130, "low": 90,
        "volume": 10, "quote_volume": 1000, "trades": 5,
    })
    result = process_data(df)
    dd = result["drawdown_pct"].round(4).tolist()
    assert dd[0] == 0.0
    assert dd[1] == 0.0
    assert np.isclose(dd[2], -25.0)  # 90 от пика 120
    assert dd[3] == 0.0  # новый максимум


def test_data_quality_report():
    report = data_quality_report(process_data(_raw_frame()))
    assert "Записей всего" in report
    assert "BTC" in report


def test_process_data_empty_and_insufficient():
    assert process_data(pd.DataFrame()).empty
    one = pd.DataFrame({"date": ["2025-01-01"], "coin": ["BTC"], "close": [100],
                        "open": 100, "high": 101, "low": 99,
                        "volume": 10, "quote_volume": 1000, "trades": 5})
    assert process_data(one).empty
