"""Аналитические расчёты с использованием Pandas и NumPy."""

import numpy as np
import pandas as pd


def build_summary(data):
    rows = []

    for (coin, source), group in data.groupby(["coin", "source"]):
        group = group.sort_values("date")

        prices = group["close"]
        returns = prices.pct_change().dropna()

        first_price = prices.iloc[0]
        last_price = prices.iloc[-1]

        volatility = (
            returns.std(ddof=1) * 100
            if len(returns) > 1 else 0
        )

        annual_volatility = volatility * np.sqrt(365)

        peak = prices.cummax()
        drawdown = (prices / peak - 1) * 100

        rows.append({
            "coin": coin,
            "source": source,
            "records": len(group),
            "start_date": group["date"].min().date(),
            "end_date": group["date"].max().date(),
            "start_price": first_price,
            "latest_price": last_price,
            "change_pct": (last_price / first_price - 1) * 100,
            "average_daily_return_pct": returns.mean() * 100,
            "volatility_pct": volatility,
            "annual_volatility_pct": annual_volatility,
            "max_drawdown_pct": drawdown.min(),
            "min_price": prices.min(),
            "max_price": prices.max(),
            "average_price": prices.mean(),
            "average_volume": group["quote_volume"].mean(),
            "total_volume": group["quote_volume"].sum()
        })

    return pd.DataFrame(rows).round(4)


def calculate_drawdowns(data):
    frames = []

    for (coin, source), group in data.groupby(["coin", "source"]):
        group = group.sort_values("date").copy()
        peak = group["close"].cummax()

        group["drawdown_pct"] = (
            group["close"] / peak - 1
        ) * 100

        frames.append(
            group[["date", "coin", "source", "drawdown_pct"]]
        )

    return pd.concat(frames, ignore_index=True)


def source_price_difference(data):
    """Расхождение цен Binance и Bitstamp по общим датам.

    Единая метрика для аналитики, CSV и графиков:
      diff = |P_binance - P_bitstamp| / P_bitstamp * 100 %
    База — Bitstamp (USD); USDT (Binance) принят близким к USD.
    """
    rows = []

    for coin, group in data.groupby("coin"):
        prices = group.pivot_table(
            index="date",
            columns="source",
            values="close",
            aggfunc="mean"
        )

        if not {"binance", "bitstamp"}.issubset(prices.columns):
            continue

        common = prices.dropna(subset=["binance", "bitstamp"])
        if common.empty:
            continue

        difference = (
            (common["binance"] - common["bitstamp"]).abs()
            / common["bitstamp"] * 100
        )

        rows.append({
            "coin": coin,
            "common_days": len(common),
            "average_difference_pct": difference.mean(),
            "max_difference_pct": difference.max()
        })

    return pd.DataFrame(rows).round(4)


def key_insights(summary):
    if summary.empty:
        return ["Недостаточно данных для выводов."]

    # Для выводов берём один источник (Binance), чтобы одна и та же монета
    # не попадала в выборку дважды.
    base = summary[summary["source"] == "binance"]
    if base.empty:
        base = summary

    best = base.loc[base["change_pct"].idxmax()]
    worst = base.loc[base["change_pct"].idxmin()]
    safest = base.loc[base["annual_volatility_pct"].idxmin()]

    return [
        f"Наибольшая доходность: {best.coin} ({best.source}), "
        f"{best.change_pct:.2f}%.",
        f"Наименьшая доходность: {worst.coin} ({worst.source}), "
        f"{worst.change_pct:.2f}%.",
        f"Наименьшая годовая волатильность: {safest.coin} "
        f"({safest.source}), {safest.annual_volatility_pct:.2f}%.",
    ]