"""Интеграция: автоматический запуск, конвейер и отсутствие интерактива."""
import importlib
from pathlib import Path

import pandas as pd
import pytest

MODULES = ["config", "main", "modules.data_sources", "modules.processing",
           "modules.analysis", "modules.visualization", "modules.pipeline",
           "modules.report", "modules.ui", "modules.chart_style"]

COINS = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LTC", "LINK", "AVAX", "DOT")


def _df(days=60):
    dates = pd.date_range("2025-01-01", periods=days)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin in COINS:
            for i, d in enumerate(dates):
                p = 100.0 + i + (0.3 if source == "bitstamp" else 0)
                rows.append({"date": d, "source": source, "coin": coin, "open": p,
                             "high": p, "low": p, "close": p, "volume": 100 + i,
                             "quote_volume": p * 1000})
    from modules.processing import process_data
    return process_data(pd.DataFrame(rows))


def _update_result(data):
    return {
        "data": data,
        "previous_rows": 7000,
        "fetched_rows": 7200,
        "combined_rows": len(data),
        "combined_stats": {"removed": 10, "duplicates": 5, "missing": 1,
                           "bad_types": 1, "bad_ohlcv": 3},
        "failures": [],
    }


def _pipeline_result(data, charts=4):
    from modules.pipeline import PipelineResult
    from modules.visualization import CHART_FILES

    return PipelineResult(
        ok=True,
        data=data,
        summary=pd.DataFrame(),
        source_comparison=pd.DataFrame(),
        insights={"best_return": "BTC (+1.00%)", "worst_return": "DOT (-2.00%)",
                  "lowest_volatility": "BTC (10.00%)", "highest_volatility": "DOT (20.00%)",
                  "max_drawdown": "DOT (-30.00%)"},
        chart_paths=[Path("results/charts") / name for name in CHART_FILES[:charts]],
        report_path=Path("results/report.txt"),
        summary_path=Path("results/summary.csv"),
    )


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name):
    assert importlib.import_module(name) is not None


def test_local_dataset_valid():
    from modules.data_sources import load_dataset
    df = load_dataset()
    assert len(df) >= 50
    assert {"binance", "bitstamp"} <= set(df["source"].unique())
    assert df["coin"].nunique() == 10


def test_main_has_no_interactive_input():
    """В основном сценарии не должно быть input(), меню и ожидания Enter."""
    source = Path("main.py").read_text(encoding="utf-8")
    assert "input(" not in source
    assert "MENU" not in source
    assert "menu(" not in source
    assert "Нажмите Enter" not in source


def test_fully_offline_pipeline(tmp_path, monkeypatch):
    """Полный прогон без сети: анализ + 4 графика + отчёт, без галереи."""
    import requests
    def _blocked(*a, **k):
        raise RuntimeError("network used offline")
    monkeypatch.setattr(requests, "get", _blocked)

    from modules.data_sources import load_dataset
    from modules.pipeline import run_pipeline
    from modules.visualization import CHART_FILES

    result = run_pipeline(dataset=load_dataset(),
                          charts_dir=tmp_path / "charts",
                          results_dir=tmp_path)
    assert result.ok
    assert len(result.summary) == 20  # 10 монет × 2 источника
    assert [p.name for p in result.chart_paths] == CHART_FILES
    assert (tmp_path / "report.txt").exists()
    assert (tmp_path / "summary.csv").exists()
    assert not (tmp_path / "chart_gallery").exists()
    assert not (tmp_path / "index.html").exists()
    assert not (tmp_path / "chart_catalog.json").exists()


def test_auto_pipeline_builds_four_charts(tmp_path):
    from modules.pipeline import run_pipeline
    from modules.visualization import CHART_FILES

    result = run_pipeline(dataset=_df(), charts_dir=tmp_path / "charts", results_dir=tmp_path)
    assert result.ok
    assert len(result.chart_paths) == 4
    assert {p.name for p in result.chart_paths} == set(CHART_FILES)
    for path in result.chart_paths:
        assert path.exists() and path.stat().st_size > 3000

    obsolete = {"price_dynamics.png", "price_normalized.png", "period_return.png",
                "daily_returns.png", "returns_distribution.png", "annual_volatility.png",
                "rolling_volatility.png", "max_drawdown.png", "source_price_compare.png",
                "market_metrics_heatmap.png"}
    for name in obsolete:
        assert not (tmp_path / "charts" / name).exists()


def test_pipeline_handles_missing_data(tmp_path):
    from modules.pipeline import run_pipeline
    result = run_pipeline(dataset=pd.DataFrame(), charts_dir=tmp_path, results_dir=tmp_path)
    assert not result.ok
    assert "не найден" in result.message or "пуст" in result.message


def test_pipeline_handles_corrupted_data(tmp_path):
    from modules.pipeline import run_pipeline
    bad = pd.DataFrame({
        "date": ["not-a-date", "also-bad"], "source": ["binance", "binance"],
        "coin": ["BTC", "BTC"], "open": [-1, -1], "high": [-1, -1], "low": [-1, -1],
        "close": [-1, -1], "volume": [-1, -1], "quote_volume": [-1, -1]})
    result = run_pipeline(dataset=bad, charts_dir=tmp_path, results_dir=tmp_path)
    assert not result.ok
    assert "корректных" in result.message


def test_pipeline_falls_back_to_raw_data(tmp_path, monkeypatch):
    """Если очищенного датасета нет, конвейер использует data/raw/ и сообщает об этом."""
    from modules import pipeline

    dates = pd.date_range("2025-01-01", periods=5)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin in ("BTC", "ETH"):
            for i, day in enumerate(dates):
                price = 100.0 + i
                rows.append({"date": day, "source": source, "coin": coin,
                             "open": price, "high": price, "low": price, "close": price,
                             "volume": 10, "quote_volume": price * 10})
    raw = pd.DataFrame(rows)

    monkeypatch.setattr(pipeline, "load_dataset", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(pipeline, "load_raw", lambda *a, **k: raw)
    result = pipeline.run_pipeline(charts_dir=tmp_path / "charts", results_dir=tmp_path)
    assert result.ok
    assert "сырые" in result.message.lower()
    assert len(result.chart_paths) == 4
    assert (tmp_path / "report.txt").exists()


def test_automatic_run_success(monkeypatch):
    import main

    data = _df()
    monkeypatch.setattr(main, "check_sources", lambda *a, **k: {
        "binance": {"available": True, "error": None},
        "bitstamp": {"available": True, "error": None}})
    monkeypatch.setattr(main, "update_dataset", lambda *a, **k: _update_result(data))
    monkeypatch.setattr(main, "run_pipeline", lambda *a, **k: _pipeline_result(data))
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("input() не должен вызываться"))
    messages = []
    original_success = main.ui.success
    monkeypatch.setattr(main.ui, "success",
                        lambda text: (messages.append(text), original_success(text))[1])
    assert main.run_analysis() == 0
    assert any("Анализ завершён" in text for text in messages)


def test_automatic_run_one_source_unavailable(monkeypatch):
    import main

    data = _df()
    calls = {}

    def fake_update(coins, days, sources=None):
        calls["sources"] = sources
        return _update_result(data)

    monkeypatch.setattr(main, "check_sources", lambda *a, **k: {
        "binance": {"available": True, "error": None},
        "bitstamp": {"available": False, "error": "timeout"}})
    monkeypatch.setattr(main, "update_dataset", fake_update)
    monkeypatch.setattr(main, "run_pipeline", lambda *a, **k: _pipeline_result(data))
    warnings = []
    original_warn = main.ui.warn
    monkeypatch.setattr(main.ui, "warn",
                        lambda text: (warnings.append(text), original_warn(text))[1])
    assert main.run_analysis() == 0
    assert calls["sources"] == ["binance"]
    assert any("Bitstamp" in text and "timeout" in text for text in warnings)


def test_automatic_run_both_unavailable_uses_local(monkeypatch):
    import main

    data = _df()
    calls = {}

    def fake_update(coins, days, sources=None):
        calls["sources"] = sources
        return _update_result(data)

    monkeypatch.setattr(main, "check_sources", lambda *a, **k: {
        "binance": {"available": False, "error": "timeout"},
        "bitstamp": {"available": False, "error": "timeout"}})
    monkeypatch.setattr(main, "update_dataset", fake_update)
    monkeypatch.setattr(main, "run_pipeline", lambda *a, **k: _pipeline_result(data))
    warnings = []
    original_warn = main.ui.warn
    monkeypatch.setattr(main.ui, "warn",
                        lambda text: (warnings.append(text), original_warn(text))[1])
    assert main.run_analysis() == 0
    assert calls["sources"] == []
    assert any("Оба источника недоступны" in text for text in warnings)


def test_automatic_run_without_data_returns_nonzero(monkeypatch):
    import main

    monkeypatch.setattr(main, "check_sources", lambda *a, **k: {
        "binance": {"available": False, "error": "timeout"},
        "bitstamp": {"available": False, "error": "timeout"}})
    monkeypatch.setattr(main, "update_dataset", lambda *a, **k: {
        "data": pd.DataFrame(), "failures": [], "previous_rows": 0,
        "fetched_rows": 0, "combined_stats": {}})
    monkeypatch.setattr(main, "load_dataset", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(main, "run_pipeline",
                        lambda *a, **k: pytest.fail("pipeline не должен запускаться"))
    assert main.run_analysis() == 1


def test_automatic_run_incomplete_charts_returns_nonzero(monkeypatch):
    import main

    data = _df()
    monkeypatch.setattr(main, "check_sources", lambda *a, **k: {
        "binance": {"available": True, "error": None},
        "bitstamp": {"available": True, "error": None}})
    monkeypatch.setattr(main, "update_dataset", lambda *a, **k: _update_result(data))
    monkeypatch.setattr(main, "run_pipeline", lambda *a, **k: _pipeline_result(data, charts=3))
    assert main.run_analysis() == 1


def test_results_paths_are_relative_to_project():
    import main
    paths = main.results_paths()
    rel = main._rel(paths["report"])
    assert not rel.startswith("/")
    assert rel == "results/report.txt"
    assert "/home/pavel" not in str(paths)
    assert len(paths["charts"]) == 4


def test_filtering_module_importable():
    assert importlib.import_module("modules.filtering") is not None
