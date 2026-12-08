"""Формирование текстового отчёта (TXT) и таблицы (CSV) по результатам анализа."""
from datetime import datetime
from pathlib import Path


def _table(df, columns):
    cols = [c for c in columns if c in df.columns]
    if df is None or df.empty or not cols:
        return "(нет данных)"
    return df[cols].to_string(index=False, float_format=lambda x: f"{x:,.4f}")


def save_report(summary, drawdowns, volume_dynamics, output_dir, source_comparison=None, meta=None):
    """Сохранить report.txt и summary.csv. Вернуть путь к TXT."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    meta = meta or {}
    now = datetime.now().astimezone()

    summary.to_csv(out / "summary.csv", index=False)

    lines = [
        "ОТЧЁТ: СРАВНИТЕЛЬНЫЙ АНАЛИЗ КРИПТОВАЛЮТ",
        f"Дата формирования: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        "Источники данных: Binance (основной) и Bitstamp (сверка), публичные API без ключа.",
    ]
    if meta.get("period"):
        lines.append(f"Период: {meta['period']}")
    lines += [
        "",
        "1. СРАВНИТЕЛЬНАЯ СТАТИСТИКА (по источникам и активам)",
        _table(summary, ["source", "coin", "start_price_usd", "latest_price_usd",
                         "change_period_pct", "average_daily_return_pct",
                         "volatility_pct", "max_drawdown_pct"]),
        "",
        "2. ЦЕНЫ И ОБОРОТ (USD)",
        _table(summary, ["source", "coin", "min_price_usd", "average_price_usd",
                         "max_price_usd", "average_quote_volume_usd",
                         "latest_quote_volume_usd", "quote_volume_change_pct"]),
        "",
        "3. МАКСИМАЛЬНЫЕ ПРОСАДКИ",
        _table(drawdowns, ["source", "coin", "max_drawdown_pct"]),
        "",
        "4. ДИНАМИКА ОБОРОТА (USD)",
        _table(volume_dynamics, ["source", "coin", "first_half_avg_usd",
                                 "second_half_avg_usd", "trend_pct"]),
        "",
        "5. СВЕРКА ИСТОЧНИКОВ (расхождение цен закрытия по общим датам)",
        _table(source_comparison, ["coin", "common_days", "avg_diff_pct", "max_diff_pct"]),
        "",
        "6. ГРАФИКИ (results/charts/)",
        "price_dynamics.png    — динамика цен (нормализация к 100)",
        "period_return.png     — доходность за период",
        "volatility.png        — волатильность дневной доходности",
        "trading_volume.png    — динамика торгового оборота (USD)",
        "max_drawdown.png      — максимальная просадка",
        "risk_return.png       — риск/доходность",
        "drawdown_curve.png    — кривая просадки",
        "source_comparison.png — расхождение цен между источниками",
        "",
        "7. ОГРАНИЧЕНИЯ",
        "Показатели описывают только выбранный исторический период.",
        "Волатильность — стандартное отклонение дневной доходности (ddof=1).",
        "Результаты не являются финансовой рекомендацией или прогнозом.",
    ]
    path = out / "report.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
