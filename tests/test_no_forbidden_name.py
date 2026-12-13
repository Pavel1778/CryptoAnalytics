"""Критическая проверка: в проекте нет запрещённого названия с версией 2.0."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".csv", ".json", ".html", ".yml", ".yaml",
                 ".toml", ".cfg", ".ini"}


def _forbidden_patterns():
    version = "2" + r"\.0"
    name = "Crypto" + "Analytics"
    return [re.compile(pattern, re.IGNORECASE) for pattern in (
        rf"{version}\s*{name}",
        rf"{name}\s*(?:v|version)?\s*{version}",
        rf"{version}\s*(?:Крипто|крипто)",
        rf"(?:Крипто|крипто)\s*{version}",
    )]


def _files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue
        yield path


def test_no_forbidden_project_name_in_text_files():
    for path in _files():
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in _forbidden_patterns():
            match = pattern.search(text)
            assert not match, f"{path}: найдено запрещённое название {match.group(0)!r}"


def test_no_forbidden_project_name_in_paths():
    for path in _files():
        for pattern in _forbidden_patterns():
            match = pattern.search(path.name)
            assert not match, f"{path}: запрещённое название в имени {match.group(0)!r}"


def test_no_forbidden_project_name_in_presentation():
    pytest.importorskip("pptx")
    from pptx import Presentation

    ppt = ROOT / "results" / "presentation.pptx"
    if not ppt.exists():
        pytest.skip("presentation.pptx отсутствует")
    prs = Presentation(str(ppt))
    cp = prs.core_properties
    texts = [cp.title, cp.subject, cp.author, cp.keywords, cp.comments, cp.category]
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)
    blob = "\n".join(str(text or "") for text in texts)
    for pattern in _forbidden_patterns():
        match = pattern.search(blob)
        assert not match, f"презентация: найдено запрещённое название {match.group(0)!r}"
