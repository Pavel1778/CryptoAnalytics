"""Сборка презентации CryptoAnalytics 2.0.

Запуск: python3 tools/build_presentation.py
Результат: results/presentation.pptx + results/presentation_assets/*.png

Все числовые данные берутся из results/summary.csv,
results/source_comparison.csv и results/drawdowns.csv.
"""

from pathlib import Path
import math
import random

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter, MaxNLocator
from matplotlib.lines import Line2D
from PIL import Image, ImageDraw, ImageFilter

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

W, H = 13.333, 7.5

# ---------------------------------------------------------------- palette
INK = RGBColor(0x0F, 0x17, 0x2A)
INK_SOFT = RGBColor(0x1E, 0x29, 0x3B)
SLATE = RGBColor(0x64, 0x74, 0x8B)
MUTED = RGBColor(0x94, 0xA3, 0xB8)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)
BG = RGBColor(0xF5, 0xF7, 0xFA)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
TEAL = RGBColor(0x0F, 0x9F, 0x94)
TEAL_LIGHT = RGBColor(0xE6, 0xF4, 0xF1)
TEAL_BRIGHT = RGBColor(0x2D, 0xD4, 0xBF)
AMBER = RGBColor(0xD9, 0x8E, 0x2B)
AMBER_LIGHT = RGBColor(0xFF, 0xF4, 0xE5)
CORAL = RGBColor(0xD9, 0x5A, 0x4E)
DARK = RGBColor(0x0B, 0x12, 0x20)
DARK2 = RGBColor(0x11, 0x1A, 0x2B)
DARK_LINE = RGBColor(0x26, 0x34, 0x49)
LIGHT_TEXT = RGBColor(0xCB, 0xD5, 0xE1)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEX_INK = "#0F172A"
HEX_SLATE = "#64748B"
HEX_MUTED = "#94A3B8"
HEX_GRID = "#E2E8F0"
HEX_TEAL = "#0F9F94"
HEX_AMBER = "#D98E2B"
HEX_CORAL = "#D95A4E"

DISPLAY = "Cambria"
BODY = "Calibri"


# ---------------------------------------------------------------- assets
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 8.5,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.6,
    "axes.labelcolor": "#475569",
    "xtick.color": "#64748B",
    "ytick.color": "#64748B",
    "text.color": "#0F172A",
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "savefig.facecolor": "#FFFFFF",
    "axes.grid": True,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.55,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def _require_results():
    required = [
        RESULTS / "summary.csv",
        RESULTS / "source_comparison.csv",
        RESULTS / "drawdowns.csv",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(
            "Сначала выполните python3 main.py. Не найдены: " + ", ".join(missing)
        )


def _save(fig, name):
    path = ASSETS / name
    fig.savefig(path, dpi=300, bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)
    return path


def make_drawdown_chart(summary, comparison, drawdowns):
    d = drawdowns[drawdowns.source == "binance"].copy()
    d["date"] = pd.to_datetime(d["date"])
    pivot = d.pivot_table(
        index="date", columns="coin", values="drawdown_pct", aggfunc="mean"
    ).sort_index()

    fig, ax = plt.subplots(figsize=(6.65, 2.85))
    highlights = {"BTC": HEX_AMBER, "DOT": HEX_CORAL, "LINK": HEX_TEAL}
    for coin in pivot.columns:
        if coin not in highlights:
            ax.plot(pivot.index, pivot[coin], color=HEX_MUTED, lw=0.7, alpha=0.32, zorder=1)
    for coin, color in highlights.items():
        ax.plot(pivot.index, pivot[coin], color=color, lw=2.3, zorder=3)

    ax.axhline(0, color=HEX_MUTED, lw=0.7, zorder=2)
    ax.set_ylim(-85, 6)
    ax.set_xlim(pivot.index.min(), pivot.index.max())
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.set_xlabel("Дата", labelpad=6)
    ax.set_ylabel("Просадка, %", labelpad=6)
    ax.grid(axis="x", visible=False)
    handles = [
        Line2D([0], [0], color=color, lw=2.3, label=coin)
        for coin, color in highlights.items()
    ]
    handles.append(Line2D([0], [0], color=HEX_MUTED, lw=1.0, alpha=0.6, label="остальные"))
    ax.legend(
        handles=handles, loc="lower left", ncol=4, frameon=False,
        fontsize=7.4, handlelength=1.6, columnspacing=1.2, borderaxespad=0.1
    )
    return _save(fig, "chart_drawdown.png")


def make_risk_return_chart(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].copy()
    fig, ax = plt.subplots(figsize=(5.0, 2.5))
    for _, row in d.iterrows():
        coin = row.coin
        if coin == "BTC":
            color, size = HEX_AMBER, 95
        elif coin == "DOT":
            color, size = HEX_CORAL, 95
        elif coin in ("LINK", "LTC"):
            color, size = HEX_TEAL, 60
        else:
            color, size = HEX_MUTED, 52
        ax.scatter(
            row.annual_volatility_pct, row.change_pct,
            s=size, color=color, edgecolor="white", linewidth=1.0, zorder=3
        )
    offsets = {
        "BTC": (-13, -13), "DOT": (5, -13), "LINK": (6, 4), "LTC": (-18, 6),
        "ETH": (6, 5), "SOL": (6, -10), "XRP": (-6, -13), "DOGE": (6, -9),
        "ADA": (6, 4), "AVAX": (6, 5),
    }
    for _, row in d.iterrows():
        dx, dy = offsets.get(row.coin, (6, 5))
        ax.annotate(
            row.coin, (row.annual_volatility_pct, row.change_pct),
            xytext=(dx, dy), textcoords="offset points", fontsize=7.2,
            color=HEX_INK if row.coin in ("BTC", "DOT") else HEX_SLATE,
            fontweight="bold" if row.coin in ("BTC", "DOT") else "normal",
        )
    ax.axhline(0, color=HEX_MUTED, lw=0.7, ls=(0, (4, 3)))
    ax.set_xlim(46, 84)
    ax.set_ylim(-78, -44)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.set_xlabel("Годовая волатильность, %", labelpad=6)
    ax.set_ylabel("Доходность, %", labelpad=6)
    return _save(fig, "chart_risk_return.png")


def make_source_diff_chart(summary, comparison, drawdowns):
    d = comparison.sort_values("average_difference_pct", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.55, 1.55))
    y = np.arange(len(d))
    for i, row in enumerate(d.itertuples()):
        ax.hlines(
            i, row.average_difference_pct, row.max_difference_pct,
            color="#CBD5E1", lw=2.0, zorder=1
        )
    ax.scatter(
        d.average_difference_pct, y, s=28, color=HEX_TEAL,
        edgecolor="white", linewidth=0.8, zorder=3, label="среднее"
    )
    ax.scatter(
        d.max_difference_pct, y, s=28, color=HEX_AMBER,
        edgecolor="white", linewidth=0.8, zorder=3, label="максимум"
    )
    for i, row in enumerate(d.itertuples()):
        ax.text(
            row.max_difference_pct + 0.012, i, f"{row.max_difference_pct:.2f}",
            va="center", ha="left", fontsize=6.6, color=HEX_AMBER
        )
    ax.set_yticks(y)
    ax.set_yticklabels(d.coin, fontsize=7.0)
    ax.set_xlim(0, 1.06)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}%"))
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="x", labelsize=6.8, pad=2)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.set_xlabel("Расхождение цен, %", labelpad=4, fontsize=7.2)
    ax.legend(
        loc="lower right", frameon=False, fontsize=6.4, ncol=2,
        handletextpad=0.3, columnspacing=0.8, borderaxespad=0.0
    )
    return _save(fig, "chart_source_diff.png")


def make_volume_chart(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("average_volume", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(5.55, 1.55))
    colors = [
        HEX_AMBER if c == "BTC" else (HEX_TEAL if c in ("ETH", "SOL", "XRP") else HEX_MUTED)
        for c in d.coin
    ]
    bars = ax.barh(d.coin, d.average_volume, color=colors, height=0.58, zorder=2)
    ax.set_xscale("log")
    ax.set_xlim(d.average_volume.min() * 0.55, d.average_volume.max() * 1.9)

    def fmt(v):
        if v >= 1e9:
            return f"{v / 1e9:.2f}B"
        if v >= 1e6:
            return f"{v / 1e6:.0f}M"
        if v >= 1e3:
            return f"{v / 1e3:.0f}K"
        return f"{v:.0f}"

    for bar, val in zip(bars, d.average_volume):
        ax.text(
            val * 1.08, bar.get_y() + bar.get_height() / 2, fmt(val),
            va="center", ha="left", fontsize=6.6, color=HEX_INK
        )
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.tick_params(axis="x", labelsize=6.8, pad=2)
    ax.tick_params(axis="y", labelsize=7.0, length=0, pad=2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Средний оборот, USDT (лог. шкала)", labelpad=4, fontsize=7.2)
    return _save(fig, "chart_volume.png")


def make_returns_chart(summary, comparison, drawdowns):
    d = summary[summary.source == "binance"].sort_values("change_pct", ascending=False).copy()
    fig, ax = plt.subplots(figsize=(6.15, 3.7))
    colors = [
        HEX_AMBER if c == "BTC" else (HEX_CORAL if c == "DOT" else HEX_TEAL if c == "LINK" else HEX_MUTED)
        for c in d.coin
    ]
    bars = ax.barh(d.coin, d.change_pct, color=colors, height=0.62, zorder=2)
    for bar, val in zip(bars, d.change_pct):
        ax.text(
            -2.0, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%",
            va="center", ha="right", fontsize=7.6, color="white", fontweight="bold"
        )
    ax.axvline(0, color=HEX_MUTED, lw=0.8)
    ax.set_xlim(-80, 0)
    ax.invert_yaxis()
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.tick_params(axis="x", labelsize=7.4, pad=2)
    ax.tick_params(axis="y", labelsize=8.0, length=0, pad=2)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Изменение цены за период, %", labelpad=6, fontsize=8)
    return _save(fig, "chart_returns.png")


def make_cover_asset():
    width, height = 2667, 1500
    rng = random.Random(20261213)

    y = np.linspace(0, 1, height)[:, None]
    top = np.array([11, 18, 32], dtype=float)
    bottom = np.array([6, 11, 20], dtype=float)
    arr = np.repeat((top * (1 - y) + bottom * y)[:, None, :], width, axis=1)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for cx, cy, rad, color, alpha in [
        (0.79, 0.55, 0.52, (45, 212, 191), 38),
        (0.90, 0.30, 0.30, (251, 191, 36), 26),
        (0.66, 0.72, 0.38, (96, 165, 250), 22),
    ]:
        cx, cy, rad = int(cx * width), int(cy * height), int(rad * width)
        for i in range(10, 0, -1):
            a = int(alpha * (i / 10) ** 2)
            draw.ellipse(
                [cx - rad * i // 10, cy - rad * i // 10,
                 cx + rad * i // 10, cy + rad * i // 10],
                fill=color + (a,),
            )
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for gx in np.linspace(0.54, 1.02, 26):
        for gy in np.linspace(0.06, 0.96, 16):
            x, yy = int(gx * width), int(gy * height)
            a = 18 if gx > 0.62 else 8
            draw.ellipse([x - 1, yy - 1, x + 1, yy + 1], fill=(148, 163, 184, a))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cx, cy = int(0.79 * width), int(0.55 * height)
    for rad, alpha in [(int(0.27 * width), 40), (int(0.37 * width), 22), (int(0.47 * width), 12)]:
        draw.ellipse(
            [cx - rad, cy - rad, cx + rad, cy + rad],
            outline=(45, 212, 191, alpha), width=2,
        )
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    nodes = [
        (rng.uniform(0.56, 0.98) * width, rng.uniform(0.14, 0.88) * height)
        for _ in range(46)
    ]
    for i, (x1, y1) in enumerate(nodes):
        dists = sorted(
            (math.hypot(x2 - x1, y2 - y1), j)
            for j, (x2, y2) in enumerate(nodes) if j != i
        )
        for dist, j in dists[:2]:
            if dist < 0.12 * width:
                x2, y2 = nodes[j]
                draw.line([x1, y1, x2, y2], fill=(148, 163, 184, 28), width=1)
    for i, (x, yy) in enumerate(nodes):
        r = 3 if i % 5 else 5
        color = (45, 212, 191, 110) if i % 7 == 0 else (148, 163, 184, 70)
        draw.ellipse([x - r, yy - r, x + r, yy + r], fill=color)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    xs = np.linspace(0.56 * width, 0.985 * width, 38)
    base = 0.27 * height
    level = 0.0
    for x in xs:
        level += rng.uniform(-1, 1) * 0.018 * height
        level = max(-0.10 * height, min(0.12 * height, level))
        open_y = base + level
        close_y = open_y + rng.uniform(-1, 1) * 0.025 * height
        high_y = max(open_y, close_y) + rng.uniform(0.005, 0.03) * height
        low_y = min(open_y, close_y) - rng.uniform(0.005, 0.03) * height
        color = (45, 212, 191, 90) if close_y >= open_y else (251, 113, 133, 85)
        draw.line([x, low_y, x, high_y], fill=color, width=2)
        draw.rectangle([x - 4, min(open_y, close_y), x + 4, max(open_y, close_y)], fill=color)
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    points = []
    for i in range(90):
        t = i / 89
        x = (0.56 + 0.41 * t) * width
        yy = (0.47 + 0.16 * math.sin(t * 7.2) + 0.05 * math.sin(t * 17.0) - 0.10 * t) * height
        points.append((x, yy))
    for line_width, alpha in [(14, 10), (9, 18), (5, 40), (2, 150)]:
        draw.line(points, fill=(45, 212, 191, alpha), width=line_width, joint="curve")
    draw.line(points[-22:], fill=(251, 191, 36, 150), width=3, joint="curve")
    glow = overlay.filter(ImageFilter.GaussianBlur(10))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")

    x = np.linspace(0, 1, width)[None, :]
    alpha = np.clip((0.60 - x) / 0.45, 0, 1) ** 1.4
    dark = np.zeros((height, width, 4), dtype=np.uint8)
    dark[:, :, 0] = 8
    dark[:, :, 1] = 13
    dark[:, :, 2] = 24
    dark[:, :, 3] = (alpha * 255).astype(np.uint8)
    img = Image.alpha_composite(
        img.convert("RGBA"), Image.fromarray(dark, "RGBA")
    ).convert("RGB")

    vignette = Image.new("L", (width, height), 0)
    vd = ImageDraw.Draw(vignette)
    vd.ellipse([-width * 0.15, -height * 0.35, width * 1.15, height * 1.35], fill=180)
    vignette = vignette.filter(ImageFilter.GaussianBlur(180))
    black = Image.new("RGB", (width, height), (2, 5, 10))
    img = Image.composite(img, black, vignette)
    path = ASSETS / "cover_signal.png"
    img.save(path, quality=95)
    return path


def build_assets():
    ASSETS.mkdir(parents=True, exist_ok=True)
    _require_results()
    summary = pd.read_csv(RESULTS / "summary.csv")
    comparison = pd.read_csv(RESULTS / "source_comparison.csv")
    drawdowns = pd.read_csv(RESULTS / "drawdowns.csv")
    paths = {
        "cover": make_cover_asset(),
        "drawdown": make_drawdown_chart(summary, comparison, drawdowns),
        "risk_return": make_risk_return_chart(summary, comparison, drawdowns),
        "source_diff": make_source_diff_chart(summary, comparison, drawdowns),
        "volume": make_volume_chart(summary, comparison, drawdowns),
        "returns": make_returns_chart(summary, comparison, drawdowns),
    }
    return paths


# ---------------------------------------------------------------- pptx helpers
def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_text(slide, x, y, w, h, text, size=14, color=INK, font=BODY,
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
        font_obj = run.font
        font_obj.name = font
        font_obj.size = Pt(size)
        font_obj.bold = bold
        font_obj.italic = italic
        font_obj.color.rgb = color
    if name:
        box.name = name
    return box


def add_shadow(shape, blur=120000, dist=30000, direction=5400000, alpha=18000):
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
    shape = slide.shapes.add_shape(
        shape_type, Inches(x), Inches(y), Inches(w), Inches(h)
    )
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


def add_line(slide, x1, y1, x2, y2, color=MUTED, width=1.0, dash=None):
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    if dash is not None:
        conn.line.dash_style = dash
    return conn


def add_picture_fit(slide, path, x, y, w, h):
    with Image.open(path) as image:
        iw, ih = image.size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    return slide.shapes.add_picture(
        str(path),
        Inches(x + (w - pw) / 2),
        Inches(y + (h - ph) / 2),
        Inches(pw),
        Inches(ph),
    )


def add_chip(slide, x, y, w, h, text, fill=DARK2, text_color=LIGHT_TEXT,
             size=8.5, bold=False):
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, radius=0.22)
    add_text(
        slide, x + 0.06, y + 0.01, w - 0.12, h - 0.02, text,
        size=size, color=text_color, bold=bold,
        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )


def add_page_number(slide, number, dark=False):
    color = MUTED if dark else RGBColor(0x94, 0xA3, 0xB8)
    add_text(
        slide, W - 1.05, H - 0.35, 0.55, 0.2, f"{number:02d} / 07",
        size=8, color=color, align=PP_ALIGN.RIGHT,
    )


def add_footer(slide, dark=False):
    color = RGBColor(0x64, 0x74, 0x8B) if dark else RGBColor(0x94, 0xA3, 0xB8)
    add_text(slide, 0.65, H - 0.35, 4.0, 0.2, "CryptoAnalytics 2.0", size=8, color=color)


def add_section_label(slide, text, color=TEAL):
    add_text(slide, 0.65, 0.42, 3.0, 0.25, text, size=10.5, color=color, bold=True)


def add_title(slide, text, color=INK, y=0.72, size=30):
    add_text(
        slide, 0.65, y, 11.8, 0.85, text,
        size=size, color=color, font=DISPLAY, bold=True, line_spacing=0.95,
    )


def add_stat(slide, x, y, w, value, label, color=INK, value_size=28, label_size=9):
    add_text(slide, x, y, w, 0.55, value, size=value_size, color=color, bold=True)
    add_text(slide, x, y + 0.5, w, 0.35, label, size=label_size, color=SLATE)


# ---------------------------------------------------------------- slides
def slide_cover(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(
        str(assets["cover"]), 0, 0, width=Inches(W), height=Inches(H)
    )
    add_text(slide, 0.75, 0.78, 5.0, 0.3, "CryptoAnalytics 2.0", size=11.5, color=TEAL_BRIGHT, bold=True)
    add_text(
        slide, 0.75, 1.35, 6.4, 2.1,
        "Сравнительный\nанализ криптовалют",
        size=44, color=WHITE, font=DISPLAY, bold=True, line_spacing=0.92,
    )
    add_text(
        slide, 0.75, 3.55, 6.1, 0.45,
        "10 активов, две биржи, 365 дней",
        size=18, color=RGBColor(0xF2, 0xB8, 0x4B), bold=True,
    )
    add_text(
        slide, 0.75, 4.12, 5.8, 0.9,
        "Доходность, риск и согласованность цен\nна данных Binance и Bitstamp",
        size=13, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.15,
    )
    add_text(
        slide, 0.75, 6.18, 5.6, 0.3,
        "Python / Pandas / NumPy / Matplotlib",
        size=9.5, color=TEAL_BRIGHT, bold=True,
    )
    add_text(
        slide, 0.75, 6.62, 6.0, 0.3,
        "Pavel1778 · учебный аналитический проект · 2026",
        size=9.5, color=RGBColor(0x94, 0xA3, 0xB8),
    )
    add_page_number(slide, 1, dark=True)
    return slide


def slide_context(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, BG)
    add_section_label(slide, "Контекст")
    add_title(slide, "Зачем сравнивать криптовалюты")
    add_text(
        slide, 0.65, 1.75, 5.95, 1.05,
        "Цена сама по себе не отвечает на вопрос, какой актив рискованнее "
        "и где рынок согласован. Для объективной картины нужны доходность, "
        "волатильность и просадка.",
        size=13.5, color=SLATE, line_spacing=1.18,
    )
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.65, 3.0, 5.95, 1.55, fill=TEAL_LIGHT, radius=0.08)
    add_text(slide, 0.9, 3.18, 5.4, 0.25, "Цель проекта", size=10, color=TEAL, bold=True)
    add_text(
        slide, 0.9, 3.48, 5.4, 0.9,
        "Сравнить 10 криптовалют за год на данных двух бирж и показать, "
        "как Python превращает сырые свечи в выводы.",
        size=14, color=INK, line_spacing=1.12,
    )
    add_text(slide, 0.65, 4.95, 1.2, 0.25, "В фокусе", size=9.5, color=SLATE, bold=True)
    add_text(
        slide, 0.65, 5.22, 6.0, 0.55,
        "BTC · ETH · SOL · XRP · ADA · DOGE · LTC · LINK · AVAX · DOT",
        size=10.5, color=INK, line_spacing=1.15,
    )
    add_text(
        slide, 0.65, 5.95, 6.0, 0.35,
        "Две независимые площадки позволяют проверить согласованность цен.",
        size=10.5, color=SLATE,
    )

    # source cards
    for i, (name, sub, icon, accent) in enumerate([
        ("Binance", "публичный API · USDT", "B", TEAL),
        ("Bitstamp", "публичный API · USD", "S", AMBER),
    ]):
        x = 7.15 + i * 2.8
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, 1.55, 2.6, 1.0, fill=PAPER, line=LINE, radius=0.08, shadow=True)
        add_shape(slide, MSO_SHAPE.OVAL, x + 0.18, 1.75, 0.42, 0.42, fill=accent, line=None)
        add_text(slide, x + 0.18, 1.82, 0.42, 0.25, icon, size=10, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, x + 0.72, 1.68, 1.75, 0.3, name, size=12, color=INK, bold=True)
        add_text(slide, x + 0.72, 1.98, 1.75, 0.3, sub, size=8.5, color=SLATE)

    # merge lines and dataset card
    add_line(slide, 8.45, 2.55, 9.82, 2.86, color=MUTED, width=0.9)
    add_line(slide, 11.25, 2.55, 9.88, 2.86, color=MUTED, width=0.9)
    add_shape(slide, MSO_SHAPE.OVAL, 9.79, 2.80, 0.12, 0.12, fill=TEAL, line=None)
    add_line(slide, 9.85, 2.92, 9.85, 3.16, color=TEAL, width=1.2)
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 7.15, 3.2, 5.4, 1.15, fill=INK, line=None, radius=0.08, shadow=True)
    add_text(slide, 7.42, 3.34, 2.2, 0.55, "7 400", size=27, color=WHITE, bold=True)
    add_text(slide, 7.42, 3.88, 2.2, 0.25, "уникальных наблюдений", size=9, color=LIGHT_TEXT)
    add_text(slide, 9.55, 3.38, 2.7, 0.75, "14 700 строк\n→ очистка\n→ 7 400", size=9.5, color=TEAL_BRIGHT, bold=True, line_spacing=1.15)
    add_text(slide, 7.15, 4.52, 5.4, 0.3, "10 активов × 2 источника × 365 дней", size=9.5, color=SLATE, bold=True)

    # bottom stat band
    y = 6.28
    stats = [("10", "активов"), ("2", "биржи"), ("14 700", "строк"), ("365", "дней")]
    for i, (value, label) in enumerate(stats):
        x = 0.65 + i * 3.0
        add_text(slide, x, y, 1.25, 0.35, value, size=18, color=INK, bold=True)
        add_text(slide, x + 1.25, y + 0.07, 1.2, 0.25, label, size=8.5, color=SLATE)
        if i < 3:
            add_line(slide, x + 2.72, y + 0.02, x + 2.72, y + 0.38, color=LINE, width=0.75)
    add_footer(slide)
    add_page_number(slide, 2)
    return slide


def slide_architecture(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Архитектура", color=TEAL_BRIGHT)
    add_title(slide, "Python-конвейер: от API до графика", color=WHITE)
    add_text(
        slide, 0.65, 1.42, 9.8, 0.35,
        "Один воспроизводимый путь: данные → очистка → анализ → визуализация",
        size=11.5, color=LIGHT_TEXT,
    )

    stages = [
        ("01", "Данные", ["Binance API", "Bitstamp API", "CSV-снимок"], ["Binance", "Bitstamp", "CSV"]),
        ("02", "Очистка", ["типы и пропуски", "дубликаты и OHLC", "сортировка"], ["Pandas", "clean_data"]),
        ("03", "Анализ", ["доходность", "волатильность", "просадка и объём"], ["NumPy", "Pandas"]),
        ("04", "Визуализация", ["4 графика", "подписи и единицы", "PNG 300 dpi"], ["Matplotlib", "Rich"]),
    ]
    x0, y0, w, h, gap = 0.65, 2.0, 2.85, 3.45, 0.25
    for i, (number, title, lines, chips) in enumerate(stages):
        x = x0 + i * (w + gap)
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y0, w, h, fill=DARK2, line=DARK_LINE, radius=0.05, shadow=False)
        add_text(slide, x + 0.25, y0 + 0.2, 0.6, 0.35, number, size=19, color=TEAL_BRIGHT, bold=True)
        add_text(slide, x + 0.25, y0 + 0.62, w - 0.5, 0.35, title, size=15, color=WHITE, bold=True)
        add_text(
            slide, x + 0.25, y0 + 1.12, w - 0.5, 1.2,
            "\n".join(lines), size=9.5, color=LIGHT_TEXT, line_spacing=1.25,
        )
        metric = ["14 700 строк", "7 400 записей", "6 метрик", "4 PNG"][i]
        add_text(slide, x + 0.25, y0 + 1.92, w - 0.5, 0.25, metric, size=9, color=TEAL_BRIGHT, bold=True)
        for j, chip in enumerate(chips):
            add_chip(slide, x + 0.25, y0 + 2.45 + j * 0.32, w - 0.5, 0.26, chip, fill=RGBColor(0x1B, 0x26, 0x3B), text_color=RGBColor(0xCB, 0xD5, 0xE1), size=8)
        if i < 3:
            add_shape(slide, MSO_SHAPE.RIGHT_ARROW, x + w + 0.03, y0 + 1.55, 0.19, 0.18, fill=TEAL, line=None)

    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.65, 5.85, 12.05, 0.95, fill=RGBColor(0x0F, 0x17, 0x2A), line=DARK_LINE, radius=0.06)
    add_text(slide, 0.9, 6.02, 2.6, 0.25, "Koda · ИИ-ассистент", size=11, color=RGBColor(0xF2, 0xB8, 0x4B), bold=True)
    for i, (label, x) in enumerate([("данные", 3.35), ("аналитика", 5.0), ("визуализация", 6.75)]):
        add_shape(slide, MSO_SHAPE.OVAL, x, 6.06, 0.16, 0.16, fill=TEAL, line=None)
        add_text(slide, x + 0.24, 6.0, 1.5, 0.25, label, size=9.5, color=LIGHT_TEXT)
    add_text(slide, 9.6, 6.02, 2.85, 0.25, "предложения проверены вручную", size=9, color=MUTED)
    add_footer(slide, dark=True)
    add_page_number(slide, 3, dark=True)
    return slide


def slide_cleaning(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, BG)
    add_section_label(slide, "Данные")
    add_title(slide, "От сырых строк к аналитическому датасету")
    add_text(
        slide, 0.65, 1.45, 11.6, 0.35,
        "Основной датасет остаётся чистым; дефекты вынесены в отдельную демо-копию",
        size=11, color=SLATE,
    )

    rows = [
        ("14 700", "строк в файле", 2.4, TEAL),
        ("7 400", "уникальных записей", 1.21, AMBER),
        ("7 320", "в анализе за 365 дней", 1.20, INK),
    ]
    for i, (value, label, bar_w, color) in enumerate(rows):
        y = 2.15 + i * 0.92
        add_text(slide, 0.55, y, 1.5, 0.4, value, size=23, color=INK, bold=True, align=PP_ALIGN.RIGHT)
        add_text(slide, 2.15, y + 0.08, 1.7, 0.25, label, size=9.2, color=SLATE)
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 3.95, y + 0.04, bar_w, 0.34, fill=color, radius=0.18)
    add_text(
        slide, 0.65, 4.9, 5.9, 0.55,
        "7 300 дубликатов удалено · 20 конфликтующих групп\nразрешено детерминированно (макс. quote_volume)",
        size=10.5, color=SLATE, line_spacing=1.15,
    )

    # quality panel
    add_text(slide, 6.95, 2.15, 4.8, 0.3, "Контроль качества", size=11, color=TEAL, bold=True)
    checks = [
        "0 пропусков в основном файле",
        "0 некорректных значений",
        "7 400 уникальных ключей",
        "9 столбцов · 10 монет · 2 источника",
    ]
    for i, text in enumerate(checks):
        y = 2.62 + i * 0.5
        add_shape(slide, MSO_SHAPE.OVAL, 6.95, y + 0.02, 0.18, 0.18, fill=TEAL_LIGHT, line=None)
        add_text(slide, 7.03, y - 0.01, 0.18, 0.2, "✓", size=8, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, 7.3, y - 0.04, 4.8, 0.3, text, size=10.5, color=INK)

    # demo note
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 6.95, 5.15, 5.7, 1.35, fill=AMBER_LIGHT, line=RGBColor(0xF3, 0xD1, 0x9B), radius=0.06)
    add_text(slide, 7.2, 5.3, 5.1, 0.25, "Демо-копия", size=9.5, color=AMBER, bold=True)
    add_text(
        slide, 7.2, 5.58, 5.1, 0.8,
        "31 учебное повреждение: 6 пропусков в ключах, 11 в значениях, "
        "11 некорректных, 3 текстовых. Обрабатывается отдельно.",
        size=9.5, color=INK, line_spacing=1.12,
    )
    add_text(
        slide, 0.65, 6.75, 11.8, 0.25,
        "Структура: date, source, coin, open, high, low, close, volume, quote_volume",
        size=8, color=MUTED,
    )
    add_footer(slide)
    add_page_number(slide, 4)
    return slide


def slide_dashboard(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "Визуальный анализ", color=TEAL_BRIGHT)
    add_title(slide, "Четыре сигнала рынка", color=WHITE)
    add_text(
        slide, 0.65, 1.28, 11.0, 0.3,
        "Просадка, риск, расхождение цен и оборот — на одном экране",
        size=10.5, color=LIGHT_TEXT,
    )

    def card(x, y, w, h, number, title, image):
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=PAPER, line=None, radius=0.045, shadow=True)
        add_text(slide, x + 0.2, y + 0.12, 2.0, 0.22, number, size=8.2, color=TEAL, bold=True)
        add_text(slide, x + 0.2, y + 0.33, w - 0.4, 0.25, title, size=10.0, color=INK, bold=True)
        add_picture_fit(slide, image, x + 0.15, y + 0.62, w - 0.3, h - 0.75)

    card(0.6, 1.55, 7.05, 3.1, "01 / Просадка", "DOT — до −77,7% от пика", assets["drawdown"])
    card(7.8, 1.55, 4.95, 3.1, "02 / Риск", "BTC min risk · DOT max risk", assets["risk_return"])
    card(0.6, 4.8, 6.0, 2.3, "03 / Сверка", "Среднее 0,0905% · максимум 0,9421%", assets["source_diff"])
    card(6.75, 4.8, 6.0, 2.3, "04 / Оборот", "BTC — 1,35 млрд USDT/день", assets["volume"])
    add_text(
        slide, 0.65, 7.3, 12.0, 0.15,
        "Источник: расчёты проекта · 366 общих дней · Binance USDT / Bitstamp USD",
        size=7.2, color=RGBColor(0x64, 0x74, 0x8B),
    )
    add_page_number(slide, 5, dark=True)
    return slide


def slide_results(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, BG)
    add_section_label(slide, "Результаты")
    add_title(slide, "Что показал год")
    add_text(
        slide, 0.65, 1.45, 11.0, 0.3,
        "Фактические результаты за 2025-12-13 — 2026-12-13",
        size=11, color=SLATE,
    )

    # returns card
    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 0.6, 1.8, 6.6, 4.8, fill=PAPER, line=None, radius=0.045, shadow=True)
    add_text(slide, 0.82, 1.95, 2.0, 0.22, "Доходность", size=8.8, color=TEAL, bold=True)
    add_text(slide, 0.82, 2.16, 5.9, 0.3, "Все 10 активов в минусе; разброс 25,9 п.п.", size=10.5, color=INK, bold=True)
    add_picture_fit(slide, assets["returns"], 0.75, 2.55, 6.3, 3.85)

    # hero stat
    add_text(slide, 7.45, 1.8, 5.3, 0.25, "BTC · лучшая доходность", size=9.5, color=SLATE, bold=True)
    add_text(slide, 7.45, 2.05, 5.3, 0.75, "−47,22%", size=40, color=AMBER, bold=True)
    add_text(
        slide, 7.45, 2.78, 5.3, 0.4,
        "DOT — худшая доходность: −73,16%\nLINK — следующий: −47,60%",
        size=8.5, color=SLATE, line_spacing=1.1,
    )

    # stat grid
    grid = [
        ("48,44%", "BTC · минимальная волатильность"),
        ("−77,74%", "DOT · максимальная просадка"),
        ("0,0905%", "среднее расхождение бирж"),
        ("0,9421%", "максимальное расхождение (DOT)"),
    ]
    for i, (value, label) in enumerate(grid):
        col, row = i % 2, i // 2
        x = 7.45 + col * 2.65
        y = 3.2 + row * 1.05
        add_text(slide, x, y, 2.4, 0.35, value, size=20, color=INK, bold=True)
        add_text(slide, x, y + 0.36, 2.4, 0.4, label, size=8.2, color=SLATE, line_spacing=1.05)

    add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, 7.45, 5.4, 5.3, 0.95, fill=TEAL_LIGHT, line=None, radius=0.06)
    add_text(
        slide, 7.65, 5.53, 4.9, 0.7,
        "BTC — наименее рискованный, DOT — самый рискованный; "
        "цены двух бирж согласованы.",
        size=9.5, color=INK, line_spacing=1.1,
    )
    add_text(
        slide, 0.65, 6.78, 11.9, 0.2,
        "BTC — 1,35 млрд USDT/день; расхождение = |Binance − Bitstamp| / Bitstamp × 100%",
        size=7.6, color=MUTED,
    )
    add_footer(slide)
    add_page_number(slide, 6)
    return slide


def slide_ai(prs, assets):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, DARK)
    add_section_label(slide, "ИИ и выводы", color=TEAL_BRIGHT)
    add_title(slide, "Koda: ИИ как ускоритель, а не замена анализа", color=WHITE)
    add_text(
        slide, 0.65, 1.45, 11.5, 0.3,
        "Три этапа, на которых ИИ помог, и три проверки, которые сделал человек",
        size=11, color=LIGHT_TEXT,
    )

    add_shape(slide, MSO_SHAPE.OVAL, 10.9, 5.15, 2.4, 2.4, fill=None, line=RGBColor(0x1F, 0x3A, 0x4A), line_width=0.75)

    items = [
        ("01", "Данные", ["поиск дефектов дедупликации", "детерминированная стратегия", "14 700 строк → 7 400 уникальных"], "20 конфликтов · 7 400 строк"),
        ("02", "Аналитика", ["единая формула расхождения", "набор метрик и выводов", "6 метрик и единая формула"], "CSV и графики совпадают"),
        ("03", "Визуализация", ["типы графиков и читаемость", "единицы и подписи осей", "4 графика в PNG 300 dpi"], "4 PNG проверены визуально"),
    ]
    for i, (number, title, lines, check) in enumerate(items):
        x = 0.65 + i * 3.8
        add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.05, 3.55, 3.25, fill=DARK2, line=DARK_LINE, radius=0.05)
        add_text(slide, x + 0.25, 2.22, 0.6, 0.3, number, size=18, color=TEAL_BRIGHT, bold=True)
        add_text(slide, x + 0.25, 2.62, 3.0, 0.3, title, size=14, color=WHITE, bold=True)
        add_text(slide, x + 0.25, 3.05, 3.0, 0.8, "\n".join(lines), size=9.5, color=LIGHT_TEXT, line_spacing=1.2)
        add_text(slide, x + 0.25, 4.28, 3.0, 0.25, "проверено вручную", size=8.5, color=RGBColor(0xF2, 0xB8, 0x4B), bold=True)
        add_text(slide, x + 0.25, 4.55, 3.0, 0.4, check, size=8.5, color=MUTED, line_spacing=1.1)

    add_text(slide, 0.65, 5.75, 9.6, 0.55, "10 активов. 2 биржи. 7 400 наблюдений.", size=24, color=WHITE, font=DISPLAY, bold=True)
    add_text(
        slide, 0.65, 6.28, 9.8, 0.35,
        "Один воспроизводимый анализ — от сырых свечей до выводов о риске.",
        size=11, color=LIGHT_TEXT,
    )
    add_text(
        slide, 0.65, 6.78, 9.8, 0.2,
        "CryptoAnalytics 2.0 · 2026 · Python / Pandas / NumPy / Matplotlib",
        size=8.5, color=MUTED,
    )
    add_page_number(slide, 7, dark=True)
    return slide


def build():
    ASSETS.mkdir(parents=True, exist_ok=True)
    assets = build_assets()

    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slides = [
        slide_cover(prs, assets),
        slide_context(prs, assets),
        slide_architecture(prs, assets),
        slide_cleaning(prs, assets),
        slide_dashboard(prs, assets),
        slide_results(prs, assets),
        slide_ai(prs, assets),
    ]
    notes = [
        "Тема проекта, масштаб исследования и два источника данных.",
        "Почему важен сравнительный анализ, цель проекта и структура датасета: 10 активов, 2 биржи, 14 700 строк.",
        "Стек Python и конвейер обработки: данные, очистка, анализ, визуализация. Koda помогал на трёх этапах.",
        "Очистка данных: 14 700 строк, 7 400 уникальных записей, 7 320 в анализе. Основной датасет чистый; демо-копия с 31 дефектом обрабатывается отдельно.",
        "Четыре сигнала: просадка, риск и доходность, расхождение цен, торговый объём.",
        "Ключевые результаты: BTC −47,22%, DOT −73,16%, среднее расхождение 0,0905%, максимум 0,9421%.",
        "Koda на трёх этапах; все предложения проверены по данным и коду. Итог: воспроизводимый анализ 10 активов на двух биржах.",
    ]
    for slide, note in zip(slides, notes):
        slide.notes_slide.notes_text_frame.text = note

    prs.save(OUTPUT)
    print(f"Презентация сохранена: {OUTPUT}")
    print(f"Ассеты: {ASSETS}")


if __name__ == "__main__":
    build()
