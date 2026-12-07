"""Интеграционные тесты: импорт модулей и сквозной путь raw → processed → графики → отчёт."""
import json
import importlib

import pandas as pd
import pytest


MODULES = ["config", "main", "modules.api", "modules.csv_loader",
           "modules.processing", "modules.analysis", "modules.ai_analysis",
           "modules.visualization", "modules.report"]


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name):
    assert importlib.import_module(name) is not None


def _raw():
    dates = pd.date_range("2025-01-01", periods=30).date
    rows = []
    for coin, base in [("BTC", 40000), ("ETH", 2000), ("SOL", 100),
                       ("BNB", 300), ("XRP", 0.5)]:
        for i, d in enumerate(dates):
            p = base * (1 + 0.01 * i)
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p, "high": p * 1.01, "low": p * 0.99, "close": p,
                         "volume": 1000 + i, "quote_volume": p * 1000, "trades": 500})
    return pd.DataFrame(rows)


def test_raw_and_processed_differ(tmp_path):
    from modules.processing import process_data
    raw = _raw()
    processed = process_data(raw)
    raw_file = tmp_path / "raw_data.csv"
    processed_file = tmp_path / "processed_data.csv"
    raw.to_csv(raw_file, index=False)
    processed.to_csv(processed_file, index=False)

    raw_loaded = pd.read_csv(raw_file)
    processed_loaded = pd.read_csv(processed_file)
    assert "daily_return_pct" not in raw_loaded.columns
    assert "daily_return_pct" in processed_loaded.columns
    assert raw_file.read_bytes() != processed_file.read_bytes()
    # Не менее 50 записей и 3 содержательных столбца (требование ТЗ)
    assert len(processed_loaded) >= 50
    assert processed_loaded.shape[1] >= 3


def test_full_pipeline_charts_and_report(tmp_path):
    from modules.processing import process_data
    from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics
    from modules.visualization import create_all_charts
    from modules.report import save_report

    processed = process_data(_raw())
    summary = build_summary(processed)
    dd = calculate_drawdowns(processed)
    vd = calculate_volume_dynamics(processed)

    charts = create_all_charts(processed, tmp_path / "charts")
    assert len(charts) == 7  # TOP-7 основных графиков

    report_path = save_report(summary, dd, vd, tmp_path, meta={"period": "тест"})
    assert report_path.exists()
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert len(payload["summary"]) == 5
    assert set(payload["assets"]) == {"BTC", "ETH", "SOL", "BNB", "XRP"}
