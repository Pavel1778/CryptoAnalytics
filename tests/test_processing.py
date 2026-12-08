"""Очистка и подготовка данных."""
import numpy as np
import pandas as pd

from modules.processing import (process_data, clean_data, validate_structure,
                                data_quality_report, DATASET_COLUMNS)


def _raw():
    dates = pd.date_range("2025-01-01", periods=20)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin in ("BTC", "ETH", "SOL"):
            for i, d in enumerate(dates):
                p = 100.0 + i
                rows.append({"date": d, "source": source, "coin": coin, "open": p,
                             "high": p + 1, "low": p - 1, "close": p,
                             "volume": 10, "quote_volume": p * 10})
    return pd.DataFrame(rows)


def test_validate_structure():
    assert validate_structure(pd.DataFrame(columns=["date", "coin", "close"])) == []
    assert len(validate_structure(pd.DataFrame(columns=["date"]))) >= 1


def test_ten_coins_supported_in_config():
    import config
    assert len(config.COINS) == 10
    for code in config.COINS:
        assert config.COINS[code]["binance_symbol"].endswith("USDT")
        assert config.COINS[code]["bitstamp_symbol"].endswith("usd")


# --- Очистка (clean_data) -------------------------------------------------
def test_clean_returns_schema_and_stats():
    clean, stats = clean_data(_raw())
    assert list(clean.columns) == DATASET_COLUMNS
    assert stats["raw_rows"] == len(_raw())
    assert stats["final_rows"] == len(clean)
    assert stats["coins"] == 3
    assert set(stats["sources"]) == {"binance", "bitstamp"}


def test_clean_trims_whitespace_and_normalizes_case():
    df = pd.DataFrame([
        {"date": "2025-01-01", "source": " Binance ", "coin": " btc ",
         "open": 100, "high": 110, "low": 90, "close": 105, "volume": 10, "quote_volume": 1050},
        {"date": "2025-01-02", "source": "BINANCE", "coin": "BTC",
         "open": 105, "high": 112, "low": 100, "close": 110, "volume": 11, "quote_volume": 1210}])
    clean, _ = clean_data(df)
    assert (clean["source"] == "binance").all()
    assert (clean["coin"] == "BTC").all()


def test_clean_converts_types():
    df = pd.DataFrame([
        {"date": "2025-01-01", "source": "binance", "coin": "BTC",
         "open": "100", "high": "110", "low": "90", "close": "105",
         "volume": "10", "quote_volume": "1050"},
        {"date": "2025-01-02", "source": "binance", "coin": "BTC",
         "open": "notnum", "high": "112", "low": "100", "close": "110",
         "volume": "11", "quote_volume": "1210"}])
    clean, stats = clean_data(df)
    assert pd.api.types.is_numeric_dtype(clean["open"])
    assert stats["bad_types"] >= 1


def test_clean_detects_missing_and_duplicates():
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-02", "2025-01-03"],
        "source": ["binance"] * 4, "coin": ["BTC"] * 4,
        "open": 100, "high": 101, "low": 99,
        "close": [100, np.nan, 101, -5], "volume": 1, "quote_volume": 100})
    clean, stats = clean_data(df)
    assert stats["duplicates"] >= 1
    assert stats["missing"] >= 1
    assert clean["close"].min() > 0
    assert not clean.duplicated(["date", "source", "coin"]).any()


def test_clean_ohlcv_validation():
    df = pd.DataFrame([
        # high < low
        {"date": "2025-01-01", "source": "binance", "coin": "BTC",
         "open": 100, "high": 80, "low": 120, "close": 100, "volume": 1, "quote_volume": 100},
        # корректная
        {"date": "2025-01-02", "source": "binance", "coin": "BTC",
         "open": 100, "high": 110, "low": 90, "close": 105, "volume": 1, "quote_volume": 100},
        # high < close
        {"date": "2025-01-03", "source": "binance", "coin": "BTC",
         "open": 100, "high": 100, "low": 90, "close": 120, "volume": 1, "quote_volume": 100},
        # ещё одна корректная (чтобы серия прошла фильтр «минимум 2 записи»)
        {"date": "2025-01-04", "source": "binance", "coin": "BTC",
         "open": 105, "high": 115, "low": 100, "close": 108, "volume": 1, "quote_volume": 100},
    ])
    clean, stats = clean_data(df)
    assert stats["bad_ohlcv"] == 2
    assert len(clean) == 2


def test_clean_drops_bad_date():
    df = pd.DataFrame([
        {"date": "not-a-date", "source": "binance", "coin": "BTC",
         "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1, "quote_volume": 1},
        {"date": "2025-01-01", "source": "binance", "coin": "BTC",
         "open": 100, "high": 110, "low": 90, "close": 105, "volume": 1, "quote_volume": 100},
        {"date": "2025-01-02", "source": "binance", "coin": "BTC",
         "open": 100, "high": 110, "low": 90, "close": 106, "volume": 1, "quote_volume": 100},
    ])
    clean, stats = clean_data(df)
    assert stats["missing"] >= 1
    assert len(clean) == 2


def test_clean_is_idempotent():
    """Повторная очистка не портит уже очищенные данные."""
    clean1, _ = clean_data(_raw())
    clean2, stats2 = clean_data(clean1)
    assert clean1.equals(clean2)
    assert stats2["removed"] == 0


def test_clean_empty():
    clean, stats = clean_data(pd.DataFrame())
    assert clean.empty
    assert stats["final_rows"] == 0


# --- Производные показатели (process_data) --------------------------------
def test_derived_columns():
    clean, _ = clean_data(_raw())
    df = process_data(clean)
    for col in ("daily_return_pct", "cumulative_max", "drawdown_pct"):
        assert col in df.columns


def test_series_isolated():
    clean, _ = clean_data(_raw())
    df = process_data(clean)
    for _, g in df.groupby(["source", "coin"]):
        assert pd.isna(g.sort_values("date")["daily_return_pct"].iloc[0])


def test_daily_return_and_drawdown_formulas():
    raw = pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=4), "source": "binance", "coin": "BTC",
        "close": [100, 120, 90, 130], "open": 100, "high": 130, "low": 90,
        "volume": 1, "quote_volume": 100})
    clean, _ = clean_data(raw)
    df = process_data(clean)
    assert np.isclose(df["daily_return_pct"].iloc[1], 20.0)
    assert df["drawdown_pct"].round(4).tolist() == [0.0, 0.0, -25.0, 0.0]


def test_empty_and_quality_report():
    assert process_data(pd.DataFrame()).empty
    clean, _ = clean_data(_raw())
    assert "Записей всего" in data_quality_report(process_data(clean))


def test_clean_stats_fields_present():
    """Статистика очистки содержит все поля для таблицы «до/после»."""
    _, stats = clean_data(_raw())
    for key in ("raw_rows", "final_rows", "missing", "duplicates", "bad_dates",
                "bad_types", "bad_ohlcv", "removed", "reasons", "period", "sources"):
        assert key in stats
    assert stats["raw_rows"] == stats["final_rows"]  # чистые данные — без потерь


def test_clean_counts_bad_dates():
    df = pd.DataFrame([
        {"date": "not-a-date", "source": "binance", "coin": "BTC",
         "open": 1, "high": 1, "low": 1, "close": 1, "volume": 1, "quote_volume": 1},
        {"date": "2025-01-01", "source": "binance", "coin": "BTC",
         "open": 100, "high": 110, "low": 90, "close": 105, "volume": 1, "quote_volume": 100},
        {"date": "2025-01-02", "source": "binance", "coin": "BTC",
         "open": 100, "high": 110, "low": 90, "close": 106, "volume": 1, "quote_volume": 100},
    ])
    clean, stats = clean_data(df)
    assert stats["bad_dates"] >= 1
    assert len(clean) == 2


def test_clean_data_drops_non_numeric_rows():
    """Строки с нечисловыми значениями в числовых полях должны удаляться,
    а не оставаться с NaN (регрессия: раньше open='abc' сохранялся)."""
    import pandas as pd
    from modules.processing import clean_data

    base = {"source": "binance", "coin": "BTC", "high": 110, "low": 90,
            "close": 105, "volume": 10, "quote_volume": 1050}
    dirty = pd.DataFrame([
        {**base, "date": "2026-01-01", "open": 100},
        {**base, "date": "2026-01-02", "open": "abc"},
        {**base, "date": "2026-01-03", "open": -1},
        {**base, "date": "2026-01-04", "open": 101},
    ])
    clean, stats = clean_data(dirty)
    assert not clean.isna().any().any(), "в очищенных данных не должно быть NaN"
    assert set(clean["date"].dt.strftime("%Y-%m-%d")) == {"2026-01-01", "2026-01-04"}
    assert stats["bad_types"] == 1
    assert stats["removed"] == 2
