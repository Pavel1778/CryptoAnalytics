
"""Основной конвейер аналитической обработки."""

from dataclasses import dataclass
from time import perf_counter

import pandas as pd

from config import DATASET_FILE, RESULTS_DIR, CHARTS_DIR
from modules.processing import (
    load_dataset, clean_data, filter_data, dataset_structure
)
from modules.analysis import (
    build_summary, calculate_drawdowns,
    source_price_difference, key_insights
)
from modules.visualization import create_charts


@dataclass
class AnalysisResult:
    ok: bool
    message: str
    data: object = None
    summary: object = None
    chart_paths: object = None
    duration_s: float = 0
    structure: object = None
    stats: object = None


def run_pipeline():
    started = perf_counter()

    if not DATASET_FILE.exists():
        raise FileNotFoundError(
            f"Датасет не найден: {DATASET_FILE}"
        )

    raw = load_dataset(DATASET_FILE)
    structure = dataset_structure(raw)
    data, stats = clean_data(raw)

    if data.empty:
        raise ValueError("После очистки датасет оказался пустым.")

    # Анализируем данные за последний год.
    latest_date = data["date"].max()
    start_date = latest_date - pd.Timedelta(days=365)

    data = filter_data(
        data,
        start=start_date,
        end=latest_date
    )

    if data.empty:
        raise ValueError("После фильтрации датасет оказался пустым.")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    summary = build_summary(data)
    drawdowns = calculate_drawdowns(data)
    comparison = source_price_difference(data)

    summary.to_csv(
        RESULTS_DIR / "summary.csv", index=False
    )
    comparison.to_csv(
        RESULTS_DIR / "source_comparison.csv", index=False
    )
    drawdowns.to_csv(
        RESULTS_DIR / "drawdowns.csv", index=False
    )

    chart_paths = create_charts(
        data, summary, CHARTS_DIR
    )

    insights = key_insights(summary)

    with open(
        RESULTS_DIR / "report.txt", "w", encoding="utf-8"
    ) as file:
        file.write("CRYPTOANALYTICS — ИТОГОВЫЙ ОТЧЁТ\n")
        file.write("=" * 45 + "\n\n")
        file.write(f"Период: {data.date.min().date()} — ")
        file.write(f"{data.date.max().date()}\n")
        file.write(f"Количество записей: {len(data)}\n")
        file.write(f"Криптовалют: {data.coin.nunique()}\n")
        file.write(f"Источников: {data.source.nunique()}\n\n")
        file.write("СТАТИСТИКА ОЧИСТКИ\n")
        file.write(f"- строк до очистки: {stats['rows_before']}\n")
        file.write(f"- пропусков в ключах: {stats['missing_key']}\n")
        file.write(f"- пропусков в значениях: {stats['missing_other']}\n")
        file.write(f"- удалено дубликатов: {stats['duplicates_removed']}\n")
        file.write(f"- конфликтующих групп: {stats['conflicting_groups']}\n")
        file.write(f"- некорректных значений: {stats['invalid_values']}\n")
        file.write(f"- строк после очистки: {stats['rows_after']}\n\n")
        file.write("ОСНОВНЫЕ ВЫВОДЫ\n")

        for insight in insights:
            file.write(f"- {insight}\n")

        file.write("\nСРАВНЕНИЕ ИСТОЧНИКОВ\n")
        file.write(comparison.to_string(index=False))
        file.write("\n")

    duration = perf_counter() - started

    return AnalysisResult(
        ok=True,
        message="Анализ успешно завершён.",
        data=data,
        summary=summary,
        chart_paths=chart_paths,
        duration_s=duration,
        structure=structure,
        stats=stats
    )
