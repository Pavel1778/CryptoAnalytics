"""Сборка академической презентации CryptoAnalytics 2.0.

Запуск: python3 tools/build_presentation.py
Результат: results/presentation.pptx, results/presentation_assets/*.png

Структура: 7 основных слайдов + 5 слайдов приложения.
Все числовые данные читаются из results/summary.csv,
results/source_comparison.csv и results/drawdowns.csv.
"""

from pathlib import Path
import math

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter, MaxNLocator
from matplotlib.lines import Line2D
from PIL import Image

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.ns import qn
from lxml import etree

BASE = Path(__file__).resolve().parent.parent
RESULTS = BASE / "results"
ASSETS = RESULTS / "presentation_assets"
OUTPUT = RESULTS / "presentation.pptx"
OUTPUT_7 = RESULTS / "presentation_7slides.pptx"

W, H = 13.333, 7.5

# ------------------------------------------------------------------ palette
INK = RGBColor(0x0F, 0x17, 0x2A)
SLATE = RGBColor(0x64, 0x74, 0x8B)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
PAPER = RGBColor(0xF7, 0xF8, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
DARK = RGBColor(0x0B, 0x12, 0x20)
DARK2 = RGBColor(0x11, 0x1A, 0x2B)
DARK_LINE = RGBColor(0x24, 0x30, 0x44)
CYAN = RGBColor(0x22, 0xD3, 0xEE)
CYAN_DARK = RGBColor(0x0E, 0x74, 0x90)
ORANGE = RGBColor(0xF5, 0x9E, 0x0B)
RED = RGBColor(0xEF, 0x44, 0x44)
GREEN = RGBColor(0x10, 0xB9, 0x81)
LIGHT_TEXT = RGBColor(0xCB, 0xD5, 0xE1)

H_INK = "#0F172A"
H_SLATE = "#64748B"
H_MUTED = "#94A3B8"
H_GRID = "#E2E8F0"
H_CYAN = "#22D3EE"
H_ORANGE = "#F59E0B"
H_RED = "#EF4444"
H_GREEN = "#10B981"
H_PAPER = "#FFFFFF"

FONT = "Arial"
DISPLAY = "Arial"


# ------------------------------------------------------------------ assets
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.7,
    "axes.labelcolor": H_SLATE,
    "xtick.color": H_SLATE,
    "ytick.color": H_SLATE,
    "text.color": H_INK,
    "figure.facecolor": H_PAPER,
    "axes.facecolor": H_PAPER,
    "savefig.facecolor": H_PAPER,
    "axes.grid": True,
    "grid.color": H_GRID,
    "grid.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def _require_results():
    required = [
        RESULTS / "summary.csv",
        RESULTS / "source_comparison.csv",
        RESULTS / "drawdowns.csv",
        BASE / "data" / "market_data.csv",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Сначала выполните python3 main.py. Не найдены: " + ", ".join(missing)
        )


def _save(fig, name):
    path = ASSETS / name
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return path


def _clean_prices():
    market = pd.read_csv(BASE / "data" / "market_data.csv")
    market["date"] = pd.to_datetime(market["date"], errors="coerce")
    market["coin"] = market["coin"].astype("string").str.strip().str.upper()
    market["source"] = market["source"].astype("string").str.strip().str.lower()
    for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
        market[col] = pd.to_numeric(market[col], errors="coerce")
    market = market.dropna(subset=["date", "source", "coin", "close"])
    market = market[market["close"] > 0]
    market = market.sort_values("quote_volume").drop_duplicates(
        ["date", "source", "coin"], keep="last"
    )
    return market


def make_cover(summary, comparison, drawdowns):
    market = _clean_prices()
    base = market[market.source == "binance"]
    prices = base.pivot_table(
        index="date", columns="coin", values="close", aggfunc="mean"
    ).sort_index()
    prices = prices.loc["2025-12-13":"2026-12-13"]
    norm = prices / prices.iloc[0] * 100

    fig = plt.figure(figsize=(13.333, 7.5), dpi=200)
    fig.patch.set_facecolor("#0B1220")
    ax = fig.add_axes([0.535, 0.14, 0.435, 0.74])
    ax.set_facecolor("#0B1220")

    for coin in norm.columns:
        if coin in ("BTC", "DOT"):
            continue
        ax.plot(norm.index, norm[coin], color="#64748B", lw=0.8, alpha=0.38, zorder=1)
    ax.plot(norm.index, norm["BTC"], color=H_CYAN, lw=2.4, zorder=3)
    ax.plot(norm.index, norm["DOT"], color=H_RED, lw=2.4, zorder=3)
    ax.axhline(100, color="#475569", lw=0.8, zorder=2)

    ax.set_ylim(35, 106)
    ax.set_xlim(norm.index.min(), norm.index.max())
    ax.set_yticks([40, 60, 80, 100])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.tick_params(axis="both", labelsize=10, colors="#64748B", length=0, pad=6)
    ax.grid(axis="x", visible=False)
    ax.grid(axis="y", color="#1E293B", linewidth=0.7)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_ylabel("Нормализованная цена", fontsize=10, color="#64748B", labelpad=8)
    ax.set_xlabel("Дата", fontsize=10, color="#64748B", labelpad=8)

    path = ASSETS / "cover_market.png"
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return path


def make_dashboard_drawdown(summary, comparison, drawdowns):
    d = drawdowns[drawdowns.source == "binance"].copy()
    d["date"] = pd.to_datetime(d["date"])
    pivot = d.pivot_table(
        index="date", columns="coin", values="drawdown_pct", aggfunc="mean"
    ).sort_index()
    fig, ax = plt.subplots(figsize=(6.6, 2.75))
    for coin in pivot.columns:
        if coin in ("BTC", "DOT", "LINK"):
            continue
        ax.plot(pivot.index, pivot[coin], color=H_MUTED, lw=0.65, alpha=0.3, zorder=1)
    ax.plot(pivot.index, pivot["BTC"], color=H_CYAN, lw=2.1, zorder=3)
    ax.plot(pivot.index, pivot["DOT"], color=H_RED, lw=2.1, zorder=3)
    ax.plot(pivot.index, pivot["LINK"], color=H_SLATE, lw=1.8, alpha=0.8, zorder=3)
    ax.axhline(0, color=H_MUTED, lw=0.7)
    ax.set_ylim(-85, 5)
    ax.set_xlim(pivot.index.min(), pivot.index.max())
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.tick_params(labelsize=8, length=0, pad=3)
    ax.set_xlabel("Дата", fontsize=8.5, labelpad=4)
    ax.set_ylabel("Просадка, %", fontsize=8.5, labelpad=4)
    ax.grid(axis="x", visible=False)
    handles = [
        Line2D([0], [0], color=H_CYAN, lw=2.1, label="BTC"),
        Line2D([0], [0], color=H_RED, lw=2.1, label="DOT"),
        Line2D([0], [0], color=H_SLATE, lw=1.8, label="LINK"),
        Line2D([0], [0], color=H_MUTED, lw=0.8, alpha=0.6, label="остальные"),
    ]
    ax.legend(handles=handles, loc="lower left", ncol=4, frameon=False,
              fontsize=7.2, handlelength=1.4, columnspacing=0.9, borderaxespad=0.1)
    return _save(fig, "dash_drawdown.png")


def make_dashboard_risk_return(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].copy()
    fig, ax = plt.subplots(figsize=(4.8, 2.45))
    for _, row in d.iterrows():
        if row.coin == "BTC":
            c, s = H_CYAN, 82
        elif row.coin == "DOT":
            c, s = H_RED, 82
        else:
            c, s = H_MUTED, 44
        ax.scatter(row.annual_volatility_pct, row.change_pct, s=s, color=c,
                   edgecolor="white", linewidth=0.9, zorder=3)
    offsets = {
        "BTC": (-12, -12), "DOT": (5, -12), "LINK": (6, 4), "LTC": (-16, 5),
        "ETH": (6, 4), "SOL": (6, -9), "XRP": (-6, -12), "DOGE": (6, -8),
        "ADA": (6, 4), "AVAX": (6, 4),
    }
    for _, row in d.iterrows():
        dx, dy = offsets.get(row.coin, (5, 4))
        ax.annotate(row.coin, (row.annual_volatility_pct, row.change_pct),
                    xytext=(dx, dy), textcoords="offset points", fontsize=6.8,
                    color=H_INK if row.coin in ("BTC", "DOT") else H_SLATE,
                    fontweight="bold" if row.coin in ("BTC", "DOT") else "normal")
    ax.axhline(0, color=H_MUTED, lw=0.7, ls=(0, (4, 3)))
    ax.set_xlim(46, 84)
    ax.set_ylim(-78, -44)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.tick_params(labelsize=7.5, length=0, pad=3)
    ax.set_xlabel("Годовая волатильность, %", fontsize=8, labelpad=4)
    ax.set_ylabel("Доходность, %", fontsize=8, labelpad=4)
    return _save(fig, "dash_risk_return.png")


def make_dashboard_spread(summary, comparison, drawdowns):
    d = comparison.sort_values("average_difference_pct", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.7, 1.55))
    y = np.arange(len(d))
    for i, row in enumerate(d.itertuples()):
        ax.hlines(i, row.average_difference_pct, row.max_difference_pct,
                  color="#CBD5E1", lw=2.0, zorder=1)
    ax.scatter(d.average_difference_pct, y, s=26, color=H_CYAN,
               edgecolor="white", linewidth=0.8, zorder=3, label="среднее")
    ax.scatter(d.max_difference_pct, y, s=26, color=H_ORANGE,
               edgecolor="white", linewidth=0.8, zorder=3, label="максимум")
    for i, row in enumerate(d.itertuples()):
        ax.text(row.max_difference_pct + 0.012, i, f"{row.max_difference_pct:.2f}".replace('.', ','),
                va="center", ha="left", fontsize=6.4, color=H_ORANGE)
    ax.set_yticks(y)
    ax.set_yticklabels(d.coin, fontsize=6.8)
    ax.set_xlim(0, 1.06)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}%".replace('.', ',')))
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="x", labelsize=6.6, pad=2)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.set_xlabel("Расхождение, %", fontsize=7, labelpad=3)
    ax.legend(loc="lower right", frameon=False, fontsize=6.2, ncol=2,
              handletextpad=0.3, columnspacing=0.7, borderaxespad=0.0)
    return _save(fig, "dash_spread.png")


def make_dashboard_volume(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("average_volume", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.7, 1.55))
    colors = [H_CYAN if c == "BTC" else H_MUTED for c in d.coin]
    bars = ax.barh(d.coin, d.average_volume, color=colors, height=0.58, zorder=2)
    ax.set_xscale("log")
    ax.set_xlim(d.average_volume.min() * 0.55, d.average_volume.max() * 1.9)

    def fmt(v):
        if v >= 1e9:
            return f"{v / 1e9:.2f}".rstrip('0').rstrip('.').replace('.', ',') + " млрд"
        if v >= 1e6:
            return f"{v / 1e6:.0f} млн"
        if v >= 1e3:
            return f"{v / 1e3:.0f} тыс."
        return f"{v:.0f}"

    for bar, val in zip(bars, d.average_volume):
        ax.text(val * 1.08, bar.get_y() + bar.get_height() / 2, fmt(val),
                va="center", ha="left", fontsize=6.1, color=H_INK)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.tick_params(axis="x", labelsize=6.6, pad=2)
    ax.tick_params(axis="y", labelsize=6.8, length=0, pad=2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Средний оборот, USDT (лог.)", fontsize=7, labelpad=3)
    return _save(fig, "dash_volume.png")


def make_detail_drawdown(summary, comparison, drawdowns):
    d = drawdowns[drawdowns.source == "binance"].copy()
    d["date"] = pd.to_datetime(d["date"])
    pivot = d.pivot_table(index="date", columns="coin", values="drawdown_pct", aggfunc="mean").sort_index()
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    for coin in pivot.columns:
        if coin in ("BTC", "DOT", "LINK"):
            continue
        ax.plot(pivot.index, pivot[coin], color=H_MUTED, lw=0.8, alpha=0.32, zorder=1)
    ax.plot(pivot.index, pivot["BTC"], color=H_CYAN, lw=2.4, zorder=3)
    ax.plot(pivot.index, pivot["DOT"], color=H_RED, lw=2.4, zorder=3)
    ax.plot(pivot.index, pivot["LINK"], color=H_SLATE, lw=2.1, alpha=0.8, zorder=3)
    ax.axhline(0, color=H_MUTED, lw=0.8)
    ax.set_ylim(-85, 5)
    ax.set_xlim(pivot.index.min(), pivot.index.max())
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.tick_params(labelsize=10, length=0, pad=5)
    ax.set_xlabel("Дата", fontsize=11, labelpad=7)
    ax.set_ylabel("Просадка, %", fontsize=11, labelpad=7)
    ax.grid(axis="x", visible=False)
    handles = [
        Line2D([0], [0], color=H_CYAN, lw=2.4, label="BTC"),
        Line2D([0], [0], color=H_RED, lw=2.4, label="DOT"),
        Line2D([0], [0], color=H_SLATE, lw=2.1, label="LINK"),
        Line2D([0], [0], color=H_MUTED, lw=1.0, alpha=0.6, label="остальные 7"),
    ]
    ax.legend(handles=handles, loc="lower left", ncol=4, frameon=False,
              fontsize=10, handlelength=1.6, columnspacing=1.2, borderaxespad=0.1)
    return _save(fig, "detail_drawdown.png")


def make_detail_risk_return(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].copy()
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    for _, row in d.iterrows():
        if row.coin == "BTC":
            c, s = H_CYAN, 110
        elif row.coin == "DOT":
            c, s = H_RED, 110
        else:
            c, s = H_MUTED, 58
        ax.scatter(row.annual_volatility_pct, row.change_pct, s=s, color=c,
                   edgecolor="white", linewidth=1.1, zorder=3)
    offsets = {
        "BTC": (-16, -17), "DOT": (6, -17), "LINK": (8, 6), "LTC": (-24, 7),
        "ETH": (8, 6), "SOL": (8, -12), "XRP": (-8, -16), "DOGE": (8, -11),
        "ADA": (8, 6), "AVAX": (8, 6),
    }
    for _, row in d.iterrows():
        dx, dy = offsets.get(row.coin, (7, 5))
        ax.annotate(row.coin, (row.annual_volatility_pct, row.change_pct),
                    xytext=(dx, dy), textcoords="offset points", fontsize=10,
                    color=H_INK if row.coin in ("BTC", "DOT") else H_SLATE,
                    fontweight="bold" if row.coin in ("BTC", "DOT") else "normal")
    ax.axhline(0, color=H_MUTED, lw=0.8, ls=(0, (4, 3)))
    ax.set_xlim(46, 84)
    ax.set_ylim(-78, -44)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.tick_params(labelsize=10, length=0, pad=4)
    ax.set_xlabel("Годовая волатильность, %", fontsize=11, labelpad=7)
    ax.set_ylabel("Доходность за период, %", fontsize=11, labelpad=7)
    return _save(fig, "detail_risk_return.png")


def make_detail_spread(summary, comparison, drawdowns):
    d = comparison.sort_values("max_difference_pct", ascending=False).copy()
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    y = np.arange(len(d))
    h = 0.34
    ax.barh(y - h/2, d.average_difference_pct, height=h, color=H_CYAN, label="среднее", zorder=2)
    ax.barh(y + h/2, d.max_difference_pct, height=h, color=H_ORANGE, label="максимум", zorder=2)
    for i, row in enumerate(d.itertuples()):
        ax.text(row.average_difference_pct + 0.012, i - h/2, f"{row.average_difference_pct:.2f}".replace('.', ','),
                va="center", ha="left", fontsize=10, color=H_CYAN)
        ax.text(row.max_difference_pct + 0.012, i + h/2, f"{row.max_difference_pct:.2f}".replace('.', ','),
                va="center", ha="left", fontsize=10, color=H_ORANGE)
    ax.set_yticks(y)
    ax.set_yticklabels(d.coin, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.12)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}%".replace('.', ',')))
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="x", labelsize=10, pad=4)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_xlabel("Расхождение цен, %", fontsize=11, labelpad=7)
    ax.legend(loc="lower right", frameon=False, fontsize=9, ncol=2,
              handletextpad=0.4, columnspacing=1.2)
    return _save(fig, "detail_spread.png")


def make_detail_volume(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("average_volume", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    colors = [H_CYAN if c == "BTC" else H_MUTED for c in d.coin]
    bars = ax.barh(d.coin, d.average_volume, color=colors, height=0.62, zorder=2)
    ax.set_xscale("log")
    ax.set_xlim(d.average_volume.min() * 0.55, d.average_volume.max() * 1.9)

    def fmt(v):
        if v >= 1e9:
            return f"{v / 1e9:.2f}".rstrip('0').rstrip('.').replace('.', ',') + " млрд"
        if v >= 1e6:
            return f"{v / 1e6:.0f} млн"
        if v >= 1e3:
            return f"{v / 1e3:.0f} тыс."
        return f"{v:.0f}"

    for bar, val in zip(bars, d.average_volume):
        ax.text(val * 1.08, bar.get_y() + bar.get_height() / 2, fmt(val),
                va="center", ha="left", fontsize=10, color=H_INK)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.tick_params(axis="x", labelsize=10, pad=4)
    ax.tick_params(axis="y", labelsize=10, length=0, pad=4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Средний дневной оборот, USDT (логарифмическая шкала)", fontsize=11, labelpad=7)
    return _save(fig, "detail_volume.png")


def make_detail_returns(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("change_pct", ascending=False).copy()
    fig, ax = plt.subplots(figsize=(11.5, 4.6))
    colors = [H_CYAN if c == "BTC" else (H_RED if c == "DOT" else H_MUTED) for c in d.coin]
    bars = ax.barh(d.coin, d.change_pct, color=colors, height=0.62, zorder=2)
    for bar, val in zip(bars, d.change_pct):
        ax.text(-1.5, bar.get_y() + bar.get_height() / 2,
                f"{val:.2f}%".replace('.', ','),
                va="center", ha="right", fontsize=10, color="white", fontweight="bold")
    ax.axvline(0, color=H_MUTED, lw=0.8)
    ax.set_xlim(-80, 0)
    ax.invert_yaxis()
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.tick_params(axis="x", labelsize=10, pad=4)
    ax.tick_params(axis="y", labelsize=10, length=0, pad=4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Изменение цены за период, %", fontsize=11, labelpad=7)
    return _save(fig, "detail_returns.png")


def make_compact_risk_return(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].copy()
    fig, ax = plt.subplots(figsize=(5.7, 3.6))
    for _, row in d.iterrows():
        if row.coin == "BTC":
            c, s = H_CYAN, 95
        elif row.coin == "DOT":
            c, s = H_RED, 95
        else:
            c, s = H_MUTED, 46
        ax.scatter(row.annual_volatility_pct, row.change_pct, s=s, color=c,
                   edgecolor="white", linewidth=1.0, zorder=3)
    offsets = {"BTC": (-14, -15), "DOT": (6, -15), "LINK": (8, 5)}
    for _, row in d.iterrows():
        if row.coin not in offsets:
            continue
        dx, dy = offsets[row.coin]
        ax.annotate(row.coin, (row.annual_volatility_pct, row.change_pct),
                    xytext=(dx, dy), textcoords="offset points", fontsize=10,
                    color=H_INK if row.coin in ("BTC", "DOT") else H_SLATE,
                    fontweight="bold" if row.coin in ("BTC", "DOT") else "normal")
    ax.axhline(0, color=H_MUTED, lw=0.7, ls=(0, (4, 3)))
    ax.set_xlim(46, 84)
    ax.set_ylim(-78, -44)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.tick_params(labelsize=10, length=0, pad=4)
    ax.set_xlabel("Годовая волатильность, %", fontsize=10, labelpad=6)
    ax.set_ylabel("Доходность, %", fontsize=10, labelpad=6)
    return _save(fig, "compact_risk_return.png")


def make_compact_spread(summary, comparison, drawdowns):
    d = comparison.sort_values("average_difference_pct", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.7, 3.6))
    y = np.arange(len(d))
    for i, row in enumerate(d.itertuples()):
        ax.hlines(i, row.average_difference_pct, row.max_difference_pct,
                  color="#CBD5E1", lw=2.0, zorder=1)
    ax.scatter(d.average_difference_pct, y, s=30, color=H_CYAN,
               edgecolor="white", linewidth=0.8, zorder=3, label="среднее")
    ax.scatter(d.max_difference_pct, y, s=30, color=H_ORANGE,
               edgecolor="white", linewidth=0.8, zorder=3, label="максимум")
    for i, row in enumerate(d.itertuples()):
        ax.text(row.max_difference_pct + 0.014, i,
                f"{row.max_difference_pct:.2f}".replace('.', ','),
                va="center", ha="left", fontsize=10, color=H_ORANGE)
    ax.set_yticks(y)
    ax.set_yticklabels(d.coin, fontsize=10)
    ax.set_xlim(0, 1.08)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}%".replace('.', ',')))
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="x", labelsize=10, pad=4)
    ax.tick_params(axis="y", length=0, pad=4)
    ax.set_xlabel("Расхождение цен, %", fontsize=10, labelpad=6)
    ax.legend(loc="lower right", frameon=False, fontsize=10, ncol=2,
              handletextpad=0.4, columnspacing=1.0)
    return _save(fig, "compact_spread.png")


def make_compact_drawdown(summary, comparison, drawdowns):
    d = drawdowns[drawdowns.source == "binance"].copy()
    d["date"] = pd.to_datetime(d["date"])
    pivot = d.pivot_table(index="date", columns="coin", values="drawdown_pct", aggfunc="mean").sort_index()
    fig, ax = plt.subplots(figsize=(5.7, 3.6))
    for coin in pivot.columns:
        if coin in ("BTC", "DOT", "LINK"):
            continue
        ax.plot(pivot.index, pivot[coin], color=H_MUTED, lw=0.65, alpha=0.3, zorder=1)
    ax.plot(pivot.index, pivot["BTC"], color=H_CYAN, lw=2.1, zorder=3)
    ax.plot(pivot.index, pivot["DOT"], color=H_RED, lw=2.1, zorder=3)
    ax.plot(pivot.index, pivot["LINK"], color=H_SLATE, lw=1.8, alpha=0.8, zorder=3)
    ax.axhline(0, color=H_MUTED, lw=0.7)
    ax.set_ylim(-85, 5)
    ax.set_xlim(pivot.index.min(), pivot.index.max())
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.tick_params(labelsize=10, length=0, pad=4)
    ax.set_xlabel("Дата", fontsize=10, labelpad=6)
    ax.set_ylabel("Просадка, %", fontsize=10, labelpad=6)
    ax.grid(axis="x", visible=False)
    handles = [
        Line2D([0], [0], color=H_CYAN, lw=2.1, label="BTC"),
        Line2D([0], [0], color=H_RED, lw=2.1, label="DOT"),
        Line2D([0], [0], color=H_SLATE, lw=1.8, label="LINK"),
        Line2D([0], [0], color=H_MUTED, lw=0.8, alpha=0.6, label="остальные"),
    ]
    ax.legend(handles=handles, loc="lower left", ncol=4, frameon=False,
              fontsize=10, handlelength=1.4, columnspacing=0.9, borderaxespad=0.1)
    return _save(fig, "compact_drawdown.png")


def make_compact_volume(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("average_volume", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.7, 3.6))
    colors = [H_CYAN if c == "BTC" else H_MUTED for c in d.coin]
    bars = ax.barh(d.coin, d.average_volume, color=colors, height=0.62, zorder=2)
    ax.set_xscale("log")
    ax.set_xlim(d.average_volume.min() * 0.55, d.average_volume.max() * 1.9)

    def fmt(v):
        if v >= 1e9:
            return f"{v / 1e9:.2f}".rstrip('0').rstrip('.').replace('.', ',') + " млрд"
        if v >= 1e6:
            return f"{v / 1e6:.0f} млн"
        if v >= 1e3:
            return f"{v / 1e3:.0f} тыс."
        return f"{v:.0f}"

    for bar, val in zip(bars, d.average_volume):
        ax.text(val * 1.08, bar.get_y() + bar.get_height() / 2, fmt(val),
                va="center", ha="left", fontsize=10, color=H_INK)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.tick_params(axis="x", labelsize=10, pad=4)
    ax.tick_params(axis="y", labelsize=10, length=0, pad=4)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Средний оборот, USDT (лог. шкала)", fontsize=10, labelpad=6)
    return _save(fig, "compact_volume.png")


def build_assets():
    ASSETS.mkdir(parents=True, exist_ok=True)
    _require_results()
    summary = pd.read_csv(RESULTS / "summary.csv")
    comparison = pd.read_csv(RESULTS / "source_comparison.csv")
    drawdowns = pd.read_csv(RESULTS / "drawdowns.csv")
    assets = {
        "cover": make_cover(summary, comparison, drawdowns),
        "detail_drawdown": make_detail_drawdown(summary, comparison, drawdowns),
        "detail_risk_return": make_detail_risk_return(summary, comparison, drawdowns),
        "detail_spread": make_detail_spread(summary, comparison, drawdowns),
        "detail_volume": make_detail_volume(summary, comparison, drawdowns),
        "detail_returns": make_detail_returns(summary, comparison, drawdowns),
        "compact_risk_return": make_compact_risk_return(summary, comparison, drawdowns),
        "compact_spread": make_compact_spread(summary, comparison, drawdowns),
        "compact_drawdown": make_compact_drawdown(summary, comparison, drawdowns),
        "compact_volume": make_compact_volume(summary, comparison, drawdowns),
    }
    return assets, summary, comparison


# ------------------------------------------------------------------ pptx helpers
def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text(slide, x, y, w, h, text, size=16, color=INK, font=FONT,
             bold=False, italic=False, align=PP_ALIGN.LEFT,
             valign=MSO_ANCHOR.TOP, line_spacing=1.0, space_after=0,
             margins=(0, 0, 0, 0), name=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    tf.vertical_anchor = valign
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        run = p.add_run()
        run.text = line
        f = run.font
        f.name = font
        f.size = Pt(size)
        f.bold = bold
        f.italic = italic
        f.color.rgb = color
    if name:
        box.name = name
    return box


def add_shadow(shape, blur=120000, dist=25000, direction=5400000, alpha=14000):
    shape.shadow.inherit = False
    sp_pr = shape._element.spPr
    effect_lst = sp_pr.find(qn("a:effectLst"))
    if effect_lst is None:
        effect_lst = etree.SubElement(sp_pr, qn("a:effectLst"))
    outer = etree.SubElement(effect_lst, qn("a:outerShdw"))
    outer.set("blurRad", str(blur))
    outer.set("dist", str(dist))
    outer.set("dir", str(direction))
    outer.set("algn", "ctr")
    outer.set("rotWithShape", "0")
    color = etree.SubElement(outer, qn("a:srgbClr"))
    color.set("val", "000000")
    alpha_el = etree.SubElement(color, qn("a:alpha"))
    alpha_el.set("val", str(alpha))


def add_shape(slide, shape_type, x, y, w, h, fill=None, line=None,
              line_width=0.75, radius=None, shadow=False):
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
    if radius is not None and shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
        shape.adjustments[0] = radius
    if shadow:
        add_shadow(shape)
    return shape


def add_line(slide, x1, y1, x2, y2, color=MUTED, width=1.0):
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    return conn


def add_picture_fit(slide, path, x, y, w, h):
    with Image.open(path) as image:
        iw, ih = image.size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    return slide.shapes.add_picture(
        str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2),
        Inches(pw), Inches(ph),
    )


def add_footer(slide, page, dark=False, appendix=False):
    color = MUTED if dark else SLATE
    left = "Приложение · Источник: Binance API, Bitstamp API" if appendix else "Источник: Binance API, Bitstamp API · период ~365 дней"
    add_text(slide, 0.6, H - 0.38, 8.5, 0.22, left, size=10, color=color)
    add_text(slide, W - 1.15, H - 0.38, 0.6, 0.22, page, size=10, color=color, align=PP_ALIGN.RIGHT)


def add_section_label(slide, text, color=CYAN):
    add_text(slide, 0.6, 0.42, 3.5, 0.25, text, size=10.5, color=color, bold=True)


def add_title(slide, text, color=INK, size=32, y=0.7):
    add_text(slide, 0.6, y, 12.0, 0.85, text, size=size, color=color,
             font=DISPLAY, bold=True, line_spacing=0.98)


def add_stat(slide, x, y, w, value, label, color=INK, value_size=30, label_size=10):
    add_text(slide, x, y, w, 0.55, value, size=value_size, color=color, bold=True)
    add_text(slide, x, y + 0.52, w, 0.3, label, size=label_size, color=SLATE)


def add_chip(slide, x, y, w, h, text, fill=DARK2, text_color=LIGHT_TEXT, size=10):
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, radius=0.18)
    add_text(slide, x + 0.05, y + 0.01, w - 0.1, h - 0.02, text,
             size=size, color=text_color, align=PP_ALIGN.CENTER,
             valign=MSO_ANCHOR.MIDDLE)


# ------------------------------------------------------------------ slides
def slide_cover(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(str(assets["cover"]), 0, 0, width=Inches(W), height=Inches(H))
    add_text(slide, 0.7, 0.72, 4.0, 0.25, "CRYPTOANALYTICS 2.0", size=11, color=CYAN, bold=True)
    add_text(slide, 0.7, 1.15, 5.8, 1.4,
             "Сравнение 10\nкриптовалют",
             size=40, color=WHITE, bold=True, line_spacing=0.95)
    add_text(slide, 0.7, 2.62, 5.8, 0.45,
             "по доходности и риску",
             size=24, color=CYAN, bold=True)
    add_text(slide, 0.7, 3.28, 5.8, 0.35,
             "Год исторических дневных данных · Binance + Bitstamp",
             size=16, color=LIGHT_TEXT)
    add_text(slide, 0.7, 3.82, 5.8, 0.3,
             "10 активов · 2 биржи · 365 дней",
             size=14, color=LIGHT_TEXT, bold=True)
    add_text(slide, 0.7, 6.18, 5.8, 0.25,
             "Учебный аналитический проект · 2026",
             size=10, color=MUTED)
    add_text(slide, 0.7, 6.52, 5.8, 0.25,
             "Нормализованная динамика цен, Binance, 2025-12-13 — 2026-12-13",
             size=10, color=MUTED)
    add_text(slide, W - 1.15, H - 0.38, 0.6, 0.22, "01 / 07", size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def slide_context(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Контекст")
    add_title(slide, "Цена не равна риску")
    add_text(slide, 0.6, 1.72, 5.9, 1.0,
             "За год все 10 активов подешевели. Но для сравнения важны не только цены, "
             "а доходность, волатильность и глубина просадки.",
             size=16, color=SLATE, line_spacing=1.18)
    add_shape(slide, MSO_SHAPE.RECTANGLE, 0.6, 3.0, 6.1, 1.55, fill=WHITE, line=LINE, line_width=0.75)
    add_text(slide, 0.85, 3.18, 5.6, 0.25, "Исследовательский вопрос", size=10, color=CYAN_DARK, bold=True)
    add_text(slide, 0.85, 3.48, 5.55, 0.85,
             "Кто оказался устойчивее в год общего падения — и согласованы ли цены двух независимых бирж?",
             size=19, color=INK, bold=True, line_spacing=1.12)

    metrics = [
        ("Доходность", "изменение цены за период"),
        ("Волатильность", "std дневной доходности × √365"),
        ("Просадка", "падение от накопленного максимума"),
        ("Spread", "|Binance − Bitstamp| / Bitstamp × 100%"),
    ]
    y = 1.72
    for i, (title, text) in enumerate(metrics):
        add_text(slide, 7.05, y, 5.6, 0.3, title, size=12, color=INK, bold=True)
        add_text(slide, 7.05, y + 0.3, 5.6, 0.3, text, size=11, color=SLATE)
        if i < len(metrics) - 1:
            add_line(slide, 7.05, y + 0.72, 12.65, y + 0.72, color=LINE, width=0.75)
        y += 0.92

    add_text(slide, 0.6, 5.05, 5.8, 0.3,
             "Данные, а не мнения: 10 активов, две биржи, один год.",
             size=12, color=CYAN_DARK, bold=True)
    add_text(slide, 7.05, 5.0, 5.6, 0.25, "Полный датасет: 2025-12-09 — 2026-12-13", size=10.5, color=INK, bold=True)
    add_text(slide, 7.05, 5.25, 5.6, 0.25, "Окно анализа: 2025-12-13 — 2026-12-13", size=10.5, color=INK, bold=True)
    add_text(slide, 7.05, 5.5, 5.6, 0.25, "366 общих дней · 10 активов × 2 источника", size=10, color=SLATE)
    add_footer(slide, "02 / 07")
    return slide


def slide_methodology(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Данные и методика", color=CYAN)
    add_title(slide, "От сырых свечей к сопоставимым метрикам", color=WHITE, size=30)

    facts = [("10", "активов"), ("2", "биржи"), ("365", "дней"), ("14 700", "строк")]
    for i, (value, label) in enumerate(facts):
        x = 0.6 + i * 3.1
        add_text(slide, x, 1.72, 1.5, 0.45, value, size=24, color=WHITE, bold=True)
        add_text(slide, x + 1.5, 1.82, 1.4, 0.25, label, size=10, color=MUTED)
        if i < 3:
            add_line(slide, x + 2.85, 1.72, x + 2.85, 2.12, color=DARK_LINE, width=0.75)

    steps = [
        ("01", "Данные", "CSV / API", "Binance · Bitstamp"),
        ("02", "Очистка", "Pandas", "типы · пропуски · дубликаты"),
        ("03", "Метрики", "NumPy", "доходность · риск · просадка"),
        ("04", "Сверка", "Pandas", "общие даты · spread"),
        ("05", "Графики", "Matplotlib", "4 PNG · 300 dpi"),
    ]
    y_line = 3.15
    add_line(slide, 0.85, y_line, 12.45, y_line, color=DARK_LINE, width=1.0)
    for i, (number, title, tool, detail) in enumerate(steps):
        x = 0.85 + i * 2.9
        add_shape(slide, MSO_SHAPE.OVAL, x - 0.14, y_line - 0.14, 0.28, 0.28, fill=CYAN, line=None)
        add_text(slide, x - 0.12, y_line - 0.12, 0.24, 0.22, "", size=8)
        add_text(slide, x - 0.45, 2.45, 1.5, 0.3, number, size=11, color=CYAN, bold=True)
        add_text(slide, x - 0.45, 2.72, 1.6, 0.3, title, size=14, color=WHITE, bold=True)
        add_text(slide, x - 0.45, 3.42, 1.7, 0.25, tool, size=10, color=WHITE, bold=True)
        add_text(slide, x - 0.45, 3.68, 1.8, 0.45, detail, size=10, color=MUTED, line_spacing=1.1)

    formulas = [
        ("Доходность", "= (P_end / P_start − 1) × 100%"),
        ("Волатильность", "= std(daily) × √365 × 100%"),
        ("Просадка", "= min(P / cummax(P) − 1) × 100%"),
        ("Spread", "= |P_binance − P_bitstamp| / P_bitstamp × 100%"),
    ]
    for i, (label, formula) in enumerate(formulas):
        col, row = i % 2, i // 2
        x = 0.6 + col * 6.1
        y = 4.45 + row * 0.85
        add_text(slide, x, y, 1.8, 0.25, label, size=10, color=CYAN, bold=True)
        add_text(slide, x + 1.85, y, 4.1, 0.3, formula, size=11.5, color=WHITE, bold=True)
    add_text(slide, 0.6, 6.55, 11.8, 0.25,
             "Koda: помощь в очистке, аналитике и визуализации; предложения проверены вручную.",
             size=10, color=MUTED)
    add_footer(slide, "03 / 07", dark=True)
    return slide


def slide_quality(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Качество данных")
    add_title(slide, "14 700 → 7 400 → 7 320", size=32)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "Строк в файле → уникальных записей → в анализе за 365 дней",
             size=11, color=SLATE)

    rows = [
        ("14 700", "строк в файле", 2.4, CYAN),
        ("7 400", "уникальных записей", 1.21, ORANGE),
        ("7 320", "в анализе", 1.20, INK),
    ]
    for i, (value, label, bar_w, color) in enumerate(rows):
        y = 2.15 + i * 0.9
        add_text(slide, 0.55, y, 1.5, 0.4, value, size=24, color=INK, bold=True, align=PP_ALIGN.RIGHT)
        add_text(slide, 2.15, y + 0.08, 1.7, 0.25, label, size=10, color=SLATE)
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 3.95, y + 0.04, bar_w, 0.32, fill=color, radius=0.18)
    add_text(slide, 0.6, 4.85, 6.0, 0.6,
             "7 300 дубликатов удалено · 20 конфликтующих групп\nразрешены по максимальному quote_volume",
             size=11, color=SLATE, line_spacing=1.15)

    add_text(slide, 6.95, 2.15, 5.0, 0.3, "Что проверяли", size=11, color=CYAN_DARK, bold=True)
    checks = [
        "0 пропусков в основном файле",
        "0 некорректных значений",
        "7 400 уникальных ключей",
        "9 столбцов: OHLCV + source + coin + date",
    ]
    for i, text in enumerate(checks):
        y = 2.62 + i * 0.48
        add_shape(slide, MSO_SHAPE.OVAL, 6.95, y + 0.02, 0.18, 0.18, fill=RGBColor(0xE0, 0xF7, 0xFA), line=None)
        add_text(slide, 7.03, y - 0.01, 0.18, 0.2, "✓", size=8, color=CYAN_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, 7.3, y - 0.04, 5.2, 0.3, text, size=11, color=INK)

    add_shape(slide, MSO_SHAPE.RECTANGLE, 6.95, 5.2, 5.7, 1.2, fill=RGBColor(0xFF, 0xF7, 0xED), line=RGBColor(0xFD, 0xE6, 0x8A))
    add_text(slide, 7.2, 5.35, 5.1, 0.25, "Демо-копия", size=10, color=ORANGE, bold=True)
    add_text(slide, 7.2, 5.62, 5.1, 0.65,
             "31 учебный дефект: 6 пропусков в ключах, 11 в значениях, "
             "11 некорректных, 3 текстовых. Основной датасет остаётся чистым.",
             size=10, color=INK, line_spacing=1.12)
    add_text(slide, 0.6, 6.35, 11.8, 0.25,
             "Исходный файл не изменяется: очистка выполняется в памяти при каждом запуске.",
             size=10, color=MUTED)
    add_footer(slide, "04 / 07")
    return slide


def slide_kpi(prs, assets, summary, comparison, page="05 / 07"):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Главное в цифрах", color=CYAN)
    add_title(slide, "Все 10 активов в минусе", color=WHITE, size=36)
    add_text(slide, 0.6, 1.55, 11.8, 0.3,
             "Разница между лучшим и худшим — 25,9 п.п.",
             size=14, color=LIGHT_TEXT)

    btc = summary[(summary.source == "binance") & (summary.coin == "BTC")].iloc[0]
    dot = summary[(summary.source == "binance") & (summary.coin == "DOT")].iloc[0]
    avg_diff = comparison.average_difference_pct.mean()
    max_diff = comparison.max_difference_pct.max()
    common_days = int(comparison.common_days.max())

    columns = [
        ("BTC", CYAN, [
            ("−47,22%", "доходность за период", 40, WHITE, 2.55),
            ("48,44%", "годовая волатильность", 24, WHITE, 3.95),
            ("1,35 млрд", "USDT средний оборот/день", 20, LIGHT_TEXT, 5.25),
        ]),
        ("DOT", RED, [
            ("−73,16%", "доходность за период", 40, WHITE, 2.55),
            ("82,10%", "годовая волатильность", 24, WHITE, 3.95),
            ("−77,74%", "максимальная просадка", 20, LIGHT_TEXT, 5.25),
        ]),
        ("Binance ↔ Bitstamp", CYAN, [
            ("0,0905%", "среднее расхождение", 40, WHITE, 2.55),
            ("0,9421%", "максимум (DOT)", 24, WHITE, 3.95),
            (f"{common_days}", "общих дней", 20, LIGHT_TEXT, 5.25),
        ]),
    ]
    for i, (label, accent, rows) in enumerate(columns):
        x = 0.6 + i * 4.15
        add_text(slide, x, 2.15, 3.8, 0.3, label, size=12, color=accent, bold=True)
        for value, sub, size, color, y in rows:
            add_text(slide, x, y, 3.8, 0.6, value, size=size, color=color, bold=True)
            offset = 0.72 if size >= 30 else (0.42 if size >= 22 else 0.34)
            add_text(slide, x, y + offset, 3.8, 0.25, sub, size=10, color=MUTED)
        if i < 2:
            add_line(slide, x + 3.95, 2.2, x + 3.95, 6.0, color=DARK_LINE, width=0.75)

    add_text(slide, 0.6, 6.55, 11.8, 0.3,
             "BTC — лучший по доходности и риску; DOT — худший по всем трём метрикам.",
             size=11, color=LIGHT_TEXT)
    add_footer(slide, page, dark=True)
    return slide


def slide_drawdown(prs, assets, summary, comparison, page="06 / 07"):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Визуальный анализ")
    add_title(slide, "Просадка: главный риск года", size=32)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "Все 10 активов ниже пика; DOT — до −77,7%, LINK — минимальная просадка −53,9%.",
             size=11, color=SLATE)
    add_picture_fit(slide, assets["detail_drawdown"], 0.6, 1.8, 12.1, 4.3)
    add_text(slide, 0.6, 6.45, 12.1, 0.35,
             "Просадка = min(P / cummax(P) − 1) × 100%; чем глубже, тем выше риск.",
             size=11, color=SLATE)
    add_footer(slide, page)
    return slide


def slide_conclusions(prs, assets, summary, comparison, page="07 / 07"):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Выводы", color=CYAN)
    add_title(slide, "Что показал год", color=WHITE, size=34)

    conclusions = [
        ("Все 10 активов в минусе", "−47,22% … −73,16%"),
        ("BTC — лучший по доходности и риску", "−47,22% · 48,44%"),
        ("DOT — максимальный риск", "82,10% · −77,74%"),
        ("Цены двух бирж согласованы", "0,0905% среднее · 0,9421% максимум"),
    ]
    for i, (title, value) in enumerate(conclusions):
        y = 1.8 + i * 1.05
        add_text(slide, 0.6, y, 0.4, 0.3, f"0{i+1}", size=10, color=CYAN, bold=True)
        add_text(slide, 1.05, y - 0.02, 6.4, 0.3, title, size=15, color=WHITE, bold=True)
        add_text(slide, 1.05, y + 0.3, 6.4, 0.3, value, size=12, color=LIGHT_TEXT)

    add_text(slide, 8.1, 1.8, 4.5, 0.3, "Ограничения", size=11, color=ORANGE, bold=True)
    limits = [
        "Один исторический период; это не прогноз.",
        "Binance — USDT, Bitstamp — USD; курс USDT входит в spread.",
        "Округления: проценты до 2 знаков, объёмы — до 2 знаков.",
    ]
    add_text(slide, 8.1, 2.2, 4.5, 1.4, "\n".join(f"• {x}" for x in limits),
             size=11, color=LIGHT_TEXT, line_spacing=1.3)
    add_text(slide, 8.1, 4.1, 4.5, 0.3, "AI / Koda", size=11, color=CYAN, bold=True)
    add_text(slide, 8.1, 4.4, 4.5, 1.0,
             "Три этапа: данные, аналитика, визуализация.\nПредложения проверены вручную.",
             size=11, color=LIGHT_TEXT, line_spacing=1.25)

    add_text(slide, 0.6, 6.2, 11.8, 0.5,
             "Итог: данные двух бирж согласованы, но рыночный риск остаётся высоким.",
             size=16, color=WHITE, bold=True)
    add_footer(slide, page, dark=True)
    return slide


def appendix_header(slide, index, title, subtitle):
    set_bg(slide, PAPER)
    add_section_label(slide, f"Приложение · {index:02d} / 05", color=CYAN_DARK)
    add_title(slide, title, size=28)
    add_text(slide, 0.6, 1.45, 11.8, 0.3, subtitle, size=11, color=SLATE)


def slide_appendix_returns(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    appendix_header(slide, 4, "Все 10 активов в минусе",
                    "Доходность за период: от −47,22% (BTC) до −73,16% (DOT), Binance")
    add_picture_fit(slide, assets["detail_returns"], 0.6, 1.8, 12.1, 4.3)
    add_text(slide, 0.6, 6.45, 12.1, 0.35,
             "Разброс 25,9 п.п.; BTC — лучший по доходности, DOT — худший. "
             "Период: 2025-12-13 — 2026-12-13.",
             size=11, color=SLATE)
    add_footer(slide, "A4 / A5", appendix=True)
    return slide


def slide_appendix_risk(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    appendix_header(slide, 1, "BTC — минимальный риск, DOT — максимальный",
                    "Годовая волатильность и доходность за период, Binance")
    add_picture_fit(slide, assets["detail_risk_return"], 0.6, 1.8, 11.5, 4.6)
    add_text(slide, 0.6, 6.55, 12.1, 0.35,
             "Левее и выше — лучше. Все 10 активов имеют отрицательную доходность; "
             "BTC — минимальная волатильность 48,44%.",
             size=11, color=SLATE)
    add_footer(slide, "A1 / A5", appendix=True)
    return slide


def slide_appendix_spread(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    appendix_header(slide, 2, "Среднее расхождение 0,0905%, максимум 0,9421%",
                    "Сравнение цен Binance и Bitstamp по общим датам, %")
    add_picture_fit(slide, assets["detail_spread"], 0.6, 1.8, 12.1, 4.6)
    add_text(slide, 0.6, 6.55, 12.1, 0.35,
             "366 общих дней; база — Bitstamp USD. USDT принят близким к USD, "
             "остаточное отклонение курса входит в spread.",
             size=11, color=SLATE)
    add_footer(slide, "A2 / A5", appendix=True)
    return slide


def slide_appendix_volume(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    appendix_header(slide, 3, "BTC — 1,35 млрд USDT/день",
                    "Средний дневной оборот в котировочной валюте, Binance")
    add_picture_fit(slide, assets["detail_volume"], 0.6, 1.8, 11.5, 4.6)
    add_text(slide, 0.6, 6.55, 12.1, 0.35,
             "Логарифмическая шкала. BTC — 1,35 млрд, ETH — 755 млн, DOT — 9 млн USDT/день. "
             "Источники не суммируются.",
             size=11, color=SLATE)
    add_footer(slide, "A3 / A5", appendix=True)
    return slide


def slide_appendix_sources(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Приложение · 05 / 05", color=CYAN)
    add_title(slide, "Источники, ИИ и ограничения", color=WHITE, size=30)

    add_text(slide, 0.6, 1.7, 5.8, 0.3, "Данные и инструменты", size=11, color=CYAN, bold=True)
    left = [
        "Binance API · Bitstamp API · CSV-снимок",
        "Pandas · NumPy · Matplotlib · Requests · Rich",
        "14 700 строк → 7 400 уникальных → 7 320 в анализе",
        "20 конфликтующих групп; демо-копия — 31 дефект",
        "4 графика в results/charts; презентация — 300 dpi",
    ]
    add_text(slide, 0.6, 2.1, 5.8, 2.5, "\n".join(f"• {x}" for x in left),
             size=11, color=LIGHT_TEXT, line_spacing=1.3)

    add_text(slide, 7.0, 1.7, 5.7, 0.3, "AI / Koda", size=11, color=ORANGE, bold=True)
    right = [
        "Данные: поиск дефектов дедупликации",
        "Аналитика: единая формула расхождения",
        "Визуализация: типы графиков и читаемость",
        "Проверка: запуск, CSV, графики, ручной просмотр",
    ]
    add_text(slide, 7.0, 2.1, 5.7, 1.8, "\n".join(f"• {x}" for x in right),
             size=11, color=LIGHT_TEXT, line_spacing=1.3)

    add_text(slide, 0.6, 4.15, 12.0, 0.3, "Ограничения", size=11, color=ORANGE, bold=True)
    limits = [
        "Один исторический период; результаты не являются прогнозом.",
        "Binance котирует в USDT, Bitstamp — в USD; остаточное отклонение курса входит в spread.",
        "Округления: проценты до 2 знаков, объёмы — до 2 знаков.",
    ]
    add_text(slide, 0.6, 4.5, 12.0, 0.8, "\n".join(f"• {x}" for x in limits),
             size=11, color=LIGHT_TEXT, line_spacing=1.25)
    add_text(slide, 0.6, 5.42, 11.8, 0.3, "Воспроизводимость", size=11, color=CYAN, bold=True)
    add_text(slide, 0.6, 5.78, 11.8, 0.35,
             "Код, исходные CSV и графики находятся в репозитории; запуск: python3 main.py.",
             size=11, color=LIGHT_TEXT)
    add_text(slide, 0.6, 6.35, 11.8, 0.25,
             "CryptoAnalytics 2.0 · 2026 · воспроизводимый анализ данных Binance и Bitstamp",
             size=10, color=MUTED)
    add_footer(slide, "A5 / A5", dark=True, appendix=True)
    return slide


def slide_compact_context(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Контекст")
    add_title(slide, "Цена не равна риску", size=32)
    add_text(slide, 0.6, 1.7, 5.9, 1.0,
             "За год все 10 активов подешевели. Но для сравнения важны не только цены, "
             "а доходность, волатильность и глубина просадки.",
             size=16, color=SLATE, line_spacing=1.18)
    add_shape(slide, MSO_SHAPE.RECTANGLE, 0.6, 3.0, 5.9, 1.65, fill=WHITE, line=LINE, line_width=0.75)
    add_text(slide, 0.85, 3.18, 5.4, 0.25, "Исследовательский вопрос", size=10, color=CYAN_DARK, bold=True)
    add_text(slide, 0.85, 3.48, 5.35, 0.85,
             "Кто оказался устойчивее в год общего падения — и согласованы ли цены двух независимых бирж?",
             size=19, color=INK, bold=True, line_spacing=1.12)
    add_text(slide, 0.6, 5.05, 5.8, 0.3,
             "Данные, а не мнения: 10 активов, две биржи, один год.",
             size=12, color=CYAN_DARK, bold=True)

    stats = [("10", "активов", 7.0, 1.7), ("2", "биржи", 9.95, 1.7),
             ("365", "дней", 7.0, 3.1), ("14 700", "строк", 9.95, 3.1)]
    for value, label, x, y in stats:
        add_text(slide, x, y, 2.6, 0.55, value, size=32, color=INK, bold=True)
        add_text(slide, x, y + 0.5, 2.6, 0.25, label, size=10, color=SLATE)
    add_text(slide, 7.0, 4.5, 5.7, 0.25, "Полный датасет: 2025-12-09 — 2026-12-13", size=10.5, color=INK, bold=True)
    add_text(slide, 7.0, 4.75, 5.7, 0.25, "Окно анализа: 2025-12-13 — 2026-12-13", size=10.5, color=INK, bold=True)
    add_text(slide, 7.0, 5.0, 5.7, 0.25, "366 общих дней · 10 активов × 2 источника", size=10, color=SLATE)
    add_footer(slide, "02 / 07")
    return slide


def slide_compact_method(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Данные и методика", color=CYAN)
    add_title(slide, "От сырых свечей к метрикам", color=WHITE, size=30)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "10 активов · 2 биржи · окно анализа ~365 дней · 14 700 строк",
             size=11, color=LIGHT_TEXT)

    steps = [
        ("01", "Данные", "CSV / API", "Binance · Bitstamp"),
        ("02", "Очистка", "Pandas", "типы · пропуски · дубликаты"),
        ("03", "Метрики", "NumPy", "доходность · риск · просадка"),
        ("04", "Сверка", "Pandas", "общие даты · spread"),
        ("05", "Графики", "Matplotlib", "4 PNG · 300 dpi"),
    ]
    y_line = 2.75
    add_line(slide, 0.85, y_line, 12.45, y_line, color=DARK_LINE, width=1.0)
    for i, (number, title, tool, detail) in enumerate(steps):
        x = 0.85 + i * 2.9
        add_shape(slide, MSO_SHAPE.OVAL, x - 0.12, y_line - 0.12, 0.24, 0.24, fill=CYAN, line=None)
        add_text(slide, x - 0.45, 2.05, 1.5, 0.3, number, size=11, color=CYAN, bold=True)
        add_text(slide, x - 0.45, 2.32, 1.6, 0.3, title, size=14, color=WHITE, bold=True)
        add_text(slide, x - 0.45, 3.02, 1.7, 0.25, tool, size=10, color=WHITE, bold=True)
        add_text(slide, x - 0.45, 3.28, 1.8, 0.45, detail, size=10, color=MUTED, line_spacing=1.1)

    formulas = [
        ("Доходность", "= (P_end / P_start − 1) × 100%"),
        ("Волатильность", "= std(daily) × √365 × 100%"),
        ("Просадка", "= min(P / cummax(P) − 1) × 100%"),
        ("Spread", "= |P_binance − P_bitstamp| / P_bitstamp × 100%"),
    ]
    for i, (label, formula) in enumerate(formulas):
        col, row = i % 2, i // 2
        x = 0.6 + col * 6.1
        y = 4.0 + row * 0.75
        add_text(slide, x, y, 1.8, 0.25, label, size=10, color=CYAN, bold=True)
        add_text(slide, x + 1.85, y, 4.1, 0.3, formula, size=11.5, color=WHITE, bold=True)

    add_text(slide, 0.6, 5.55, 11.8, 0.3,
             "14 700 → 7 400 → 7 320;  7 300 дубликатов, 20 конфликтов.",
             size=10.5, color=WHITE, bold=True)
    add_text(slide, 0.6, 5.9, 11.8, 0.3,
             "Основной датасет чистый; демо-копия — 31 дефект (6/11/11/3), обрабатывается отдельно.",
             size=10.5, color=LIGHT_TEXT)
    add_text(slide, 0.6, 6.55, 11.8, 0.25,
             "Koda: помощь в очистке, аналитике и визуализации; предложения проверены вручную.",
             size=10, color=MUTED)
    add_footer(slide, "03 / 07", dark=True)
    return slide


def slide_compact_risk_spread(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Риск и согласованность")
    add_title(slide, "Риск и цены: что важно", size=30)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "BTC — минимальный риск, DOT — максимальный; среднее расхождение 0,0905%.",
             size=11, color=SLATE)

    for x, number, title, image in [
        (0.6, "01 / Риск и доходность", "Риск и доходность", assets["compact_risk_return"]),
        (6.75, "02 / Сверка бирж", "Сверка Binance и Bitstamp", assets["compact_spread"]),
    ]:
        add_shape(slide, MSO_SHAPE.RECTANGLE, x, 1.7, 6.0, 4.6, fill=WHITE, line=LINE, line_width=0.75)
        add_text(slide, x + 0.2, 1.85, 4.0, 0.22, number, size=10, color=CYAN_DARK, bold=True)
        add_text(slide, x + 0.2, 2.07, 5.6, 0.25, title, size=11, color=INK, bold=True)
        add_picture_fit(slide, image, x + 0.15, 2.4, 5.7, 3.75)

    add_text(slide, 0.6, 6.42, 12.1, 0.55,
             "Левее и выше — лучше; серые точки — остальные 7 активов.\n"
             "spread = |Binance − Bitstamp| / Bitstamp × 100%.",
             size=10, color=SLATE, line_spacing=1.1)
    add_footer(slide, "06 / 07")
    return slide


def slide_compact_risk(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Визуальный анализ")
    add_title(slide, "Риск: просадка и волатильность", size=30)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "DOT — максимальная просадка и волатильность; BTC — минимальная волатильность.",
             size=11, color=SLATE)

    for x, number, title, image in [
        (0.6, "01 / Просадка", "Просадка от максимума", assets["compact_drawdown"]),
        (6.75, "02 / Риск и доходность", "Риск и доходность", assets["compact_risk_return"]),
    ]:
        add_shape(slide, MSO_SHAPE.RECTANGLE, x, 1.7, 6.0, 4.6, fill=WHITE, line=LINE, line_width=0.75)
        add_text(slide, x + 0.2, 1.85, 4.0, 0.22, number, size=10, color=CYAN_DARK, bold=True)
        add_text(slide, x + 0.2, 2.07, 5.6, 0.25, title, size=11, color=INK, bold=True)
        add_picture_fit(slide, image, x + 0.15, 2.4, 5.7, 3.75)

    add_text(slide, 6.95, 6.02, 5.5, 0.2,
             "Серые точки — остальные 7 активов.", size=10, color=MUTED)
    add_text(slide, 0.6, 6.5, 12.1, 0.35,
             "Просадка = min(P / cummax(P) − 1) × 100%; левее и выше — лучше.",
             size=10.5, color=SLATE)
    add_footer(slide, "05 / 07")
    return slide


def slide_compact_market(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, PAPER)
    add_section_label(slide, "Согласованность и ликвидность")
    add_title(slide, "Цены и ликвидность", size=30)
    add_text(slide, 0.6, 1.45, 11.8, 0.3,
             "Среднее расхождение Binance/Bitstamp — 0,0905%; BTC — 1,35 млрд USDT/день.",
             size=11, color=SLATE)

    for x, number, title, image in [
        (0.6, "01 / Сверка бирж", "Сверка Binance и Bitstamp", assets["compact_spread"]),
        (6.75, "02 / Торговый объём", "Средний дневной объём", assets["compact_volume"]),
    ]:
        add_shape(slide, MSO_SHAPE.RECTANGLE, x, 1.7, 6.0, 4.6, fill=WHITE, line=LINE, line_width=0.75)
        add_text(slide, x + 0.2, 1.85, 4.0, 0.22, number, size=10, color=CYAN_DARK, bold=True)
        add_text(slide, x + 0.2, 2.07, 5.6, 0.25, title, size=11, color=INK, bold=True)
        add_picture_fit(slide, image, x + 0.15, 2.4, 5.7, 3.75)

    add_text(slide, 0.6, 6.5, 12.1, 0.35,
             "Spread = |Binance − Bitstamp| / Bitstamp × 100%; объём — логарифмическая шкала.",
             size=10.5, color=SLATE)
    add_footer(slide, "06 / 07")
    return slide


def slide_compact_ai_conclusions(prs, assets, summary, comparison):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "ИИ и выводы", color=CYAN)
    add_title(slide, "Применение GPT-4", color=WHITE, size=30)
    add_chip(slide, 9.6, 0.78, 3.1, 0.3, "Иллюстративные примеры",
             fill=RGBColor(0x2A, 0x23, 0x15), text_color=ORANGE, size=10)
    add_text(slide, 0.6, 1.35, 8.8, 0.45,
             "Фактически в проекте использован ИИ-ассистент Koda; дословных логов GPT-4 нет. "
             "Примеры ниже реконструированы по docs/AI_USAGE.md.",
             size=10, color=LIGHT_TEXT, line_spacing=1.12)

    examples = [
        ("Пример 1. Дедупликация", [
            ("Запрос", "14 700 строк, ~7 400 ключей; полные дубликаты и конфликты close. Как обработать детерминированно?"),
            ("Результат", "Разделить дубликаты и конфликты; в конфликтах оставить max quote_volume; считать их число."),
            ("Применение", "clean_data: conflicting_groups, сортировка quote_volume, drop_duplicates(keep='last')."),
            ("Проверка", "Независимый скрипт: 20 конфликтов, 7 400 строк после очистки."),
        ]),
        ("Пример 2. Единая метрика бирж", [
            ("Запрос", "Spread в analysis.py считался как bitstamp/binance−1, в visualization.py — |binance−bitstamp|/bitstamp. Как сделать одну метрику?"),
            ("Результат", "Вынести source_price_difference: |binance−bitstamp|/bitstamp×100%, среднее и максимум."),
            ("Применение", "analysis.py; pipeline.py → source_comparison.csv; plot_source_diff."),
            ("Проверка", "Среднее по CSV ≈0,09% совпадает с графиком; формула одна."),
        ]),
    ]
    for i, (header, rows) in enumerate(examples):
        x = 0.6 + i * 6.15
        add_text(slide, x, 1.88, 5.8, 0.28, header, size=11, color=CYAN, bold=True)
        y = 2.2
        for label, text in rows:
            add_text(slide, x, y, 1.1, 0.22, label, size=10, color=ORANGE, bold=True)
            add_text(slide, x + 1.15, y - 0.02, 4.65, 0.6, text,
                     size=10, color=LIGHT_TEXT, line_spacing=1.06)
            y += 0.78

    add_text(slide, 0.6, 5.55, 12.0, 0.3,
             "Итог: все 10 активов в минусе; BTC — лучший по доходности и риску, DOT — худший; spread 0,0905%.",
             size=11, color=WHITE, bold=True)
    add_text(slide, 0.6, 5.95, 12.0, 0.3,
             "Ограничения: один исторический период; не прогноз; Binance USDT / Bitstamp USD; округления.",
             size=10, color=LIGHT_TEXT)
    add_footer(slide, "07 / 07", dark=True)
    return slide


def build_full(assets, summary, comparison):
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slides = [
        slide_cover(prs, assets, summary, comparison),
        slide_context(prs, assets, summary, comparison),
        slide_methodology(prs, assets, summary, comparison),
        slide_quality(prs, assets, summary, comparison),
        slide_kpi(prs, assets, summary, comparison),
        slide_drawdown(prs, assets, summary, comparison),
        slide_conclusions(prs, assets, summary, comparison),
        slide_appendix_risk(prs, assets, summary, comparison),
        slide_appendix_spread(prs, assets, summary, comparison),
        slide_appendix_volume(prs, assets, summary, comparison),
        slide_appendix_returns(prs, assets, summary, comparison),
        slide_appendix_sources(prs, assets, summary, comparison),
    ]
    notes = [
        "CryptoAnalytics 2.0: сравнение 10 криптовалют по доходности и риску на данных Binance и Bitstamp.",
        "Почему важны доходность, волатильность и просадка; исследовательский вопрос и две независимые биржи.",
        "Данные и методика: 10 активов, 2 биржи, 365 дней, 14 700 строк; формулы доходности, волатильности, просадки и spread.",
        "Качество данных: 14 700 → 7 400 → 7 320; 7 300 дубликатов, 20 конфликтов, 31 дефект в отдельной демо-копии.",
        "Главное в цифрах: все 10 активов в минусе; BTC — лучший по доходности и риску; DOT — худший; spread 0,0905%.",
        "Просадка: все активы ниже пика; DOT — до −77,7%, LINK — минимальная просадка −53,9%.",
        "Выводы и ограничения: BTC, DOT, согласованность цен, один исторический период, USDT/USD, округления.",
        "Приложение: риск и доходность; BTC — минимальная волатильность, DOT — максимальная.",
        "Приложение: расхождение цен Binance и Bitstamp; среднее 0,0905%, максимум 0,9421%.",
        "Приложение: торговые объёмы; BTC — 1,35 млрд USDT/день, логарифмическая шкала.",
        "Приложение: доходность всех 10 активов; BTC — лучший, DOT — худший, разброс 25,9 п.п.",
        "Приложение: источники, инструменты, применение Koda и ограничения исследования.",
    ]
    for slide, note in zip(slides, notes):
        slide.notes_slide.notes_text_frame.text = note

    prs.save(OUTPUT)
    print(f"Полная презентация сохранена: {OUTPUT}")


def build_compact(assets, summary, comparison):
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slides = [
        slide_cover(prs, assets, summary, comparison),
        slide_compact_context(prs, assets, summary, comparison),
        slide_compact_method(prs, assets, summary, comparison),
        slide_kpi(prs, assets, summary, comparison, page="04 / 07"),
        slide_compact_risk(prs, assets, summary, comparison),
        slide_compact_market(prs, assets, summary, comparison),
        slide_compact_ai_conclusions(prs, assets, summary, comparison),
    ]
    notes = [
        "CryptoAnalytics 2.0: сравнение 10 криптовалют по доходности и риску на данных Binance и Bitstamp.",
        "Контекст и данные: цена не равна риску; 10 активов, 2 биржи, 14 700 строк; полный период и окно анализа разделены.",
        "Данные и методика: очистка, формулы доходности, волатильности, просадки и spread; качество данных.",
        "Главное в цифрах: все 10 активов в минусе; BTC — лучший, DOT — худший; spread 0,0905%.",
        "Риск: просадка и волатильность; DOT — максимальная просадка и волатильность, BTC — минимальная волатильность.",
        "Согласованность и ликвидность: spread 0,0905% / 0,9421%; BTC — 1,35 млрд USDT/день.",
        "Применение GPT-4: два иллюстративных примера по docs/AI_USAGE.md; проверка человеком и кодом; итог и ограничения.",
    ]
    for slide, note in zip(slides, notes):
        slide.notes_slide.notes_text_frame.text = note
    prs.save(OUTPUT_7)
    print(f"Компактная презентация сохранена: {OUTPUT_7}")


def build():
    ASSETS.mkdir(parents=True, exist_ok=True)
    assets, summary, comparison = build_assets()
    build_full(assets, summary, comparison)
    build_compact(assets, summary, comparison)
    print(f"Ассеты: {ASSETS}")


if __name__ == "__main__":
    build()
