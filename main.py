"""Консольный инструмент сравнительного анализа криптовалют.

При запуске программа автоматически (офлайн) загружает локальный датасет,
проверяет и очищает его, рассчитывает показатели, строит четыре графика и
формирует отчёт. Сетевой запрос к Binance и Bitstamp выполняется только по
команде пользователя — пункт 1 «Обновить данные».
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pandas as pd

import config
from modules import ui
from modules.data_sources import source_status, update_dataset
from modules.pipeline import PipelineResult, run_pipeline
from modules.processing import validate_structure
from modules.visualization import CHART_FILES

BASE_DIR = Path(__file__).resolve().parent

_state: dict[str, PipelineResult | None] = {"result": None}


def _rel(path):
    """Путь относительно каталога проекта (без жёстких абсолютных префиксов)."""
    path = Path(path)
    try:
        return str(path.resolve().relative_to(BASE_DIR))
    except ValueError:
        return str(path)


def _result():
    return _state.get("result")


def _show_cleaning_stats(stats):
    """Показать таблицу результатов очистки данных (до / после)."""
    ui.table(
        [("Показатель", None), ("До очистки", None), ("После очистки", None)],
        [
            ["Количество записей", f"{stats['raw_rows']}", f"{stats['final_rows']}"],
            ["Пропущенные значения", f"{stats['missing']}", "0"],
            ["Дубликаты", f"{stats['duplicates']}", "0"],
            ["Некорректные даты", f"{stats['bad_dates']}", "0"],
            ["Некорректные типы", f"{stats['bad_types']}", "0"],
            ["Нарушения OHLCV", f"{stats['bad_ohlcv']}", "0"],
        ],
        title="Результаты очистки данных",
        justify=["l", "r", "r"])
    ui.message(f"Удалено записей: {stats['removed']}")
    if stats.get("reasons"):
        ui.message("Причины исключения записей:")
        for reason in stats["reasons"]:
            ui.message(f"  • {reason}")
    else:
        ui.message("Причин для исключения записей не обнаружено (данные корректны).")
    if stats.get("period"):
        ui.kv_summary("ПОСЛЕ ОЧИСТКИ", [
            ("Период данных", stats["period"]),
            ("Криптовалют", str(stats["coins"])),
        ] + [(f"Источник {config.SOURCE_LABELS.get(s, s)}", f"{n} записей")
             for s, n in stats.get("sources", {}).items()],
            border="blue")


# ---------------------------------------------------------------------------
# Автоматический конвейер
# ---------------------------------------------------------------------------
def _compact_usd(value):
    value = float(value)
    if abs(value) >= 1e9:
        return f"{value / 1e9:.2f}B"
    if abs(value) >= 1e6:
        return f"{value / 1e6:.1f}M"
    if abs(value) >= 1e3:
        return f"{value / 1e3:.0f}K"
    return f"{value:.0f}"


def _show_pipeline_status(result):
    """Краткое состояние программы после автоматической обработки."""
    if result is None or not result.ok:
        message = result.message if result is not None else "неизвестная ошибка"
        ui.error(f"Автоматическая обработка не выполнена: {message}")
        ui.message("Проверьте локальные данные и выполните пункт 1 «Обновить данные».")
        return

    data = result.data
    last_date = data["date"].max().date()
    age_days = max(0, (pd.Timestamp.now().normalize() - pd.Timestamp(last_date)).days)
    rows = [
        ("Период данных", f"{data['date'].min().date()} — {last_date}"),
        ("Последняя дата", f"{last_date} (данные на эту дату, не «сейчас»)"),
        ("Давность", f"{age_days} дн. с последней даты"),
        ("Записей", str(len(data))),
        ("Активов", str(data["coin"].nunique())),
        ("Источников", ", ".join(config.SOURCE_LABELS.get(s, s)
                                for s in sorted(data["source"].unique()))),
    ]
    for src, st in source_status(data).items():
        rows.append((config.SOURCE_LABELS.get(src, src),
                     f"{st['rows']} записей / {st['coins']} монет"))
    raw_files = {"Binance": config.RAW_BINANCE_FILE, "Bitstamp": config.RAW_BITSTAMP_FILE}
    rows.append(("Сырые данные", ", ".join(
        f"{name}: {'есть' if path.exists() else 'нет'}" for name, path in raw_files.items())))
    rows += [
        ("Графиков", f"{len(result.chart_paths)} из {len(CHART_FILES)}"),
        ("Отчёт", _rel(result.report_path) if result.report_path else "—"),
        ("Сводка", _rel(result.summary_path) if result.summary_path else "—"),
        ("Время обработки", f"{result.duration_s:.1f} с"),
    ]
    ui.info_panel(rows, title="СОСТОЯНИЕ ПРОГРАММЫ", border="green")
    if result.message and result.message != "Обработка завершена.":
        ui.warn(result.message)
    if len(result.chart_paths) < len(CHART_FILES):
        ui.warn("Построены не все графики — подробности в сообщениях выше.")


def run_auto_pipeline():
    """Один полный офлайн-цикл: данные → аналитика → 4 графика → отчёт."""
    with ui.spinner("Автоматическая обработка данных..."):
        result = run_pipeline()
    _state["result"] = result
    _show_pipeline_status(result)
    return result


def startup():
    """Заголовок и однократный автоматический запуск конвейера."""
    ui.header()
    try:
        return run_auto_pipeline()
    except Exception as exc:
        ui.error(f"Автоматическая обработка завершилась ошибкой: {exc}")
        _state["result"] = None
        return None


# ---------------------------------------------------------------------------
# 1. Обновление данных
# ---------------------------------------------------------------------------
def refresh_data():
    ui.rule("Обновление данных (Binance + Bitstamp)")
    with ui.spinner("Загрузка исторических свечей (может занять ~10–20 с)..."):
        res = update_dataset(config.COINS, config.HISTORY_DAYS)
    if res["failures"]:
        ui.warn(f"Не удалось получить {len(res['failures'])} серий:")
        for src, coin, err in res["failures"]:
            ui.message(f"  {config.SOURCE_LABELS.get(src, src)} · {coin}: {err}")
    for src, path in res.get("raw_paths", {}).items():
        ui.message(f"Сырые данные {config.SOURCE_LABELS.get(src, src)}: {path}")
    if not res["saved"]:
        ui.error("Новые данные не получены. Рабочий CSV не изменён.")
        return

    stats = res["stats"]
    ui.success(f"Очищено и сохранено: {stats['final_rows']} записей из {stats['raw_rows']} сырых")
    ui.message("Сырые данные сохранены в data/raw/, очищенный — в data/market_data.csv.")
    _show_cleaning_stats(stats)

    ui.rule("Пересчёт аналитических материалов")
    run_auto_pipeline()
    ui.success("Обновление завершено: аналитика, четыре графика и отчёт пересчитаны.")


# ---------------------------------------------------------------------------
# 2. Просмотр данных
# ---------------------------------------------------------------------------
def show_data():
    result = _result()
    if result is None or not result.ok or result.data.empty:
        ui.warn("Данные не загружены. Выполните пункт 1 «Обновить данные».")
        return
    df = result.data
    problems = validate_structure(df)
    ui.kv_summary("СТРУКТУРА ДАННЫХ", [
        ("Записей", f"{len(df)}"),
        ("Столбцов", f"{df.shape[1]}"),
        ("Период", f"{df['date'].min().date()} — {df['date'].max().date()}"),
        ("Активов", f"{df['coin'].nunique()}"),
        ("Источников", f"{df['source'].nunique()} (" +
         ", ".join(config.SOURCE_LABELS.get(s, s) for s in sorted(df['source'].unique())) + ")"),
        ("Обязательные столбцы", "все на месте" if not problems else "; ".join(problems)),
    ], border="green")
    ui.table([("Столбец", None), ("Тип данных", None)],
             [[c, str(df[c].dtype)] for c in df.columns],
             title="Основные столбцы и типы данных", justify=["l", "l"])

    latest = df.sort_values("date").groupby(["source", "coin"], as_index=False).tail(1)
    rows = []
    for _, r in latest.sort_values(["coin", "source"]).iterrows():
        rows.append([r["coin"], config.SOURCE_LABELS.get(r["source"], r["source"]),
                     str(pd.to_datetime(r["date"]).date()),
                     f"{r['close']:,.2f}", _compact_usd(r["quote_volume"]),
                     "—" if pd.isna(r["daily_return_pct"]) else f"{r['daily_return_pct']:+.2f}",
                     "—" if pd.isna(r["drawdown_pct"]) else f"{r['drawdown_pct']:.2f}"])
    ui.table([("Актив", None), ("Ист.", None), ("Дата", None), ("Цена, USD", None),
              ("Оборот", None), ("Дн. дох., %", None), ("Просадка, %", None)],
             rows, title="Последние доступные значения",
             justify=["l", "l", "l", "r", "r", "r", "r"], no_wrap=False)


# ---------------------------------------------------------------------------
# 3. Аналитическая сводка
# ---------------------------------------------------------------------------
def _summary_table(summary, title="Сравнительная таблица"):
    """Две компактные таблицы: результативность и цены/оборот."""
    perf, prices = [], []
    for _, r in summary.iterrows():
        perf.append([r["coin"], config.SOURCE_LABELS.get(r["source"], r["source"]),
                     f"{r['change_period_pct']:+.2f}",
                     f"{r['average_daily_return_pct']:+.3f}",
                     f"{r['annual_volatility_pct']:.1f}",
                     f"{r['max_drawdown_pct']:.2f}"])
        prices.append([r["coin"], config.SOURCE_LABELS.get(r["source"], r["source"]),
                       f"{r['min_price_usd']:,.2f}",
                       f"{r['average_price_usd']:,.2f}",
                       f"{r['max_price_usd']:,.2f}",
                       f"{r['average_quote_volume_usd']:,.0f}"])
    ui.table([("Актив", None), ("Источник", None), ("Доходн., %", None),
              ("Ср.дн., %", None), ("Год.волат., %", None), ("Просадка, %", None)],
             perf, title=f"{title}: доходность и риск", justify=["l", "l", "r", "r", "r", "r"])
    ui.table([("Актив", None), ("Источник", None), ("Мин.цена", None), ("Ср.цена", None),
              ("Макс.цена", None), ("Ср.оборот, USD", None)],
             prices, title=f"{title}: цены и оборот", justify=["l", "l", "r", "r", "r", "r"])


def show_analytics():
    result = _result()
    if result is None or not result.ok or result.summary.empty:
        ui.warn("Аналитика ещё не рассчитана. Выполните пункт 1 «Обновить данные».")
        return

    ins = result.insights
    ui.kv_summary("КЛЮЧЕВЫЕ ВЫВОДЫ (Binance)", [
        ("Лучшая доходность", ins.get("best_return", "—")),
        ("Худшая доходность", ins.get("worst_return", "—")),
        ("Наименьшая волатильность", ins.get("lowest_volatility", "—")),
        ("Наибольшая волатильность", ins.get("highest_volatility", "—")),
        ("Максимальная просадка", ins.get("max_drawdown", "—")),
    ], border="magenta")

    _summary_table(result.summary)

    comp = result.source_comparison
    if not comp.empty:
        rows = [[r["coin"], str(r["common_days"]), f"{r['avg_diff_pct']:.3f}",
                 f"{r['max_diff_pct']:.3f}"] for _, r in comp.iterrows()]
        ui.table([("Актив", None), ("Общих дней", None), ("Ср. разница, %", None),
                  ("Макс. разница, %", None)], rows,
                 title="Сравнение Binance и Bitstamp: расхождение цен",
                 justify=["l", "r", "r", "r"])
        ui.message(f"Среднее расхождение по активам: {comp['avg_diff_pct'].mean():.3f} %, "
                   f"максимальное: {comp['max_diff_pct'].max():.3f} %.")
    else:
        ui.message("Для сравнения источников недостаточно общих дат.")

    ui.message("Основные выводы:")
    ui.message(f"Лучшая доходность: {ins.get('best_return', '—')}; "
               f"худшая: {ins.get('worst_return', '—')}.")
    ui.message(f"Наименьшая волатильность: {ins.get('lowest_volatility', '—')}; "
               f"наибольшая: {ins.get('highest_volatility', '—')}.")
    ui.message(f"Максимальная просадка: {ins.get('max_drawdown', '—')}.")
    if not comp.empty:
        ui.message(f"Цены Binance и Bitstamp согласованы: средняя разница "
                   f"{comp['avg_diff_pct'].mean():.3f} %.")


# ---------------------------------------------------------------------------
# 4. Просмотр результатов
# ---------------------------------------------------------------------------
def results_paths():
    """Пути ко всем созданным результатам (относительно каталога проекта)."""
    charts = config.CHARTS_DIR
    return {
        "dataset": config.DATASET_FILE,
        "raw": {
            "binance": config.RAW_BINANCE_FILE,
            "bitstamp": config.RAW_BITSTAMP_FILE,
        },
        "charts_dir": charts,
        "charts": [charts / name for name in CHART_FILES],
        "report": config.RESULTS_DIR / "report.txt",
        "summary": config.RESULTS_DIR / "summary.csv",
    }


def _offer_open(path):
    """Открыть файл системным приложением Debian, если есть графическая сессия."""
    path = Path(path)
    if not path.exists():
        ui.warn(f"Файл не найден: {_rel(path)}")
        return False
    try:
        answer = input("Открыть отчёт в системном приложении? [y/N]: ").strip().lower()
    except EOFError:
        return False
    if answer not in ("y", "yes", "д", "да"):
        return False
    opener = shutil.which("xdg-open")
    if not opener or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        ui.warn("Системное открытие недоступно (нет графической сессии или xdg-open).")
        ui.message(f"Откройте вручную: {path.resolve()}")
        return False
    try:
        subprocess.Popen([opener, str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        ui.warn(f"Не удалось открыть отчёт: {exc}")
        ui.message(f"Откройте вручную: {path.resolve()}")
        return False
    ui.success("Отчёт передан системному приложению.")
    return True


def show_results():
    ui.rule("Результаты анализа")
    paths = results_paths()
    rows = []

    def add(label, path):
        path = Path(path)
        rows.append([label, str(path.resolve()), _rel(path),
                     "есть" if path.exists() else "нет"])

    add("Очищенный датасет", paths["dataset"])
    add("Исходные данные Binance", paths["raw"]["binance"])
    add("Исходные данные Bitstamp", paths["raw"]["bitstamp"])
    add("Каталог графиков", paths["charts_dir"])
    for name in CHART_FILES:
        add(f"График {name}", paths["charts_dir"] / name)
    add("Текстовый отчёт", paths["report"])
    add("Сводная таблица summary.csv", paths["summary"])

    ui.table([("Результат", None), ("Абсолютный путь", None),
              ("Относительный путь", None), ("Наличие", None)],
             rows, title="Созданные результаты", justify=["l", "l", "l", "l"],
             no_wrap=False)
    ui.message("HTML-галерея не создаётся: проект формирует только четыре PNG-графика.")
    _offer_open(paths["report"])
    return paths


# ---------------------------------------------------------------------------
# Меню
# ---------------------------------------------------------------------------
MENU = [
    ("1", "Обновить данные (Binance + Bitstamp)", refresh_data),
    ("2", "Просмотреть данные", show_data),
    ("3", "Аналитическая сводка", show_analytics),
    ("4", "Просмотреть результаты", show_results),
    ("0", "Выход", None),
]


def _confirm_exit():
    try:
        return input("Выйти из программы? [y/N]: ").strip().lower() in ("y", "yes", "д", "да")
    except EOFError:
        return True


def menu():
    startup()
    actions = {key: func for key, _label, func in MENU if func}
    while True:
        ui.table([("Пункт", None), ("Действие", None)],
                 [[k, label] for k, label, _f in MENU], title="ГЛАВНОЕ МЕНЮ",
                 justify=["l", "l"])
        try:
            choice = input("Выберите действие: ").strip()
        except EOFError:
            break
        if choice == "0":
            if _confirm_exit():
                ui.success("Работа завершена.")
                break
            continue
        action = actions.get(choice)
        if action is None:
            ui.warn("Неизвестный пункт меню.")
        else:
            try:
                action()
            except KeyboardInterrupt:
                ui.warn("Операция прервана пользователем.")
            except Exception as exc:
                ui.error(f"Ошибка выполнения операции: {exc}")
        try:
            input("\nНажмите Enter, чтобы продолжить...")
        except EOFError:
            break


if __name__ == "__main__":
    menu()
