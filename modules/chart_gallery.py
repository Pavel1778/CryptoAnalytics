"""Галерея аналитических графиков CryptoAnalytics (расширенный набор).

Строит широкий набор визуализаций по реальным данным проекта (Binance, дневные
свечи). Каждая функция возвращает dict-описание графика и сохраняет PNG в
results/chart_gallery/. Модуль используется для сравнения вариантов оформления
и выбора лучших для основного приложения.

Запрещено: корреляция, прогнозирование, торговые сигналы, RSI, SMA.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle, Patch

from modules import chart_style as cs
from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics

CATALOG: list[dict] = []


def _record(fn, title, category, description, path, note=None):
    CATALOG.append({
        "file": Path(path).name,
        "title": title,
        "category": category,
        "description": description,
        "note": note or "",
        "builder": fn,
    })
    return path


def _coins(df):
    return cs.coin_sequence(df["coin"].unique())


# ===========================================================================
# A. Динамика цены
# ===========================================================================
def a1_close_lines(df, out):
    fig, ax = cs.new_figure((11, 6), "Цена закрытия по монетам",
                            "Дневное закрытие, USD (логарифмическая шкала)")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        ax.plot(g["date"], g["close"], color=cs.coin_color(c), lw=1.7, label=c)
    ax.set_yscale("log")
    cs.price_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_ylabel("Цена, USD")
    cs.footer(fig)
    p = cs.save(fig, out / "a1_close_lines.png")
    return _record("a1_close_lines", "Цена закрытия (5 монет)", "Динамика цены",
                   "Логарифмический график дневного закрытия всех монет на одном поле.",
                   p)


def a2_normalized(df, out):
    fig, ax = cs.new_figure((11, 6), "Нормированная динамика (база 100)",
                            "Относительное изменение цены с начала периода")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        idx = g["close"] / g["close"].iloc[0] * 100
        ax.plot(g["date"], idx, color=cs.coin_color(c), lw=1.8, label=c)
        ax.annotate(f"{idx.iloc[-1]:.0f}", (g["date"].iloc[-1], idx.iloc[-1]),
                    color=cs.coin_color(c), fontsize=9, va="center")
    ax.axhline(100, color=cs.MUTED, lw=0.8, ls="--", alpha=0.7)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_ylabel("Индекс (начало = 100)")
    cs.footer(fig)
    p = cs.save(fig, out / "a2_normalized.png")
    return _record("a2_normalized", "Нормированная динамика (100)", "Динамика цены",
                   "Индекс цены, начало периода = 100; подписи конечных значений.",
                   p)


def a3_area(df, out):
    fig, ax = cs.new_figure((11, 6), "Area-график цены (BTC)",
                            "Заливка области под ценой закрытия")
    g = df[df["coin"] == "BTC"].sort_values("date")
    ax.plot(g["date"], g["close"], color=cs.coin_color("BTC"), lw=1.6)
    ax.fill_between(g["date"], g["close"], g["close"].min() * 0.98,
                    color=cs.coin_color("BTC"), alpha=0.22)
    cs.price_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_ylabel("Цена, USD")
    cs.footer(fig)
    p = cs.save(fig, out / "a3_area_btc.png")
    return _record("a3_area", "Area-график (BTC)", "Динамика цены",
                   "Цена с заливкой области — акцент на уровне цены.", p)


def a4_small_multiples(df, out):
    coins = _coins(df)
    fig, axes = plt.subplots(2, 3, figsize=(13, 7))
    fig.suptitle("Small multiples: цена закрытия по каждой монете",
                 fontsize=16, fontweight="bold", color=cs.TEXT)
    axes = axes.flatten()
    for i, c in enumerate(coins):
        ax = axes[i]
        g = df[df["coin"] == c].sort_values("date")
        ax.plot(g["date"], g["close"], color=cs.coin_color(c), lw=1.5)
        ax.set_title(c, color=cs.coin_color(c), fontsize=13, fontweight="bold")
        ax.set_facecolor(cs.PANEL)
        cs.style_axes(ax)
        cs.date_axis(fig, ax)
        ax.tick_params(labelsize=8)
    for j in range(len(coins), len(axes)):
        axes[j].axis("off")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    p = cs.save(fig, out / "a4_small_multiples.png")
    return _record("a4_small_multiples", "Small multiples", "Динамика цены",
                   "Отдельная мини-панель с ценой для каждой монеты.", p)


def a5_candles(df, out):
    """Японские свечи для BTC (данные OHLC доступны)."""
    g = df[df["coin"] == "BTC"].sort_values("date").reset_index(drop=True)
    fig, ax = cs.new_figure((12, 6), "Японские свечи — BTC",
                            "OHLC по дневным свечам")
    up = g["close"] >= g["open"]
    width = 0.6
    for i, row in g.iterrows():
        color = cs.UP if row["close"] >= row["open"] else cs.DOWN
        ax.plot([i, i], [row["low"], row["high"]], color=color, lw=0.8)
        lo, hi = sorted([row["open"], row["close"]])
        ax.add_patch(Rectangle((i - width / 2, lo), width, max(hi - lo, 1e-9),
                               facecolor=color, edgecolor=color, alpha=0.9))
    step = max(1, len(g) // 10)
    ax.set_xticks(range(0, len(g), step))
    ax.set_xticklabels([g["date"].iloc[i].strftime("%m-%d") for i in range(0, len(g), step)])
    cs.price_axis(ax)
    cs.style_axes(ax)
    ax.set_ylabel("Цена, USD")
    cs.footer(fig)
    p = cs.save(fig, out / "a5_candles_btc.png")
    return _record("a5_candles", "Японские свечи (BTC)", "Динамика цены",
                   "OHLC-свечи: тело — open/close, тень — high/low.", p)


def a6_highlow(df, out):
    fig, ax = cs.new_figure((12, 6), "Диапазон High–Low с линией Close (BTC)",
                            "Дневной коридор цен и закрытие")
    g = df[df["coin"] == "BTC"].sort_values("date")
    ax.fill_between(g["date"], g["low"], g["high"], color=cs.coin_color("BTC"), alpha=0.18,
                    label="High–Low")
    ax.plot(g["date"], g["close"], color=cs.TEXT, lw=1.2, label="Close")
    cs.price_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(loc="upper right")
    ax.set_ylabel("Цена, USD")
    cs.footer(fig)
    p = cs.save(fig, out / "a6_highlow_btc.png")
    return _record("a6_highlow", "Диапазон High–Low", "Динамика цены",
                   "Коридор дневных максимумов/минимумов и линия закрытия.", p)


def a7_change_pct_bar(df, out):
    summ = build_summary(df)
    fig, ax = cs.new_figure((10, 5.5), "Изменение цены за период",
                            "Доходность за период, %")
    data = summ.sort_values("change_period_pct")
    colors = [cs.DOWN if v < 0 else cs.UP for v in data["change_period_pct"]]
    bars = ax.bar(data["coin"], data["change_period_pct"], color=colors, width=0.6)
    for b, v in zip(bars, data["change_period_pct"]):
        ax.annotate(f"{v:+.1f}%", (b.get_x() + b.get_width() / 2, v),
                    ha="center", va="bottom" if v >= 0 else "top", color=cs.TEXT, fontsize=10)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.set_ylabel("Изменение, %")
    cs.footer(fig)
    p = cs.save(fig, out / "a7_change_pct.png")
    return _record("a7_change_pct", "Изменение цены за период", "Динамика цены",
                   "Итоговая доходность каждого актива за период.", p)


# ===========================================================================
# B. Доходность
# ===========================================================================
def b1_period_return_bar(df, out):
    return a7_change_pct_bar(df, out) if False else _b1(df, out)


def _b1(df, out):
    summ = build_summary(df)
    fig, ax = cs.new_figure((10, 5.5), "Общая доходность за период",
                            "Столбцы по активам")
    d = summ.sort_values("change_period_pct")
    ax.barh(d["coin"], d["change_period_pct"],
            color=[cs.UP if v >= 0 else cs.DOWN for v in d["change_period_pct"]])
    for i, (c, v) in enumerate(zip(d["coin"], d["change_period_pct"])):
        ax.annotate(f"{v:+.1f}%", (v, i), va="center",
                    ha="left" if v >= 0 else "right", color=cs.TEXT, fontsize=10)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b1_period_return_bar.png")
    return _record("b1_period_return_bar", "Общая доходность (горизонт.)", "Доходность",
                   "Горизонтальные столбцы итоговой доходности.", p)


def b2_cumulative_return(df, out):
    fig, ax = cs.new_figure((11, 6), "Накопленная доходность во времени",
                            "Прирост к началу периода, %")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        cum = (g["close"] / g["close"].iloc[0] - 1) * 100
        ax.plot(g["date"], cum, color=cs.coin_color(c), lw=1.7, label=c)
    ax.axhline(0, color=cs.MUTED, lw=0.8, ls="--")
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_ylabel("Накопленная доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b2_cumulative_return.png")
    return _record("b2_cumulative_return", "Накопленная доходность", "Доходность",
                   "Рост 100 единиц вложений во времени по каждому активу.", p)


def b3_daily_returns(df, out):
    fig, ax = cs.new_figure((12, 6), "Ежедневная доходность (BTC)",
                            "Процентное изменение день к дню")
    g = df[df["coin"] == "BTC"].sort_values("date")
    ax.bar(g["date"], g["daily_return_pct"],
           color=[cs.UP if v >= 0 else cs.DOWN for v in g["daily_return_pct"]], width=0.8)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_ylabel("Дневная доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b3_daily_returns_btc.png")
    return _record("b3_daily_returns", "Ежедневная доходность (BTC)", "Доходность",
                   "Столбцы дневных изменений цены BTC.", p)


def b4_hist_returns(df, out):
    fig, ax = cs.new_figure((11, 6), "Распределение дневной доходности",
                            "Гистограмма по всем активам")
    data = df["daily_return_pct"].dropna()
    ax.hist(data, bins=40, color=cs.ACCENT, alpha=0.8, edgecolor=cs.BG)
    ax.axvline(data.mean(), color=cs.UP, lw=1.5, ls="--",
               label=f"Среднее {data.mean():+.2f}%")
    ax.axvline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax)
    ax.set_xlabel("Дневная доходность, %")
    ax.set_ylabel("Частота")
    ax.legend(loc="upper right")
    cs.footer(fig)
    p = cs.save(fig, out / "b4_hist_returns.png")
    return _record("b4_hist_returns", "Гистограмма доходности", "Доходность",
                   "Форма распределения дневных доходностей (все активы).", p)


def b5_box_returns(df, out):
    fig, ax = cs.new_figure((10, 5.5), "Boxplot дневной доходности",
                            "Разброс доходностей по активам")
    coins = _coins(df)
    data = [df[df["coin"] == c]["daily_return_pct"].dropna().values for c in coins]
    bp = ax.boxplot(data, tick_labels=coins, patch_artist=True, widths=0.55,
                    medianprops=dict(color=cs.BG, lw=1.5),
                    whiskerprops=dict(color=cs.MUTED), capprops=dict(color=cs.MUTED),
                    flierprops=dict(marker="o", markersize=3, markerfacecolor=cs.MUTED,
                                    markeredgecolor="none", alpha=0.5))
    for patch, c in zip(bp["boxes"], coins):
        patch.set_facecolor(cs.coin_color(c)); patch.set_alpha(0.85)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.set_ylabel("Дневная доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b5_box_returns.png")
    return _record("b5_box_returns", "Boxplot доходности", "Доходность",
                   "Квартили и выбросы дневной доходности по каждому активу.", p)


def b6_violin(df, out):
    """Violin без scipy: оценка плотности через гистограмму (KDE-подобная форма)."""
    fig, ax = cs.new_figure((10, 5.5), "Violin-распределение доходности",
                            "Плотность распределения (гистограммная оценка)")
    coins = _coins(df)
    for i, c in enumerate(coins, start=1):
        vals = df[df["coin"] == c]["daily_return_pct"].dropna().values
        if len(vals) < 5:
            continue
        hist, edges = np.histogram(vals, bins=30, density=True)
        centers = (edges[:-1] + edges[1:]) / 2
        hist = hist / hist.max() * 0.4
        ax.fill_betweenx(centers, i - hist, i + hist, color=cs.coin_color(c), alpha=0.55)
        ax.plot(i - hist, centers, color=cs.coin_color(c), lw=0.8)
        ax.plot(i + hist, centers, color=cs.coin_color(c), lw=0.8)
        ax.plot([i, i], [np.percentile(vals, 5), np.percentile(vals, 95)],
                color=cs.BG, lw=1.5)
    ax.set_xticks(range(1, len(coins) + 1)); ax.set_xticklabels(coins)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax, grid_axis="y")
    ax.set_ylabel("Дневная доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b6_violin.png")
    return _record("b6_violin", "Violin-распределение", "Доходность",
                   "Форма распределения доходности (оценка плотности по гистограмме).", p)


def b7_best_worst_days(df, out):
    coins = _coins(df)
    fig, ax = cs.new_figure((11, 6), "Лучший и худший день по монетам",
                            "Максимальный и минимальный дневной прирост, %")
    best = [df[df["coin"] == c]["daily_return_pct"].max() for c in coins]
    worst = [df[df["coin"] == c]["daily_return_pct"].min() for c in coins]
    x = np.arange(len(coins)); w = 0.38
    ax.bar(x - w / 2, best, w, color=cs.UP, label="Лучший день")
    ax.bar(x + w / 2, worst, w, color=cs.DOWN, label="Худший день")
    for i, (b, wr) in enumerate(zip(best, worst)):
        ax.annotate(f"{b:+.1f}", (i - w / 2, b), ha="center", va="bottom", fontsize=8, color=cs.TEXT)
        ax.annotate(f"{wr:+.1f}", (i + w / 2, wr), ha="center", va="top", fontsize=8, color=cs.TEXT)
    ax.set_xticks(x); ax.set_xticklabels(coins)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.legend(loc="upper right")
    ax.set_ylabel("Дневная доходность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "b7_best_worst_days.png")
    return _record("b7_best_worst_days", "Лучший/худший день", "Доходность",
                   "Экстремальные дневные движения каждого актива.", p)


def b8_updown(df, out):
    coins = _coins(df)
    fig, ax = cs.new_figure((10, 5.5), "Дни роста против дней падения",
                            "Количество положительных и отрицательных дней")
    ups = [(df[df["coin"] == c]["daily_return_pct"] > 0).sum() for c in coins]
    downs = [(df[df["coin"] == c]["daily_return_pct"] < 0).sum() for c in coins]
    x = np.arange(len(coins)); w = 0.38
    ax.bar(x - w / 2, ups, w, color=cs.UP, label="Рост")
    ax.bar(x + w / 2, downs, w, color=cs.DOWN, label="Падение")
    ax.set_xticks(x); ax.set_xticklabels(coins)
    cs.style_axes(ax)
    ax.legend(loc="upper right")
    ax.set_ylabel("Число дней")
    cs.footer(fig)
    p = cs.save(fig, out / "b8_updown.png")
    return _record("b8_updown", "Дни роста/падения", "Доходность",
                   "Баланс положительных и отрицательных торговых дней.", p)


# ===========================================================================
# C. Волатильность и риск
# ===========================================================================
def c1_rolling_vol(df, out):
    fig, ax = cs.new_figure((12, 6), "Скользящая волатильность (BTC)",
                            "Стандартное отклонение дневной доходности, окна 7/14/30")
    g = df[df["coin"] == "BTC"].sort_values("date").set_index("date")
    for w, col in [(7, cs.ACCENT), (14, cs.UP), (30, cs.DOWN)]:
        vol = g["daily_return_pct"].rolling(w).std()
        ax.plot(vol.index, vol.values, lw=1.6, color=col, label=f"{w} дн.")
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(loc="upper left", ncol=3)
    ax.set_ylabel("Волатильность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "c1_rolling_vol_btc.png")
    return _record("c1_rolling_vol", "Скользящая волатильность", "Волатильность и риск",
                   "Волатильность BTC на разных окнах — динамика риска.", p)


def c2_vol_compare(df, out):
    summ = build_summary(df).sort_values("volatility_pct")
    fig, ax = cs.new_figure((10, 5.5), "Волатильность по активам",
                            "Стандартное отклонение дневной доходности, %")
    ax.barh(summ["coin"], summ["volatility_pct"],
            color=[cs.coin_color(c) for c in summ["coin"]])
    for i, v in enumerate(summ["volatility_pct"]):
        ax.annotate(f"{v:.2f}%", (v, i), va="center", ha="left", color=cs.TEXT, fontsize=10)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Волатильность, %")
    cs.footer(fig)
    p = cs.save(fig, out / "c2_vol_compare.png")
    return _record("c2_vol_compare", "Сравнение волатильности", "Волатильность и риск",
                   "Волатильность активов по возрастанию.", p)


def c3_drawdown_curve(df, out):
    fig, ax = cs.new_figure((12, 6), "Кривая просадки (все монеты)",
                            "Отклонение от накопленного максимума, %")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        ax.plot(g["date"], g["drawdown_pct"], color=cs.coin_color(c), lw=1.4, label=c)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="lower center", bbox_to_anchor=(0.5, -0.16))
    ax.set_ylabel("Просадка, %")
    cs.footer(fig)
    p = cs.save(fig, out / "c3_drawdown_curve.png")
    return _record("c3_drawdown_curve", "Кривая просадки", "Волатильность и риск",
                   "Просадка от максимума во времени — глубина падений.", p)


def c4_max_drawdown_bar(df, out):
    dd = calculate_drawdowns(df).sort_values("max_drawdown_pct")
    fig, ax = cs.new_figure((10, 5.5), "Максимальная просадка по активам",
                            "Наибольшее падение от пика, %")
    ax.barh(dd["coin"], dd["max_drawdown_pct"], color=[cs.coin_color(c) for c in dd["coin"]])
    for i, v in enumerate(dd["max_drawdown_pct"]):
        ax.annotate(f"{v:.1f}%", (v, i), va="center", ha="right", color=cs.TEXT, fontsize=10)
    cs.pct_axis(ax, axis="x", signed=True)
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Максимальная просадка, %")
    cs.footer(fig)
    p = cs.save(fig, out / "c4_max_drawdown_bar.png")
    return _record("c4_max_drawdown_bar", "Максимальная просадка", "Волатильность и риск",
                   "Сравнение наибольших просадок активов.", p)


def c5_highlow_range(df, out):
    fig, ax = cs.new_figure((11, 6), "Диапазон High–Low, % от Close",
                            "Дневной размах цен относительно закрытия")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        rng = (g["high"] - g["low"]) / g["close"] * 100
        ax.plot(g["date"], rng.rolling(7, min_periods=1).mean(),
                color=cs.coin_color(c), lw=1.5, label=c)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_ylabel("Размах, % (сглажено 7 дн.)")
    cs.footer(fig)
    p = cs.save(fig, out / "c5_highlow_range.png")
    return _record("c5_highlow_range", "Диапазон High–Low, %", "Волатильность и риск",
                   "Внутридневной размах как мера волатильности.", p)


def c6_risk_return(df, out):
    summ = build_summary(df)
    fig, ax = cs.new_figure((10, 6), "Риск и доходность",
                            "Ось X — волатильность, ось Y — доходность за период")
    for _, r in summ.iterrows():
        ax.scatter(r["volatility_pct"], r["change_period_pct"], s=220,
                   color=cs.coin_color(r["coin"]), edgecolor=cs.TEXT, linewidth=1.2, zorder=3)
        ax.annotate(r["coin"], (r["volatility_pct"], r["change_period_pct"]),
                    xytext=(8, 6), textcoords="offset points", color=cs.TEXT, fontsize=11,
                    fontweight="bold")
    ax.axhline(0, color=cs.MUTED, lw=0.8, ls="--")
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Волатильность, %")
    ax.set_ylabel("Доходность за период, %")
    cs.footer(fig)
    p = cs.save(fig, out / "c6_risk_return.png")
    return _record("c6_risk_return", "Риск/доходность", "Волатильность и риск",
                   "Квадрант риск–доходность: выше и левее — лучше.", p)


def c7_vol_dist(df, out):
    fig, ax = cs.new_figure((11, 6), "Распределение дневных колебаний",
                            "Гистограмма абсолютных дневных изменений, %")
    absret = df["daily_return_pct"].abs().dropna()
    ax.hist(absret, bins=40, color=cs.ACCENT, alpha=0.85, edgecolor=cs.BG)
    ax.axvline(absret.mean(), color=cs.DOWN, ls="--", lw=1.5,
               label=f"Среднее |Δ| {absret.mean():.2f}%")
    cs.pct_axis(ax, axis="x")
    cs.style_axes(ax)
    ax.set_xlabel("|Дневное изменение|, %")
    ax.set_ylabel("Частота")
    ax.legend(loc="upper right")
    cs.footer(fig)
    p = cs.save(fig, out / "c7_vol_dist.png")
    return _record("c7_vol_dist", "Распределение колебаний", "Волатильность и риск",
                   "Как часто случаются крупные дневные движения.", p)


# ===========================================================================
# D. Торговая активность
# ===========================================================================
def d1_volume_time(df, out):
    fig, ax = cs.new_figure((12, 6), "Оборот торгов во времени (USDT)",
                            "quote_volume по дням")
    for c in _coins(df):
        g = df[df["coin"] == c].sort_values("date")
        ax.plot(g["date"], g["quote_volume"], color=cs.coin_color(c), lw=1.3, label=c, alpha=0.9)
    cs.money_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.12))
    ax.set_ylabel("Оборот, USDT")
    cs.footer(fig)
    p = cs.save(fig, out / "d1_volume_time.png")
    return _record("d1_volume_time", "Оборот во времени", "Торговая активность",
                   "Дневной оборот в USDT по всем активам.", p)


def d2_avg_volume_bar(df, out):
    summ = build_summary(df).sort_values("average_quote_volume_usd", ascending=True)
    fig, ax = cs.new_figure((10, 5.5), "Средний дневной оборот (USDT)",
                            "Среднее по периоду")
    ax.barh(summ["coin"], summ["average_quote_volume_usd"],
            color=[cs.coin_color(c) for c in summ["coin"]])
    for i, v in enumerate(summ["average_quote_volume_usd"]):
        ax.annotate(cs.fmt_volume_usd(v), (v, i), va="center", ha="left", color=cs.TEXT, fontsize=10)
    cs.money_axis(ax, axis="x")
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Средний оборот, USDT")
    cs.footer(fig)
    p = cs.save(fig, out / "d2_avg_volume_bar.png")
    return _record("d2_avg_volume_bar", "Средний оборот", "Торговая активность",
                   "Сравнение среднего дневного оборота активов.", p)


def d3_volume_share(df, out):
    summ = build_summary(df)
    fig, ax = plt.subplots(figsize=(9, 6))
    fig.suptitle("Доля активов в суммарном обороте", fontsize=16, fontweight="bold", color=cs.TEXT)
    vals = summ["average_quote_volume_usd"].values
    labels = summ["coin"].values
    colors = [cs.coin_color(c) for c in labels]
    wedges, _, autotexts = ax.pie(vals, labels=labels, colors=colors, autopct="%1.1f%%",
                                  startangle=90, textprops=dict(color=cs.TEXT, fontsize=11),
                                  wedgeprops=dict(width=0.42, edgecolor=cs.BG, linewidth=2))
    for t in autotexts:
        t.set_color(cs.BG); t.set_fontweight("bold")
    ax.set_facecolor(cs.BG)
    cs.footer(fig)
    p = cs.save(fig, out / "d3_volume_share.png")
    return _record("d3_volume_share", "Доля в обороте", "Торговая активность",
                   "Вклад каждого актива в общий оборот (donut).", p)


def d4_volume_change(df, out):
    fig, ax = cs.new_figure((12, 6), "Изменение оборота к предыдущему дню (BTC)",
                            "Дневное изменение quote_volume, %")
    g = df[df["coin"] == "BTC"].sort_values("date")
    chg = g["quote_volume"].pct_change() * 100
    ax.bar(g["date"], chg, color=[cs.UP if v >= 0 else cs.DOWN for v in chg.fillna(0)], width=0.8)
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.set_ylabel("Изменение оборота, %")
    cs.footer(fig)
    p = cs.save(fig, out / "d4_volume_change_btc.png")
    return _record("d4_volume_change", "Изменение оборота", "Торговая активность",
                   "Всплески и спады дневного оборота BTC.", p)


def d5_price_volume(df, out):
    """Цена BTC + оборот на второй оси."""
    g = df[df["coin"] == "BTC"].sort_values("date")
    fig, ax = cs.new_figure((12, 6), "Цена и оборот (BTC)",
                            "Совмещение цены и торговой активности")
    ax.plot(g["date"], g["close"], color=cs.coin_color("BTC"), lw=1.8, label="Цена")
    ax.set_ylabel("Цена, USD", color=cs.coin_color("BTC"))
    cs.price_axis(ax)
    ax2 = ax.twinx()
    ax2.bar(g["date"], g["quote_volume"], color=cs.ACCENT, alpha=0.25, width=0.8, label="Оборот")
    ax2.set_ylabel("Оборот, USDT", color=cs.ACCENT)
    cs.money_axis(ax2)
    ax2.tick_params(colors=cs.MUTED)
    for sp in ("top",): ax2.spines[sp].set_visible(False)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(loc="upper left")
    cs.footer(fig)
    p = cs.save(fig, out / "d5_price_volume_btc.png")
    return _record("d5_price_volume", "Цена и оборот", "Торговая активность",
                   "Связь цены и объёма торгов на двух осях (BTC).", p)


def d6_high_volume_days(df, out):
    fig, ax = cs.new_figure((12, 6), "Дни с необычно высоким оборотом (BTC)",
                            "Оборот выше среднего + 1σ выделен")
    g = df[df["coin"] == "BTC"].sort_values("date")
    mean, std = g["quote_volume"].mean(), g["quote_volume"].std()
    normal = g["quote_volume"] <= mean + std
    ax.bar(g["date"], g["quote_volume"], color=cs.ACCENT, alpha=0.35, width=0.8)
    ax.bar(g.loc[~normal, "date"], g.loc[~normal, "quote_volume"],
           color=cs.UP, alpha=0.9, width=0.8)
    ax.axhline(mean + std, color=cs.DOWN, ls="--", lw=1.2, label="Среднее + 1σ")
    cs.money_axis(ax)
    cs.style_axes(ax)
    cs.date_axis(fig, ax)
    ax.legend(loc="upper right")
    ax.set_ylabel("Оборот, USDT")
    cs.footer(fig)
    p = cs.save(fig, out / "d6_high_volume_btc.png")
    return _record("d6_high_volume_days", "Аномальные дни оборота", "Торговая активность",
                   "Выделение дней с оборотом выше среднего на одно σ.", p)


# ===========================================================================
# E. Дополнительная аналитика
# ===========================================================================
def e1_calendar_heatmap(df, out):
    """Календарная тепловая карта дневной доходности BTC по неделям×дням."""
    g = df[df["coin"] == "BTC"].sort_values("date").copy()
    g["week"] = g["date"].dt.isocalendar().week.astype(int)
    g["dow"] = g["date"].dt.day_of_week
    pivot = g.pivot_table(index="dow", columns="week", values="daily_return_pct")
    fig, ax = plt.subplots(figsize=(13, 5))
    fig.suptitle("Календарная тепловая карта доходности (BTC)",
                 fontsize=16, fontweight="bold", color=cs.TEXT)
    vmax = np.nanmax(np.abs(pivot.values))
    im = ax.imshow(pivot.values, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)
    ax.set_yticks(range(7)); ax.set_yticklabels(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"])
    ax.set_xticks(range(pivot.shape[1]))
    ax.set_xticklabels([str(w) for w in pivot.columns], fontsize=8)
    ax.set_xlabel("Неделя года")
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("Доходность, %", color=cs.TEXT)
    cb.ax.yaxis.set_tick_params(color=cs.MUTED)
    cs.footer(fig)
    p = cs.save(fig, out / "e1_calendar_heatmap_btc.png")
    return _record("e1_calendar_heatmap", "Календарная теплокарта (BTC)", "Доп. аналитика",
                   "Дневная доходность по дням недели и неделям года.", p)


def e2_monthly_returns(df, out):
    g = df[df["coin"] == "BTC"].sort_values("date").copy()
    g["month"] = g["date"].dt.to_period("M").astype(str)
    monthly = g.groupby("month")["daily_return_pct"].agg(["sum", "mean", "std"])
    fig, ax = cs.new_figure((10, 5.5), "Доходность по месяцам (BTC)",
                            "Суммарная дневная доходность в месяце, %")
    ax.bar(monthly.index, monthly["sum"],
           color=[cs.UP if v >= 0 else cs.DOWN for v in monthly["sum"]])
    ax.axhline(0, color=cs.MUTED, lw=0.8)
    cs.pct_axis(ax, signed=True)
    cs.style_axes(ax)
    ax.set_ylabel("Доходность за месяц, %")
    ax.set_xlabel("Месяц")
    cs.footer(fig)
    p = cs.save(fig, out / "e2_monthly_returns_btc.png")
    return _record("e2_monthly_returns", "Доходность по месяцам", "Доп. аналитика",
                   "Суммарная доходность BTC в разрезе месяцев.", p)


def e3_range_compare(df, out):
    summ = build_summary(df)
    summ["range_pct"] = (summ["max_price_usd"] / summ["min_price_usd"] - 1) * 100
    summ = summ.sort_values("range_pct")
    fig, ax = cs.new_figure((10, 5.5), "Размах цены за период",
                            "Отношение максимум/минимум, %")
    ax.barh(summ["coin"], summ["range_pct"], color=[cs.coin_color(c) for c in summ["coin"]])
    for i, v in enumerate(summ["range_pct"]):
        ax.annotate(f"{v:.0f}%", (v, i), va="center", ha="left", color=cs.TEXT, fontsize=10)
    cs.pct_axis(ax, axis="x")
    cs.style_axes(ax, grid_axis="x")
    ax.set_xlabel("Размах (max/min − 1), %")
    cs.footer(fig)
    p = cs.save(fig, out / "e3_range_compare.png")
    return _record("e3_range_compare", "Размах цены", "Доп. аналитика",
                   "Насколько сильно цена ходила от минимума к максимуму.", p)


def e4_ranking(df, out):
    summ = build_summary(df).copy()
    summ = summ.set_index("coin")
    metrics = {
        "Доходность": summ["change_period_pct"].rank(ascending=True),
        "Волатильность": summ["volatility_pct"].rank(ascending=False),
        "Просадка": summ["max_drawdown_pct"].rank(ascending=True),
    }
    rank_df = pd.DataFrame(metrics)
    fig, ax = plt.subplots(figsize=(10, 5.5))
    fig.suptitle("Рейтинг активов (1 = лучший)", fontsize=16, fontweight="bold", color=cs.TEXT)
    im = ax.imshow(rank_df.values, cmap="RdYlGn_r", aspect="auto", vmin=1, vmax=5)
    ax.set_xticks(range(rank_df.shape[1])); ax.set_xticklabels(rank_df.columns, color=cs.TEXT)
    ax.set_yticks(range(rank_df.shape[0])); ax.set_yticklabels(rank_df.index, color=cs.TEXT)
    for i in range(rank_df.shape[0]):
        for j in range(rank_df.shape[1]):
            ax.text(j, i, int(rank_df.values[i, j]), ha="center", va="center",
                    color=cs.BG, fontweight="bold", fontsize=13)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01)
    cb.ax.yaxis.set_tick_params(color=cs.MUTED)
    cs.footer(fig)
    p = cs.save(fig, out / "e4_ranking.png")
    return _record("e4_ranking", "Рейтинг активов", "Доп. аналитика",
                   "Сводный рейтинг по доходности, волатильности и просадке.", p)


def e5_price_volume_scatter(df, out):
    """Соотношение цены и объёма (scatter, BTC)."""
    g = df[df["coin"] == "BTC"].sort_values("date")
    fig, ax = cs.new_figure((10, 6), "Цена против оборота (BTC)",
                            "Каждая точка — торговый день")
    sc = ax.scatter(g["close"], g["quote_volume"], c=g["daily_return_pct"],
                    cmap="RdYlGn", vmin=-5, vmax=5, s=40, edgecolor=cs.BG, linewidth=0.5)
    cb = fig.colorbar(sc, ax=ax, fraction=0.03, pad=0.01)
    cb.set_label("Дневная доходность, %", color=cs.TEXT)
    cb.ax.yaxis.set_tick_params(color=cs.MUTED)
    cs.price_axis(ax, axis="x")
    cs.money_axis(ax)
    cs.style_axes(ax, grid_axis="both")
    ax.set_xlabel("Цена, USD")
    ax.set_ylabel("Оборот, USDT")
    cs.footer(fig)
    p = cs.save(fig, out / "e5_price_volume_scatter_btc.png")
    return _record("e5_price_volume_scatter", "Цена vs объём (scatter)", "Доп. аналитика",
                   "Как оборот соотносится с уровнем цены (цвет — доходность).", p)


def e6_returns_heatmap_coins(df, out):
    """Теплокарта дневной доходности: монеты × даты (последние 60 дней)."""
    pivot = df.pivot_table(index="coin", columns="date", values="daily_return_pct")
    pivot = pivot.reindex(cs.coin_sequence(pivot.index))
    pivot = pivot.iloc[:, -60:]
    fig, ax = plt.subplots(figsize=(13, 4.5))
    fig.suptitle("Теплокарта дневной доходности (последние 60 дней)",
                 fontsize=15, fontweight="bold", color=cs.TEXT)
    vmax = np.nanmax(np.abs(pivot.values))
    im = ax.imshow(pivot.values, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)
    ax.set_yticks(range(len(pivot.index))); ax.set_yticklabels(pivot.index, color=cs.TEXT)
    step = max(1, pivot.shape[1] // 10)
    ax.set_xticks(range(0, pivot.shape[1], step))
    ax.set_xticklabels([pivot.columns[i].strftime("%m-%d") for i in range(0, pivot.shape[1], step)],
                       fontsize=8)
    cb = fig.colorbar(im, ax=ax, fraction=0.02, pad=0.01)
    cb.set_label("Доходность, %", color=cs.TEXT)
    cb.ax.yaxis.set_tick_params(color=cs.MUTED)
    cs.footer(fig)
    p = cs.save(fig, out / "e6_returns_heatmap_coins.png")
    return _record("e6_returns_heatmap_coins", "Теплокарта доходности (монеты)", "Доп. аналитика",
                   "Дневная доходность пяти активов в разрезе дат.", p)


# ===========================================================================
# Сборка
# ===========================================================================
BUILDERS = [
    a1_close_lines, a2_normalized, a3_area, a4_small_multiples, a5_candles,
    a6_highlow, a7_change_pct_bar,
    _b1, b2_cumulative_return, b3_daily_returns, b4_hist_returns, b5_box_returns,
    b6_violin, b7_best_worst_days, b8_updown,
    c1_rolling_vol, c2_vol_compare, c3_drawdown_curve, c4_max_drawdown_bar,
    c5_highlow_range, c6_risk_return, c7_vol_dist,
    d1_volume_time, d2_avg_volume_bar, d3_volume_share, d4_volume_change,
    d5_price_volume, d6_high_volume_days,
    e1_calendar_heatmap, e2_monthly_returns, e3_range_compare, e4_ranking,
    e5_price_volume_scatter, e6_returns_heatmap_coins,
]


def build_gallery(df, output_dir):
    """Построить всю галерею. Вернуть каталог (список dict)."""
    cs.apply_theme()
    CATALOG.clear()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for builder in BUILDERS:
        try:
            builder(df, out)
        except Exception as exc:  # не роняем всю галерею из-за одного графика
            print(f"  ! {builder.__name__}: {exc}")
    return list(CATALOG)
