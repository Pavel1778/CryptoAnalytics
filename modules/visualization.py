"""Графики сравнительного анализа (Matplotlib).

Графики строятся по данным Binance. Отдельно строится график расхождения
цен между двумя источниками (Binance и Bitstamp). Все графики — без
брендирования, с подписями осей, единицами измерения и легендами.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from modules import chart_style as cs
from modules.analysis import build_summary, compare_sources

COLORS = cs.COIN_COLORS


def _color(coin):
    return cs.coin_color(coin)


def _save(fig, path):
    return cs.save(fig, path)


def _base(df):
    """Данные Binance (основной источник для графиков)."""
    if "source" in df.columns and "binance" in set(df["source"]):
        return df[df["source"] == "binance"].copy()
    return df.copy()


# 1. Нормированная динамика цен
def plot_normalized_prices(df, path):
    base = _base(df)
    fig, ax = cs.new_figure((11, 6), "Динамика цен (начало периода = 100)",
                            "Относительное изменение цены, база 100")
    for coin in cs.coin_sequence(base["coin"].unique()):
        g = base[base["coin"] == coin].sort_values("date").dropna(subset=["close"])
        if g.empty or not g["close"].iloc[0]:
            continue
        index = g["close"] / g["close"].iloc[0] * 100
        ax.plot(g["date"], index, label=coin, color=_color(coin), linewidth=1.9)
    ax.axhline(100, color=cs.MUTED, linewidth=0.8, linestyle="--", alpha=0.8)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Индекс цены (начало = 100)")
    ax.legend(loc="best", ncol=3)
    return _save(fig, path)


# 2. Доходность за период
def plot_period_return(summary, path):
    data = summary.dropna(subset=["change_period_pct"]).sort_values("change_period_pct")
    fig, ax = cs.new_figure((10, 5.5), "Доходность за период",
                            "Изменение цены с начала периода, %")
    labels = [f"{r.coin}\n({r.source})" if len(set(summary['source'])) > 1 else r.coin
              for r in data.itertuples()]
    colors = [cs.DOWN if v < 0 else cs.UP for v in data["change_period_pct"]]
    bars = ax.bar(labels, data["change_period_pct"], color=colors, width=0.6)
    for b, value in zip(bars, data["change_period_pct"]):
        ax.annotate(f"{value:+.1f}%", (b.get_x() + b.get_width() / 2, value),
                    ha="center", va="bottom" if value >= 0 else "top", fontsize=10, color=cs.TEXT)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.set_xlabel("Актив (источник)")
    ax.set_ylabel("Изменение цены за период, %")
    return _save(fig, path)


# 3. Волатильность
def plot_volatility(summary, path):
    data = summary.dropna(subset=["volatility_pct"]).sort_values("volatility_pct")
    fig, ax = cs.new_figure((10, 5.5), "Волатильность дневной доходности",
                            "Стандартное отклонение дневной доходности (ddof=1)")
    labels = [f"{r.coin}\n({r.source})" if len(set(summary['source'])) > 1 else r.coin
              for r in data.itertuples()]
    ax.bar(labels, data["volatility_pct"], color=[_color(c) for c in data["coin"]], width=0.6)
    for x, value in enumerate(data["volatility_pct"]):
        ax.annotate(f"{value:.2f}%", (x, value), ha="center", va="bottom", fontsize=10, color=cs.TEXT)
    cs.style_axes(ax)
    ax.set_xlabel("Актив (источник)")
    ax.set_ylabel("Волатильность, %")
    return _save(fig, path)


# 4. Оборот торгов (USD)
def plot_trading_volume(df, path):
    base = _base(df)
    fig, ax = cs.new_figure((12, 6), "Динамика торгового оборота (USD)",
                            "Дневной оборот quote_volume, USD")
    for coin in cs.coin_sequence(base["coin"].unique()):
        g = base[base["coin"] == coin].sort_values("date").dropna(subset=["quote_volume"])
        if g.empty:
            continue
        ax.plot(g["date"], g["quote_volume"], label=coin, color=_color(coin), linewidth=1.5)
    cs.money_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Оборот за день, USD")
    ax.legend(loc="best", ncol=3)
    return _save(fig, path)


# 5. Максимальная просадка
def plot_max_drawdown(summary, path):
    data = summary.dropna(subset=["max_drawdown_pct"]).sort_values("max_drawdown_pct")
    fig, ax = cs.new_figure((10, 5.5), "Максимальная просадка за период",
                            "Наибольшее падение от пика, %")
    labels = [f"{r.coin}\n({r.source})" if len(set(summary['source'])) > 1 else r.coin
              for r in data.itertuples()]
    ax.barh(labels, data["max_drawdown_pct"], color=[_color(c) for c in data["coin"]], height=0.6)
    for i, value in enumerate(data["max_drawdown_pct"]):
        ax.annotate(f"{value:.1f}%", (value, i), va="center",
                    ha="right" if value < 0 else "left", fontsize=10, color=cs.TEXT)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Максимальная просадка от пика, %")
    ax.set_ylabel("Актив (источник)")
    return _save(fig, path)


# 6. Риск / доходность
def plot_risk_return(summary, path):
    summ = summary.dropna(subset=["volatility_pct", "change_period_pct"])
    fig, ax = cs.new_figure((10, 6), "Риск и доходность",
                            "Ось X — волатильность, ось Y — доходность за период")
    for _, r in summ.iterrows():
        ax.scatter(r["volatility_pct"], r["change_period_pct"], s=220,
                   color=_color(r["coin"]), edgecolor=cs.TEXT, linewidth=1.0, zorder=3)
        ax.annotate(f"{r['coin']}", (r["volatility_pct"], r["change_period_pct"]),
                    xytext=(8, 6), textcoords="offset points", color=cs.TEXT, fontsize=10)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8, linestyle="--")
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    return _save(fig, path)


# 7. Кривая просадки
def plot_drawdown_curve(df, path):
    base = _base(df)
    fig, ax = cs.new_figure((12, 6), "Кривая просадки во времени",
                            "Отклонение цены от накопленного максимума, %")
    for coin in cs.coin_sequence(base["coin"].unique()):
        g = base[base["coin"] == coin].sort_values("date")
        if g.empty or "drawdown_pct" not in g:
            continue
        ax.plot(g["date"], g["drawdown_pct"], label=coin, color=_color(coin), linewidth=1.4)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    ax.legend(loc="lower left", ncol=3)
    return _save(fig, path)


# 8. Сравнение источников (расхождение цен Binance vs Bitstamp)
def plot_source_comparison(df, path):
    comp = compare_sources(df)
    if comp.empty:
        return None
    fig, ax = cs.new_figure((9, 5.5), "Расхождение цен между источниками",
                            "Средняя и максимальная разница цен по общим датам, %")
    x = np.arange(len(comp))
    w = 0.38
    ax.bar(x - w / 2, comp["avg_diff_pct"], w, color=cs.ACCENT, label="Средняя разница")
    ax.bar(x + w / 2, comp["max_diff_pct"], w, color=cs.UP, label="Максимальная разница")
    for i, (a, m) in enumerate(zip(comp["avg_diff_pct"], comp["max_diff_pct"])):
        ax.annotate(f"{a:.2f}", (i - w / 2, a), ha="center", va="bottom", fontsize=9, color=cs.TEXT)
        ax.annotate(f"{m:.2f}", (i + w / 2, m), ha="center", va="bottom", fontsize=9, color=cs.TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels(comp["coin"])
    cs.pct_axis(ax)
    cs.style_axes(ax)
    ax.set_xlabel("Актив")
    ax.set_ylabel("Расхождение цен, %")
    ax.legend(loc="best")
    return _save(fig, path)


def create_all_charts(df, output_dir):
    """Построить все графики. Вернуть список путей."""
    cs.apply_theme()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary = build_summary(df)
    if summary.empty:
        return []
    paths = [
        plot_normalized_prices(df, out / "price_dynamics.png"),
        plot_period_return(summary, out / "period_return.png"),
        plot_volatility(summary, out / "volatility.png"),
        plot_trading_volume(df, out / "trading_volume.png"),
        plot_max_drawdown(summary, out / "max_drawdown.png"),
        plot_risk_return(summary, out / "risk_return.png"),
        plot_drawdown_curve(df, out / "drawdown_curve.png"),
    ]
    src = plot_source_comparison(df, out / "source_comparison.png")
    if src:
        paths.append(src)
    return paths
