"""Галерея графиков: index.html, chart_catalog.json и README для results/chart_gallery.

Собирает уже сгенерированные PNG в удобную офлайн-страницу с категориями,
описаниями и просмотром в полном размере. Без внешних CDN.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

# Описания графиков: файл -> (категория, заголовок, описание)
CATALOG = [
    ("price_dynamics.png", "Динамика цен", "Цена по активам",
     "Отдельная панель на каждый актив: цена на Binance (сплошная) и Bitstamp (штриховая)."),
    ("price_normalized.png", "Динамика цен", "Нормированная динамика (100)",
     "Относительное изменение цены всех активов, начало периода = 100."),
    ("period_return.png", "Доходность", "Доходность за период",
     "Итоговое изменение цены каждого актива за год, %."),
    ("daily_returns.png", "Доходность", "Ежедневная доходность",
     "Дневные изменения цены по каждому активу, %."),
    ("returns_distribution.png", "Доходность", "Распределение дневной доходности",
     "Гистограмма дневных изменений по всем активам."),
    ("annual_volatility.png", "Волатильность и риск", "Годовая волатильность",
     "Стандартное отклонение дневной доходности × √365, %."),
    ("rolling_volatility.png", "Волатильность и риск", "Скользящая волатильность",
     "Волатильность на окне 30 дней по каждому активу."),
    ("trading_volume.png", "Торговая активность", "Средний дневной оборот",
     "Средний дневной оборот (quote_volume) в USD, логарифмическая шкала."),
    ("max_drawdown.png", "Волатильность и риск", "Максимальная просадка",
     "Наибольшее падение от пика за период, %."),
    ("drawdown_curves.png", "Волатильность и риск", "Кривые просадки",
     "Динамика просадки от накопленного максимума по каждому активу."),
    ("risk_return.png", "Волатильность и риск", "Риск и доходность",
     "Квадрант: годовая волатильность против доходности за период."),
    ("source_price_compare.png", "Сравнение источников", "Цены Binance и Bitstamp",
     "Наложение цен двух бирж по каждому активу (разный стиль линии)."),
    ("source_price_diff.png", "Сравнение источников", "Расхождение цен источников",
     "Средняя и максимальная разница цен Binance и Bitstamp по общим датам."),
    ("market_metrics_heatmap.png", "Сводка", "Сводные рыночные показатели",
     "Теплокарта: доходность, годовая волатильность и максимальная просадка."),
]

CATEGORY_ORDER = ["Динамика цен", "Доходность", "Волатильность и риск",
                  "Торговая активность", "Сравнение источников", "Сводка"]


def _present(catalog, out_dir):
    out = Path(out_dir)
    return [item for item in catalog if (out / item[0]).exists()]


def write_catalog_json(items, out_dir):
    path = Path(out_dir) / "chart_catalog.json"
    data = [{"file": f, "category": c, "title": t, "description": d} for f, c, t, d in items]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _card(f, c, t, d):
    return (
        '<figure class="card">'
        f'<a href="{html.escape(f)}" target="_blank" rel="noopener">'
        f'<img src="{html.escape(f)}" alt="{html.escape(t)}" loading="lazy"></a>'
        f'<figcaption><h3>{html.escape(t)}</h3><p>{html.escape(d)}</p></figcaption>'
        '</figure>'
    )


def write_index_html(items, out_dir, subtitle="Галерея графиков"):
    groups = {c: [] for c in CATEGORY_ORDER}
    for item in items:
        groups.setdefault(item[1], []).append(item)
    nav = "".join(f'<a class="nav-link" href="#{html.escape(c)}">{html.escape(c)}</a>'
                  for c, lst in groups.items() if lst)
    sections = []
    for c, lst in groups.items():
        if not lst:
            continue
        cards = "".join(_card(*it) for it in lst)
        sections.append(f'<section id="{html.escape(c)}"><h2>{html.escape(c)} '
                        f'<span class="count">{len(lst)}</span></h2>'
                        f'<div class="grid">{cards}</div></section>')
    doc = f'''<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(subtitle)}</title>
<style>
 :root{{--bg:#F7F9FB;--panel:#FFF;--grid:#DCE3EA;--text:#1F2933;--muted:#5B6B7B;--accent:#2F6DB5;}}
 *{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);
   font-family:'Segoe UI',system-ui,DejaVu Sans,sans-serif;line-height:1.5}}
 header{{padding:36px 24px 16px;max-width:1400px;margin:0 auto}}
 header h1{{margin:0 0 6px;font-size:28px}} header p{{margin:0;color:var(--muted)}}
 .nav{{position:sticky;top:0;z-index:10;background:rgba(247,249,251,.95);
   border-bottom:1px solid var(--grid);padding:10px 24px;display:flex;gap:8px;flex-wrap:wrap}}
 .nav-link{{color:var(--text);text-decoration:none;font-size:14px;padding:5px 12px;
   border:1px solid var(--grid);border-radius:999px;background:#fff}}
 .nav-link:hover{{border-color:var(--accent);color:var(--accent)}}
 main{{max-width:1400px;margin:0 auto;padding:12px 24px 60px}}
 h2{{font-size:21px;border-left:4px solid var(--accent);padding-left:12px;margin:34px 0 14px}}
 .count{{color:var(--muted);font-size:14px;font-weight:400}}
 .grid{{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(360px,1fr))}}
 .card{{margin:0;background:var(--panel);border:1px solid var(--grid);border-radius:12px;
   overflow:hidden;transition:transform .15s,border-color .15s}}
 .card:hover{{transform:translateY(-3px);border-color:var(--accent)}}
 .card img{{width:100%;display:block;aspect-ratio:16/10;object-fit:cover;background:#fff}}
 figcaption{{padding:12px 14px 16px}} figcaption h3{{margin:0 0 6px;font-size:15px}}
 figcaption p{{margin:0;color:var(--muted);font-size:13px}}
 footer{{text-align:center;color:var(--muted);font-size:12px;padding:24px}}
</style></head><body>
<header><h1>{html.escape(subtitle)}</h1>
<p>10 криптовалют · Binance и Bitstamp · исторические дневные данные · всего {len(items)} графиков</p></header>
<nav class="nav">{nav}</nav><main>{''.join(sections)}</main>
<footer>Клик по графику — полный размер. Страница работает офлайн.</footer></body></html>'''
    path = Path(out_dir) / "index.html"
    path.write_text(doc, encoding="utf-8")
    return path


def write_readme(items, out_dir):
    groups = {c: [] for c in CATEGORY_ORDER}
    for item in items:
        groups.setdefault(item[1], []).append(item)
    lines = ["# Галерея графиков", "",
             f"Всего графиков: **{len(items)}**. Открой `index.html` в браузере.", ""]
    for c, lst in groups.items():
        if not lst:
            continue
        lines.append(f"## {c}")
        for f, _c, t, d in lst:
            lines.append(f"- **{t}** (`{f}`) — {d}")
        lines.append("")
    path = Path(out_dir) / "README.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def build_gallery(catalog, out_dir):
    """Собрать галерею из существующих PNG. Вернуть dict путей."""
    items = _present(catalog, out_dir)
    return {
        "index": write_index_html(items, out_dir),
        "catalog": write_catalog_json(items, out_dir),
        "readme": write_readme(items, out_dir),
        "count": len(items),
    }
