"""Графики: генерация, палитра, отсутствие брендирования."""
from pathlib import Path

import pandas as pd

from modules.processing import process_data
from modules.analysis import build_summary, compare_sources
from modules import visualization, chart_style as cs
from modules.report import save_report

EXPECTED = ["price_dynamics.png", "price_normalized.png", "period_return.png",
            "daily_returns.png", "returns_distribution.png", "annual_volatility.png",
            "rolling_volatility.png", "trading_volume.png", "max_drawdown.png",
            "drawdown_curves.png", "risk_return.png", "source_price_compare.png",
            "source_price_diff.png", "market_metrics_heatmap.png"]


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


def test_all_14_charts(tmp_path):
    paths = visualization.create_all_charts(_df(), tmp_path)
    assert [p.name for p in paths] == EXPECTED
    assert len(paths) >= 12
    for p in paths:
        assert p.exists() and p.stat().st_size > 3000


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
