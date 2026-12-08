"""Формирование текстового отчёта (TXT) и сводной таблицы (CSV). Полностью офлайн."""
from datetime import datetime
from pathlib import Path

import config


def _table(df, columns):
    if df is None or df.empty:
        return "(нет данных)"
    cols = [c for c in columns if c in df.columns]
    if not cols:
        return "(нет данных)"
    return df[cols].to_string(index=False, float_format=lambda x: f"{x:,.2f}")


def save_report(summary, drawdowns, volume_dynamics, output_dir,
                source_comparison=None, meta=None):
    """Сохранить report.txt и summary.csv. Вернуть путь к TXT."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    meta = meta or {}
    now = datetime.now().astimezone()

    summary.to_csv(out / "summary.csv", index=False)

    lines = [
        "ОТЧЁТ: СРАВНИТЕЛЬНЫЙ АНАЛИЗ КРИПТОВАЛЮТ",
        f"Дата формирования: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"Период данных: {meta.get('period', '—')}",
        "Источники данных: Binance (USDT) и Bitstamp (USD), публичные API без ключа.",
        f"Активы ({meta.get('n_coins', '—')}): {meta.get('coins', '—')}",
        f"Всего записей в датасете: {meta.get('rows', '—')}",
    ]
    if meta.get("completeness"):
        lines.append("Полнота: " + meta["completeness"])

    lines += [
        "",
        "1. СРАВНИТЕЛЬНАЯ СТАТИСТИКА (Binance, основной источник)",
        _table(meta.get("summary_binance"), [
            "coin", "start_price_usd", "latest_price_usd", "change_period_pct",
            "absolute_return_usd", "average_daily_return_pct",
            "max_daily_return_pct", "min_daily_return_pct",
            "std_daily_return_pct", "annual_volatility_pct", "max_drawdown_pct"]),
        "",
        "2. ЦЕНЫ И ОБОРОТ (USD)",
        _table(meta.get("summary_binance"), [
            "coin", "min_price_usd", "average_price_usd", "max_price_usd",
            "average_quote_volume_usd", "total_quote_volume_usd"]),
        "",
        "3. СРАВНЕНИЕ BINANCE И BITSTAMP (расхождение цен закрытия, %)",
        _table(source_comparison, ["coin", "common_days", "avg_diff_pct", "max_diff_pct"]),
        "",
        "4. ДИНАМИКА ОБОРОТА (USD)",
        _table(volume_dynamics, ["source", "coin", "first_half_avg_usd",
                                 "second_half_avg_usd", "trend_pct"]),
        "",
        "5. ГРАФИКИ (results/charts/)",
    ]
    for name, title in [
        ("price_dynamics.png", "динамика цен по активам (Binance и Bitstamp)"),
        ("price_normalized.png", "нормированная динамика (база 100)"),
        ("period_return.png", "доходность за период"),
        ("daily_returns.png", "ежедневная доходность"),
        ("returns_distribution.png", "распределение дневной доходности"),
        ("annual_volatility.png", "годовая волатильность"),
        ("rolling_volatility.png", "скользящая волатильность (30 дней)"),
        ("trading_volume.png", "средний дневной оборот"),
        ("max_drawdown.png", "максимальная просадка"),
        ("drawdown_curves.png", "кривые просадки"),
        ("risk_return.png", "риск и доходность"),
        ("source_price_compare.png", "сравнение цен источников"),
        ("source_price_diff.png", "расхождение цен источников"),
        ("market_metrics_heatmap.png", "сводные рыночные показатели"),
    ]:
        lines.append(f"  {name:28} — {title}")
    lines.append("  Галерея: results/chart_gallery/index.html")

    lines += [
        "",
        "6. ОГРАНИЧЕНИЯ",
        "Показатели описывают только выбранный исторический период.",
        "Binance котирует в USDT, Bitstamp — в USD; расхождение цен между биржами ожидаемо.",
        "Годовая волатильность = std дневной доходности × √365 (ddof=1).",
        "Результаты не являются финансовой рекомендацией или прогнозом.",
    ]
    path = out / "report.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
