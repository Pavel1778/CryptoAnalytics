"""Сборка презентации на 6 слайдов из реальных данных и графиков проекта."""
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

from modules.analysis import build_summary, calculate_drawdowns

BASE = Path(__file__).resolve().parent
CHARTS = BASE / "results" / "charts"
OUT = BASE / "results" / "presentation.pptx"

DARK = RGBColor(0x1F, 0x2A, 0x44)
ACCENT = RGBColor(0x2E, 0x86, 0xDE)
GREY = RGBColor(0x55, 0x5F, 0x6D)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def _title(slide, text, subtitle=None):
    box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(12.3), Inches(0.9))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(30)
    p.font.bold = True
    p.font.color.rgb = DARK
    if subtitle:
        sub = slide.shapes.add_textbox(Inches(0.6), Inches(1.25), Inches(12.3), Inches(0.5))
        sp = sub.text_frame.paragraphs[0]
        sp.text = subtitle
        sp.font.size = Pt(16)
        sp.font.color.rgb = GREY


def _bullets(slide, items, left=0.7, top=1.9, width=12.1, height=4.9, size=17):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = "•  " + item
        p.font.size = Pt(size)
        p.font.color.rgb = DARK
        p.space_after = Pt(8)
    return box


def _accent_bar(slide):
    bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.33), Inches(0.18))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ACCENT
    bar.line.fill.background()


def _load_ai_summary(history_dir):
    """Краткие честные выводы по последнему двухэтапному прогону ИИ."""
    import json
    files = sorted(Path(history_dir).glob("ai_analysis_*.json")) if Path(history_dir).exists() else []
    if not files:
        return ["ИИ: запустите пункт 6 (нужен хотя бы один ключ провайдера)."]
    d = json.loads(files[-1].read_text(encoding="utf-8"))
    out = []
    stages = d.get("stages", {})
    for key, label in (("stage1", "Этап 1 (анализ)"), ("stage2", "Этап 2 (проверка)")):
        st = stages.get(key, {})
        if st.get("status") == "ok":
            out.append(f"{label}: {st.get('provider')} · {st.get('model')} — ответ получен.")
        else:
            err = st.get("error") or {}
            out.append(f"{label}: {st.get('provider')} — {err.get('kind', st.get('status'))}.")
    verdict = (d.get("stage2_verdict") or {}).get("verdict")
    if verdict:
        out.append(f"Вердикт этапа 2: {verdict}.")
    return out


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    df = pd.read_csv(BASE / "data" / "processed_data.csv", parse_dates=["date"])
    summary = build_summary(df)
    dd = calculate_drawdowns(df)
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    best = summary.iloc[0]
    worst = summary.iloc[-1]
    vol = summary.sort_values("volatility_pct").iloc[-1]

    # Слайд 1 — титул
    s = _blank(prs)
    _accent_bar(s)
    box = s.shapes.add_textbox(Inches(0.8), Inches(2.4), Inches(11.7), Inches(1.4))
    p = box.text_frame.paragraphs[0]
    p.text = "Сравнительный анализ криптовалют"
    p.font.size = Pt(44); p.font.bold = True; p.font.color.rgb = DARK
    sub = s.shapes.add_textbox(Inches(0.8), Inches(3.7), Inches(11.7), Inches(1.4))
    st = sub.text_frame; st.word_wrap = True
    st.paragraphs[0].text = "BTC · ETH · SOL · BNB · XRP"
    st.paragraphs[0].font.size = Pt(24); st.paragraphs[0].font.color.rgb = ACCENT
    p2 = st.add_paragraph()
    p2.text = "Pandas · NumPy · Matplotlib · ИИ через OpenRouter"
    p2.font.size = Pt(18); p2.font.color.rgb = GREY
    p3 = st.add_paragraph()
    p3.text = f"Период данных: {period} · Источник: Binance"
    p3.font.size = Pt(16); p3.font.color.rgb = GREY

    # Слайд 2 — задача и данные
    s = _blank(prs)
    _accent_bar(s)
    _title(s, "Задача и данные", "Что анализируем и на каких данных")
    _bullets(s, [
        "Цель: сравнить поведение пяти криптоактивов и показать применение Pandas/NumPy и ИИ.",
        "Источник: Binance, публичный /api/v3/klines (API-ключ не требуется).",
        f"Датасет: 5 активов × 90 дней = {len(df)} записей, {df.shape[1]} столбцов после обработки.",
        "Показатели: доходность, волатильность, просадка, цены, оборот торгов (USDT).",
        "Данные очищаются: пропуски, дубликаты, нулевые/отрицательные значения.",
    ])

    # Слайд 3 — методы
    s = _blank(prs)
    _accent_bar(s)
    _title(s, "Методы", "Расчёты отдельно по каждой монете")
    _bullets(s, [
        "Доходность за период = (последняя цена / первая цена − 1) × 100 %.",
        "Дневная доходность = процентное изменение к предыдущему закрытию.",
        "Волатильность = стандартное отклонение дневной доходности (ddof=1).",
        "Просадка = отклонение цены от накопленного максимума; макс. просадка — минимум.",
        "Оборот торгов — по quote_volume (USDT), а не по количеству монет.",
    ])

    # Слайд 4 — графики (2 изображения)
    s = _blank(prs)
    _accent_bar(s)
    _title(s, "Графики", "Динамика цен и доходность за период")
    s.shapes.add_picture(str(CHARTS / "price_dynamics.png"), Inches(0.5), Inches(1.7), width=Inches(6.1))
    s.shapes.add_picture(str(CHARTS / "period_return.png"), Inches(6.8), Inches(1.7), width=Inches(6.0))

    # Слайд 5 — графики (3 изображения)
    s = _blank(prs)
    _accent_bar(s)
    _title(s, "Графики", "Волатильность · оборот торгов · максимальная просадка")
    s.shapes.add_picture(str(CHARTS / "volatility.png"), Inches(0.4), Inches(1.7), width=Inches(4.1))
    s.shapes.add_picture(str(CHARTS / "trading_volume.png"), Inches(4.65), Inches(1.7), width=Inches(4.1))
    s.shapes.add_picture(str(CHARTS / "max_drawdown.png"), Inches(8.9), Inches(1.7), width=Inches(4.1))

    # Слайд 6 — ИИ и выводы (данные из последнего реального прогона ИИ, если есть)
    ai = _load_ai_summary(BASE / "results" / "ai_history")
    s = _blank(prs)
    _accent_bar(s)
    _title(s, "ИИ и выводы", "Два этапа: анализ + независимая проверка · 4 провайдера")
    bullets = [
        "Этап 1 — анализ показателей; этап 2 — независимая проверка другим провайдером.",
        "Провайдеры: Groq, Google Gemini, OpenRouter, GigaChat (единый интерфейс).",
        "Программа сверяет ответы с расчётами; промпты и ответы сохраняются в JSON.",
        f"Наиболее устойчив {best['coin']}: доходность {best['change_period_pct']:.1f} %, "
        f"просадка {best['max_drawdown_pct']:.1f} %.",
        f"Слабейший — {worst['coin']} ({worst['change_period_pct']:.1f} %). "
        f"Максимальная волатильность у {vol['coin']} ({vol['volatility_pct']:.2f} %).",
    ]
    bullets += ai
    _bullets(s, bullets, size=16)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"Презентация сохранена: {path}")
