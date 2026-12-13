"""Сборка презентации проекта CryptoAnalytics (7 слайдов).

Запуск: python tools/build_presentation.py
Результат: results/presentation.pptx
"""

from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

BASE = Path(__file__).resolve().parent.parent
CHARTS = BASE / "results" / "charts"
OUTPUT = BASE / "results" / "presentation.pptx"

DARK = RGBColor(0x1F, 0x29, 0x33)
ACCENT = RGBColor(0x2F, 0x6D, 0xB5)
MUTED = RGBColor(0x5B, 0x6B, 0x7B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF4, 0xF7, 0xFA)


def add_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])  # blank


def background(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def title_bar(slide, text, subtitle=None):
    bar = slide.shapes.add_shape(
        1, 0, 0, SLIDE_W, Inches(1.1)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()

    tf = bar.text_frame
    tf.margin_left = Inches(0.4)
    tf.vertical_anchor = 3  # middle
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = WHITE

    if subtitle:
        box = slide.shapes.add_textbox(
            Inches(0.4), Inches(1.2), SLIDE_W - Inches(0.8),
            Inches(0.5)
        )
        p = box.text_frame.paragraphs[0]
        p.text = subtitle
        p.font.size = Pt(15)
        p.font.italic = True
        p.font.color.rgb = MUTED


SLIDE_W = Inches(13.333)


def bullets(slide, items, top=1.8, left=0.6, width=12.2, size=17):
    height = min(4.8, 7.5 - top - 0.3)  # не выходить за пределы слайда
    box = slide.shapes.add_textbox(
        Inches(left), Inches(top), Inches(width), Inches(height)
    )
    tf = box.text_frame
    tf.word_wrap = True
    for i, (text, level) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = ("• " if level == 0 else "– ") + text
        p.level = level
        p.font.size = Pt(size - level * 2)
        p.font.color.rgb = DARK if level == 0 else MUTED
        p.space_after = Pt(8)
    return box


def picture(slide, path, left, top, max_width, max_height):
    """Картинка с сохранением пропорций, вписанная в ячейку и центрированная."""
    from PIL import Image

    with Image.open(path) as img:
        iw, ih = img.size
    scale = min(max_width * 914400 / iw, max_height * 914400 / ih)
    w, h = iw * scale / 914400, ih * scale / 914400
    slide.shapes.add_picture(
        str(path),
        Inches(left + (max_width - w) / 2),
        Inches(top + (max_height - h) / 2),
        width=Inches(w), height=Inches(h),
    )


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # Слайд 1 — название и актуальность
    s = add_slide(prs)
    background(s, LIGHT)
    big = s.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(11.7), Inches(1.6))
    p = big.text_frame.paragraphs[0]
    p.text = "CryptoAnalytics"
    p.font.size = Pt(48)
    p.font.bold = True
    p.font.color.rgb = ACCENT
    p2 = big.text_frame.add_paragraph()
    p2.text = "Сравнительный анализ десяти криптовалют"
    p2.font.size = Pt(24)
    p2.font.color.rgb = DARK
    bullets(s, [
        ("Актуальность: высокая волатильность рынка требует объективных", 0),
        ("показателей доходности и риска, а не сравнения цен.", 0),
        ("Сопоставление двух независимых бирж проверяет корректность цен.", 0),
    ], top=4.2, size=16)

    # Слайд 2 — цель, задачи, данные
    s = add_slide(prs)
    title_bar(s, "Цель, задачи и исходные данные")
    bullets(s, [
        ("Цель: сравнить 10 криптовалют по историческим дневным данным за год.", 0),
        ("Задачи:", 0),
        ("загрузка и очистка данных Binance и Bitstamp;", 1),
        ("расчёт доходности, волатильности, просадки, объёмов;", 1),
        ("сверка цен двух бирж;", 1),
        ("4 графика и выводы.", 1),
        ("Данные: 10 монет, 2 биржи, период ~365 дней, CSV + публичные API.", 0),
    ])

    # Слайд 3 — источники и библиотеки
    s = add_slide(prs)
    title_bar(s, "Источники данных и библиотеки")
    bullets(s, [
        ("Binance — публичный /api/v3/klines, котировка USDT, без ключа.", 0),
        ("Bitstamp — публичный /api/v2/ohlc, котировка USD, без ключа.", 0),
        ("Pandas — загрузка, очистка, фильтрация, сортировка, группировка.", 0),
        ("NumPy — статистика: std, cummax, sqrt, просадка.", 0),
        ("Matplotlib — четыре графика с заголовками и подписями осей.", 0),
        ("Requests — загрузка данных при обновлении; Rich — консольный вывод.", 0),
    ])

    # Слайд 4 — обработка и аналитика
    s = add_slide(prs)
    title_bar(s, "Обработка данных и аналитические методы")
    bullets(s, [
        ("Очистка: типы, пропуски, дубликаты, проверка OHLC, сортировка.", 0),
        ("14 700 строк → 7 400 уникальных; 20 конфликтов разрешены детерминированно.", 0),
        ("Доходность за период = (P_end / P_start − 1) × 100 %.", 0),
        ("Волатильность = std дневной доходности × √365.", 0),
        ("Макс. просадка = min(P / cummax(P) − 1) × 100 %.", 0),
        ("Сверка бирж = |P_binance − P_bitstamp| / P_bitstamp × 100 %.", 0),
    ])

    # Слайд 5 — графики (сетка 2×2, ячейки 6.05×2.95 дюйма без перекрытий)
    s = add_slide(prs)
    title_bar(s, "Четыре графика и их назначение")
    picture(s, CHARTS / "drawdown_curves.png", 0.4, 1.30, 6.05, 2.95)
    picture(s, CHARTS / "risk_return.png", 6.85, 1.30, 6.05, 2.95)
    picture(s, CHARTS / "source_price_diff.png", 0.4, 4.35, 6.05, 2.95)
    picture(s, CHARTS / "trading_volume.png", 6.85, 4.35, 6.05, 2.95)

    # Слайд 6 — результаты
    s = add_slide(prs)
    title_bar(s, "Основные результаты исследования")
    bullets(s, [
        ("За год все 10 активов показали отрицательную доходность.", 0),
        ("Наибольшая доходность — BTC (−47 %), наименьшая — DOT (−73 %).", 0),
        ("Наименьший риск — BTC (годовая волатильность 48 %).", 0),
        ("Наибольший риск — DOT (волатильность 82 %, просадка −78 %).", 0),
        ("Среднее расхождение цен Binance и Bitstamp ≈ 0.09 %.", 0),
        ("Наибольший оборот — BTC (≈1.35 млрд USDT/день).", 0),
    ])

    # Слайд 7 — ИИ и заключение
    s = add_slide(prs)
    title_bar(s, "Применение ИИ и заключение")
    bullets(s, [
        ("ИИ применялся на этапах: обработка данных, методы анализа, визуализация.", 0),
        ("Предложения проверялись запуском программы и сверкой с данными.", 0),
        ("Заключение: программа корректно обрабатывает данные, считает", 0),
        ("показатели и строит графики; два источника дают согласованные цены.", 0),
        ("Результаты описывают один исторический период и не являются прогнозом.", 0),
    ])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUTPUT)
    print(f"Презентация сохранена: {OUTPUT}")
    return OUTPUT


if __name__ == "__main__":
    build()
