
"""Профессиональная визуализация сравнительного анализа криптовалют."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd


FILES = [
    "drawdown_curves.png",
    "risk_return.png",
    "source_price_diff.png",
    "trading_volume.png"
]

COLORS = {
    "BTC": "#E8890C", "ETH": "#4C6EF5",
    "SOL": "#8B5CF6", "XRP": "#0EA5A5",
    "ADA": "#2563EB", "DOGE": "#CA8A04",
    "LTC": "#7C8A99", "LINK": "#1E40AF",
    "AVAX": "#E11D48", "DOT": "#DB2777"
}

BG = "#FFFFFF"
PANEL = "#FBFCFD"
GRID = "#DCE3EA"
TEXT = "#1F2933"
MUTED = "#5B6B7B"
ACCENT = "#2F6DB5"
UP = "#1E8E5A"


def setup():
    plt.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": PANEL,
        "savefig.facecolor": BG,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT,
        "axes.titlecolor": TEXT,
        "text.color": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "grid.color": GRID,
        "grid.linewidth": 0.7,
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": True,
        "legend.framealpha": 0.95
    })


def color(coin):
    return COLORS.get(coin, ACCENT)


def figure(size, title, subtitle):
    fig, ax = plt.subplots(figsize=size, constrained_layout=True)
    fig.suptitle(title, fontsize=15, fontweight="bold", color=TEXT)
    ax.set_title(subtitle, fontsize=10, color=MUTED, pad=9)
    ax.grid(True, axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


def percent(axis, signed=False, decimals=0):
    def fmt(value, _):
        if abs(value) < 1e-9:
            return "0%"
        sign = "+" if signed else ""
        return f"{value:{sign}.{decimals}f}%"

    axis.set_major_formatter(mticker.FuncFormatter(fmt))


def base_data(data):
    if "binance" in set(data["source"]):
        return data[data["source"] == "binance"]
    return data


def create_charts(data, summary, output_dir):
    setup()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []

    # 1. Кривые просадки
    base = base_data(data)
    fig, ax = figure(
        (12, 6.5),
        "Кривые просадки активов",
        "Отклонение цены от накопленного максимума, %"
    )

    for coin in sorted(base["coin"].unique()):
        group = base[base["coin"] == coin].sort_values("date")
        peak = group["close"].cummax()
        drawdown = (group["close"] / peak - 1) * 100

        ax.plot(
            group["date"], drawdown,
            label=coin, color=color(coin), linewidth=1.5
        )

    ax.axhline(0, color=MUTED, linewidth=0.8)
    percent(ax.yaxis, signed=True)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    ax.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.13),
        ncol=10, frameon=False
    )
    fig.autofmt_xdate()
    paths.append(save(fig, out / FILES[0]))

    # 2. Соотношение риска и доходности
    base = base_data(summary)
    fig, ax = figure(
        (10, 6),
        "Риск и доходность активов",
        "X — годовая волатильность; Y — изменение цены за период"
    )

    for _, row in base.iterrows():
        x = row["annual_volatility_pct"]
        y = row["change_pct"]

        ax.scatter(
            x, y, s=170, color=color(row["coin"]),
            edgecolor=TEXT, linewidth=0.8, zorder=3
        )
        ax.annotate(
            row["coin"], (x, y),
            xytext=(7, 5), textcoords="offset points",
            fontsize=9, color=TEXT
        )

    ax.axhline(0, color=MUTED, linewidth=0.8, linestyle="--")
    percent(ax.xaxis)
    percent(ax.yaxis, signed=True)
    ax.set_xlabel("Годовая волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    paths.append(save(fig, out / FILES[1]))

    # 3. Сравнение цен Binance и Bitstamp
    rows = []

    for coin, group in data.groupby("coin"):
        pivot = group.pivot_table(
            index="date", columns="source",
            values="close", aggfunc="mean"
        )

        if not {"binance", "bitstamp"}.issubset(pivot.columns):
            continue

        common = pivot.dropna(subset=["binance", "bitstamp"])
        if common.empty:
            continue

        diff = (
            (common["binance"] - common["bitstamp"]).abs()
            / common["bitstamp"].replace(0, np.nan) * 100
        ).dropna()

        if not diff.empty:
            rows.append({
                "coin": coin,
                "average": diff.mean(),
                "maximum": diff.max()
            })

    if rows:
        comp = pd.DataFrame(rows).sort_values("average")
        fig, ax = figure(
            (11, 6),
            "Расхождение цен Binance и Bitstamp",
            "Средняя и максимальная разница на общих датах, %"
        )

        x = np.arange(len(comp))
        width = 0.38

        ax.bar(
            x - width / 2, comp["average"], width,
            color=ACCENT, label="Средняя разница"
        )
        ax.bar(
            x + width / 2, comp["maximum"], width,
            color=UP, label="Максимальная разница"
        )

        for i, row in enumerate(comp.itertuples()):
            ax.annotate(
                f"{row.average:.2f}",
                (i - width / 2, row.average),
                ha="center", va="bottom", fontsize=8
            )
            ax.annotate(
                f"{row.maximum:.2f}",
                (i + width / 2, row.maximum),
                ha="center", va="bottom", fontsize=8
            )

        ax.set_xticks(x)
        ax.set_xticklabels(comp["coin"])
        percent(ax.yaxis, decimals=2)
        ax.set_xlabel("Криптовалюта")
        ax.set_ylabel("Расхождение цен, %")
        ax.legend(loc="upper left")
        paths.append(save(fig, out / FILES[2]))

    # 4. Торговые объёмы
    volumes = (
        base_data(data)
        .groupby("coin")["quote_volume"]
        .mean()
        .sort_values()
    )

    if not volumes.empty:
        fig, ax = figure(
            (11, 6),
            "Средний дневной торговый объём",
            ""
        )

        bars = ax.barh(
            volumes.index,
            volumes.values,
            color=[color(c) for c in volumes.index],
            height=0.65
        )

        ax.set_xscale("log")
        ax.set_xlim(volumes.min() * 0.6, volumes.max() * 2)
        ax.set_xlabel("Средний торговый объём, USDT")
        ax.set_ylabel("Криптовалюта")
        ax.grid(True, axis="x", color=GRID)

        for bar, value in zip(bars, volumes.values):
            if value >= 1e9:
                label = f"{value / 1e9:.1f}B"
            elif value >= 1e6:
                label = f"{value / 1e6:.0f}M"
            elif value >= 1e3:
                label = f"{value / 1e3:.0f}K"
            else:
                label = f"{value:.0f}"

            ax.annotate(
                label,
                (value, bar.get_y() + bar.get_height() / 2),
                xytext=(5, 0), textcoords="offset points",
                va="center", fontsize=9, color=TEXT
            )

        paths.append(save(fig, out / FILES[3]))

    return paths
