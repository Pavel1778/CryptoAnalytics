"""Графики: ровно четыре файла, палитра, отсутствие брендирования."""
import pandas as pd

from modules.processing import process_data
from modules.analysis import build_summary, compare_sources
from modules import visualization, chart_style as cs
from modules.report import save_report

EXPECTED = ["drawdown_curves.png", "risk_return.png",
            "source_price_diff.png", "trading_volume.png"]


def _df():
    dates = pd.date_range("2025-01-01", periods=60)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin in ("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LTC", "LINK", "AVAX", "DOT"):
            for i, d in enumerate(dates):
                p = 100.0 + i + (0.3 if source == "bitstamp" else 0)
                rows.append({"date": d, "source": source, "coin": coin, "open": p,
                             "high": p, "low": p, "close": p, "volume": 100 + i,
                             "quote_volume": p * 1000})
    return process_data(pd.DataFrame(rows))


def test_all_four_charts(tmp_path):
    paths = visualization.create_all_charts(_df(), tmp_path)
    assert [p.name for p in paths] == EXPECTED
    assert len(paths) == 4
    for p in paths:
        assert p.exists() and p.stat().st_size > 3000


def test_no_obsolete_charts(tmp_path):
    visualization.create_all_charts(_df(), tmp_path)
    created = {p.name for p in tmp_path.glob("*.png")}
    assert created == set(EXPECTED)


def test_chart_files_constant_matches_generator():
    assert visualization.CHART_FILES == EXPECTED


def test_palette_constant_and_distinct():
    assert len(cs.COIN_COLORS) == 10
    assert len(set(cs.COIN_COLORS.values())) == 10  # все цвета разные
    # цвет монеты не зависит от источника
    assert cs.coin_color("BTC") == cs.COIN_COLORS["BTC"]


def test_no_branding():
    import inspect
    assert "CryptoAnalytics" not in inspect.getsource(visualization)
    assert "CryptoAnalytics" not in inspect.getsource(cs)


def test_report_offline(tmp_path):
    df = _df()
    path = save_report(build_summary(df), pd.DataFrame(), pd.DataFrame(), tmp_path,
                       source_comparison=compare_sources(df),
                       meta={"period": "тест", "n_coins": 10, "rows": len(df)})
    text = path.read_text(encoding="utf-8")
    for sec in ("СРАВНИТЕЛЬНАЯ СТАТИСТИКА", "СРАВНЕНИЕ BINANCE И BITSTAMP", "ГРАФИКИ"):
        assert sec in text
    for name in EXPECTED:
        assert name in text
    assert "chart_gallery" not in text
