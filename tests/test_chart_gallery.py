"""Тесты галереи графиков и профессиональной темы."""
from pathlib import Path

import pandas as pd
import pytest

from modules.processing import process_data
from modules import chart_style as cs
from modules import chart_gallery as cg
from modules.gallery_build import build_all


def _df(n=40):
    dates = pd.date_range("2025-01-01", periods=n).date
    rows = []
    for coin, base in [("BTC", 40000), ("ETH", 2000), ("SOL", 100), ("BNB", 300), ("XRP", 0.5)]:
        for i, d in enumerate(dates):
            p = base * (1 + 0.01 * i)
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p * 0.99, "high": p * 1.02, "low": p * 0.98, "close": p,
                         "volume": 1000 + i, "quote_volume": p * 1000, "trades": 500})
    return process_data(pd.DataFrame(rows))


def test_palette_and_formatters():
    assert cs.coin_color("BTC") == cs.COIN_COLORS["BTC"]
    assert cs.fmt_volume_usd(1.5e9) == "1.5B"
    assert cs.fmt_volume_usd(2.3e6) == "2M"
    assert cs.fmt_price(43000) == "43,000"
    assert cs.fmt_price(0.7698) == "0.7698"
    assert cs.coin_sequence(["XRP", "BTC", "ETH"]) == ["BTC", "ETH", "XRP"]


def test_gallery_builds_many_charts(tmp_path):
    df = _df()
    catalog = cg.build_gallery(df, tmp_path)
    assert len(catalog) >= 30  # широкая галерея
    pngs = list(Path(tmp_path).glob("*.png"))
    assert len(pngs) == len(catalog)
    for p in pngs:
        assert p.stat().st_size > 3000, f"{p.name} пустой/крошечный"


def test_gallery_html_readme_catalog(tmp_path):
    df = _df()
    catalog = cg.build_gallery(df, tmp_path)
    paths = build_all(catalog, tmp_path)
    for key in ("index", "readme", "catalog"):
        assert paths[key].exists()
    html = paths["index"].read_text(encoding="utf-8")
    assert html.count('<figure class="card">') == len(catalog)
    assert "<img " in html and "a1_close_lines.png" in html
    import json
    data = json.loads(paths["catalog"].read_text(encoding="utf-8"))
    assert len(data) == len(catalog)
    assert all("title" in d and "category" in d for d in data)


def test_gallery_categories_present(tmp_path):
    df = _df()
    catalog = cg.build_gallery(df, tmp_path)
    cats = {c["category"] for c in catalog}
    for expected in ("Динамика цены", "Доходность", "Волатильность и риск",
                     "Торговая активность", "Доп. аналитика"):
        assert expected in cats


def test_no_forbidden_indicators():
    """Галерея не должна ВЫЧИСЛЯТЬ запрещённые метрики (проверяем код, не докстринги)."""
    import ast
    tree = ast.parse(Path(cg.__file__).read_text(encoding="utf-8"))
    doc_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                doc_nodes.add(id(body[0].value))
    used = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_nodes:
            used.append(node.value.lower())
    joined = " ".join(used)
    for banned in ("correlation", "rsi", "sma_7", "sma_30"):
        assert banned not in joined, f"найден запрещённый индикатор: {banned}"
