"""Пять основных графиков Matplotlib.

Каждый график имеет заголовок, подписи осей, корректные единицы измерения
и сохраняется в PNG в отдельную директорию.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

from modules.analysis import build_summary

COLORS = {
    "BTC": "#f7931a", "ETH": "#627eea", "SOL": "#14f195",
    "BNB": "#f0b90b", "XRP": "#23292f",
}


def _color(coin):
    return COLORS.get(coin, "#4c72b0")


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_normalized_prices(df, path):
    """1. Динамика цен с нормализацией к 100."""
    fig, ax = plt.subplots(figsize=(11, 6))
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date").dropna(subset=["close"])
        if group.empty or not group["close"].iloc[0]:
            continue
        index = group["close"] / group["close"].iloc[0] * 100
        ax.plot(group["date"], index, label=coin, color=_color(coin), linewidth=1.8)
    ax.set_title("Динамика цен криптовалют (начало периода = 100)")
    ax.set_xlabel("Дата")
    ax.set_ylabel("Индекс цены (начало периода = 100)")
    ax.legend(title="Актив")
    ax.grid(alpha=0.3)
    ax.axhline(100, color="grey", linestyle="--", linewidth=0.8)
    fig.autofmt_xdate()
    return _save(fig, path)


def plot_period_return(summary, path):
    """2. Доходность за период (столбчатая диаграмма)."""
    data = summary.sort_values("change_period_pct")
    colors = ["#d62728" if v < 0 else "#2ca02c" for v in data["change_period_pct"]]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(data["coin"], data["change_period_pct"], color=colors)
    for x, value in enumerate(data["change_period_pct"]):
        ax.annotate(f"{value:+.2f}%", (x, value),
                    ha="center", va="bottom" if value >= 0 else "top",
                    fontsize=9)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Доходность криптовалют за период")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Изменение цены за период, %")
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def plot_volatility(summary, path):
    """3. Волатильность дневной доходности."""
    data = summary.dropna(subset=["volatility_pct"]).sort_values("volatility_pct")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(data["coin"], data["volatility_pct"],
           color=[_color(c) for c in data["coin"]])
    for x, value in enumerate(data["volatility_pct"]):
        ax.annotate(f"{value:.2f}%", (x, value), ha="center", va="bottom", fontsize=9)
    ax.set_title("Волатильность дневной доходности")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Стандартное отклонение дневной доходности, %")
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def plot_trading_volume(df, path):
    """4. Динамика торгового оборота в USDT (quote_volume)."""
    fig, ax = plt.subplots(figsize=(11, 6))
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date").dropna(subset=["quote_volume"])
        if group.empty:
            continue
        ax.plot(group["date"], group["quote_volume"], label=coin,
                color=_color(coin), linewidth=1.5)
    ax.set_title("Динамика торгового оборота (объём в USDT)")
    ax.set_xlabel("Дата")
    ax.set_ylabel("Оборот за день, млрд USDT")
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"{v / 1e9:,.1f}"))
    ax.legend(title="Актив")
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    return _save(fig, path)


def plot_max_drawdown(summary, path):
    """5. Максимальная просадка за период."""
    data = summary.dropna(subset=["max_drawdown_pct"]).sort_values("max_drawdown_pct")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(data["coin"], data["max_drawdown_pct"],
           color=[_color(c) for c in data["coin"]])
    for x, value in enumerate(data["max_drawdown_pct"]):
        ax.annotate(f"{value:.2f}%", (x, value), ha="center", va="top", fontsize=9)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Максимальная просадка за период")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Максимальная просадка от пика, %")
    ax.grid(axis="y", alpha=0.3)
    return _save(fig, path)


def create_all_charts(df, output_dir):
    """Построить все пять графиков. Вернуть список путей."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary = build_summary(df)
    if summary.empty:
        return []
    return [
        plot_normalized_prices(df, out / "price_dynamics.png"),
        plot_period_return(summary, out / "period_return.png"),
        plot_volatility(summary, out / "volatility.png"),
        plot_trading_volume(df, out / "trading_volume.png"),
        plot_max_drawdown(summary, out / "max_drawdown.png"),
    ]
