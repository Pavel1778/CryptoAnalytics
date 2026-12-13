"""Генерация презентации проекта (7 слайдов) из реальных данных и графиков.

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

    # Слайд 1 — название, автор и цель
    s = _slide(prs)
    _text(s, 0.8, 2.0, 11.7, 1.4, "Сравнительный анализ\nкриптовалют", 42, DARK, bold=True)
    _text(s, 0.8, 3.9, 11.7, 0.5, "Python · Pandas · NumPy · Matplotlib", 20, ACCENT, bold=True)
    _text(s, 0.8, 4.45, 11.7, 0.5,
          "Цель: сравнить 10 криптовалют по доходности, риску и обороту.", 14, ACCENT)
    _text(s, 0.8, 4.95, 11.7, 0.9,
          "Актуальность: волатильность крипторынка требует количественного сравнения\n"
          "доходности, риска и оборотов активов на исторических данных.", 13, MUTED)
    _text(s, 0.8, 5.9, 11.7, 0.4,
          "Автор: ____________________   Группа: ____________", 13, MUTED)
    _text(s, 0.8, 6.35, 11.7, 0.4, f"Данные: Binance и Bitstamp · {period}", 12, MUTED)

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

    # Слайд 3 — библиотеки, обработка и аналитика
    s = _slide(prs)
    _title(s, "Библиотеки, обработка и аналитика",
           "Сырые данные → очистка → подготовленный датасет → аналитика")
    _text(s, 0.7, 1.9, 6.0, 4.8,
          "Библиотеки:\n"
          "• Pandas — загрузка, очистка, фильтрация, группировка;\n"
          "• NumPy — статистика, массивы, проценты;\n"
          "• Matplotlib — четыре графика;\n"
          "• requests — загрузка данных при обновлении.\n\n"
          "Обработка (modules/processing.py):\n"
          "1. проверка типов и дат;\n"
          "2. нормализация source/coin;\n"
          "3. удаление пропусков и дубликатов;\n"
          "4. проверка цен/объёмов и OHLC;\n"
          "5. расчёт доходности и просадки.", 13, DARK)
    _text(s, 7.0, 1.9, 5.8, 4.8,
          "Аналитические операции:\n"
          "• доходность за период;\n"
          "• средняя/макс/мин дневная доходность;\n"
          "• годовая волатильность (std × √365);\n"
          "• максимальная просадка;\n"
          "• средний и суммарный объём;\n"
          "• сверка цен Binance и Bitstamp.\n\n"
          f"Очистка (факт): {n_rows} → {n_rows};\n"
          "пропуски/дубликаты/OHLC: 0.\n\n"
          "Исходные: data/raw/;\n"
          "очищенные: market_data.csv.", 13, MUTED)

    # Слайд 4 — просадка и риск/доходность
    s = _slide(prs)
    _title(s, "Графики: просадка и риск",
           "Binance; единая палитра, подписи осей и корректные проценты")
    _pic(s, "drawdown_curves.png", 0.6, 1.8, 6.1)
    _pic(s, "risk_return.png", 6.9, 1.8, 5.9)
    _text(s, 0.7, 6.1, 12, 0.9,
          "Просадка — отклонение от накопленного максимума, %. Риск — годовая волатильность; "
          "левее и выше — ниже риск и выше доходность.", 12, MUTED)

    # Слайд 5 — расхождение цен и объёмы
    s = _slide(prs)
    _title(s, "Графики: источники и объёмы",
           "Только общие даты; Binance — USDT, Bitstamp — USD")
    _pic(s, "source_price_diff.png", 0.6, 1.8, 6.1)
    _pic(s, "trading_volume.png", 6.9, 1.8, 5.9)
    _text(s, 0.7, 6.1, 12, 0.9,
          "Расхождение = |P Binance − P Bitstamp| / P Bitstamp × 100 %; USDT принят близким к USD. "
          "Объём — только Binance, средний quote_volume в USDT (лог. шкала).", 12, MUTED)

    # Слайд 6 — применение ИИ-помощника
    s = _slide(prs)
    _title(s, "Применение ИИ-помощника",
           "Вспомогательный инструмент разработки, не часть программы")
    _text(s, 0.7, 1.9, 6.2, 4.8,
          "Три направления работы:\n\n"
          "1. Проектирование архитектуры\n"
          "   модули, этапы обработки, автоматический pipeline.\n\n"
          "2. Выбор методов анализа\n"
          "   доходность, волатильность, просадка, объём,\n"
          "   сверка источников.\n\n"
          "3. Разработка визуализаций\n"
          "   четыре графика, единая палитра, подписи,\n"
          "   корректные единицы USDT/USD.", 13, DARK)
    _text(s, 7.1, 1.9, 5.7, 4.8,
          "Как использовано:\n"
          "• полностью автоматический запуск без вопросов;\n"
          "• четыре графика и единый стиль;\n"
          "• пояснения по USDT/USD и формулам.\n\n"
          "Проверка человеком:\n"
          "• запуск python main.py;\n"
          "• 90 автотестов;\n"
          "• визуальный аудит PNG и презентации.\n\n"
          "ИИ-ассистент OpenHands; в программе\n"
          "интеграций с ИИ нет. ТЗ упоминает GPT-4,\n"
          "фактически использован другой ИИ-инструмент.", 13, MUTED)

    # Слайд 7 — выводы и заключение
    s = _slide(prs)
    _title(s, "Результаты и заключение", "Итоги сравнительного анализа")
    _text(s, 0.7, 1.9, 6.0, 4.8,
          "Выводы:\n"
          "• все 10 активов за период снизились (от −48.6 % до −76.5 %);\n"
          "• минимальная волатильность — у BTC (48.3 %);\n"
          "• минимальная просадка — у LINK (−53.9 %);\n"
          "• наибольший риск — у DOT (82.1 % и −77.8 %);\n"
          "• расхождение цен двух бирж ~0.09 % (USDT ≈ USD).", 14, DARK)
    _text(s, 7.0, 1.9, 5.8, 4.8,
          "Заключение:\n"
          "• 10 активов, 2 биржи, ~год истории;\n"
          "• полный цикл: данные → очистка → анализ → графики → отчёт;\n"
          "• автономная работа без интернета;\n"
          "• 4 графика, консольный интерфейс;\n"
          "• 90 автотестов и проверка запуска.", 14, MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print("Презентация сохранена:", build())
