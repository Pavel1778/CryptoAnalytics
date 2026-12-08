"""Графики сравнительного анализа (Matplotlib), 10 активов, 2 источника.

Принципы оформления:
- единая палитра (цвет монеты постоянен во всех графиках);
- источник различается стилем линии (Binance — сплошная, Bitstamp — штриховая);
- где 10 линий нечитаемы, используется разбиение на small multiples;
- constrained_layout и легенды вне области данных исключают наложения;
- без брендирования и водяных знаков.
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


def _coins(df):
    return cs.coin_sequence(df["coin"].unique())


def _grid(n, ncols=5):
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.1 * ncols, 2.4 * nrows + 0.6),
                             constrained_layout=True)
    axes = np.atleast_1d(axes).ravel()
    return fig, axes


def plot_price_small_multiples(df, path):
    coins = _coins(df)
    fig, axes = _grid(len(coins))
    fig.suptitle("Динамика цен по активам (Binance и Bitstamp)", fontsize=15,
                 fontweight="bold", color=cs.TEXT)
    for ax, coin in zip(axes, coins):
        for src in ("binance", "bitstamp"):
            g = df[(df["coin"] == coin) & (df["source"] == src)].sort_values("date")
            if g.empty:
                continue
            st = cs.source_style(src)
            ax.plot(g["date"], g["close"], color=_color(coin), label=src.capitalize(), **st)
        ax.set_title(coin, fontsize=11, fontweight="bold", color=_color(coin))
        cs.style_axes(ax)
        cs.price_axis(ax)
        cs.date_axis(fig, ax)
        ax.tick_params(labelsize=8)
    for ax in axes[len(coins):]:
        ax.axis("off")
    fig.supxlabel("Дата", fontsize=10, color=cs.MUTED)
    fig.supylabel("Цена закрытия, USD", fontsize=10, color=cs.MUTED)
    axes[0].legend(fontsize=8, loc="upper left")
    return _save(fig, path)


def plot_normalized_prices(df, path):
    base = df[df["source"] == "binance"] if "binance" in set(df["source"]) else df
    fig, ax = cs.new_figure((12, 6.5), "Нормированная динамика (начало периода = 100)",
                            "Относительное изменение цены по активам, база 100")
    for coin in _coins(base):
        g = base[base["coin"] == coin].sort_values("date").dropna(subset=["close"])
        if g.empty or not g["close"].iloc[0]:
            continue
        ax.plot(g["date"], g["close"] / g["close"].iloc[0] * 100,
                label=coin, color=_color(coin), linewidth=1.7)
    ax.axhline(100, color=cs.MUTED, linewidth=0.8, linestyle="--", alpha=0.8)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Индекс цены (начало = 100)")
    cs.legend_below(ax, ncol=10)
    return _save(fig, path)


def plot_period_return(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.dropna(subset=["change_period_pct"]).sort_values("change_period_pct")
    fig, ax = cs.new_figure((11, 6), "Доходность за период",
                            "Изменение цены с начала периода, % (Binance)")
    colors = [cs.DOWN if v < 0 else cs.UP for v in data["change_period_pct"]]
    ax.barh(data["coin"], data["change_period_pct"], color=colors, height=0.65)
    for i, v in enumerate(data["change_period_pct"]):
        ax.annotate(f"{v:+.1f}%", (v, i), va="center",
                    ha="left" if v >= 0 else "right", fontsize=9, color=cs.TEXT)
    ax.axvline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Изменение цены за период, %")
    ax.set_ylabel("Актив")
    return _save(fig, path)


def plot_daily_returns(df, path):
    base = df[df["source"] == "binance"] if "binance" in set(df["source"]) else df
    coins = _coins(base)
    fig, axes = _grid(len(coins))
    fig.suptitle("Ежедневная доходность по активам, %", fontsize=15, fontweight="bold", color=cs.TEXT)
    for ax, coin in zip(axes, coins):
        g = base[base["coin"] == coin].sort_values("date")
        vals = g["daily_return_pct"]
        ax.bar(g["date"], vals, color=[cs.UP if v >= 0 else cs.DOWN for v in vals.fillna(0)],
               width=1.0)
        ax.axhline(0, color=cs.MUTED, linewidth=0.6)
        ax.set_title(coin, fontsize=11, fontweight="bold", color=_color(coin))
        cs.style_axes(ax)
        cs.pct_axis(ax, signed=True)
        cs.date_axis(fig, ax)
        ax.tick_params(labelsize=7)
    for ax in axes[len(coins):]:
        ax.axis("off")
    fig.supxlabel("Дата", fontsize=10, color=cs.MUTED)
    fig.supylabel("Дневная доходность, %", fontsize=10, color=cs.MUTED)
    return _save(fig, path)


def plot_returns_distribution(df, path):
    fig, ax = cs.new_figure((11, 5.5), "Распределение дневной доходности",
                            "Гистограмма дневных изменений по всем активам, %")
    data = df["daily_return_pct"].dropna()
    ax.hist(data, bins=60, color=cs.ACCENT, alpha=0.85, edgecolor=cs.BG)
    ax.axvline(0, color=cs.MUTED, linewidth=0.8)
    ax.axvline(data.mean(), color=cs.UP, linestyle="--", linewidth=1.2,
               label=f"Среднее {data.mean():+.2f}%")
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax)
    ax.set_xlabel("Дневная доходность, %")
    ax.set_ylabel("Частота")
    ax.legend(loc="upper right")
    return _save(fig, path)


def plot_annual_volatility(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.dropna(subset=["annual_volatility_pct"]).sort_values("annual_volatility_pct")
    fig, ax = cs.new_figure((11, 6), "Годовая волатильность",
                            "Стандартное отклонение дневной доходности × √365, %")
    ax.barh(data["coin"], data["annual_volatility_pct"],
            color=[_color(c) for c in data["coin"]], height=0.65)
    for i, v in enumerate(data["annual_volatility_pct"]):
        ax.annotate(f"{v:.1f}%", (v, i), va="center", ha="left", fontsize=9, color=cs.TEXT)
    cs.pct_axis(ax, axis="x")
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Годовая волатильность, %")
    ax.set_ylabel("Актив")
    return _save(fig, path)


def plot_rolling_volatility(df, path):
    base = df[df["source"] == "binance"] if "binance" in set(df["source"]) else df
    coins = _coins(base)
    fig, axes = _grid(len(coins))
    fig.suptitle("Скользящая волатильность (окно 30 дней), %",
                 fontsize=15, fontweight="bold", color=cs.TEXT)
    for ax, coin in zip(axes, coins):
        g = base[base["coin"] == coin].sort_values("date").set_index("date")
        vol = g["daily_return_pct"].rolling(30).std()
        ax.plot(vol.index, vol.values, color=_color(coin), linewidth=1.4)
        ax.set_title(coin, fontsize=11, fontweight="bold", color=_color(coin))
        cs.style_axes(ax)
        cs.date_axis(fig, ax)
        ax.tick_params(labelsize=7)
    for ax in axes[len(coins):]:
        ax.axis("off")
    fig.supxlabel("Дата", fontsize=10, color=cs.MUTED)
    fig.supylabel("Скользящая волатильность (30 дней), %", fontsize=10, color=cs.MUTED)
    return _save(fig, path)


def plot_trading_volume(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.dropna(subset=["average_quote_volume_usd"]).sort_values("average_quote_volume_usd")
    fig, ax = cs.new_figure((11, 6), "Средний дневной оборот",
                            "Средний quote_volume, USD (логарифмическая шкала)")
    ax.barh(data["coin"], data["average_quote_volume_usd"],
            color=[_color(c) for c in data["coin"]], height=0.65)
    for i, v in enumerate(data["average_quote_volume_usd"]):
        ax.annotate(cs.fmt_volume_usd(v), (v, i), va="center", ha="left", fontsize=9, color=cs.TEXT)
    ax.set_xscale("log")
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Средний оборот, USD (лог. шкала)")
    ax.set_ylabel("Актив")
    return _save(fig, path)


def plot_max_drawdown(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.dropna(subset=["max_drawdown_pct"]).sort_values("max_drawdown_pct")
    fig, ax = cs.new_figure((11, 6), "Максимальная просадка",
                            "Наибольшее падение от пика за период, %")
    ax.barh(data["coin"], data["max_drawdown_pct"],
            color=[_color(c) for c in data["coin"]], height=0.65)
    for i, v in enumerate(data["max_drawdown_pct"]):
        ax.annotate(f"{v:.1f}%", (v, i), va="center", ha="right", fontsize=9, color=cs.TEXT)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Максимальная просадка, %")
    ax.set_ylabel("Актив")
    return _save(fig, path)


def plot_drawdown_curves(df, path):
    base = df[df["source"] == "binance"] if "binance" in set(df["source"]) else df
    fig, ax = cs.new_figure((12, 6.5), "Кривые просадки",
                            "Отклонение цены от накопленного максимума, %")
    for coin in _coins(base):
        g = base[base["coin"] == coin].sort_values("date")
        ax.plot(g["date"], g["drawdown_pct"], label=coin, color=_color(coin), linewidth=1.3)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_xlabel("Дата")
    ax.set_ylabel("Просадка, %")
    cs.legend_below(ax, ncol=10)
    return _save(fig, path)


def plot_risk_return(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.dropna(subset=["annual_volatility_pct", "change_period_pct"])
    fig, ax = cs.new_figure((10, 6), "Риск и доходность",
                            "Ось X — годовая волатильность, ось Y — доходность за период")
    for _, r in data.iterrows():
        ax.scatter(r["annual_volatility_pct"], r["change_period_pct"], s=160,
                   color=_color(r["coin"]), edgecolor=cs.TEXT, linewidth=0.8, zorder=3)
        ax.annotate(r["coin"], (r["annual_volatility_pct"], r["change_period_pct"]),
                    xytext=(7, 5), textcoords="offset points", fontsize=9, color=cs.TEXT)
    ax.axhline(0, color=cs.MUTED, linewidth=0.8, linestyle="--")
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Годовая волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    return _save(fig, path)


def plot_source_price_compare(df, path):
    coins = _coins(df)
    fig, axes = _grid(len(coins))
    fig.suptitle("Сравнение цен: Binance и Bitstamp", fontsize=15, fontweight="bold", color=cs.TEXT)
    for ax, coin in zip(axes, coins):
        for src in ("binance", "bitstamp"):
            g = df[(df["coin"] == coin) & (df["source"] == src)].sort_values("date")
            if g.empty:
                continue
            st = cs.source_style(src)
            ax.plot(g["date"], g["close"], color=_color(coin), label=src.capitalize(), **st)
        ax.set_title(coin, fontsize=11, fontweight="bold", color=_color(coin))
        cs.style_axes(ax)
        cs.price_axis(ax)
        cs.date_axis(fig, ax)
        ax.tick_params(labelsize=8)
    for ax in axes[len(coins):]:
        ax.axis("off")
    fig.supxlabel("Дата", fontsize=10, color=cs.MUTED)
    fig.supylabel("Цена закрытия, USD", fontsize=10, color=cs.MUTED)
    axes[0].legend(fontsize=8, loc="upper left")
    return _save(fig, path)


def plot_source_price_diff(df, path):
    comp = compare_sources(df)
    if comp.empty:
        return None
    comp = comp.sort_values("avg_diff_pct")
    fig, ax = cs.new_figure((11, 6), "Расхождение цен между источниками",
                            "Средняя и максимальная разница цен по общим датам, %")
    x = np.arange(len(comp))
    w = 0.38
    ax.bar(x - w / 2, comp["avg_diff_pct"], w, color=cs.ACCENT, label="Средняя разница")
    ax.bar(x + w / 2, comp["max_diff_pct"], w, color=cs.UP, label="Максимальная разница")
    for i, (a, m) in enumerate(zip(comp["avg_diff_pct"], comp["max_diff_pct"])):
        ax.annotate(f"{a:.2f}", (i - w / 2, a), ha="center", va="bottom", fontsize=8, color=cs.TEXT)
        ax.annotate(f"{m:.2f}", (i + w / 2, m), ha="center", va="bottom", fontsize=8, color=cs.TEXT)
    ax.set_xticks(x)
    ax.set_xticklabels(comp["coin"])
    cs.pct_axis(ax)
    cs.style_axes(ax)
    ax.set_xlabel("Актив")
    ax.set_ylabel("Расхождение цен, %")
    ax.legend(loc="upper left")
    return _save(fig, path)


def plot_market_metrics_heatmap(summary, path):
    data = summary[summary["source"] == "binance"] if "binance" in set(summary["source"]) else summary
    data = data.set_index("coin")
    cols = ["change_period_pct", "annual_volatility_pct", "max_drawdown_pct"]
    labels = ["Доходность, %", "Годовая волатильность, %", "Макс. просадка, %"]
    matrix = data[cols].reindex(cs.coin_sequence(data.index))
    fig, ax = plt.subplots(figsize=(9, 6), constrained_layout=True)
    fig.suptitle("Сводные рыночные показатели (Binance)", fontsize=15, fontweight="bold", color=cs.TEXT)
    vals = matrix.values.astype(float)
    vmax = np.nanmax(np.abs(vals))
    im = ax.imshow(vals, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_yticks(range(len(matrix.index)))
    ax.set_yticklabels(matrix.index, fontsize=10)
    for i in range(vals.shape[0]):
        for j in range(vals.shape[1]):
            ax.text(j, i, f"{vals[i, j]:.1f}", ha="center", va="center",
                    fontsize=9, color=cs.BG, fontweight="bold")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.yaxis.set_tick_params(color=cs.MUTED)
    cb.set_label("Значение показателя, %", fontsize=10, color=cs.MUTED)
    ax.set_xlabel("Показатель", fontsize=10, color=cs.MUTED)
    ax.set_ylabel("Актив", fontsize=10, color=cs.MUTED)
    return _save(fig, path)


def create_all_charts(df, output_dir):
    """Построить все основные графики. Вернуть список путей."""
    cs.apply_theme()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary = build_summary(df)
    if summary.empty:
        return []
    paths = [
        plot_price_small_multiples(df, out / "price_dynamics.png"),
        plot_normalized_prices(df, out / "price_normalized.png"),
        plot_period_return(summary, out / "period_return.png"),
        plot_daily_returns(df, out / "daily_returns.png"),
        plot_returns_distribution(df, out / "returns_distribution.png"),
        plot_annual_volatility(summary, out / "annual_volatility.png"),
        plot_rolling_volatility(df, out / "rolling_volatility.png"),
        plot_trading_volume(summary, out / "trading_volume.png"),
        plot_max_drawdown(summary, out / "max_drawdown.png"),
        plot_drawdown_curves(df, out / "drawdown_curves.png"),
        plot_risk_return(summary, out / "risk_return.png"),
        plot_source_price_compare(df, out / "source_price_compare.png"),
        plot_source_price_diff(df, out / "source_price_diff.png"),
        plot_market_metrics_heatmap(summary, out / "market_metrics_heatmap.png"),
    ]
    return [p for p in paths if p]
