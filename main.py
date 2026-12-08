"""Консольный скрипт сравнительного анализа исторических данных криптовалют.

Данные: локальный датасет data/market_data.csv (Binance + Bitstamp),
готовый к работе без интернета. Интернет нужен только для необязательного
обновления данных (пункт меню «Обновить данные»).
"""
from pathlib import Path

import pandas as pd

import config
from modules import ui
from modules.data_sources import (load_dataset, build_dataset, save_dataset,
                                  available_sources)
from modules.processing import process_data, data_quality_report
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, compare_sources, key_insights)
from modules.visualization import create_all_charts
from modules.report import save_report

BASE_DIR = Path(__file__).resolve().parent
CHARTS_DIR = config.RESULTS_DIR / "charts"


def load_data():
    """Загрузить локальный датасет и подготовить его к анализу."""
    raw = load_dataset()
    if raw.empty:
        ui.error("Локальный датасет не найден: data/market_data.csv. "
                 "Запустите «Обновить данные» при наличии интернета.")
        return None
    processed = process_data(raw)
    if processed.empty:
        ui.error("Не удалось подготовить данные из датасета.")
        return None
    return processed


def _dataset_panel(df):
    srcs = ", ".join(available_sources(df))
    ui.info_panel([
        ("Источники", srcs),
        ("Активы", " ".join(sorted(df["coin"].unique()))),
        ("Период", f"{df['date'].min().date()} — {df['date'].max().date()}"),
        ("Записей", str(len(df))),
    ], title="ДАННЫЕ", border="green")


# ---------------------------------------------------------------------------
# Обновление данных (необязательно, нужен интернет)
# ---------------------------------------------------------------------------
def refresh_data():
    ui.rule("Обновление данных (Binance + Bitstamp)")
    with ui.spinner("Загрузка исторических свечей..."):
        combined = build_dataset(config.COINS, config.HISTORY_DAYS)
    if combined.empty:
        ui.error("Не удалось получить данные. Проверьте подключение к интернету.")
        return
    path = save_dataset(combined)
    ui.success(f"Данные сохранены: {path.name} ({len(combined)} строк)")
    processed = process_data(combined)
    _dataset_panel(processed)
    ui.message(data_quality_report(processed))


# ---------------------------------------------------------------------------
# Просмотр и сравнение
# ---------------------------------------------------------------------------
def show_table():
    df = load_data()
    if df is None:
        return
    latest = df.sort_values("date").groupby(["source", "coin"], as_index=False).tail(1)
    rows = []
    for _, r in latest.sort_values(["coin", "source"]).iterrows():
        rows.append([r["coin"], r["source"], str(pd.to_datetime(r["date"]).date()),
                     f"{r['close']:,.2f}", f"{r['quote_volume']:,.0f}",
                     "—" if pd.isna(r["daily_return_pct"]) else f"{r['daily_return_pct']:+.2f}",
                     "—" if pd.isna(r["drawdown_pct"]) else f"{r['drawdown_pct']:.2f}"])
    ui.table([("Актив", None), ("Источник", None), ("Дата", None), ("Цена, USD", None),
              ("Оборот, USD", None), ("Дн. доходн., %", None), ("Просадка, %", None)],
             rows, title="Последние доступные показатели",
             justify=["l", "l", "l", "r", "r", "r", "r"])


def compare_coins():
    df = load_data()
    if df is None:
        return
    available = sorted(df["coin"].unique())
    ui.message("Доступные активы: " + ", ".join(available))
    first = input("Первый актив: ").strip().upper()
    second = input("Второй актив: ").strip().upper()
    if first == second or first not in available or second not in available:
        ui.warn("Выберите два разных актива из списка.")
        return
    summary = build_summary(df[df["coin"].isin([first, second])])
    _summary_table(summary, title=f"Сравнение {first} и {second}")


def _summary_table(summary, title="Сравнительная таблица"):
    """Две компактные таблицы: результативность и цены/оборот."""
    perf, prices = [], []
    for _, r in summary.iterrows():
        perf.append([r["coin"], r["source"],
                     f"{r['change_period_pct']:+.2f}", f"{r['average_daily_return_pct']:+.3f}",
                     f"{r['volatility_pct']:.2f}", f"{r['max_drawdown_pct']:.2f}"])
        prices.append([r["coin"], r["source"], f"{r['min_price_usd']:,.2f}",
                       f"{r['average_price_usd']:,.2f}", f"{r['max_price_usd']:,.2f}",
                       f"{r['average_quote_volume_usd']:,.0f}"])
    ui.table([("Актив", None), ("Источник", None), ("Доходн., %", None),
              ("Ср.дн., %", None), ("Волат., %", None), ("Просадка, %", None)],
             perf, title=f"{title}: результативность",
             justify=["l", "l", "r", "r", "r", "r"])
    ui.table([("Актив", None), ("Источник", None), ("Мин.цена", None),
              ("Ср.цена", None), ("Макс.цена", None), ("Ср.оборот, USD", None)],
             prices, title=f"{title}: цены и оборот",
             justify=["l", "l", "r", "r", "r", "r"])


def run_analysis():
    df = load_data()
    if df is None:
        return
    summary = build_summary(df)
    if summary.empty:
        ui.warn("Недостаточно данных для анализа.")
        return
    ins = key_insights(summary)
    ui.kv_summary("КЛЮЧЕВЫЕ ВЫВОДЫ (Binance)", [
        ("Лучшая доходность", ins.get("best_return", "—")),
        ("Худшая доходность", ins.get("worst_return", "—")),
        ("Наименьшая волатильность", ins.get("lowest_volatility", "—")),
        ("Наибольшая волатильность", ins.get("highest_volatility", "—")),
        ("Максимальная просадка", ins.get("max_drawdown", "—")),
    ], border="magenta")
    _summary_table(summary)


def compare_sources_view():
    df = load_data()
    if df is None:
        return
    comp = compare_sources(df)
    if comp.empty:
        ui.warn("В датасете меньше двух источников для сверки.")
        return
    rows = [[r["coin"], str(r["common_days"]), f"{r['avg_diff_pct']:.3f}",
             f"{r['max_diff_pct']:.3f}"] for _, r in comp.iterrows()]
    ui.table([("Актив", None), ("Общих дней", None), ("Ср. разница, %", None),
              ("Макс. разница, %", None)], rows,
             title="Расхождение цен: Binance vs Bitstamp",
             justify=["l", "r", "r", "r"])


def run_charts():
    df = load_data()
    if df is None:
        return
    with ui.spinner("Построение графиков..."):
        paths = create_all_charts(df, CHARTS_DIR)
    if not paths:
        ui.warn("Недостаточно данных для построения графиков.")
        return
    ui.success(f"Готово: {len(paths)} графиков в results/charts/")
    names = {
        "price_dynamics.png": "динамика цен (база 100)",
        "period_return.png": "доходность за период",
        "volatility.png": "волатильность",
        "trading_volume.png": "оборот в USD",
        "max_drawdown.png": "максимальная просадка",
        "risk_return.png": "риск/доходность",
        "drawdown_curve.png": "кривая просадки",
        "source_comparison.png": "расхождение источников",
    }
    for p in paths:
        ui.message(f"  {p.name} — {names.get(p.name, '')}")


def run_report():
    df = load_data()
    if df is None:
        return
    summary = build_summary(df)
    if summary.empty:
        ui.warn("Недостаточно данных для отчёта.")
        return
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    with ui.spinner("Формирование отчёта..."):
        path = save_report(summary, calculate_drawdowns(df), calculate_volume_dynamics(df),
                           config.RESULTS_DIR, source_comparison=compare_sources(df),
                           meta={"period": period})
    ui.success(f"Отчёт сохранён: {path}")
    ui.message("Также: results/summary.csv")


# ---------------------------------------------------------------------------
# Меню
# ---------------------------------------------------------------------------
MENU = [
    ("1", "Обновить данные (Binance + Bitstamp)", refresh_data),
    ("2", "Просмотреть данные", show_table),
    ("3", "Сравнить активы", compare_coins),
    ("4", "Аналитика (сводка + таблица)", run_analysis),
    ("5", "Сверить источники", compare_sources_view),
    ("6", "Построить графики", run_charts),
    ("7", "Сформировать отчёт", run_report),
    ("0", "Выход", None),
]


def _status_panel():
    raw = load_dataset()
    if raw.empty:
        data_status = "датасет не найден (пункт 1)"
    else:
        data_status = (f"{len(raw)} строк · {raw['date'].min().date()} — "
                       f"{raw['date'].max().date()} · {', '.join(available_sources(raw))}")
    ui.info_panel([("Данные", data_status)], title="СОСТОЯНИЕ", border="green")


def _confirm_exit():
    try:
        return input("Выйти из программы? [y/N]: ").strip().lower() in ("y", "yes", "д", "да")
    except EOFError:
        return True


def menu():
    ui.header()
    actions = {key: func for key, _label, func in MENU if func}
    while True:
        _status_panel()
        ui.table([("Пункт", None), ("Действие", None)],
                 [[k, label] for k, label, _f in MENU], title="ГЛАВНОЕ МЕНЮ",
                 justify=["l", "l"])
        choice = input("Выберите действие: ").strip()
        if choice == "0":
            if _confirm_exit():
                ui.success("Работа завершена.")
                break
            continue
        action = actions.get(choice)
        if action:
            try:
                action()
            except KeyboardInterrupt:
                ui.warn("Операция прервана пользователем.")
            except Exception as exc:
                ui.error(f"Ошибка выполнения операции: {exc}")
        else:
            ui.warn("Неизвестный пункт меню.")
        try:
            input("\nНажмите Enter, чтобы продолжить...")
        except EOFError:
            break


if __name__ == "__main__":
    menu()
