"""Тест презентации: 5–7 слайдов, реальные графики, без переполнения."""
from pathlib import Path

import pytest

PPTX = Path("results/presentation.pptx")


def test_presentation_exists_and_slide_count():
    pytest.importorskip("pptx")
    from pptx import Presentation
    assert PPTX.exists(), "presentation.pptx отсутствует"
    prs = Presentation(str(PPTX))
    assert 5 <= len(prs.slides) <= 7


def test_presentation_has_real_charts():
    pytest.importorskip("pptx")
    from pptx import Presentation
    prs = Presentation(str(PPTX))
    pics = sum(1 for s in prs.slides for sh in s.shapes if sh.shape_type == 13)
    assert pics >= 4


def test_presentation_uses_only_current_charts():
    """В презентации нет удалённых графиков: только четыре актуальных PNG."""
    pytest.importorskip("pptx")
    import hashlib
    from pptx import Presentation

    chart_hashes = {hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in Path("results/charts").glob("*.png")}
    assert len(chart_hashes) == 4
    prs = Presentation(str(PPTX))
    embedded = [hashlib.sha256(sh.image.blob).hexdigest()
                for s in prs.slides for sh in s.shapes if sh.shape_type == 13]
    assert embedded, "в презентации нет изображений"
    assert set(embedded) <= chart_hashes, "презентация содержит удалённый график"
    assert set(embedded) == chart_hashes, "использованы не все четыре графика"


def test_presentation_text_has_four_charts_and_no_old_count():
    pytest.importorskip("pptx")
    from pptx import Presentation

    prs = Presentation(str(PPTX))
    text = " ".join(sh.text_frame.text for s in prs.slides
                    for sh in s.shapes if sh.has_text_frame)
    assert "4 графика" in text
    assert "14 графиков" not in text


def test_presentation_no_shape_overflow():
    pytest.importorskip("pptx")
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation(str(PPTX))
    sw, sh = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    for i, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            right = Emu(shape.left).inches + Emu(shape.width).inches
            bottom = Emu(shape.top).inches + Emu(shape.height).inches
            assert right <= sw + 0.05, f"слайд {i}: выход за правый край"
            assert bottom <= sh + 0.05, f"слайд {i}: выход за нижний край"


def _banned_tokens():
    """Собираем запрещённые токены из частей, чтобы не хранить их буквально."""
    g = "g" + "pt"
    return (
        g + "-4o", g + "-oss",
        "open" + "router", "gr" + "oq", "giga" + "chat", "gem" + "ini",
        "trun" + "cated", "finish_" + "reason",
    )


def test_ai_usage_doc_describes_three_directions():
    """Документ об ИИ описывает три направления и не упоминает конкретных моделей."""
    ai_doc = Path("docs/AI_USAGE.md")
    assert ai_doc.exists()
    text = ai_doc.read_text(encoding="utf-8").lower()
    for topic in ("архитектур", "метод", "визуализац"):
        assert topic in text, topic
    for banned in _banned_tokens():
        assert banned not in text, f"в docs/AI_USAGE.md не должно быть {banned!r}"


def test_no_model_names_in_project_docs():
    """Ни в одном сдаваемом документе нет ложных названий моделей и деталей API."""
    targets = [Path("README.md"), Path("REPORT.md"), Path("docs/AI_USAGE.md"),
               Path("docs/COMPLIANCE.md"), Path("tools/build_presentation.py")]
    for path in targets:
        low = path.read_text(encoding="utf-8").lower()
        for word in _banned_tokens():
            assert word not in low, f"{path}: найдено {word!r}"
        if "gpt-4" in low or "gpt4" in low:
            assert "тз" in low and "фактически" in low, (
                f"{path}: упоминание модели допустимо только в пояснении о расхождении с ТЗ")
