from pathlib import Path
from datetime import datetime


def save_report(summary, api_comparison, correlations, drawdowns, output_dir):
    out=Path(output_dir); out.mkdir(parents=True,exist_ok=True); path=out/"report.txt"
    lines=["CRYPTOANALYTICS 2.0 — ИТОГОВЫЙ ОТЧЁТ",f"Дата формирования: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}",
        "","1. СРАВНИТЕЛЬНАЯ СТАТИСТИКА",summary.to_string(index=False,float_format=lambda x:f"{x:,.4f}"),
        "","2. СРАВНЕНИЕ ИСТОЧНИКОВ API",api_comparison.to_string(index=False,float_format=lambda x:f"{x:,.4f}"),
        "","3. КОРРЕЛЯЦИЯ ДНЕВНОЙ ДОХОДНОСТИ",correlations.to_string(float_format=lambda x:f"{x:,.3f}"),
        "","4. МАКСИМАЛЬНЫЕ ПРОСАДКИ",drawdowns.to_string(index=False,float_format=lambda x:f"{x:,.3f}"),
        "","5. ОГРАНИЧЕНИЯ","Показатели описывают только выбранный исторический период.",
        "Расхождения API могут возникать из-за времени обновления, агрегации и торговой пары.",
        "Результаты не являются финансовой рекомендацией или прогнозом.",
        "","6. ИИ-АНАЛИЗ","Ответы двух моделей и результаты их сопоставления сохраняются отдельно в results/ai_history.",
        "Для документирования применения ИИ сохраните два примера запросов/ответов для отчёта по учебному заданию."]
    path.write_text("\n".join(lines),encoding="utf-8"); return path
