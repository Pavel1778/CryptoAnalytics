"""Сборка HTML-галереи, README и JSON-каталога для графиков.

Использование:
    python -m modules.gallery_build
или из кода: build_gallery_page(df, output_dir).
"""
from __future__ import annotations

import html
import json
from collections import OrderedDict
from pathlib import Path

CATEGORY_ORDER = ["Динамика цены", "Доходность", "Волатильность и риск",
                  "Торговая активность", "Доп. аналитика"]


def _group(catalog):
    groups = OrderedDict((c, []) for c in CATEGORY_ORDER)
    for item in catalog:
        groups.setdefault(item["category"], []).append(item)
    return groups


def write_catalog_json(catalog, out_dir):
    path = Path(out_dir) / "chart_catalog.json"
    data = [{"file": i["file"], "title": i["title"], "category": i["category"],
             "description": i["description"], "note": i.get("note", "")} for i in catalog]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_readme(catalog, out_dir):
    groups = _group(catalog)
    lines = ["# Галерея графиков CryptoAnalytics", "",
             f"Всего графиков: **{len(catalog)}**. Все построены на реальных данных "
             "Binance (5 монет, дневные свечи).", "",
             "Открой `index.html` в браузере для удобного просмотра.", ""]
    for cat, items in groups.items():
        if not items:
            continue
        lines.append(f"## {cat}")
        lines.append("")
        for it in items:
            note = f" _{it['note']}_" if it.get("note") else ""
            lines.append(f"- **{it['title']}** (`{it['file']}`) — {it['description']}{note}")
        lines.append("")
    path = Path(out_dir) / "README.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _card_html(it):
    note = f'<p class="note">{html.escape(it["note"])}</p>' if it.get("note") else ""
    return (
        '<figure class="card">'
        f'<a href="{html.escape(it["file"])}" target="_blank" rel="noopener">'
        f'<img src="{html.escape(it["file"])}" alt="{html.escape(it["title"])}" loading="lazy">'
        '</a>'
        '<figcaption>'
        f'<h3>{html.escape(it["title"])}</h3>'
        f'<p>{html.escape(it["description"])}</p>'
        f'{note}'
        '</figcaption>'
        '</figure>'
    )


def write_index_html(catalog, out_dir, subtitle="Галерея аналитических графиков"):
    groups = _group(catalog)
    nav = "".join(
        f'<a href="#{html.escape(cat)}" class="nav-link">{html.escape(cat)}</a>'
        for cat, items in groups.items() if items)
    sections = []
    for cat, items in groups.items():
        if not items:
            continue
        cards = "".join(_card_html(it) for it in items)
        sections.append(
            f'<section id="{html.escape(cat)}"><h2>{html.escape(cat)} '
            f'<span class="count">{len(items)}</span></h2>'
            f'<div class="grid">{cards}</div></section>')

    doc = f'''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CryptoAnalytics — {html.escape(subtitle)}</title>
<style>
  :root {{ --bg:#141A21; --panel:#1C242D; --grid:#2C3742; --text:#E6EDF3;
           --muted:#8B98A5; --accent:#4EA8E0; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
          font-family:'Segoe UI',system-ui,DejaVu Sans,sans-serif; line-height:1.5; }}
  header {{ padding:40px 24px 20px; max-width:1400px; margin:0 auto; }}
  header h1 {{ margin:0 0 8px; font-size:30px; letter-spacing:.2px; }}
  header p {{ margin:0; color:var(--muted); }}
  .nav {{ position:sticky; top:0; z-index:10; background:rgba(20,26,33,.94);
          backdrop-filter:blur(6px); border-bottom:1px solid var(--grid);
          padding:12px 24px; display:flex; gap:8px; flex-wrap:wrap; }}
  .nav-link {{ color:var(--text); text-decoration:none; font-size:14px;
               padding:6px 12px; border:1px solid var(--grid); border-radius:999px; }}
  .nav-link:hover {{ border-color:var(--accent); color:var(--accent); }}
  main {{ max-width:1400px; margin:0 auto; padding:16px 24px 60px; }}
  section {{ margin:32px 0; }}
  h2 {{ font-size:22px; border-left:4px solid var(--accent); padding-left:12px; }}
  .count {{ color:var(--muted); font-size:14px; font-weight:400; }}
  .grid {{ display:grid; gap:18px;
           grid-template-columns:repeat(auto-fill,minmax(340px,1fr)); }}
  .card {{ margin:0; background:var(--panel); border:1px solid var(--grid);
           border-radius:12px; overflow:hidden; transition:transform .15s, border-color .15s; }}
  .card:hover {{ transform:translateY(-3px); border-color:var(--accent); }}
  .card img {{ width:100%; display:block; aspect-ratio:16/10; object-fit:cover; background:#0d1116; }}
  figcaption {{ padding:12px 14px 16px; }}
  figcaption h3 {{ margin:0 0 6px; font-size:15px; }}
  figcaption p {{ margin:0; color:var(--muted); font-size:13px; }}
  .note {{ margin-top:6px !important; font-style:italic; color:#7a8794 !important; font-size:12px !important; }}
  footer {{ text-align:center; color:var(--muted); font-size:12px; padding:24px; }}
</style>
</head>
<body>
<header>
  <h1>CryptoAnalytics 2.0 — {html.escape(subtitle)}</h1>
  <p>BTC · ETH · SOL · BNB · XRP · источник Binance · дневные свечи · всего {len(catalog)} графиков</p>
</header>
<nav class="nav">{nav}</nav>
<main>
{''.join(sections)}
</main>
<footer>Сгенерировано автоматически из реальных данных проекта. Клик по графику — полный размер.</footer>
</body>
</html>'''
    path = Path(out_dir) / "index.html"
    path.write_text(doc, encoding="utf-8")
    return path


def build_all(catalog, out_dir):
    out = Path(out_dir)
    return {
        "index": write_index_html(catalog, out),
        "readme": write_readme(catalog, out),
        "catalog": write_catalog_json(catalog, out),
    }


if __name__ == "__main__":
    import pandas as pd
    from modules.chart_gallery import build_gallery
    base = Path(__file__).resolve().parent.parent
    df = pd.read_csv(base / "data" / "processed_data.csv", parse_dates=["date"])
    out = base / "results" / "chart_gallery"
    catalog = build_gallery(df, out)
    paths = build_all(catalog, out)
    print(f"Галерея: {len(catalog)} графиков -> {out}")
    for k, v in paths.items():
        print(f"  {k}: {v}")
