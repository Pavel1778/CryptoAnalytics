"""Единая визуальная система для графиков CryptoAnalytics.

Тёмная графитовая тема, аккуратная типографика, единая палитра монет и
форматтеры дат/процентов/цен/объёмов. Используется галереей и основным
модулем визуализации, чтобы все графики выглядели в одном стиле.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import rcParams

# --- палитра ---
BG = "#141A21"          # фон полотна
PANEL = "#1C242D"       # фон осей
GRID = "#2C3742"        # сетка
TEXT = "#E6EDF3"        # основной текст
MUTED = "#8B98A5"       # вторичный текст
ACCENT = "#4EA8E0"      # акцент (лазурный)
UP = "#2FBF71"          # рост
DOWN = "#E5484D"        # падение

# различимые цвета монет (узнаваемые + контрастные на тёмном фоне)
COIN_COLORS = {
    "BTC": "#F7931A",
    "ETH": "#7C8CF8",
    "SOL": "#19D3A2",
    "BNB": "#F3BA2F",
    "XRP": "#5AC8FA",
}
COIN_ORDER = ["BTC", "ETH", "SOL", "BNB", "XRP"]


def coin_color(coin: str) -> str:
    return COIN_COLORS.get(coin, ACCENT)


def coin_sequence(coins) -> list[str]:
    """Упорядочить монеты в стабильном порядке (для легенд и графиков)."""
    known = [c for c in COIN_ORDER if c in coins]
    extra = sorted(c for c in coins if c not in COIN_ORDER)
    return known + extra


def apply_theme():
    """Применить глобальную тёмную тему к Matplotlib."""
    rcParams.update({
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
        "grid.linewidth": 0.6,
        "grid.alpha": 0.55,
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "axes.labelcolor": MUTED,
        "legend.frameon": False,
        "legend.fontsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.autolayout": False,
    })


def new_figure(figsize=(11, 6), title=None, subtitle=None):
    """Создать фигуру с заголовком и подзаголовком в едином стиле."""
    fig, ax = plt.subplots(figsize=figsize)
    if title:
        fig.suptitle(title, x=0.5, y=0.98, ha="center",
                     fontsize=16, fontweight="bold", color=TEXT)
    if subtitle:
        fig.text(0.5, 0.93, subtitle, ha="center", fontsize=11, color=MUTED)
    return fig, ax


def style_axes(ax, grid_axis="y"):
    ax.grid(True, axis=grid_axis, linestyle="-", linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def fmt_price(v, _pos=None):
    """Цена с разделителями и адаптивной точностью."""
    if v is None:
        return ""
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    if abs(v) >= 1:
        return f"{v:,.2f}"
    return f"{v:.4f}"


def fmt_volume_usd(v, _pos=None):
    """Объём в USDT с суффиксами K/M/B."""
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
    fn = mticker.FuncFormatter(fmt_volume_usd)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fn)


def price_axis(ax, axis="y"):
    fn = mticker.FuncFormatter(fmt_price)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fn)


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


def save(fig, path, dpi=160):
    """Сохранить фигуру с плотными отступами и закрыть."""
    from pathlib import Path
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, dpi=dpi, facecolor=BG, bbox_inches="tight", pad_inches=0.35)
    plt.close(fig)
    return path


def footer(fig, text="CryptoAnalytics 2.0 · Binance · дневные свечи"):
    fig.text(0.5, 0.005, text, ha="center", fontsize=9, color=MUTED)
