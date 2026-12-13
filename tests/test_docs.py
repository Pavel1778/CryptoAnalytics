"""Проверка готовности документации и обязательных артефактов проекта."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_readme_has_required_sections():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    required = [
        "Цель исследования", "Используемые библиотеки", "Источники данных",
        "Поддерживаемые криптовалюты", "Структура проекта", "Установка",
        "Запуск", "Автоматический запуск", "Аналитические методы и показатели",
        "Графики (4)", "Расположение результатов", "Тестирование", "Ограничения",
    ]
    for section in required:
        assert section in text, f"README: отсутствует раздел {section!r}"
    assert "Открыть галерею" not in text
    assert "Главное меню" not in text


def test_report_has_title_page_and_required_sections():
    text = (ROOT / "REPORT.md").read_text(encoding="utf-8")
    for field in ("Учебное заведение", "ФИО студента", "Группа", "Преподаватель"):
        assert field in text, f"REPORT: отсутствует поле {field!r}"
    low = text.lower()
    for topic in ("Цель", "Задачи", "Источники", "NumPy", "Pandas", "Matplotlib",
                  "Очистка", "Аналитические", "Результаты", "Визуализация",
                  "Применение ИИ", "Выводы", "Ограничения"):
        assert topic.lower() in low, f"REPORT: отсутствует тема {topic!r}"


def test_required_artifacts_exist():
    required = [
        "main.py", "config.py", "requirements.txt", "README.md", "REPORT.md",
        "data/market_data.csv", "data/raw/binance_raw.csv",
        "data/raw/bitstamp_raw.csv", "results/report.txt", "results/summary.csv",
        "results/presentation.pptx",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), f"отсутствует обязательный файл {rel}"
    charts = sorted(p.name for p in (ROOT / "results" / "charts").glob("*.png"))
    assert charts == ["drawdown_curves.png", "risk_return.png",
                      "source_price_diff.png", "trading_volume.png"]
