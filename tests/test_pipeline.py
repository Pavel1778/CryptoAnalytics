"""Интеграция: автоматический конвейер, сокращённое меню, просмотр результатов."""
import importlib

import pandas as pd
import pytest

MODULES = ["config", "main", "modules.data_sources", "modules.processing",
           "modules.analysis", "modules.visualization", "modules.pipeline",
           "modules.report", "modules.ui", "modules.chart_style"]

COINS = ("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LTC", "LINK", "AVAX", "DOT")


@pytest.fixture(autouse=True)
def _reset_state():
    import main
    main._state["result"] = None
    yield
    main._state["result"] = None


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


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name):
    assert importlib.import_module(name) is not None


def test_local_dataset_valid():
    from modules.data_sources import load_dataset
    df = load_dataset()
    assert len(df) >= 50
    assert {"binance", "bitstamp"} <= set(df["source"].unique())
    assert df["coin"].nunique() == 10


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


def test_filter_view_uses_filtering_module(monkeypatch):
    """Фильтрация и сортировка доступны из просмотра данных."""
    import main

    answers = iter(["BTC", "", "", "", "", "", "close", "desc"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    captured = []
    original = main.ui.table
    monkeypatch.setattr(main.ui, "table",
                        lambda columns, rows, **kw: (captured.append(rows),
                                                     original(columns, rows, **kw))[1])
    ordered = main.filter_view(df=_df())
    assert ordered is not None and not ordered.empty
    assert set(ordered["coin"]) == {"BTC"}
    assert ordered["close"].is_monotonic_decreasing
    assert captured and any(row[0] == "BTC" for row in captured[-1])


def test_filter_view_rejects_unknown_coin(monkeypatch):
    import main

    answers = iter(["NOPE", "", "", "", "", ""])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    assert main.filter_view(df=_df()) is None


def test_menu_has_only_four_actions_and_exit():
    import main
    assert [key for key, _label, _func in main.MENU] == ["1", "2", "3", "4", "0"]
    labels = [label for _key, label, _func in main.MENU]
    assert labels == [
        "Обновить данные (Binance + Bitstamp)",
        "Просмотреть данные",
        "Аналитическая сводка",
        "Просмотреть результаты",
        "Выход",
    ]
    removed = ("Фильтрация", "очистка", "Сравнить криптовалюты", "Сравнить источники",
               "Построить графики", "Сформировать отчёт", "галере")
    joined = " ".join(labels).lower()
    for word in removed:
        assert word.lower() not in joined


def test_menu_runs_pipeline_once_and_does_not_regenerate(tmp_path, monkeypatch):
    """Автозапуск один раз; возврат в меню не пересчитывает материалы."""
    import main
    from modules.pipeline import run_pipeline

    result = run_pipeline(dataset=_df(), charts_dir=tmp_path / "charts", results_dir=tmp_path)
    calls = {"n": 0}

    def fake_pipeline(*args, **kwargs):
        calls["n"] += 1
        return result

    monkeypatch.setattr(main, "run_pipeline", fake_pipeline)
    answers = iter(["2", "", "0", "y"])
    monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    main.menu()
    assert calls["n"] == 1


def test_refresh_triggers_pipeline_once(monkeypatch):
    import main
    calls = {"n": 0}
    monkeypatch.setattr(main, "update_dataset", lambda *a, **k: {
        "saved": True, "failures": [], "raw_paths": {},
        "stats": {"raw_rows": 2, "final_rows": 2}})
    monkeypatch.setattr(main, "_show_cleaning_stats", lambda stats: None)
    monkeypatch.setattr(main, "run_auto_pipeline", lambda: calls.__setitem__("n", calls["n"] + 1))
    main.refresh_data()
    assert calls["n"] == 1


def test_refresh_reports_api_failure(monkeypatch, capsys):
    import main
    monkeypatch.setattr(main, "update_dataset", lambda *a, **k: {
        "saved": False, "failures": [("binance", "BTC", "timeout")], "raw_paths": {}})
    main.refresh_data()
    out = capsys.readouterr().out
    assert "BTC" in out and "timeout" in out


def test_results_view_lists_four_charts_report_and_summary(monkeypatch):
    import main
    from modules.visualization import CHART_FILES

    captured = []
    original = main.ui.table

    def fake_table(columns, rows, **kwargs):
        captured.append(rows)
        return original(columns, rows, **kwargs)

    monkeypatch.setattr(main.ui, "table", fake_table)
    monkeypatch.setattr("builtins.input", lambda *a: "n")
    paths = main.show_results()

    flat = " ".join(str(cell) for rows in captured for row in rows for cell in row)
    for name in CHART_FILES:
        assert name in flat
    assert "report.txt" in flat
    assert "summary.csv" in flat
    assert "market_data.csv" in flat
    assert "binance_raw.csv" in flat
    assert "bitstamp_raw.csv" in flat
    assert "chart_gallery" not in flat

    assert set(paths) == {"dataset", "raw", "charts_dir", "charts", "report", "summary"}
    assert len(paths["charts"]) == 4


def test_results_paths_are_relative_to_project():
    import main
    paths = main.results_paths()
    rel = main._rel(paths["report"])
    assert not rel.startswith("/")
    assert rel == "results/report.txt"
    assert "/home/pavel" not in str(paths)


def test_view_data_shows_structure_and_dtypes(monkeypatch):
    """Пункт 2 показывает структуру и типы данных."""
    import main
    from modules.pipeline import PipelineResult
    from modules.processing import validate_structure

    main._state["result"] = PipelineResult(ok=True, data=_df())

    captured = {}
    original = main.ui.table
    original_kv = main.ui.kv_summary

    def fake_table(columns, rows, **kwargs):
        captured.setdefault("tables", []).append((columns, rows, kwargs.get("title")))
        return original(columns, rows, **kwargs)

    def fake_kv(title, items, **kwargs):
        captured.setdefault("kv", []).append((title, items))
        return original_kv(title, items, **kwargs)

    monkeypatch.setattr(main.ui, "table", fake_table)
    monkeypatch.setattr(main.ui, "kv_summary", fake_kv)
    main.show_data()

    titles = [t for _c, _r, t in captured.get("tables", [])]
    assert "Основные столбцы и типы данных" in titles

    types_table = next(r for _c, r, t in captured["tables"]
                       if t == "Основные столбцы и типы данных")
    dtypes = dict(types_table)
    assert dtypes["close"] == "float64"
    assert "datetime64" in dtypes["date"]

    kv_titles = [t for t, _i in captured.get("kv", [])]
    assert "СТРУКТУРА ДАННЫХ" in kv_titles
    assert validate_structure(_df()) == []


def test_analytics_uses_cached_result(monkeypatch, tmp_path):
    """Пункт 3 не запускает конвейер повторно и показывает выводы."""
    import main
    from modules.pipeline import run_pipeline

    main._state["result"] = run_pipeline(dataset=_df(), charts_dir=tmp_path / "charts",
                                         results_dir=tmp_path)
    monkeypatch.setattr(main, "run_pipeline",
                        lambda *a, **k: pytest.fail("конвейер не должен запускаться"))
    monkeypatch.setattr("builtins.input", lambda *a: "n")
    captured = []
    original = main.ui.table
    monkeypatch.setattr(main.ui, "table",
                        lambda columns, rows, **kw: (captured.append(rows),
                                                     original(columns, rows, **kw))[1])
    main.show_analytics()
    flat = " ".join(str(cell) for rows in captured for row in rows for cell in row)
    assert "BTC" in flat
    assert "Binance" in flat and "Bitstamp" in flat


def test_filtering_module_importable():
    assert importlib.import_module("modules.filtering") is not None
