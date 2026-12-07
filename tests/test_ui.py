"""Тесты консольного UI (modules/ui.py) и компактных выводов аналитики."""
import io
from contextlib import redirect_stdout

import pandas as pd

from modules import ui
from modules.analysis import key_insights


def _summary():
    return pd.DataFrame({
        "coin": ["BNB", "SOL", "BTC", "ETH", "XRP"],
        "change_period_pct": [-39.0, -40.8, -40.8, -42.4, -45.7],
        "average_daily_return_pct": [-0.51, -0.52, -0.55, -0.57, -0.62],
        "volatility_pct": [3.00, 3.51, 2.86, 3.02, 3.47],
        "max_drawdown_pct": [-46.8, -53.6, -50.3, -52.1, -53.2],
        "min_price_usd": [425.1, 56.6, 43078.7, 1329.8, 0.74],
        "average_price_usd": [687.4, 95.7, 74885.3, 2251.2, 1.24],
        "max_price_usd": [799.4, 122.2, 86620.0, 2776.2, 1.57],
        "average_quote_volume_usd": [97e6, 236e6, 1.46e9, 699e6, 165e6],
    })


def test_ui_elements_do_not_crash():
    buf = io.StringIO()
    with redirect_stdout(buf):
        ui.header()
        ui.info_panel([("Активы", "BTC ETH"), ("Статус", "✓ ok")], title="ДАННЫЕ")
        ui.success("ok")
        ui.warn("warn")
        ui.error("err")
        ui.rule("Раздел")
        ui.table([("A", None), ("B", None)], [["1", "2"], ["3", "4"]], title="T")
        with ui.spinner("Работа..."):
            pass
    assert buf.getvalue()  # что-то напечаталось


def test_key_insights_values():
    ins = key_insights(_summary())
    assert ins["best_return"].startswith("BNB")
    assert ins["worst_return"].startswith("XRP")
    assert ins["lowest_volatility"].startswith("BTC")
    assert ins["highest_volatility"].startswith("SOL")
    assert ins["max_drawdown"].startswith("SOL")


def test_key_insights_empty():
    assert key_insights(pd.DataFrame()) == {}
