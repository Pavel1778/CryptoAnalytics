"""Единая визуальная система для графиков.

Светлая нейтральная тема. Централизованная палитра для 10 активов (цвет
монеты постоянен во всех графиках) и стилевое различие источников
(Binance — сплошная линия, Bitstamp — штриховая с маркерами). Без
брендирования и водяных знаков.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import rcParams

# --- палитра интерфейса ---
BG = "#FFFFFF"
PANEL = "#FBFCFD"
GRID = "#DCE3EA"
TEXT = "#1F2933"
MUTED = "#5B6B7B"
ACCENT = "#2F6DB5"
UP = "#1E8E5A"
DOWN = "#C0392B"

# Постоянные цвета 10 монет (узнаваемые и различимые).
COIN_COLORS = {
    "BTC":  "#E8890C",  # оранжевый
    "ETH":  "#4C6EF5",  # синий
    "SOL":  "#8B5CF6",  # фиолетовый
    "XRP":  "#0EA5A5",  # бирюзовый
    "ADA":  "#2563EB",  # синий (насыщенный)
    "DOGE": "#CA8A04",  # золотой
    "LTC":  "#7C8A99",  # серо-стальной
    "LINK": "#1E40AF",  # тёмно-синий
    "AVAX": "#E11D48",  # малиновый
    "DOT":  "#DB2777",  # розовый
}
COIN_ORDER = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LTC", "LINK", "AVAX", "DOT"]

# Стиль линии по источнику (цвет при этом — цвет монеты).
SOURCE_STYLE = {
    "binance":  {"linestyle": "-", "marker": None, "linewidth": 1.9, "alpha": 0.95},
    "bitstamp": {"linestyle": "--", "marker": "o", "markersize": 3, "linewidth": 1.2, "alpha": 0.9},
}


def coin_color(coin: str) -> str:
    return COIN_COLORS.get(coin, ACCENT)


def coin_sequence(coins) -> list[str]:
    known = [c for c in COIN_ORDER if c in coins]
    extra = sorted(c for c in coins if c not in COIN_ORDER)
    return known + extra


def source_style(source: str) -> dict:
    return SOURCE_STYLE.get(source, {"linestyle": "-", "marker": None, "linewidth": 1.5})


def apply_theme():
    rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT, "axes.titlecolor": TEXT,
        "text.color": TEXT, "xtick.color": MUTED, "ytick.color": MUTED,
        "grid.color": GRID, "grid.linewidth": 0.7, "grid.alpha": 0.9,
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.titlesize": 15, "axes.titleweight": "bold", "axes.labelsize": 10,
        "legend.frameon": True, "legend.framealpha": 0.95, "legend.edgecolor": GRID,
        "legend.fontsize": 9, "axes.spines.top": False, "axes.spines.right": False,
        "figure.autolayout": False,
    })


def new_figure(figsize=(11, 6), title=None, subtitle=None):
    fig, ax = plt.subplots(figsize=figsize, constrained_layout=True)
    if title:
        fig.suptitle(title, fontsize=15, fontweight="bold", color=TEXT)
    if subtitle:
        ax.set_title(subtitle, fontsize=10, color=MUTED, loc="center", pad=8)
    return fig, ax


def style_axes(ax, grid_axis="y"):
    ax.grid(True, axis=grid_axis, linestyle="-", linewidth=0.7, alpha=0.9)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def fmt_price(v, _pos=None):
    if v is None:
        return ""
    av = abs(v)
    if av >= 1000:
        return f"{v:,.0f}"
    if av >= 1:
        return f"{v:,.2f}"
    return f"{v:.4f}"


def fmt_volume_usd(v, _pos=None):
    if v is None:
        return ""
    av = abs(v)
    if av >= 1e9:
        return f"{v/1e9:.1f}B"
    if av >= 1e6:
        return f"{v/1e6:.0f}M"
    if av >= 1e3:
        return f"{v/1e3:.0f}K"
    return f"{v:.0f}"


def fmt_pct(v, _pos=None):
    return f"{v:.0f}%"


def fmt_pct_signed(v, _pos=None):
    return f"{v:+.0f}%"


def money_axis(ax, axis="y"):
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(mticker.FuncFormatter(fmt_volume_usd))


def price_axis(ax, axis="y"):
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(mticker.FuncFormatter(fmt_price))


def pct_axis(ax, axis="y", signed=False):
    fn = mticker.FuncFormatter(fmt_pct_signed if signed else fmt_pct)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fn)


def date_axis(fig, ax, rotate=0):
    import matplotlib.dates as mdates
    loc = mdates.AutoDateLocator(minticks=4, maxticks=8)
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    if rotate:
        for lbl in ax.get_xticklabels():
            lbl.set_rotation(rotate)


def legend_below(ax, ncol=5, title=None):
    """Легенда под графиком, чтобы не перекрывать данные."""
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12),
              ncol=ncol, title=title, frameon=False)


def save(fig, path, dpi=150):
    from pathlib import Path
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, facecolor=BG, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path
