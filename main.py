"""Консольный скрипт сравнительного анализа исторических данных криптовалют.

Данные: локальный датасет data/market_data.csv (Binance + Bitstamp) за ~365 дней.
Работает автономно без интернета; интернет нужен только для обновления данных.
"""
from pathlib import Path

import pandas as pd

import config
from modules import ui
from modules.data_sources import (load_dataset, update_dataset, available_sources,
                                  source_status, load_raw)
from modules.processing import process_data, data_quality_report, clean_data, validate_structure
from modules import filtering
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, compare_sources, key_insights)
from modules.visualization import create_all_charts
from modules.gallery import build_gallery, CATALOG
from modules.report import save_report

BASE_DIR = Path(__file__).resolve().parent
CHARTS_DIR = config.RESULTS_DIR / "charts"
GALLERY_DIR = config.RESULTS_DIR / "chart_gallery"


def load_data():
    """Загрузить подготовленный датасет и добавить производные показатели (офлайн).

    Повторная очистка не портит данные: clean_data идемпотентна для уже
    очищенного CSV (типы корректны, дубликатов нет).
    """
    stored = load_dataset()
    if stored.empty:
        ui.error("Локальный датасет не найден (data/market_data.csv). "
                 "Запустите пункт 1 «Обновить данные» при наличии интернета.")
        return None
    clean, _ = clean_data(stored)
    processed = process_data(clean)
    if processed.empty:
        ui.error("Не удалось подготовить данные из датасета.")
        return None
    return processed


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
        if stats.get("coins_count"):
            ui.table([("Актив", None), ("Записей", None)],
                     [[c, str(n)] for c, n in stats["coins_count"].items()],
                     title="Записей по валютам", justify=["l", "r"])
    if stats.get("operations"):
        ui.message("Выполненные операции очистки:")
        for op in stats["operations"]:
            ui.message(f"  • {op}")


def run_cleaning():
    """Первичная обработка и очистка данных (сырые → очищенные)."""
    ui.rule("Первичная обработка и очистка данных")
    raw = load_raw()
    if raw.empty:
        ui.warn("Сырые данные не найдены (data/raw/). "
                "Сначала выполните пункт 1 «Обновить данные».")
        ui.message("Будет очищен имеющийся data/market_data.csv.")
        stored = load_dataset()
        if stored.empty:
            ui.error("И подготовленный датасет отсутствует.")
            return
        clean, stats = clean_data(stored)
    else:
        clean, stats = clean_data(raw)

    if clean.empty:
        ui.error("После очистки не осталось корректных записей.")
        return
    _show_cleaning_stats(stats)

    # Сохраняем очищенный датасет (сырые данные не изменяются).
    from modules.data_sources import save_dataset_atomic
    save_dataset_atomic(clean)
    ui.success("Очищенный датасет сохранён: data/market_data.csv")


def _dataset_panel(df):
    status = source_status(df)
    rows = [("Период", f"{df['date'].min().date()} — {df['date'].max().date()}"),
            ("Активы", f"{df['coin'].nunique()}: " + " ".join(sorted(df['coin'].unique()))),
            ("Записей", str(len(df)))]
    for src, st in status.items():
        rows.append((config.SOURCE_LABELS.get(src, src), f"{st['rows']} записей, {st['coins']} монет"))
    ui.info_panel(rows, title="ДАННЫЕ", border="green")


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
    if res.get("raw_paths"):
        for src, path in res["raw_paths"].items():
            ui.message(f"Сырые данные {config.SOURCE_LABELS.get(src, src)}: {path}")
    if res["saved"]:
        st = res["stats"]
        ui.success(f"Очищено и сохранено: {st['final_rows']} записей из {st['raw_rows']} сырых")
        ui.message("Сырые данные сохранены в data/raw/, очищенный — в data/market_data.csv.")
        _show_cleaning_stats(st)
    else:
        ui.error("Новые данные не получены. Рабочий CSV не изменён.")


# ---------------------------------------------------------------------------
# 2. Просмотр
# ---------------------------------------------------------------------------
def show_table():
    df = load_data()
    if df is None:
        return
    problems = validate_structure(df)
    ui.kv_summary("СТРУКТУРА ДАННЫХ", [
        ("Записей", f"{len(df)}"),
        ("Столбцов", f"{df.shape[1]}"),
        ("Период", f"{df['date'].min().date()} — {df['date'].max().date()}"),
        ("Активов", f"{df['coin'].nunique()}"),
        ("Источников", f"{df['source'].nunique()}"),
        ("Обязательные столбцы", "все на месте" if not problems else "; ".join(problems)),
    ], border="green")
    ui.table([("Столбец", None), ("Тип данных", None)],
             [[c, str(df[c].dtype)] for c in df.columns],
             title="Типы данных по столбцам", justify=["l", "l"])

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


# ---------------------------------------------------------------------------
# 2b. Фильтрация и сортировка
# ---------------------------------------------------------------------------
def _ask(prompt):
    return input(prompt).strip()


def run_filter():
    """Фильтрация и сортировка подготовленного датасета (Pandas)."""
    df = load_data()
    if df is None:
        return
    ui.message("Пустое поле = без фильтра по этому признаку.")
    try:
        coin = _ask("Актив (например BTC, пусто — все): ").upper() or None
        source = _ask("Источник (binance/bitstamp, пусто — все): ").lower() or None
        date_from = filtering.parse_date(_ask("Дата от (YYYY-MM-DD, пусто — без ограничения): "))
        date_to = filtering.parse_date(_ask("Дата до (YYYY-MM-DD, пусто — без ограничения): "))
        price_min = filtering.parse_number(_ask("Цена от (USD, пусто — без ограничения): "))
        price_max = filtering.parse_number(_ask("Цена до (USD, пусто — без ограничения): "))
    except ValueError as exc:
        ui.error(f"Некорректное значение: {exc}")
        return

    if coin and coin not in set(df["coin"]):
        ui.warn(f"Актив {coin} отсутствует. Доступно: {', '.join(sorted(df['coin'].unique()))}")
        return
    if source and source not in set(df["source"]):
        ui.warn(f"Источник {source} отсутствует. Доступно: {', '.join(sorted(df['source'].unique()))}")
        return
    if price_min is not None and price_max is not None and price_min > price_max:
        ui.warn("«Цена от» больше «цена до» — пустой диапазон.")
        return

    filtered = filtering.filter_data(df, coin=coin, source=source, date_from=date_from,
                                     date_to=date_to, price_min=price_min, price_max=price_max)
    ui.success(f"После фильтрации записей: {len(filtered)} из {len(df)}")
    if filtered.empty:
        return

    sort_key = _ask("Сортировать по (date/close/quote_volume/coin) [date]: ").lower() or "date"
    order = _ask("Порядок (asc/desc) [asc]: ").lower() or "asc"
    try:
        ordered = filtering.sort_data(filtered, by=sort_key, ascending=(order != "desc"))
    except ValueError as exc:
        ui.error(str(exc))
        return

    ui.message(f"Показаны первые {min(15, len(ordered))} из {len(ordered)} записей "
               f"(сортировка: {sort_key}, {order}).")
    rows = []
    for _, r in ordered.head(15).iterrows():
        rows.append([r["coin"], r["source"], str(pd.to_datetime(r["date"]).date()),
                     f"{r['close']:,.2f}", f"{r['quote_volume']:,.0f}"])
    ui.table([("Актив", None), ("Источник", None), ("Дата", None),
              ("Цена, USD", None), ("Оборот, USD", None)], rows,
             title="Результат фильтрации и сортировки", justify=["l", "l", "l", "r", "r"])


# ---------------------------------------------------------------------------
# 3. Сравнение активов
# ---------------------------------------------------------------------------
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
    _summary_table(build_summary(df[df["coin"].isin([first, second])]),
                   title=f"Сравнение {first} и {second}")


def _summary_table(summary, title="Сравнительная таблица"):
    """Две компактные таблицы: результативность и цены/оборот."""
    perf, prices = [], []
    for _, r in summary.iterrows():
        perf.append([r["coin"], r["source"], f"{r['change_period_pct']:+.2f}",
                     f"{r['average_daily_return_pct']:+.3f}", f"{r['annual_volatility_pct']:.1f}",
                     f"{r['max_drawdown_pct']:.2f}"])
        prices.append([r["coin"], r["source"], f"{r['min_price_usd']:,.2f}",
                       f"{r['average_price_usd']:,.2f}", f"{r['max_price_usd']:,.2f}",
                       f"{r['average_quote_volume_usd']:,.0f}"])
    ui.table([("Актив", None), ("Источник", None), ("Доходн., %", None),
              ("Ср.дн., %", None), ("Год.волат., %", None), ("Просадка, %", None)],
             perf, title=f"{title}: результативность", justify=["l", "l", "r", "r", "r", "r"])
    ui.table([("Актив", None), ("Источник", None), ("Мин.цена", None), ("Ср.цена", None),
              ("Макс.цена", None), ("Ср.оборот, USD", None)],
             prices, title=f"{title}: цены и оборот", justify=["l", "l", "r", "r", "r", "r"])


# ---------------------------------------------------------------------------
# 4. Аналитическая сводка
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# 5. Сверка источников
# ---------------------------------------------------------------------------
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
             title="Расхождение цен: Binance vs Bitstamp", justify=["l", "r", "r", "r"])


# ---------------------------------------------------------------------------
# 6. Графики
# ---------------------------------------------------------------------------
def _publish_gallery():
    """Скопировать графики в results/chart_gallery и собрать index/catalog/README."""
    import shutil
    GALLERY_DIR.mkdir(parents=True, exist_ok=True)
    for png in CHARTS_DIR.glob("*.png"):
        shutil.copy2(png, GALLERY_DIR / png.name)
    return build_gallery(CATALOG, GALLERY_DIR)


def run_charts():
    df = load_data()
    if df is None:
        return
    with ui.spinner("Построение графиков..."):
        paths = create_all_charts(df, CHARTS_DIR)
        if paths:
            _publish_gallery()
    if not paths:
        ui.warn("Недостаточно данных для построения графиков.")
        return
    ui.success(f"Готово: {len(paths)} графиков в results/charts/")
    for p in paths:
        ui.message(f"  {p.name}")


# ---------------------------------------------------------------------------
# 7. Отчёт
# ---------------------------------------------------------------------------
def run_report():
    df = load_data()
    if df is None:
        return
    summary = build_summary(df)
    if summary.empty:
        ui.warn("Недостаточно данных для отчёта.")
        return
    status = source_status(df)
    completeness = ", ".join(f"{config.SOURCE_LABELS.get(s, s)}: {st['rows']} записей, "
                             f"{st['coins']} монет" for s, st in status.items())
    meta = {
        "period": f"{df['date'].min().date()} — {df['date'].max().date()}",
        "coins": " ".join(sorted(df["coin"].unique())),
        "n_coins": df["coin"].nunique(),
        "rows": len(df),
        "completeness": completeness,
        "summary_binance": summary[summary["source"] == "binance"]
            if "binance" in set(summary["source"]) else summary,
    }
    with ui.spinner("Формирование отчёта..."):
        path = save_report(summary, calculate_drawdowns(df), calculate_volume_dynamics(df),
                           config.RESULTS_DIR, source_comparison=compare_sources(df), meta=meta)
    ui.success(f"Отчёт сохранён: {path}")
    ui.message("Также: results/summary.csv")


# ---------------------------------------------------------------------------
# 8. Галерея
# ---------------------------------------------------------------------------
def open_gallery():
    if not CHARTS_DIR.exists() or not list(CHARTS_DIR.glob("*.png")):
        ui.warn("Графики ещё не построены. Сначала выполните пункт 6.")
        return
    res = _publish_gallery()
    ui.success(f"Галерея обновлена: {res['count']} графиков")
    ui.message(f"Открыть файл: {res['index']}")
    ui.message(f"Каталог: {res['catalog']}")


# ---------------------------------------------------------------------------
# Меню
# ---------------------------------------------------------------------------
MENU = [
    ("1", "Обновить данные (Binance + Bitstamp)", refresh_data),
    ("2", "Просмотреть данные", show_table),
    ("3", "Фильтрация и сортировка данных", run_filter),
    ("4", "Первичная обработка и очистка данных", run_cleaning),
    ("5", "Сравнить криптовалюты", compare_coins),
    ("6", "Аналитическая сводка", run_analysis),
    ("7", "Сравнить источники данных", compare_sources_view),
    ("8", "Построить графики", run_charts),
    ("9", "Сформировать отчёт", run_report),
    ("10", "Открыть галерею графиков", open_gallery),
    ("0", "Выход", None),
]


def _status_panel():
    raw = load_dataset()
    if raw.empty:
        ui.info_panel([("Данные", "датасет не найден (пункт 1)")], title="СОСТОЯНИЕ", border="green")
        return
    rows = [("Период", f"{raw['date'].min().date()} — {raw['date'].max().date()}"),
            ("Записей", str(len(raw))),
            ("Активы", f"{raw['coin'].nunique()}")]
    for src, st in source_status(raw).items():
        rows.append((config.SOURCE_LABELS.get(src, src), f"{st['rows']} записей / {st['coins']} монет"))
    ui.info_panel(rows, title="СОСТОЯНИЕ", border="green")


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
