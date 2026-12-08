"""Аналитические расчёты на основе Pandas и NumPy.

Показатели по каждой серии (источник + монета):
- доходность за период;
- средняя дневная доходность;
- волатильность (стандартное отклонение дневной доходности, ddof=1);
- максимальная просадка;
- минимальная / средняя / максимальная цена;
- оборот торгов (quote_volume, USD).

Отдельно — сравнение цен между источниками (Binance и Bitstamp).
"""
import numpy as np
import pandas as pd

SUMMARY_COLUMNS = [
    "source", "coin", "records", "start_date", "end_date",
    "start_price_usd", "latest_price_usd", "change_period_pct",
    "average_daily_return_pct", "volatility_pct",
    "max_price_usd", "min_price_usd", "average_price_usd",
    "max_drawdown_pct",
    "average_quote_volume_usd", "latest_quote_volume_usd", "quote_volume_change_pct",
]


def _safe_change(first, last):
    if first is None or first == 0 or pd.isna(first) or pd.isna(last):
        return np.nan
    return (last / first - 1) * 100


def _half_change(values):
    if values is None or len(values) < 2:
        return np.nan
    mid = len(values) // 2
    return _safe_change(float(np.mean(values.iloc[:mid])), float(np.mean(values.iloc[mid:])))


def build_summary(df):
    """Сводная статистика по каждой серии (источник + монета)."""
    if df is None or df.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    rows = []
    for (source, coin), group in df.groupby(["source", "coin"]):
        group = group.sort_values("date")
        prices = group["close"].dropna()
        if prices.empty:
            continue
        returns = group["daily_return_pct"].dropna()
        quote_volumes = group["quote_volume"].dropna()
        start_price, last_price = float(prices.iloc[0]), float(prices.iloc[-1])
        rows.append({
            "source": source,
            "coin": coin,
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
            "quote_volume_change_pct": _half_change(quote_volumes),
        })
    if not rows:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    return (pd.DataFrame(rows)[SUMMARY_COLUMNS]
            .sort_values(["coin", "source"]).reset_index(drop=True))


def calculate_drawdowns(df):
    """Максимальная просадка по каждой серии (отрицательное значение, %)."""
    if df is None or df.empty or "drawdown_pct" not in df.columns:
        return pd.DataFrame(columns=["source", "coin", "max_drawdown_pct"])
    return (df.groupby(["source", "coin"], as_index=False)
              .agg(max_drawdown_pct=("drawdown_pct", "min"))
              .sort_values(["coin", "source"]).reset_index(drop=True))


def calculate_volume_dynamics(df):
    """Оборот (USD) по каждой серии: средние половины периода и тренд."""
    if df is None or df.empty or "quote_volume" not in df.columns:
        return pd.DataFrame(columns=["source", "coin", "first_half_avg_usd",
                                     "second_half_avg_usd", "trend_pct"])
    rows = []
    for (source, coin), group in df.groupby(["source", "coin"]):
        volumes = group.sort_values("date")["quote_volume"].dropna()
        if len(volumes) < 2:
            continue
        mid = len(volumes) // 2
        first_avg = float(np.mean(volumes.iloc[:mid]))
        second_avg = float(np.mean(volumes.iloc[mid:]))
        rows.append({"source": source, "coin": coin,
                     "first_half_avg_usd": first_avg,
                     "second_half_avg_usd": second_avg,
                     "trend_pct": _safe_change(first_avg, second_avg)})
    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["source", "coin", "first_half_avg_usd", "second_half_avg_usd", "trend_pct"])


def compare_sources(df):
    """Расхождение цен закрытия между источниками по общим датам, %.

    Показывает, насколько цены Binance и Bitstamp отличаются в один и тот же
    день — это проверка согласованности двух источников.
    """
    cols = ["coin", "common_days", "avg_diff_pct", "max_diff_pct"]
    if df is None or df.empty or "source" not in df.columns:
        return pd.DataFrame(columns=cols)
    sources = sorted(df["source"].unique())
    if len(sources) < 2:
        return pd.DataFrame(columns=cols)
    a, b = sources[0], sources[1]
    rows = []
    for coin in sorted(df["coin"].unique()):
        pa = df[(df["source"] == a) & (df["coin"] == coin)][["date", "close"]]
        pb = df[(df["source"] == b) & (df["coin"] == coin)][["date", "close"]]
        merged = pa.merge(pb, on="date", suffixes=("_a", "_b")).dropna()
        if merged.empty:
            continue
        diff = (merged["close_a"] - merged["close_b"]).abs() / merged["close_b"].replace(0, np.nan) * 100
        rows.append({"coin": coin, "common_days": int(len(merged)),
                     "avg_diff_pct": float(diff.mean()), "max_diff_pct": float(diff.max())})
    return pd.DataFrame(rows)[cols] if rows else pd.DataFrame(columns=cols)


def key_insights(summary):
    """Компактные ключевые выводы по монетам (источник Binance, если он есть)."""
    if summary is None or summary.empty:
        return {}
    base = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary

    def pick(field, mode):
        sub = base.dropna(subset=[field])
        if sub.empty:
            return None
        idx = sub[field].idxmax() if mode == "max" else sub[field].idxmin()
        return sub.loc[idx]

    def fmt(row, field):
        if row is None:
            return "—"
        suffix = "%" if field.endswith("_pct") else ""
        sign = "+" if field == "change_period_pct" else ""
        return f"{row['coin']} ({row[field]:{sign}.2f}{suffix})"

    return {
        "best_return": fmt(pick("change_period_pct", "max"), "change_period_pct"),
        "worst_return": fmt(pick("change_period_pct", "min"), "change_period_pct"),
        "lowest_volatility": fmt(pick("volatility_pct", "min"), "volatility_pct"),
        "highest_volatility": fmt(pick("volatility_pct", "max"), "volatility_pct"),
        "max_drawdown": fmt(pick("max_drawdown_pct", "min"), "max_drawdown_pct"),
    }
