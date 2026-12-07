"""Формирование итогового текстового отчёта."""
from pathlib import Path
from datetime import datetime


def save_report(summary, api_comparison, correlations, drawdowns, output_dir, volume_dynamics=None):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "report.txt"
    lines = [
        "CRYPTOANALYTICS 2.0 — ИТОГОВЫЙ ОТЧЁТ",
        f"Дата формирования: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}",
        "",
        "1. СРАВНИТЕЛЬНАЯ СТАТИСТИКА",
        summary.to_string(index=False, float_format=lambda x: f"{x:,.4f}"),
        "",
        "2. СРАВНЕНИЕ ИСТОЧНИКОВ ДАННЫХ",
    ]
    if api_comparison is not None and not api_comparison.empty:
        lines.append(api_comparison.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))
    else:
        lines.append("Единственный источник — Binance. Сравнение источников не требуется.")

    lines += [
        "",
        "3. КОРРЕЛЯЦИЯ ДНЕВНОЙ ДОХОДНОСТИ",
        correlations.to_string(float_format=lambda x: f"{x:,.3f}"),
        "",
        "4. МАКСИМАЛЬНЫЕ ПРОСАДКИ",
        drawdowns.to_string(index=False, float_format=lambda x: f"{x:,.3f}"),
    ]
    if volume_dynamics is not None and not volume_dynamics.empty:
        lines += ["", "5. ДИНАМИКА ОБЪЁМОВ",
                  volume_dynamics.to_string(index=False, float_format=lambda x: f"{x:,.4f}")]

    lines += [
        "",
        "6. ОГРАНИЧЕНИЯ",
        "Показатели описывают только выбранный исторический период.",
        "Binance — единственный источник рыночных данных (публичные endpoints без ключа).",
        "RSI рассчитан по формуле Уайлдера и требует не менее 15 наблюдений.",
        "Результаты не являются финансовой рекомендацией или прогнозом.",
        "",
        "7. ИИ-АНАЛИЗ",
        "Две независимые модели OpenRouter получают один набор рассчитанных показателей.",
        "Выводы ИИ являются аналитическими интерпретациями, а не финансовыми рекомендациями.",
        "Ответы моделей сохраняются в results/ai_history/*.json.",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
