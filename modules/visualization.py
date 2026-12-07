"""Основные графики CryptoAnalytics в единой профессиональной теме.

Семь ключевых визуализаций (TOP-7 из галереи):
  1. price_dynamics  — нормированная динамика цен (база 100)
  2. period_return   — доходность за период
  3. volatility      — волатильность дневной доходности
  4. trading_volume  — оборот в USDT (quote_volume)
  5. max_drawdown    — максимальная просадка
  6. risk_return     — риск/доходность (волатильность vs доходность)
  7. drawdown_curve  — кривая просадки во времени

Оформление — modules/chart_style.py (тёмная тема, единая палитра и форматтеры).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from modules import chart_style as cs
from modules.analysis import build_summary

# Публичный цвет монеты (для обратной совместимости)
COLORS = cs.COIN_COLORS


def _color(coin):
    return cs.coin_color(coin)


def _save(fig, path):
    return cs.save(fig, path)


# ---------------------------------------------------------------------------
# 1. Нормированная динамика цен
# ---------------------------------------------------------------------------
def plot_normalized_prices(df, path):
    fig, ax = cs.new_figure((11, 6), "Динамика цен криптовалют (начало периода = 100)",
                            "Относительное изменение цены")
    for coin in cs.coin_sequence(df["coin"].unique()):
        group = df[df["coin"] == coin].sort_values("date").dropna(subset=["close"])
        if group.empty or not group["close"].iloc[0]:
            continue
        index = group["close"] / group["close"].iloc[0] * 100
        ax.plot(group["date"], index, label=coin, color=_color(coin), linewidth=1.9)
        ax.annotate(f"{index.iloc[-1]:.0f}",
                    (group["date"].iloc[-1], index.iloc[-1]),
                    color=_color(coin), fontsize=9, va="center", ha="left")
    ax.axhline(100, color=cs.MUTED, linewidth=0.8, linestyle="--", alpha=0.7)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Индекс цены (начало = 100)")
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.11))
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 2. Доходность за период
# ---------------------------------------------------------------------------
def plot_period_return(summary, path):
    data = summary.dropna(subset=["change_period_pct"]).sort_values("change_period_pct")
    fig, ax = cs.new_figure((10, 5.5), "Доходность криптовалют за период",
                            "Изменение цены с начала периода, %")
    colors = [cs.DOWN if v < 0 else cs.UP for v in data["change_period_pct"]]
    bars = ax.bar(data["coin"], data["change_period_pct"], color=colors, width=0.62)
    for b, value in zip(bars, data["change_period_pct"]):
        ax.annotate(f"{value:+.1f}%", (b.get_x() + b.get_width() / 2, value),
                    ha="center", va="bottom" if value >= 0 else "top",
                    fontsize=10, color=cs.TEXT)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Изменение цены за период, %")
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 3. Волатильность
# ---------------------------------------------------------------------------
def plot_volatility(summary, path):
    data = summary.dropna(subset=["volatility_pct"]).sort_values("volatility_pct")
    fig, ax = cs.new_figure((10, 5.5), "Волатильность дневной доходности",
                            "Стандартное отклонение дневной доходности (ddof=1)")
    ax.bar(data["coin"], data["volatility_pct"],
           color=[_color(c) for c in data["coin"]], width=0.62)
    for x, value in enumerate(data["volatility_pct"]):
        ax.annotate(f"{value:.2f}%", (x, value), ha="center", va="bottom",
                    fontsize=10, color=cs.TEXT)
    cs.style_axes(ax)
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Волатильность, %")
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 4. Оборот торгов (USDT)
# ---------------------------------------------------------------------------
def plot_trading_volume(df, path):
    fig, ax = cs.new_figure((12, 6), "Динамика торгового оборота (USDT)",
                            "Дневной quote_volume в USDT")
    for coin in cs.coin_sequence(df["coin"].unique()):
        group = df[df["coin"] == coin].sort_values("date").dropna(subset=["quote_volume"])
        if group.empty:
            continue
        ax.plot(group["date"], group["quote_volume"], label=coin,
                color=_color(coin), linewidth=1.5, alpha=0.92)
    cs.money_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Оборот за день, USDT")
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.11))
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 5. Максимальная просадка
# ---------------------------------------------------------------------------
def plot_max_drawdown(summary, path):
    data = summary.dropna(subset=["max_drawdown_pct"]).sort_values("max_drawdown_pct")
    fig, ax = cs.new_figure((10, 5.5), "Максимальная просадка за период",
                            "Наибольшее падение от пика, %")
    ax.barh(data["coin"], data["max_drawdown_pct"],
            color=[_color(c) for c in data["coin"]], height=0.62)
    for i, value in enumerate(data["max_drawdown_pct"]):
        ax.annotate(f"{value:.1f}%", (value, i), va="center", ha="right",
                    fontsize=10, color=cs.TEXT)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Максимальная просадка от пика, %")
    ax.set_ylabel("Криптовалюта")
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 6. Риск / доходность
# ---------------------------------------------------------------------------
def plot_risk_return(summary, path):
    summ = summary.dropna(subset=["volatility_pct", "change_period_pct"])
    fig, ax = cs.new_figure((10, 6), "Риск и доходность активов",
                            "Ось X — волатильность, ось Y — доходность за период")
    for _, r in summ.iterrows():
        ax.scatter(r["volatility_pct"], r["change_period_pct"], s=240,
                   color=_color(r["coin"]), edgecolor=cs.TEXT, linewidth=1.2, zorder=3)
        ax.annotate(r["coin"], (r["volatility_pct"], r["change_period_pct"]),
                    xytext=(9, 7), textcoords="offset points",
                    color=cs.TEXT, fontsize=11, fontweight="bold")
    ax.axhline(0, color=cs.MUTED, linewidth=0.8, linestyle="--")
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# 7. Кривая просадки
# ---------------------------------------------------------------------------
def plot_drawdown_curve(df, path):
    fig, ax = cs.new_figure((12, 6), "Кривая просадки во времени",
                            "Отклонение цены от накопленного максимума, %")
    for coin in cs.coin_sequence(df["coin"].unique()):
        group = df[df["coin"] == coin].sort_values("date")
        if "drawdown_pct" not in group or group.empty:
            continue
        ax.plot(group["date"], group["drawdown_pct"], label=coin,
                color=_color(coin), linewidth=1.4)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    ax.legend(ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.16))
    cs.footer(fig)
    return _save(fig, path)


# ---------------------------------------------------------------------------
# Сборка
# ---------------------------------------------------------------------------
def create_all_charts(df, output_dir):
    """Построить все основные графики (7). Вернуть список путей."""
    cs.apply_theme()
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
        plot_risk_return(summary, out / "risk_return.png"),
        plot_drawdown_curve(df, out / "drawdown_curve.png"),
    ]
