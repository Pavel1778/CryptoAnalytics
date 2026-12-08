"""Интеграционные тесты: импорт модулей и сквозной путь датасет → графики → отчёт."""
import importlib

import pandas as pd
import pytest


MODULES = ["config", "main", "modules.data_sources", "modules.processing",
           "modules.analysis", "modules.visualization", "modules.report", "modules.ui"]


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name):
    assert importlib.import_module(name) is not None


def _raw():
    dates = pd.date_range("2025-01-01", periods=30)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 40000.0), ("ETH", 2000.0), ("SOL", 100.0)):
            for i, d in enumerate(dates):
                p = base * (1 + 0.01 * i)
                rows.append({"date": d, "source": source, "coin": coin,
                             "open": p, "high": p, "low": p, "close": p,
                             "volume": 1000, "quote_volume": p * 1000})
    return pd.DataFrame(rows)


def test_local_dataset_exists_and_valid():
    """В проекте есть локальный датасет ≥50 записей и двух источников."""
    from modules.data_sources import load_dataset
    df = load_dataset()
    assert len(df) >= 50
    assert {"binance", "bitstamp"} <= set(df["source"].unique())
    assert {"date", "coin", "close"} <= set(df.columns)


def test_no_ai_modules_present():
    import importlib.util
    for mod in ("modules.ai_analysis", "modules.ai_providers"):
        assert importlib.util.find_spec(mod) is None


def test_full_pipeline(tmp_path):
    from modules.processing import process_data
    from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics, compare_sources
    from modules.visualization import create_all_charts
    from modules.report import save_report

    processed = process_data(_raw())
    charts = create_all_charts(processed, tmp_path / "charts")
    assert len(charts) == 8
    path = save_report(build_summary(processed), calculate_drawdowns(processed),
                       calculate_volume_dynamics(processed), tmp_path,
                       source_comparison=compare_sources(processed))
    assert path.exists()
