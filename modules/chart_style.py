"""Единая визуальная система для графиков.

Светлая нейтральная тема, удобная для печати и отчётов. Без брендирования,
водяных знаков и названий проекта на полотне. Единая палитра монет и
форматтеры дат/процентов/цен/объёмов.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import rcParams

# --- палитра ---
BG = "#FFFFFF"          # фон полотна
PANEL = "#FBFCFD"       # фон осей
GRID = "#DCE3EA"        # сетка
TEXT = "#1F2933"        # основной текст
MUTED = "#5B6B7B"       # вторичный текст
ACCENT = "#2F6DB5"      # акцент
UP = "#1E8E5A"          # рост
DOWN = "#C0392B"        # падение

# различимые цвета монет
COIN_COLORS = {
    "BTC": "#E8890C",
    "ETH": "#5B6EF5",
    "SOL": "#12A57E",
}
COIN_ORDER = ["BTC", "ETH", "SOL"]


def coin_color(coin: str) -> str:
    return COIN_COLORS.get(coin, ACCENT)


def coin_sequence(coins) -> list[str]:
    """Упорядочить монеты в стабильном порядке (для легенд и графиков)."""
    known = [c for c in COIN_ORDER if c in coins]
    extra = sorted(c for c in coins if c not in COIN_ORDER)
    return known + extra


def apply_theme():
    """Применить глобальную светлую тему к Matplotlib."""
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
        "grid.linewidth": 0.7,
        "grid.alpha": 0.9,
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "legend.frameon": True,
        "legend.framealpha": 0.95,
        "legend.edgecolor": GRID,
        "legend.fontsize": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.autolayout": False,
    })


def new_figure(figsize=(11, 6), title=None, subtitle=None):
    """Создать фигуру с заголовком и подзаголовком."""
    fig, ax = plt.subplots(figsize=figsize)
    if title:
        fig.suptitle(title, x=0.5, y=0.98, ha="center",
                     fontsize=16, fontweight="bold", color=TEXT)
    if subtitle:
        fig.text(0.5, 0.935, subtitle, ha="center", fontsize=10.5, color=MUTED)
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


def save(fig, path, dpi=150):
    """Сохранить фигуру с аккуратными отступами и закрыть."""
    from pathlib import Path
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=dpi, facecolor=BG, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


def footer(fig, text=""):
    """Зарезервировано для совместимости; по умолчанию ничего не рисует."""
    if text:
        fig.text(0.5, 0.005, text, ha="center", fontsize=9, color=MUTED)
