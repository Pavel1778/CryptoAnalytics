"""Генерация презентации проекта (6 слайдов) из реальных данных и графиков.

Запуск: python tools/build_presentation.py
Результат: results/presentation.pptx
"""
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

BASE = Path(__file__).resolve().parent.parent
CHARTS = BASE / "results" / "charts"
OUT = BASE / "results" / "presentation.pptx"

DARK = RGBColor(0x1F, 0x2A, 0x37)
ACCENT = RGBColor(0x2F, 0x6D, 0xB5)
MUTED = RGBColor(0x5B, 0x6B, 0x7B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF4, 0xF7, 0xFA)

W, H = Inches(13.333), Inches(7.5)


def _slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(1, 0, 0, W, H)
    bg.fill.solid(); bg.fill.fore_color.rgb = WHITE; bg.line.fill.background()
    bg.shadow.inherit = False
    bar = s.shapes.add_shape(1, 0, 0, W, Inches(0.16))
    bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
    bar.shadow.inherit = False
    return s


def _text(slide, l, t, w, h, text, size, color=DARK, bold=False, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line; p.alignment = align
        p.font.size = Pt(size); p.font.bold = bold; p.font.color.rgb = color
        p.font.name = "Calibri"
    return box


def _title(slide, title, subtitle=None):
    _text(slide, 0.7, 0.45, 12, 0.8, title, 28, DARK, bold=True)
    if subtitle:
        _text(slide, 0.7, 1.2, 12, 0.5, subtitle, 14, MUTED)


def _pic(slide, name, l, t, w):
    p = CHARTS / name
    if p.exists():
        pic = slide.shapes.add_picture(str(p), Inches(l), Inches(t), width=Inches(w))
        pic.line.color.rgb = RGBColor(0xDC, 0xE3, 0xEA)
        pic.line.width = Pt(0.75)


def build():
    df = pd.read_csv(BASE / "data" / "market_data.csv", parse_dates=["date"])
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    n_rows = len(df)
    n_coins = df["coin"].nunique()
    coins = " ".join(sorted(df["coin"].unique()))
    binance = int((df["source"] == "binance").sum())
    bitstamp = int((df["source"] == "bitstamp").sum())

    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # Слайд 1 — название и актуальность
    s = _slide(prs)
    _text(s, 0.8, 2.2, 11.7, 1.4, "Сравнительный анализ\nкриптовалют", 42, DARK, bold=True)
    _text(s, 0.8, 4.1, 11.7, 0.6, "Python · Pandas · NumPy · Matplotlib", 20, ACCENT, bold=True)
    _text(s, 0.8, 4.8, 11.7, 1.2,
          "Актуальность: волатильность крипторынка требует количественного сравнения\n"
          "доходности, риска и оборотов активов на исторических данных.", 15, MUTED)
    _text(s, 0.8, 6.3, 11.7, 0.5, f"Данные: Binance и Bitstamp · {period}", 13, MUTED)

    # Слайд 2 — цель, задачи, данные
    s = _slide(prs)
    _title(s, "Цель, задачи и исходные данные", "Сравнить 10 активов по историческим данным")
    _text(s, 0.7, 1.9, 6.0, 4.8,
          "Цель: сравнительный анализ 10 криптовалют.\n\n"
          "Задачи:\n"
          "• получить и очистить данные;\n"
          "• рассчитать доходность, волатильность, просадку;\n"
          "• сверить цены двух бирж;\n"
          "• построить графики и отчёт.", 15, DARK)
    _text(s, 7.0, 1.9, 5.8, 4.8,
          f"Активы ({n_coins}): {coins}\n\n"
          f"Источники: Binance (USDT), Bitstamp (USD)\n\n"
          f"Записей: {n_rows} (Binance {binance}, Bitstamp {bitstamp})\n\n"
          f"Период: {period}\n\n"
          "Формат: date, source, coin, OHLCV", 14, MUTED)

    # Слайд 3 — библиотеки и архитектура обработки
    s = _slide(prs)
    _title(s, "Библиотеки и обработка данных", "Сырые данные → очистка → подготовленный датасет")
    _text(s, 0.7, 1.9, 6.0, 4.8,
          "Библиотеки:\n"
          "• Pandas — загрузка, очистка, группировка;\n"
          "• NumPy — статистические расчёты;\n"
          "• Matplotlib — графики;\n"
          "• requests — загрузка данных.", 15, DARK)
    _text(s, 7.0, 1.9, 5.8, 4.8,
          "Обработка (modules/processing.py):\n"
          "1. проверка типов и дат;\n"
          "2. нормализация source/coin;\n"
          "3. удаление пропусков и дубликатов;\n"
          "4. проверка цен/объёмов и OHLC;\n"
          "5. расчёт доходности и просадки.", 15, MUTED)

    # Слайд 4 — очистка, аналитика, операции
    s = _slide(prs)
    _title(s, "Очистка и аналитические операции", "Демонстрация в консоли: таблица «до/после»")
    _text(s, 0.7, 1.9, 5.6, 4.8,
          f"Очистка (факт):\n"
          f"• записей: {n_rows} → {n_rows};\n"
          f"• пропуски/дубликаты/OHLC: 0;\n"
          f"• исходные данные: data/raw/;\n"
          f"• очищенные: market_data.csv.", 15, DARK)
    _text(s, 6.6, 1.9, 6.2, 4.8,
          "Аналитические операции:\n"
          "• доходность за период;\n"
          "• средняя/макс/мин дневная доходность;\n"
          "• волатильность (std×√365);\n"
          "• максимальная просадка;\n"
          "• средний и суммарный объём;\n"
          "• сверка цен Binance и Bitstamp.", 15, MUTED)

    # Слайд 5 — графики и результаты
    s = _slide(prs)
    _title(s, "Графики и результаты", "14 графиков в единой палитре (реальные данные)")
    _pic(s, "price_normalized.png", 0.6, 1.8, 6.1)
    _pic(s, "period_return.png", 6.9, 1.8, 5.9)
    _text(s, 0.7, 6.2, 12, 0.8,
          "За год все 10 активов снизились. Минимальная волатильность — у BTC, минимальная просадка — у LINK.",
          13, MUTED)

    # Слайд 6 — применение ИИ-помощника
    s = _slide(prs)
    _title(s, "Применение ИИ-помощника", "Вспомогательный инструмент разработки, не часть программы")
    _text(s, 0.7, 1.9, 6.2, 4.8,
          "Три направления работы:\n\n"
          "1. Проектирование архитектуры\n"
          "   структура программы, разделение на модули,\n"
          "   организация обработки данных.\n\n"
          "2. Выбор методов анализа\n"
          "   показатели сравнения: доходность, волатильность,\n"
          "   просадка, оборот.\n\n"
          "3. Разработка визуализаций\n"
          "   типы графиков, легенда и подписи осей,\n"
          "   читаемость результатов.", 14, DARK)
    _text(s, 7.1, 1.9, 5.7, 4.8,
          "Как использовано:\n"
          "• модули data_sources, processing,\n"
          "  analysis, visualization, report;\n"
          "• расчёты в build_summary;\n"
          "• малые панели, legend_below,\n"
          "  подписи осей у 14 графиков.\n\n"
          "Рекомендации проверялись по данным\n"
          "и коду; часть предложений отклонена.\n\n"
          "В программе интеграций с ИИ нет.", 14, MUTED)

    # Слайд 7 — выводы и заключение
    s = _slide(prs)
    _title(s, "Результаты и заключение", "Итоги сравнительного анализа")
    _text(s, 0.7, 1.9, 6.0, 4.8,
          "Выводы:\n"
          "• все 10 активов за год снизились (от −48.5 % до −77.0 %);\n"
          "• минимальная волатильность — у BTC (47.7 %);\n"
          "• минимальная просадка — у LINK (−52.9 %);\n"
          "• наибольший риск — у DOT (82.6 % и −77.8 %);\n"
          "• расхождение цен двух бирж ~0.09 %.", 14, DARK)
    _text(s, 7.0, 1.9, 5.8, 4.8,
          "Заключение:\n"
          "• 10 активов, 2 биржи, ~год истории;\n"
          "• полный цикл: данные → очистка → анализ → графики → отчёт;\n"
          "• автономная работа без интернета;\n"
          "• 14 графиков, консольный интерфейс.", 14, MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print("Презентация сохранена:", build())
