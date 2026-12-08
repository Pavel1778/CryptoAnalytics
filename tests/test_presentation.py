"""Тест презентации: 5–7 слайдов, реальные графики, без переполнения."""
import importlib.util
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
    assert pics >= 2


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
