"""Интеграция: импорт модулей и офлайн-прогон."""
import importlib

import pandas as pd
import pytest


MODULES = ["config", "main", "modules.data_sources", "modules.processing",
           "modules.analysis", "modules.visualization", "modules.gallery",
           "modules.report", "modules.ui", "modules.chart_style"]


@pytest.mark.parametrize("name", MODULES)
def test_modules_import(name):
    assert importlib.import_module(name) is not None


def test_local_dataset_valid():
    from modules.data_sources import load_dataset
    df = load_dataset()
    assert len(df) >= 50
    assert {"binance", "bitstamp"} <= set(df["source"].unique())
    assert df["coin"].nunique() == 10


def test_fully_offline(monkeypatch):
    """Полный прогон без сети: анализ + графики + отчёт."""
    import requests
    def _blocked(*a, **k):
        raise RuntimeError("network used offline")
    monkeypatch.setattr(requests, "get", _blocked)
    from modules.data_sources import load_dataset
    from modules.processing import process_data
    from modules.analysis import build_summary
    from modules.visualization import create_all_charts
    import tempfile
    df = process_data(load_dataset())
    s = build_summary(df)
    with tempfile.TemporaryDirectory() as d:
        paths = create_all_charts(df, d)
        assert len(paths) == 14
    assert len(s) == 20  # 10 монет × 2 источника


def test_menu_has_filter_and_cleaning_items():
    import main
    keys = {k for k, _label, _f in main.MENU}
    labels = " ".join(label for _k, label, _f in main.MENU)
    assert "3" in keys and "4" in keys
    assert "Фильтрация и сортировка" in labels
    assert "очистка данных" in labels.lower()


def test_filtering_module_importable():
    import importlib
    assert importlib.import_module("modules.filtering") is not None


def test_view_data_shows_structure_and_dtypes(monkeypatch, capsys):
    """Пункт 2 показывает структуру и типы данных."""
    import main
    from modules.processing import validate_structure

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
    main.show_table()

    titles = [t for _c, _r, t in captured.get("tables", [])]
    assert "Типы данных по столбцам" in titles

    types_table = next(r for _c, r, t in captured["tables"] if t == "Типы данных по столбцам")
    dtypes = dict(types_table)
    assert dtypes["close"] == "float64"
    assert "datetime64" in dtypes["date"]

    kv_titles = [t for t, _i in captured.get("kv", [])]
    assert "СТРУКТУРА ДАННЫХ" in kv_titles

    # validate_structure действительно вызывается и не находит проблем
    from modules.data_sources import load_dataset
    from modules.processing import clean_data, process_data
    clean, _ = clean_data(load_dataset())
    assert validate_structure(process_data(clean)) == []
