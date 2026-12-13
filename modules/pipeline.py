"""Автоматический офлайн-конвейер обработки данных.

Порядок шагов:
1. загрузка локального датасета (Binance + Bitstamp);
2. проверка структуры и очистка;
3. расчёт производных показателей и аналитики;
4. построение четырёх графиков;
5. формирование текстового отчёта и summary.csv.

Сетевые запросы выполняет модуль data_sources до запуска конвейера;
сам конвейер работает с уже загруженным и объединённым датасетом и не создаёт
HTML-галерей.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from time import perf_counter

import pandas as pd

import config
from modules import filtering
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, compare_sources,
                              key_insights)
from modules.data_sources import load_dataset, load_raw, source_status
from modules.processing import clean_data, process_data, validate_structure
from modules.report import save_report
from modules.visualization import create_all_charts


@dataclass
class PipelineResult:
    ok: bool
    message: str = ""
    data: pd.DataFrame = field(default_factory=pd.DataFrame)
    summary: pd.DataFrame = field(default_factory=pd.DataFrame)
    drawdowns: pd.DataFrame = field(default_factory=pd.DataFrame)
    volume_dynamics: pd.DataFrame = field(default_factory=pd.DataFrame)
    source_comparison: pd.DataFrame = field(default_factory=pd.DataFrame)
    insights: dict = field(default_factory=dict)
    cleaning_stats: dict = field(default_factory=dict)
    chart_paths: list = field(default_factory=list)
    report_path: Path | None = None
    summary_path: Path | None = None
    duration_s: float = 0.0
    generated_at: datetime | None = None


def _report_meta(data, summary):
    status = source_status(data)
    completeness = ", ".join(
        f"{config.SOURCE_LABELS.get(src, src)}: {st['rows']} записей, {st['coins']} монет"
        for src, st in status.items())
    return {
        "period": f"{data['date'].min().date()} — {data['date'].max().date()}",
        "coins": " ".join(sorted(data["coin"].unique())),
        "n_coins": int(data["coin"].nunique()),
        "rows": len(data),
        "completeness": completeness,
        "summary_binance": summary[summary["source"] == "binance"]
        if "binance" in set(summary["source"]) else summary,
    }


def run_pipeline(dataset=None, charts_dir=None, results_dir=None):
    """Выполнить полный офлайн-цикл. Вернуть PipelineResult."""
    started = perf_counter()
    charts_dir = Path(charts_dir or config.CHARTS_DIR)
    results_dir = Path(results_dir or config.RESULTS_DIR)

    source_note = ""
    if dataset is None:
        dataset = load_dataset()
        if dataset is None or dataset.empty:
            raw = load_raw()
            if raw is not None and not raw.empty:
                dataset = raw
                source_note = ("Очищенный датасет отсутствовал: использованы сырые "
                               "данные data/raw/ после проверки и очистки.")

    def failed(message, **kwargs):
        kwargs.setdefault("duration_s", perf_counter() - started)
        return PipelineResult(False, message, **kwargs)

    if dataset is None or dataset.empty:
        return failed("Локальный датасет не найден или пуст (data/market_data.csv).")

    problems = validate_structure(dataset)
    if problems:
        return failed("Структура данных некорректна: " + "; ".join(problems))

    clean, stats = clean_data(dataset)
    if clean.empty:
        return failed("После проверки и очистки не осталось корректных записей.",
                      cleaning_stats=stats)

    # Фильтрация по положительной цене и сортировка по дате — явный этап
    # подготовки данных перед аналитикой.
    prepared = filtering.filter_data(clean, price_min=0.0)
    prepared = filtering.sort_data(prepared, by="date", ascending=True)
    if prepared.empty:
        return failed("После фильтрации не осталось корректных записей.",
                      cleaning_stats=stats)

    processed = process_data(prepared)
    if processed.empty:
        return failed("Не удалось рассчитать производные показатели.",
                      cleaning_stats=stats)

    summary = build_summary(processed)
    if summary.empty:
        return failed("Недостаточно данных для аналитических расчётов.",
                      data=processed, cleaning_stats=stats)

    drawdowns = calculate_drawdowns(processed)
    volume_dynamics = calculate_volume_dynamics(processed)
    source_comparison = compare_sources(processed)
    insights = key_insights(summary)

    chart_paths = create_all_charts(processed, charts_dir)
    report_path = save_report(summary, drawdowns, volume_dynamics, results_dir,
                              source_comparison=source_comparison,
                              meta=_report_meta(processed, summary))

    return PipelineResult(
        ok=True,
        message=source_note or "Обработка завершена.",
        data=processed,
        summary=summary,
        drawdowns=drawdowns,
        volume_dynamics=volume_dynamics,
        source_comparison=source_comparison,
        insights=insights,
        cleaning_stats=stats,
        chart_paths=chart_paths,
        report_path=Path(report_path),
        summary_path=results_dir / "summary.csv",
        duration_s=perf_counter() - started,
        generated_at=datetime.now().astimezone(),
    )
