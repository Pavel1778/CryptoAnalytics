"""Четыре графика сравнительного анализа (Matplotlib).

Единое оформление: цвет закреплён за монетой, светлая нейтральная тема,
подписи осей, заголовки и легенды на русском языке. Проект строит ровно
четыре графика:
- drawdown_curves.png   — кривые просадки;
- risk_return.png       — соотношение риска и доходности;
- source_price_diff.png — расхождение цен Binance и Bitstamp;
- trading_volume.png    — торговые объёмы.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np

from modules import chart_style as cs
from modules.analysis import build_summary, compare_sources

CHART_FILES = [
    "drawdown_curves.png",
    "risk_return.png",
    "source_price_diff.png",
    "trading_volume.png",
]


def _color(coin):
    return cs.coin_color(coin)


def _save(fig, path):
    return cs.save(fig, path)


def _coins(df):
    return cs.coin_sequence(df["coin"].unique())


def _base_summary(summary):
    """Показатели Binance как основного источника (или единственного доступного)."""
    return summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary


def plot_drawdown_curves(df, path):
    """Кривые просадки: отклонение цены от накопленного максимума."""
    base = df[df["source"] == "binance"] if "binance" in set(df["source"]) else df
    fig, ax = cs.new_figure((12, 6.5), "Кривые просадки активов",
                            "Binance; отклонение цены от накопленного максимума, %\n"
                            "0% — цена достигла нового максимума")
    for coin in _coins(base):
        g = base[base["coin"] == coin].sort_values("date")
        ax.plot(g["date"], g["drawdown_pct"], label=coin, color=_color(coin), linewidth=1.4)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    cs.legend_below(ax, ncol=10)
    return _save(fig, path)


def plot_risk_return(summary, path):
    """Точечная диаграмма: годовая волатильность против доходности за период."""
    data = _base_summary(summary).dropna(subset=["annual_volatility_pct", "change_period_pct"])
    fig, ax = cs.new_figure((10, 6), "Риск и доходность активов",
                            "Binance; X — годовая волатильность, %, Y — доходность за период, %\n"
                            "Левее и выше — ниже риск и выше доходность")
    for _, r in data.iterrows():
        ax.scatter(r["annual_volatility_pct"], r["change_period_pct"], s=170,
                   color=_color(r["coin"]), edgecolor=cs.TEXT, linewidth=0.8, zorder=3)
        ax.annotate(r["coin"], (r["annual_volatility_pct"], r["change_period_pct"]),
                    xytext=(7, 5), textcoords="offset points", fontsize=9, color=cs.TEXT)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8, linestyle="--")
    cs.pct_axis(ax, axis="x")
    cs.pct_axis(ax, axis="y", signed=True)
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Годовая волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    return _save(fig, path)


def plot_source_price_diff(df, path):
    """Средняя и максимальная разница цен Binance и Bitstamp по общим датам."""
    comp = compare_sources(df)
    if comp.empty:
        return None
    comp = comp.sort_values("avg_diff_pct")
    fig, ax = cs.new_figure((11, 6), "Расхождение цен Binance и Bitstamp",
                            "Средняя и максимальная разница цен по общим датам, %\n"
                            "Binance (USDT) и Bitstamp (USD); база — Bitstamp, "
                            "USDT принят близким к USD")
    x = np.arange(len(comp))
    w = 0.38
    ax.bar(x - w / 2, comp["avg_diff_pct"], w, color=cs.ACCENT, label="Средняя разница")
    ax.bar(x + w / 2, comp["max_diff_pct"], w, color=cs.UP, label="Максимальная разница")
    for i, (avg, mx) in enumerate(zip(comp["avg_diff_pct"], comp["max_diff_pct"])):
        ax.annotate(f"{avg:.2f}", (i - w / 2, avg), ha="center", va="bottom",
                    fontsize=8, color=cs.TEXT)
        ax.annotate(f"{mx:.2f}", (i + w / 2, mx), ha="center", va="bottom",
                    fontsize=8, color=cs.TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels(comp["coin"])
    cs.pct_axis(ax, decimals=2)
    cs.style_axes(ax)
    ax.set_xlabel("Актив")
    ax.set_ylabel("Расхождение цен, %")
    ax.legend(loc="upper left")
    fig.supxlabel("Разница = |P Binance − P Bitstamp| / P Bitstamp × 100 %",
                  fontsize=8, color=cs.MUTED)
    return _save(fig, path)


def plot_trading_volume(summary, path):
    """Средний дневной оборот Binance в USDT (логарифмическая шкала)."""
    data = _base_summary(summary).dropna(subset=["average_quote_volume_usd"])
    data = data.sort_values("average_quote_volume_usd")
    fig, ax = cs.new_figure((11, 6), "Средний дневной торговый объём",
                            "Binance; средний quote_volume в USDT (≈ USD), "
                            "логарифмическая шкала")
    ax.barh(data["coin"], data["average_quote_volume_usd"],
            color=[_color(c) for c in data["coin"]], height=0.65)
    for i, v in enumerate(data["average_quote_volume_usd"]):
        ax.annotate(cs.fmt_volume_usd(v), (v, i), va="center", ha="left",
                    fontsize=9, color=cs.TEXT)
    ax.set_xscale("log")
    ax.set_xlim(data["average_quote_volume_usd"].min() * 0.6,
                data["average_quote_volume_usd"].max() * 1.8)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Средний оборот, USDT (лог. шкала)")
    ax.set_ylabel("Актив")
    return _save(fig, path)


def create_all_charts(df, output_dir):
    """Построить четыре графика. Вернуть список путей к созданным файлам."""
    cs.apply_theme()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary = build_summary(df)
    if summary.empty:
        return []
    paths = [
        plot_drawdown_curves(df, out / "drawdown_curves.png"),
        plot_risk_return(summary, out / "risk_return.png"),
        plot_source_price_diff(df, out / "source_price_diff.png"),
        plot_trading_volume(summary, out / "trading_volume.png"),
    ]
    return [p for p in paths if p]
