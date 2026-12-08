"""Тесты графиков и отчёта."""
from pathlib import Path

import pandas as pd

from modules.processing import process_data
from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics, compare_sources
from modules import visualization
from modules.report import save_report

EXPECTED = ["price_dynamics.png", "period_return.png", "volatility.png",
            "trading_volume.png", "max_drawdown.png", "risk_return.png",
            "drawdown_curve.png", "source_comparison.png"]


def _df():
    dates = pd.date_range("2025-01-01", periods=40)
    rows = []
    for source in ("binance", "bitstamp"):
        for coin, base in (("BTC", 100.0), ("ETH", 50.0), ("SOL", 20.0)):
            for i, d in enumerate(dates):
                p = base + i + (0.5 if source == "bitstamp" else 0)
                rows.append({"date": d, "source": source, "coin": coin,
                             "open": p, "high": p, "low": p, "close": p,
                             "volume": 100 + i, "quote_volume": p * 1000})
    return process_data(pd.DataFrame(rows))


def test_all_charts_created(tmp_path):
    paths = visualization.create_all_charts(_df(), tmp_path)
    assert [p.name for p in paths] == EXPECTED
    for p in paths:
        assert p.exists() and p.stat().st_size > 3000


def test_charts_have_title_and_axes(tmp_path):
    import matplotlib.pyplot as plt
    df = _df()
    summary = build_summary(df)
    captured = {}

    def fake_save(fig, path):
        ax = fig.axes[0]
        suptitle = fig._suptitle.get_text() if fig._suptitle else ""
        captured[Path(path).name] = (suptitle or ax.get_title(), ax.get_xlabel(), ax.get_ylabel())
        plt.close(fig)
        return path

    calls = [
        ("price_dynamics.png", visualization.plot_normalized_prices, (df,)),
        ("period_return.png", visualization.plot_period_return, (summary,)),
        ("volatility.png", visualization.plot_volatility, (summary,)),
        ("trading_volume.png", visualization.plot_trading_volume, (df,)),
        ("max_drawdown.png", visualization.plot_max_drawdown, (summary,)),
        ("risk_return.png", visualization.plot_risk_return, (summary,)),
        ("drawdown_curve.png", visualization.plot_drawdown_curve, (df,)),
        ("source_comparison.png", visualization.plot_source_comparison, (df,)),
    ]
    orig = visualization._save
    visualization._save = fake_save
    try:
        for name, fn, args in calls:
            fn(*args, tmp_path / name)
    finally:
        visualization._save = orig
    for name, *_ in calls:
        title, xlabel, ylabel = captured[name]
        assert title, f"{name}: нет заголовка"
        assert xlabel, f"{name}: нет подписи X"
        assert ylabel, f"{name}: нет подписи Y"


def test_no_branding_in_charts(tmp_path):
    """На графиках не должно быть названия проекта/водяных знаков."""
    paths = visualization.create_all_charts(_df(), tmp_path)
    for p in paths:
        assert p.stat().st_size > 0
    # footer по умолчанию пустой
    import inspect
    src = inspect.getsource(visualization)
    assert "CryptoAnalytics" not in src


def test_report_contains_sections(tmp_path):
    df = _df()
    path = save_report(build_summary(df), calculate_drawdowns(df),
                       calculate_volume_dynamics(df), tmp_path,
                       source_comparison=compare_sources(df),
                       meta={"period": "2025-01-01 — 2025-02-09"})
    text = path.read_text(encoding="utf-8")
    for section in ("СРАВНИТЕЛЬНАЯ СТАТИСТИКА", "СВЕРКА ИСТОЧНИКОВ", "ГРАФИКИ"):
        assert section in text
    assert "ИИ" not in text and "OpenRouter" not in text
    assert (tmp_path / "summary.csv").exists()
