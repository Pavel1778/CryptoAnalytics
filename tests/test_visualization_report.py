"""Тесты visualization.py и report.py"""
import pandas as pd
from modules.processing import process_data
from modules.analysis import build_summary, calculate_correlations, calculate_drawdowns
from modules.visualization import create_all_charts
from modules.report import save_report


def _sample():
    dates = pd.date_range("2025-01-01", periods=40, tz="UTC").normalize().date
    rows = []
    for coin, base in [("BTC", 100), ("ETH", 50), ("SOL", 20)]:
        for i, d in enumerate(dates):
            p = base + i
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p, "high": p, "low": p, "close": p,
                         "volume": 100+i, "quote_volume": p*100, "trades": 50})
    return process_data(pd.DataFrame(rows))


def test_create_all_charts(tmp_path):
    df = _sample()
    paths = create_all_charts(df, tmp_path / "charts")
    assert len(paths) >= 3
    for p in paths:
        assert p.exists()
        assert p.stat().st_size > 0


def test_save_report(tmp_path):
    df = _sample()
    summary = build_summary(df)
    corr = calculate_correlations(df)
    dd = calculate_drawdowns(df)
    path = save_report(summary, pd.DataFrame(), corr, dd, tmp_path)
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "CRYPTOANALYTICS 2.0" in content
    assert "Binance" in content
