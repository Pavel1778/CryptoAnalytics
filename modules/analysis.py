"""Аналитические расчёты на основе Pandas и NumPy.

Показатели по каждому активу:
- доходность за период;
- средняя дневная доходность;
- волатильность (стандартное отклонение дневной доходности);
- максимальная просадка;
- средние и минимальные/максимальные цены;
- оборот торгов в USDT (quote_volume).
"""
import numpy as np
import pandas as pd

SUMMARY_COLUMNS = [
    "coin", "coin_name", "records", "start_date", "end_date",
    "start_price_usd", "latest_price_usd", "change_period_pct",
    "average_daily_return_pct", "volatility_pct",
    "max_price_usd", "min_price_usd", "average_price_usd",
    "max_drawdown_pct",
    "average_quote_volume_usd", "latest_quote_volume_usd", "quote_volume_change_pct",
]


def _half_change(values):
    """Изменение средней второй половины к первой, %."""
    if values is None or len(values) < 2:
        return np.nan
    mid = len(values) // 2
    return _safe_change(float(np.mean(values.iloc[:mid])), float(np.mean(values.iloc[mid:])))


def _safe_change(first, last):
    if first is None or first == 0 or pd.isna(first) or pd.isna(last):
        return np.nan
    return (last / first - 1) * 100


def build_summary(df):
    """Сводная статистика по каждой монете (без смешивания активов)."""
    if df is None or df.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    rows = []
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date")
        prices = group["close"].dropna()
        if prices.empty:
            continue
        returns = group["daily_return_pct"].dropna()
        quote_volumes = group["quote_volume"].dropna()
        start_price, last_price = float(prices.iloc[0]), float(prices.iloc[-1])
        rows.append({
            "coin": coin,
            "coin_name": group["coin_name"].dropna().iloc[0]
                if group["coin_name"].notna().any() else coin,
            "records": int(len(group)),
            "start_date": group["date"].min().date(),
            "end_date": group["date"].max().date(),
            "start_price_usd": start_price,
            "latest_price_usd": last_price,
            "change_period_pct": _safe_change(start_price, last_price),
            "average_daily_return_pct": float(np.mean(returns)) if len(returns) else np.nan,
            "volatility_pct": float(np.std(returns, ddof=1)) if len(returns) > 1 else np.nan,
            "max_price_usd": float(np.max(prices)),
            "min_price_usd": float(np.min(prices)),
            "average_price_usd": float(np.mean(prices)),
            "max_drawdown_pct": float(group["drawdown_pct"].min()),
            "average_quote_volume_usd": float(np.mean(quote_volumes)) if len(quote_volumes) else np.nan,
            "latest_quote_volume_usd": float(quote_volumes.iloc[-1]) if len(quote_volumes) else np.nan,
            # Изменение оборота = средняя второй половины к первой (как в
            # calculate_volume_dynamics), чтобы не было противоречий между разделами.
            "quote_volume_change_pct": _half_change(quote_volumes),
        })
    if not rows:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    return (pd.DataFrame(rows)[SUMMARY_COLUMNS]
            .sort_values("change_period_pct", ascending=False)
            .reset_index(drop=True))


def calculate_drawdowns(df):
    """Максимальная просадка по каждой монете (отрицательное значение, %)."""
    if df is None or df.empty or "drawdown_pct" not in df.columns:
        return pd.DataFrame(columns=["coin", "max_drawdown_pct"])
    return (df.groupby("coin", as_index=False)
              .agg(max_drawdown_pct=("drawdown_pct", "min"))
              .sort_values("max_drawdown_pct")
              .reset_index(drop=True))


def calculate_volume_dynamics(df):
    """Оборот торгов (USDT) по каждой монете: средние половины периода и тренд."""
    if df is None or df.empty or "quote_volume" not in df.columns:
        return pd.DataFrame(columns=["coin", "first_half_avg_usd",
                                     "second_half_avg_usd", "trend_pct"])
    rows = []
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date")
        volumes = group["quote_volume"].dropna()
        if len(volumes) < 2:
            continue
        mid = len(volumes) // 2
        first_avg = float(np.mean(volumes.iloc[:mid]))
        second_avg = float(np.mean(volumes.iloc[mid:]))
        rows.append({
            "coin": coin,
            "first_half_avg_usd": first_avg,
            "second_half_avg_usd": second_avg,
            # Тренд = изменение средней второй половины к первой (согласовано
            # с показанными средними, устойчивее сравнения двух крайних дней).
            "trend_pct": _safe_change(first_avg, second_avg),
        })
    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["coin", "first_half_avg_usd", "second_half_avg_usd", "trend_pct"])


def print_analysis(summary, drawdowns, volume_dynamics):
    """Вывести все расчёты в консоль."""
    print("\n=== СВОДНАЯ СТАТИСТИКА ===")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))
    print("\n=== МАКСИМАЛЬНЫЕ ПРОСАДКИ ===")
    print(drawdowns.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    if volume_dynamics is not None and not volume_dynamics.empty:
        print("\n=== ДИНАМИКА ОБОРОТА ТОРГОВ (USDT) ===")
        print(volume_dynamics.to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
    print("\nИсторические результаты не гарантируют будущую доходность.")


def key_insights(summary):
    """Компактные ключевые выводы: лучший/худший, волатильность, просадка."""
    if summary is None or summary.empty:
        return {}
    def _row(field, mode):
        sub = summary.dropna(subset=[field])
        if sub.empty:
            return None
        idx = sub[field].idxmax() if mode == "max" else sub[field].idxmin()
        return sub.loc[idx]
    best = _row("change_period_pct", "max")
    worst = _row("change_period_pct", "min")
    calm = _row("volatility_pct", "min")
    wild = _row("volatility_pct", "max")
    deep = _row("max_drawdown_pct", "min")
    def fmt(row, field, suffix="%"):
        if row is None:
            return "—"
        return f"{row['coin']} ({row[field]:+.2f}{suffix})" if field == "change_period_pct" \
            else f"{row['coin']} ({row[field]:.2f}{suffix})"
    return {
        "best_return": fmt(best, "change_period_pct"),
        "worst_return": fmt(worst, "change_period_pct"),
        "lowest_volatility": fmt(calm, "volatility_pct"),
        "highest_volatility": fmt(wild, "volatility_pct"),
        "max_drawdown": fmt(deep, "max_drawdown_pct"),
    }
