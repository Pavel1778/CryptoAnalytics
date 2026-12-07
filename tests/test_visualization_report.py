"""Тесты modules/visualization.py и modules/report.py."""
import json

import pandas as pd

from modules.processing import process_data
from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics
from modules import visualization
from modules.report import save_report

EXPECTED_CHARTS = ["price_dynamics.png", "period_return.png", "volatility.png",
                   "trading_volume.png", "max_drawdown.png",
                   "risk_return.png", "drawdown_curve.png"]


def _sample():
    dates = pd.date_range("2025-01-01", periods=40).date
    rows = []
    for coin, base in [("BTC", 100), ("ETH", 50), ("SOL", 20)]:
        for i, d in enumerate(dates):
            p = base + i
            rows.append({"date": d, "coin": coin, "coin_name": coin,
                         "open": p, "high": p, "low": p, "close": p,
                         "volume": 100 + i, "quote_volume": p * 1000, "trades": 50})
    return process_data(pd.DataFrame(rows))


def test_create_all_charts_seven(tmp_path):
    paths = visualization.create_all_charts(_sample(), tmp_path / "charts")
    assert [p.name for p in paths] == EXPECTED_CHARTS  # TOP-7
    for p in paths:
        assert p.exists() and p.stat().st_size > 0
    # Устаревшие графики не создаются
    names = {p.name for p in (tmp_path / "charts").iterdir()}
    assert "correlation.png" not in names
    assert "rsi.png" not in names


def test_charts_have_title_and_axis_labels(tmp_path):
    """Перехватываем фигуру до сохранения и проверяем заголовок и подписи осей."""
    import matplotlib.pyplot as plt
    df = _sample()
    summary = build_summary(df)
    captured = {}

    def fake_save(fig, path):
        ax = fig.axes[0]
        suptitle = fig._suptitle.get_text() if fig._suptitle else ""
        captured[path.name] = (suptitle or ax.get_title(),
                               ax.get_xlabel(), ax.get_ylabel())
        plt.close(fig)
        return path

    calls = [
        ("price_dynamics.png", visualization.plot_normalized_prices, (df,)),
        ("period_return.png", visualization.plot_period_return, (summary,)),
        ("volatility.png", visualization.plot_volatility, (summary,)),
        ("trading_volume.png", visualization.plot_trading_volume, (df,)),
        ("max_drawdown.png", visualization.plot_max_drawdown, (summary,)),
    ]
    original = visualization._save
    visualization._save = fake_save
    try:
        for name, func, args in calls:
            func(*args, tmp_path / name)
    finally:
        visualization._save = original

    for name, *_ in calls:
        title, xlabel, ylabel = captured[name]
        assert title, f"{name}: пустой заголовок"
        assert xlabel, f"{name}: нет подписи оси X"
        assert ylabel, f"{name}: нет подписи оси Y"


def test_volume_chart_uses_quote_volume(tmp_path):
    from pathlib import Path
    df = _sample()
    path = Path(visualization.plot_trading_volume(df, tmp_path / "vol.png"))
    assert path.exists()
    # Оборот в USDT (тысячи) заметно больше количества монет (~100)
    assert df["quote_volume"].mean() > df["volume"].mean() * 100


def test_save_report_txt_csv_json(tmp_path):
    df = _sample()
    summary = build_summary(df)
    dd = calculate_drawdowns(df)
    vd = calculate_volume_dynamics(df)
    path = save_report(summary, dd, vd, tmp_path, ai_result=None,
                       meta={"period": "2025-01-01 — 2025-02-09"})
    content = path.read_text(encoding="utf-8")
    assert "CRYPTOANALYTICS" in content
    assert "Binance" in content
    assert "ИИ-анализ не запускался" in content
    assert "correlation" not in content.lower()
    assert "коррел" not in content.lower()
    assert (tmp_path / "summary.csv").exists()
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert payload["data_source"].startswith("Binance")
    assert payload["ai_analysis"] is None
    assert len(payload["summary"]) == 3


def test_save_report_with_ai_result(tmp_path):
    df = _sample()
    summary = build_summary(df)
    dd = calculate_drawdowns(df)
    vd = calculate_volume_dynamics(df)
    ai_result = {
        "provider": "OpenRouter",
        "configured_models": ["m1", "m2"],
        "models": {"m1": {"summary": "тест", "strongest_asset": "BTC"}},
        "comparison": {"note": "Доступна только одна модель — сравнение невозможно",
                       "available_models": ["m1"]},
        "validation": [],
        "errors": {"m2": {"kind": "TIMEOUT", "message": "таймаут"}},
        "history_file": "results/ai_history/x.json",
    }
    path = save_report(summary, dd, vd, tmp_path, ai_result=ai_result)
    content = path.read_text(encoding="utf-8")
    assert "OpenRouter" not in content  # в TXT указываются модели, а не провайдер построчно
    assert "m1" in content
    assert "TIMEOUT" in content
    payload = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert payload["ai_analysis"]["answered_models"] == ["m1"]
