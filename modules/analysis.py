"""Аналитические расчёты на основе Pandas и NumPy.

Показатели по каждой серии (источник + актив):
начальная/конечная цена, изменение за период (%), абсолютная доходность,
средняя/максимальная/минимальная дневная доходность, стандартное отклонение
доходности, годовая волатильность, максимальная просадка, средний и общий
объём торгов. Отдельно — сравнение цен между источниками.

Валюта котировки различается: Binance — USDT, Bitstamp — USD. Колонка
quote_currency фиксирует это явно; суффикс _usd в именах колонок означает
«в котировочной валюте источника», а не приведение к одному доллару.
"""
import numpy as np
import pandas as pd

SUMMARY_COLUMNS = [
    "source", "quote_currency", "coin", "records", "start_date", "end_date",
    "start_price_usd", "latest_price_usd", "change_period_pct", "absolute_return_usd",
    "average_daily_return_pct", "max_daily_return_pct", "min_daily_return_pct",
    "std_daily_return_pct", "annual_volatility_pct", "max_drawdown_pct",
    "min_price_usd", "max_price_usd", "average_price_usd",
    "average_quote_volume_usd", "total_quote_volume_usd",
]

TRADING_DAYS = 365
QUOTE_CURRENCIES = {"binance": "USDT", "bitstamp": "USD"}


def _safe_change(first, last):
    if first is None or first == 0 or pd.isna(first) or pd.isna(last):
        return np.nan
    return (last / first - 1) * 100


def build_summary(df):
    """Сводная статистика по каждой серии (источник + актив)."""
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
        std_ret = float(np.std(returns, ddof=1)) if len(returns) > 1 else np.nan
        rows.append({
            "source": source,
            "quote_currency": QUOTE_CURRENCIES.get(source, "USD"),
            "coin": coin,
            "records": int(len(group)),
            "start_date": group["date"].min().date(),
            "end_date": group["date"].max().date(),
            "start_price_usd": start_price,
            "latest_price_usd": last_price,
            "change_period_pct": _safe_change(start_price, last_price),
            "absolute_return_usd": last_price - start_price,
            "average_daily_return_pct": float(np.mean(returns)) if len(returns) else np.nan,
            "max_daily_return_pct": float(np.max(returns)) if len(returns) else np.nan,
            "min_daily_return_pct": float(np.min(returns)) if len(returns) else np.nan,
            "std_daily_return_pct": std_ret,
            # Годовая волатильность: std дневной доходности × √365.
            "annual_volatility_pct": std_ret * np.sqrt(TRADING_DAYS) if not pd.isna(std_ret) else np.nan,
            "max_drawdown_pct": float(group["drawdown_pct"].min()),
            "min_price_usd": float(np.min(prices)),
            "max_price_usd": float(np.max(prices)),
            "average_price_usd": float(np.mean(prices)),
            "average_quote_volume_usd": float(np.mean(quote_volumes)) if len(quote_volumes) else np.nan,
            "total_quote_volume_usd": float(np.sum(quote_volumes)) if len(quote_volumes) else np.nan,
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
                     "first_half_avg_usd": first_avg, "second_half_avg_usd": second_avg,
                     "trend_pct": _safe_change(first_avg, second_avg)})
    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["source", "coin", "first_half_avg_usd", "second_half_avg_usd", "trend_pct"])


def compare_sources(df):
    """Расхождение цен закрытия между источниками по общим датам, %.

    Binance котирует в USDT, Bitstamp — в USD. USDT — стейблкоин, близкий к USD,
    поэтому цены сопоставимы без отдельного курса; остаточное отклонение USDT/USD
    входит в расхождение. База — Bitstamp (USD):
    diff = |P_binance − P_bitstamp| / P_bitstamp × 100 %.
    Сравниваются только одинаковые активы и общие даты.
    """
    cols = ["coin", "common_days", "avg_diff_pct", "max_diff_pct"]
    if df is None or df.empty or "source" not in df.columns:
        return pd.DataFrame(columns=cols)
    sources = sorted(df["source"].unique())
    if len(sources) < 2:
        return pd.DataFrame(columns=cols)
    base = "bitstamp" if "bitstamp" in sources else sources[-1]
    other = next(src for src in sources if src != base)
    rows = []
    for coin in sorted(df["coin"].unique()):
        pa = df[(df["source"] == other) & (df["coin"] == coin)][["date", "close"]]
        pb = df[(df["source"] == base) & (df["coin"] == coin)][["date", "close"]]
        merged = pa.merge(pb, on="date", how="inner", suffixes=("_a", "_b")).dropna()
        if merged.empty:
            continue
        diff = ((merged["close_a"] - merged["close_b"]).abs()
                / merged["close_b"].replace(0, np.nan) * 100)
        rows.append({"coin": coin, "common_days": int(len(merged)),
                     "avg_diff_pct": float(diff.mean()), "max_diff_pct": float(diff.max())})
    return pd.DataFrame(rows)[cols] if rows else pd.DataFrame(columns=cols)


def key_insights(summary):
    """Ключевые выводы по монетам (источник Binance, если есть)."""
    if summary is None or summary.empty:
        return {}
    base = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary

    def pick(field, mode):
        sub = base.dropna(subset=[field])
        if sub.empty:
            return None
        idx = sub[field].idxmax() if mode == "max" else sub[field].idxmin()
        return sub.loc[idx]

    def fmt(row, field, sign=False):
        if row is None:
            return "—"
        return f"{row['coin']} ({row[field]:+.2f}%)" if sign else f"{row['coin']} ({row[field]:.2f}%)"

    return {
        "best_return": fmt(pick("change_period_pct", "max"), "change_period_pct", True),
        "worst_return": fmt(pick("change_period_pct", "min"), "change_period_pct", True),
        "lowest_volatility": fmt(pick("annual_volatility_pct", "min"), "annual_volatility_pct"),
        "highest_volatility": fmt(pick("annual_volatility_pct", "max"), "annual_volatility_pct"),
        "max_drawdown": fmt(pick("max_drawdown_pct", "min"), "max_drawdown_pct"),
    }
