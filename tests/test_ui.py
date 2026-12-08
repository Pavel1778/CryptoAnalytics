"""Тесты консольного UI (modules/ui.py)."""
import io
from contextlib import redirect_stdout

from modules import ui


def test_ui_elements_do_not_crash():
    buf = io.StringIO()
    with redirect_stdout(buf):
        ui.header()
        ui.info_panel([("Активы", "BTC ETH")], title="ДАННЫЕ")
        ui.success("ok")
        ui.warn("warn")
        ui.error("err")
        ui.rule("Раздел")
        ui.table([("A", None), ("B", None)], [["1", "2"]], title="T")
        with ui.spinner("Работа..."):
            pass
    assert buf.getvalue()


def test_no_project_branding_in_ui():
    """В заголовке интерфейса нет старого названия проекта."""
    assert "CryptoAnalytics" not in ui.APP_TITLE
