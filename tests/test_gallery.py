"""Галерея графиков: index.html, каталог, ссылки."""
import json
from pathlib import Path

from modules.gallery import build_gallery, CATALOG


def test_gallery_build(tmp_path):
    # создаём пустые PNG-файлы с именами из каталога
    for f, *_ in CATALOG:
        (tmp_path / f).write_bytes(b"\x89PNG\r\n")
    res = build_gallery(CATALOG, tmp_path)
    assert res["count"] == len(CATALOG)
    html = Path(res["index"]).read_text(encoding="utf-8")
    assert html.count('<figure class="card">') == len(CATALOG)
    data = json.loads(Path(res["catalog"]).read_text(encoding="utf-8"))
    assert len(data) == len(CATALOG)
    assert all("file" in d and "category" in d for d in data)


def test_gallery_skips_missing(tmp_path):
    # только первый файл существует
    f0 = CATALOG[0][0]
    (tmp_path / f0).write_bytes(b"\x89PNG\r\n")
    res = build_gallery(CATALOG, tmp_path)
    assert res["count"] == 1
