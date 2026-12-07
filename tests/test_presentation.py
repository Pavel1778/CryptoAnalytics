"""Тесты генерации презентации и конфигурации CA для GigaChat."""
import importlib
from pathlib import Path

import pandas as pd
import pytest

from pptx import Presentation
from pptx.util import Emu


def test_presentation_builds_6_slides_with_charts(tmp_path, monkeypatch):
    import build_presentation as bp
    # строим во временную папку, чтобы не трогать результаты
    out = tmp_path / "presentation.pptx"
    monkeypatch.setattr(bp, "OUT", out)
    path = bp.build()
    assert path.exists()
    prs = Presentation(str(path))
    assert 5 <= len(prs.slides) <= 7  # требование ТЗ: 5–7 слайдов
    total_pics = sum(1 for s in prs.slides for sh in s.shapes if sh.shape_type == 13)
    assert total_pics == 6  # 6 графиков встроено в слайды


def test_presentation_no_shape_overflow(tmp_path, monkeypatch):
    import build_presentation as bp
    out = tmp_path / "presentation.pptx"
    monkeypatch.setattr(bp, "OUT", out)
    bp.build()
    prs = Presentation(str(out))
    sw, sh = Emu(prs.slide_width).inches, Emu(prs.slide_height).inches
    for idx, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            right = Emu(shape.left).inches + Emu(shape.width).inches
            bottom = Emu(shape.top).inches + Emu(shape.height).inches
            assert right <= sw + 0.05, f"slide {idx}: фигура выходит за правый край"
            assert bottom <= sh + 0.05, f"slide {idx}: фигура выходит за нижний край"


def test_gigachat_default_ca_bundle_configured():
    import config
    # по умолчанию должен быть указан встроенный бандл (если файл существует)
    assert config.GIGACHAT_CA_BUNDLE
    assert Path(config.GIGACHAT_CA_BUNDLE).exists()
    # TLS не отключается
    assert config.GIGACHAT_CA_BUNDLE.endswith(".pem")
