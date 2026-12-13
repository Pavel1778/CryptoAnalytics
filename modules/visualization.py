"""Построение четырёх основных графиков анализа криптовалют."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

from modules.analysis import source_price_difference

FILES = [
    "drawdown_curves.png",
    "risk_return.png",
    "source_price_diff.png",
    "trading_volume.png",
]

COLORS = {
    "BTC": "#E8890C", "ETH": "#4C6EF5",
    "SOL": "#8B5CF6", "XRP": "#0EA5A5",
    "ADA": "#2563EB", "DOGE": "#CA8A04",
    "LTC": "#7C8A99", "LINK": "#1E40AF",
    "AVAX": "#E11D48", "DOT": "#DB2777",
}
TEXT = "#1F2933"
MUTED = "#5B6B7B"
ACCENT = "#2F6DB5"
UP = "#1E8E5A"


def setup():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": "#DCE3EA",
        "grid.linewidth": 0.7,
    })


def color(coin):
    return COLORS.get(coin, ACCENT)


def new_figure(size, title):
    fig, ax = plt.subplots(figsize=size, constrained_layout=True)
    fig.suptitle(title, fontsize=15, fontweight="bold", color=TEXT)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    return path


def percent(axis, signed=False, decimals=0):
    def fmt(value, _):
        sign = "+" if signed and value > 0 else ""
        return f"{value:{sign}.{decimals}f}%"

    axis.set_major_formatter(mticker.FuncFormatter(fmt))


def binance_only(data):
    if "binance" in set(data["source"]):
        return data[data["source"] == "binance"]
    return data


def plot_drawdown(data, out):
    """Кривые просадки от накопленного максимума (Binance, %)."""
    base = binance_only(data)
    fig, ax = new_figure((12, 6.5), "Кривые просадки активов")

    for coin in sorted(base["coin"].unique()):
        group = base[base["coin"] == coin].sort_values("date")
        drawdown = (group["close"] / group["close"].cummax() - 1) * 100
        ax.plot(group["date"], drawdown, label=coin,
                color=color(coin), linewidth=1.5)

    ax.axhline(0, color=MUTED, linewidth=0.8)
    percent(ax.yaxis, signed=True)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13),
              ncol=10, frameon=False)
    fig.autofmt_xdate()
    return save(fig, out / FILES[0])


def plot_risk_return(summary, out):
    """Риск (годовая волатильность) и доходность за период (Binance, %)."""
    base = binance_only(summary)
    fig, ax = new_figure((10, 6), "Риск и доходность активов")

    for _, row in base.iterrows():
        x, y = row["annual_volatility_pct"], row["change_pct"]
        ax.scatter(x, y, s=170, color=color(row["coin"]),
                   edgecolor=TEXT, linewidth=0.8, zorder=3)
        ax.annotate(row["coin"], (x, y), xytext=(7, 5),
                    textcoords="offset points", fontsize=9)

    ax.axhline(0, color=MUTED, linewidth=0.8, linestyle="--")
    percent(ax.xaxis)
    percent(ax.yaxis, signed=True)
    ax.set_xlabel("Годовая волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    return save(fig, out / FILES[1])


def plot_source_diff(data, out):
    """Расхождение цен Binance и Bitstamp (та же метрика, что в аналитике)."""
    comp = source_price_difference(data)
    if comp.empty:
        return None

    comp = comp.sort_values("average_difference_pct")
    fig, ax = new_figure((11, 6),
                         "Расхождение цен Binance и Bitstamp")

    x = np.arange(len(comp))
    width = 0.38
    ax.bar(x - width / 2, comp["average_difference_pct"], width,
           color=ACCENT, label="Средняя разница")
    ax.bar(x + width / 2, comp["max_difference_pct"], width,
           color=UP, label="Максимальная разница")

    for i, row in enumerate(comp.itertuples()):
        ax.annotate(f"{row.average_difference_pct:.2f}",
                    (i - width / 2, row.average_difference_pct),
                    ha="center", va="bottom", fontsize=8)
        ax.annotate(f"{row.max_difference_pct:.2f}",
                    (i + width / 2, row.max_difference_pct),
                    ha="center", va="bottom", fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(comp["coin"])
    percent(ax.yaxis, decimals=2)
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Расхождение цен, %")
    ax.legend(loc="upper left")
    return save(fig, out / FILES[2])


def plot_volume(data, out):
    """Средний дневной оборот в котировочной валюте (Binance, USDT)."""
    volumes = (
        binance_only(data).groupby("coin")["quote_volume"].mean()
        .sort_values()
    )
    if volumes.empty:
        return None

    fig, ax = new_figure((11, 6), "Средний дневной торговый объём")
    bars = ax.barh(volumes.index, volumes.values,
                   color=[color(c) for c in volumes.index], height=0.65)

    ax.set_xscale("log")
    ax.set_xlim(volumes.min() * 0.6, volumes.max() * 2)
    ax.set_xlabel("Средний торговый объём, USDT")
    ax.set_ylabel("Криптовалюта")

    for bar, value in zip(bars, volumes.values):
        if value >= 1e9:
            label = f"{value / 1e9:.1f}B"
        elif value >= 1e6:
            label = f"{value / 1e6:.0f}M"
        elif value >= 1e3:
            label = f"{value / 1e3:.0f}K"
        else:
            label = f"{value:.0f}"
        ax.annotate(label, (value, bar.get_y() + bar.get_height() / 2),
                    xytext=(5, 0), textcoords="offset points",
                    va="center", fontsize=9)

    return save(fig, out / FILES[3])


def create_charts(data, summary, output_dir):
    """Строит и сохраняет четыре графика, возвращает список путей."""
    setup()
    out = Path(output_dir)
    paths = [
        plot_drawdown(data, out),
        plot_risk_return(summary, out),
        plot_source_diff(data, out),
        plot_volume(data, out),
    ]
    return [p for p in paths if p is not None]
