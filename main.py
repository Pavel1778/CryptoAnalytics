"""Автоматический консольный анализ криптовалют.

Запуск: python3 main.py

Программа без вопросов пользователю проверяет источники, обновляет данные,
выполняет очистку и аналитику, строит четыре графика и формирует отчёт.
Все результаты только сохраняются на диск; ничего не открывается автоматически.
"""
from __future__ import annotations

import sys
from pathlib import Path
from time import perf_counter

import pandas as pd

import config
from modules import ui
from modules.data_sources import (check_sources, load_dataset, source_status,
                                  update_dataset)
from modules.pipeline import run_pipeline
from modules.visualization import CHART_FILES

BASE_DIR = Path(__file__).resolve().parent


def _rel(path):
    """Путь относительно каталога проекта."""
    path = Path(path)
    try:
        return str(path.resolve().relative_to(BASE_DIR))
    except ValueError:
        return str(path)


def _path_value(path):
    """Относительный и абсолютный путь в одной строке."""
    path = Path(path)
    return f"{_rel(path)}  |  {path.resolve()}"


def results_paths():
    """Пути ко всем результатам автоматического запуска."""
    charts = config.CHARTS_DIR
    return {
        "dataset": config.DATASET_FILE,
        "raw": {
            "binance": config.RAW_BINANCE_FILE,
            "bitstamp": config.RAW_BITSTAMP_FILE,
        },
        "charts_dir": charts,
        "charts": [charts / name for name in CHART_FILES],
        "report": config.RESULTS_DIR / "report.txt",
        "summary": config.RESULTS_DIR / "summary.csv",
    }


def _source_rows(availability, data, failures):
    """Таблица состояния источников: статус, записи, фактическая последняя дата."""
    status = source_status(data)
    failed_sources = {src for src, _coin, _error in failures}
    rows = []
    for src in ("binance", "bitstamp"):
        label = config.SOURCE_LABELS.get(src, src)
        stats = status.get(src, {"rows": 0, "coins": 0})
        source_data = data[data["source"] == src] if "source" in data.columns else data.iloc[0:0]
        last = source_data["date"].max() if not source_data.empty else pd.NaT
        last_str = last.date().isoformat() if pd.notna(last) else "—"
        info = availability.get(src, {"available": False, "error": "не проверен"})
        if info.get("available"):
            state = "обновлён частично" if src in failed_sources else "обновлён"
        elif stats["rows"] > 0:
            state = f"недоступен ({info.get('error') or 'ошибка'}); сохранённые данные"
        else:
            state = f"недоступен ({info.get('error') or 'ошибка'}); данных нет"
        rows.append([label, state, str(stats["rows"]), last_str])
    return rows


def _print_final_summary(result, update_res, availability, elapsed):
    data = result.data
    combined = update_res.get("combined_stats", {})
    previous_rows = update_res.get("previous_rows", 0)
    fetched_rows = update_res.get("fetched_rows", 0)

    ui.info_panel([
        ("Загружено из API", str(fetched_rows)),
        ("Очищено новых записей", str(update_res.get("new_rows", 0))),
        ("Период новых данных", update_res.get("new_stats", {}).get("period", "—")),
        ("Было в локальном датасете", str(previous_rows)),
        ("После объединения и очистки", str(len(data))),
        ("Криптовалют", str(data["coin"].nunique())),
        ("Период итогового датасета", f"{data['date'].min().date()} — {data['date'].max().date()}"),
        ("Удалено записей всего", str(combined.get("removed", 0))),
        ("Из них дубликатов", str(combined.get("duplicates", 0))),
        ("Пропуски", str(combined.get("missing", 0))),
        ("Некорректные типы", str(combined.get("bad_types", 0))),
        ("Нарушения OHLCV", str(combined.get("bad_ohlcv", 0))),
        ("Время выполнения", f"{elapsed:.1f} с"),
    ], title="ИТОГИ АНАЛИЗА", border="green")

    ui.table(
        [("Источник", None), ("Статус", None), ("Записей", None), ("Последняя дата", None)],
        _source_rows(availability, data, update_res.get("failures", [])),
        title="СОСТОЯНИЕ ИСТОЧНИКОВ",
        justify=["l", "l", "r", "l"],
        no_wrap=False)

    insights = result.insights
    ui.kv_summary("КЛЮЧЕВЫЕ ВЫВОДЫ (Binance)", [
        ("Лучшая доходность", insights.get("best_return", "—")),
        ("Худшая доходность", insights.get("worst_return", "—")),
        ("Наименьшая волатильность", insights.get("lowest_volatility", "—")),
        ("Наибольшая волатильность", insights.get("highest_volatility", "—")),
        ("Максимальная просадка", insights.get("max_drawdown", "—")),
    ], border="magenta")
    comparison = result.source_comparison
    if not comparison.empty:
        ui.message(f"Расхождение цен Binance и Bitstamp: "
                   f"среднее {comparison['avg_diff_pct'].mean():.3f} %, "
                   f"максимальное {comparison['max_diff_pct'].max():.3f} % "
                   f"(USDT ≈ USD).")

    paths = results_paths()
    ui.info_panel(
        [("Каталог", _path_value(paths["charts_dir"]))]
        + [(name, _path_value(paths["charts_dir"] / name)) for name in CHART_FILES],
        title="ГРАФИКИ", border="cyan")
    ui.info_panel([
        ("Текстовый отчёт", _path_value(paths["report"])),
        ("Сводная таблица", _path_value(paths["summary"])),
    ], title="ОТЧЁТЫ И ТАБЛИЦЫ", border="cyan")
    ui.info_panel([
        ("Очищенный датасет", _path_value(paths["dataset"])),
        ("Сырые данные Binance", _path_value(paths["raw"]["binance"])),
        ("Сырые данные Bitstamp", _path_value(paths["raw"]["bitstamp"])),
    ], title="ДАННЫЕ", border="cyan")


def run_analysis():
    """Полный автоматический цикл. Возвращает код возврата процесса."""
    started = perf_counter()
    ui.header()

    ui.rule("Проверка источников")
    with ui.spinner("Проверка доступности Binance и Bitstamp..."):
        availability = check_sources()
    available = [src for src, info in availability.items() if info["available"]]
    for src in ("binance", "bitstamp"):
        info = availability.get(src, {"available": False, "error": "не проверен"})
        label = config.SOURCE_LABELS.get(src, src)
        if info["available"]:
            ui.success(f"{label}: доступен")
        else:
            ui.warn(f"{label}: недоступен ({info['error']})")

    ui.rule("Загрузка и объединение данных")
    try:
        with ui.spinner("Загрузка данных и объединение с историей..."):
            update_res = update_dataset(config.COINS, config.HISTORY_DAYS, sources=available)
    except Exception as exc:
        ui.error(f"Ошибка загрузки/объединения данных: {exc}")
        return 1

    for src, coin, error in update_res.get("failures", []):
        ui.warn(f"{config.SOURCE_LABELS.get(src, src)} · {coin}: {error}")
    if not available:
        ui.warn("Оба источника недоступны: используется локальный датасет.")

    data = update_res.get("data")
    if data is None or data.empty:
        data = load_dataset()
    if data is None or data.empty:
        ui.error("Нет доступных данных: источники недоступны, локальный датасет отсутствует.")
        ui.error("Проверьте сеть или файл data/market_data.csv.")
        return 1

    ui.rule("Аналитика, графики и отчёт")
    try:
        with ui.spinner("Расчёт показателей и построение четырёх графиков..."):
            result = run_pipeline(dataset=data)
    except Exception as exc:
        ui.error(f"Ошибка анализа или генерации результатов: {exc}")
        return 1

    if not result.ok:
        ui.error(f"Анализ не выполнен: {result.message}")
        return 1
    if len(result.data) != len(data):
        ui.error(f"Несогласованность датасета: итог {len(result.data)} != "
                 f"объединённый {len(data)} записей.")
        return 1
    if len(result.chart_paths) != len(CHART_FILES):
        ui.error(f"Создано {len(result.chart_paths)} из {len(CHART_FILES)} графиков.")
        return 1

    elapsed = perf_counter() - started
    _print_final_summary(result, update_res, availability, elapsed)
    ui.success("Анализ завершён. Все результаты сохранены.")
    return 0


def main():
    return run_analysis()


if __name__ == "__main__":
    sys.exit(main())
