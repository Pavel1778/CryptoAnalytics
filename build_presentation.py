"""Сборка презентации CryptoAnalytics 2.0 (6 слайдов) из реальных данных и графиков.

Стиль: тёмный графитовый фон, белая типографика, один спокойный акцент (лазурный).
Слайды содержат только реальные цифры из датасета и реальные графики проекта.
"""
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

from modules.analysis import build_summary, calculate_drawdowns, key_insights

BASE = Path(__file__).resolve().parent
CHARTS = BASE / "results" / "charts"
OUT = BASE / "results" / "presentation.pptx"

# --- палитра: графит + белый + один акцент ---
BG = RGBColor(0x1E, 0x24, 0x2B)        # глубокий сине-серый графит
BG_SOFT = RGBColor(0x27, 0x2E, 0x37)   # панель
ACCENT = RGBColor(0x4E, 0xA8, 0xE0)    # спокойный лазурный
WHITE = RGBColor(0xF2, 0xF5, 0xF8)
MUTED = RGBColor(0x9A, 0xA6, 0xB2)
FONT_NAME = "Calibri"  # поддерживает кириллицу, есть в PowerPoint/LibreOffice

W = Inches(13.333)
H = Inches(7.5)


def _slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(1, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    return s


def _text(slide, left, top, width, height, text, size, color=WHITE,
          bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.0):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.name = FONT_NAME
        p.font.color.rgb = color
        p.line_spacing = spacing
    return box


def _rule(slide, left, top, width, color=ACCENT, height=0.05):
    bar = slide.shapes.add_shape(1, Inches(left), Inches(top), Inches(width), Inches(height))
    bar.fill.solid()
    bar.fill.fore_color.rgb = color
    bar.line.fill.background()
    bar.shadow.inherit = False
    return bar


def _card(slide, left, top, width, height, fill=BG_SOFT):
    c = slide.shapes.add_shape(1, Inches(left), Inches(top), Inches(width), Inches(height))
    c.fill.solid()
    c.fill.fore_color.rgb = fill
    c.line.fill.background()
    c.shadow.inherit = False
    return c


def _header(slide, title, subtitle=None):
    _text(slide, 0.7, 0.45, 12, 0.7, title, 30, WHITE, bold=True)
    if subtitle:
        _text(slide, 0.7, 1.15, 12, 0.5, subtitle, 15, MUTED)
    _rule(slide, 0.7, 1.72, 1.6)


def _stat(slide, left, top, value, label, color=ACCENT):
    """Крупная цифра + подпись (KPI-блок)."""
    _text(slide, left, top, 3.0, 0.8, value, 30, color, bold=True)
    _text(slide, left, top + 0.75, 3.0, 0.5, label, 12, MUTED)


def _picture(slide, path, left, top, width):
    """Вставить график с тонкой рамкой, чтобы он смотрелся как оформленная вставка."""
    if Path(path).exists():
        pic = slide.shapes.add_picture(str(path), Inches(left), Inches(top), width=Inches(width))
        pic.line.color.rgb = RGBColor(0x3A, 0x44, 0x50)
        pic.line.width = Pt(0.75)
        return pic
    return None


def _footer(slide, idx, total=6):
    _text(slide, 0.7, 7.0, 8, 0.35, "CryptoAnalytics 2.0 · сравнительный анализ криптовалют",
          10, MUTED)
    _text(slide, 11.9, 7.0, 0.9, 0.35, f"{idx} / {total}", 10, MUTED, align=PP_ALIGN.RIGHT)


def _load_ai(history_dir):
    import json
    files = sorted(Path(history_dir).glob("ai_analysis_*.json")) if Path(history_dir).exists() else []
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None


def build():
    df = pd.read_csv(BASE / "data" / "processed_data.csv", parse_dates=["date"])
    summary = build_summary(df)
    dd = calculate_drawdowns(df)
    ins = key_insights(summary)
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    n_records = len(df)
    n_assets = df["coin"].nunique()

    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H

    # ---------- Слайд 1: титул ----------
    s = _slide(prs)
    _rule(s, 0.9, 2.05, 2.0)
    _text(s, 0.9, 2.25, 11.5, 1.4, "Сравнительный анализ\nкриптовалют", 46, WHITE, bold=True,
          spacing=1.05)
    _text(s, 0.9, 4.35, 11.5, 0.6, "BTC · ETH · SOL · BNB · XRP", 22, ACCENT, bold=True)
    _text(s, 0.9, 5.05, 11.5, 0.5,
          "Pandas · NumPy · Matplotlib · ИИ на двух этапах", 16, MUTED)
    _text(s, 0.9, 5.55, 11.5, 0.5, f"Данные Binance · {period}", 14, MUTED)

    # ---------- Слайд 2: цель и данные ----------
    s = _slide(prs)
    _header(s, "Цель и данные", "Что сравниваем и на каких данных")
    _text(s, 0.7, 2.0, 11.9, 0.8,
          "Сравнить пять криптоактивов по доходности, риску и обороту "
          "за единый исторический период.", 18, WHITE)
    _stat(s, 0.7, 3.1, str(n_records), "записей в датасете")
    _stat(s, 3.85, 3.1, str(n_assets), "криптовалюты")
    _stat(s, 6.95, 3.1, "Binance", "источник (API без ключа)")
    _stat(s, 10.05, 3.1, f"{df['date'].nunique()} дн.", "глубина истории")
    _card(s, 0.7, 4.6, 12.0, 1.6)
    _text(s, 1.0, 4.8, 11.4, 1.3,
          "Данные: дневные свечи OHLCV. Для оборота используется quote_volume — "
          "объём в USDT, а не количество монет.", 15, MUTED)

    # ---------- Слайд 3: методика ----------
    s = _slide(prs)
    _header(s, "Методика", "От сырых данных к показателям")
    steps = [
        ("01  Очистка", "Типы, пропуски, дубликаты (date, coin), нулевые/отрицательные цены."),
        ("02  Расчёты", "Дневная доходность, накопленный максимум и просадка — по каждой монете."),
        ("03  Сводка", "Доходность за период, волатильность (std, ddof=1), цены, оборот USDT."),
        ("04  Визуализация", "Семь основных графиков Matplotlib и двухэтапный ИИ-анализ."),
    ]
    y = 2.0
    for title, desc in steps:
        _card(s, 0.7, y, 12.0, 1.05)
        _text(s, 1.0, y + 0.12, 3.0, 0.8, title, 16, ACCENT, bold=True)
        _text(s, 4.0, y + 0.15, 8.5, 0.8, desc, 14, WHITE)
        y += 1.18

    # ---------- Слайд 4: динамика рынка ----------
    s = _slide(prs)
    _header(s, "Динамика рынка", "Нормализованная цена (база 100) и доходность за период")
    _picture(s, CHARTS / "price_dynamics.png", 0.7, 1.95, 6.1)
    _picture(s, CHARTS / "period_return.png", 7.0, 1.95, 5.7)
    _text(s, 0.7, 6.35, 12.0, 0.6,
          f"Все активы снизились за период. Лучший результат — {ins.get('best_return', '—')}, "
          f"худший — {ins.get('worst_return', '—')}.", 13, MUTED)

    # ---------- Слайд 5: волатильность и риски ----------
    s = _slide(prs)
    _header(s, "Волатильность и риски", "Волатильность · оборот в USDT · просадка · риск/доходность")
    _picture(s, CHARTS / "volatility.png", 0.7, 1.95, 3.0)
    _picture(s, CHARTS / "trading_volume.png", 3.85, 1.95, 3.0)
    _picture(s, CHARTS / "max_drawdown.png", 7.0, 1.95, 3.0)
    _picture(s, CHARTS / "risk_return.png", 10.15, 1.95, 2.9)
    _text(s, 0.7, 6.35, 12.0, 0.6,
          f"Наибольшая волатильность — {ins.get('highest_volatility', '—')}, "
          f"наибольшая просадка — {ins.get('max_drawdown', '—')}.", 13, MUTED)

    # ---------- Слайд 6: ИИ-анализ и выводы ----------
    s = _slide(prs)
    _header(s, "ИИ-анализ и выводы", "Два независимых этапа: анализ и перекрёстная проверка")
    ai = _load_ai(BASE / "results" / "ai_history")
    left_rows = []
    if ai and ai.get("stages"):
        st1 = ai["stages"].get("stage1", {})
        st2 = ai["stages"].get("stage2", {})
        left_rows = [
            f"Этап 1 — анализ: {st1.get('provider', '—')} · {st1.get('model', '—')}",
            f"Этап 2 — проверка: {st2.get('provider', '—')} · {st2.get('model', '—')}",
        ]
        verdict = (ai.get("stage2_verdict") or {}).get("verdict")
        if verdict:
            left_rows.append(f"Вердикт проверки: {verdict}")
    else:
        left_rows = ["ИИ-анализ запускается пунктом меню 6 при наличии ключей провайдеров."]
    _card(s, 0.7, 2.0, 6.0, 3.6)
    _text(s, 1.0, 2.2, 5.4, 3.2, "\n".join(left_rows), 15, WHITE, spacing=1.3)

    _card(s, 7.0, 2.0, 5.7, 3.6)
    _text(s, 7.3, 2.2, 5.1, 0.5, "Ключевые выводы", 15, ACCENT, bold=True)
    _text(s, 7.3, 2.7, 5.1, 2.7,
          f"• Лучшая доходность: {ins.get('best_return', '—')}\n"
          f"• Наибольшая волатильность: {ins.get('highest_volatility', '—')}\n"
          f"• Максимальная просадка: {ins.get('max_drawdown', '—')}",
          13, WHITE, spacing=1.4)
    _text(s, 0.7, 6.0, 12.0, 0.6,
          "Числовые расчёты программы первичны; ИИ интерпретирует их и проходит проверку вторым этапом.",
          13, MUTED)

    # футеры на всех слайдах, кроме титула
    for i, sl in enumerate(prs.slides, start=1):
        if i > 1:
            _footer(sl, i)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"Презентация сохранена: {path}")
