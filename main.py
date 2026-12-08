"""CryptoAnalytics 2.0 — консольное меню и координация сценариев.

Порядок работы: загрузка дневных свечей Binance → сохранение исходных данных →
очистка (Pandas) → расчёты (NumPy/Pandas) → аналитические сводки → графики →
двухэтапный ИИ-анализ (анализ + независимая проверка) → отчёт.

Оформление вывода — модуль modules/ui.py (rich), с безопасным текстовым фолбэком.
"""
import json
from pathlib import Path

import pandas as pd

import config
from modules import ui
from modules.api import collect_market_data
from modules.csv_loader import load_csv, save_project_csv
from modules.processing import process_data, data_quality_report, validate_structure
from modules.analysis import (build_summary, calculate_drawdowns,
                              calculate_volume_dynamics, key_insights)
from modules.ai_analysis import run_two_stage, run_provider_comparison
from modules.ai_providers import get_provider
from modules.visualization import create_all_charts
from modules.report import save_report

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
CHARTS_DIR = RESULTS_DIR / "charts"
AI_DIR = RESULTS_DIR / "ai_history"
RAW_FILE = DATA_DIR / "raw_data.csv"
PROCESSED_FILE = DATA_DIR / "processed_data.csv"


# ---------------------------------------------------------------------------
# Данные
# ---------------------------------------------------------------------------
def load_processed_data(quiet=False):
    if not PROCESSED_FILE.exists():
        if not quiet:
            ui.warn("Обработанные данные не найдены. Загрузите их: пункт 1 (Binance) или 9 (CSV).")
        return None
    try:
        df = pd.read_csv(PROCESSED_FILE, parse_dates=["date"])
    except Exception as exc:
        ui.error(f"Не удалось прочитать данные: {exc}")
        return None
    if df.empty:
        if not quiet:
            ui.warn("Файл обработанных данных пуст.")
        return None
    return df


def get_analysis(df):
    return (build_summary(df), calculate_drawdowns(df), calculate_volume_dynamics(df))


def _dataset_panel(df):
    """Компактная панель о состоянии набора данных."""
    rows = [
        ("Активы", " ".join(sorted(df["coin"].unique()))),
        ("Источник", "Binance"),
        ("Период", f"{df['date'].min().date()} — {df['date'].max().date()}"),
        ("Записей", f"{len(df)}"),
        ("Статус", "✓ Данные загружены"),
    ]
    ui.info_panel(rows, title="ДАННЫЕ", border="green")


def refresh_data():
    ui.rule("Загрузка данных из Binance")
    with ui.spinner("Получение дневных свечей из Binance..."):
        raw = collect_market_data(config.COINS, config.HISTORY_DAYS)
    if raw.empty:
        ui.error("Не удалось получить данные из Binance. Проверьте подключение к интернету.")
        return
    problems = validate_structure(raw)
    if problems:
        ui.error("Структура данных некорректна:")
        for problem in problems:
            ui.message(f"  {problem}")
        return
    DATA_DIR.mkdir(exist_ok=True)
    # Исходные данные сохраняются ДО очистки и без производных показателей.
    raw.to_csv(RAW_FILE, index=False)
    with ui.spinner("Очистка и подготовка данных..."):
        processed = process_data(raw)
    if processed.empty:
        ui.error("Данные не удалось подготовить (слишком мало записей).")
        return
    processed.to_csv(PROCESSED_FILE, index=False)
    ui.success(f"Исходные данные: {RAW_FILE.name} ({len(raw)} строк)")
    ui.success(f"Обработанные данные: {PROCESSED_FILE.name} ({len(processed)} строк)")
    _dataset_panel(processed)


def load_csv_data():
    """Загрузить CSV с котировками, сохранить исходные и обработанные данные."""
    path = input("\nПуть к CSV-файлу: ").strip().strip('"')
    if not path:
        ui.warn("Путь не указан.")
        return
    coin = input("Тикер монеты (для формата Binance vision, иначе Enter): ").strip().upper() or None
    df = load_csv(path, coin)
    if df.empty:
        ui.error("Загрузка не удалась.")
        return
    DATA_DIR.mkdir(exist_ok=True)
    save_project_csv(df, RAW_FILE)
    processed = process_data(df)
    if processed.empty:
        ui.error("Не удалось подготовить данные из файла.")
        return
    processed.to_csv(PROCESSED_FILE, index=False)
    ui.success(f"Исходные данные: {RAW_FILE.name}")
    ui.success(f"Обработанные данные: {PROCESSED_FILE.name}")
    _dataset_panel(processed)


# ---------------------------------------------------------------------------
# Просмотр и сравнение
# ---------------------------------------------------------------------------
def show_table():
    df = load_processed_data()
    if df is None:
        return
    latest = df.sort_values("date").groupby("coin", as_index=False).tail(1)
    rows = []
    for _, r in latest.sort_values("coin").iterrows():
        rows.append([
            r["coin"], str(pd.to_datetime(r["date"]).date()),
            f"{r['close']:,.2f}", f"{r['quote_volume']:,.0f}",
            "—" if pd.isna(r["daily_return_pct"]) else f"{r['daily_return_pct']:+.2f}",
            "—" if pd.isna(r["drawdown_pct"]) else f"{r['drawdown_pct']:.2f}",
        ])
    ui.table(
        [("Актив", None), ("Дата", None), ("Цена, USD", None), ("Оборот, USDT", None),
         ("Дн. доходн., %", None), ("Просадка, %", None)],
        rows, title="Последние доступные показатели",
        justify=["l", "l", "r", "r", "r", "r"])


def compare_coins():
    df = load_processed_data()
    if df is None:
        return
    available = sorted(df["coin"].dropna().unique())
    ui.message("Доступные активы: " + ", ".join(available))
    first = input("Первая криптовалюта: ").strip().upper()
    second = input("Вторая криптовалюта: ").strip().upper()
    if first == second or first not in available or second not in available:
        ui.warn("Выберите две разные криптовалюты из списка.")
        return
    summary = build_summary(df[df["coin"].isin([first, second])])
    _summary_table(summary, title=f"Сравнение {first} и {second}")


# ---------------------------------------------------------------------------
# Аналитика (компактная сводка + таблица)
# ---------------------------------------------------------------------------
def _summary_table(summary, title="Сравнительная таблица"):
    """Две компактные таблицы: результативность и цены/оборот."""
    perf = []
    prices = []
    for _, r in summary.iterrows():
        perf.append([
            r["coin"],
            f"{r['change_period_pct']:+.2f}",
            f"{r['average_daily_return_pct']:+.3f}",
            f"{r['volatility_pct']:.2f}",
            f"{r['max_drawdown_pct']:.2f}",
        ])
        prices.append([
            r["coin"],
            f"{r['min_price_usd']:,.2f}",
            f"{r['average_price_usd']:,.2f}",
            f"{r['max_price_usd']:,.2f}",
            f"{r['average_quote_volume_usd']:,.0f}",
        ])
    ui.table(
        [("Актив", None), ("Доходн., %", None), ("Ср.дн., %", None),
         ("Волат., %", None), ("Просадка, %", None)],
        perf, title=f"{title}: результативность",
        justify=["l", "r", "r", "r", "r"])
    ui.table(
        [("Актив", None), ("Мин. цена", None), ("Ср. цена", None),
         ("Макс. цена", None), ("Ср. оборот, USDT", None)],
        prices, title=f"{title}: цены и оборот",
        justify=["l", "r", "r", "r", "r"])


def run_analysis():
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        ui.warn("Недостаточно данных для анализа.")
        return
    ins = key_insights(summary)
    ui.kv_summary("КЛЮЧЕВЫЕ ВЫВОДЫ", [
        ("Лучшая доходность", ins.get("best_return", "—")),
        ("Худшая доходность", ins.get("worst_return", "—")),
        ("Наименьшая волатильность", ins.get("lowest_volatility", "—")),
        ("Наибольшая волатильность", ins.get("highest_volatility", "—")),
        ("Максимальная просадка", ins.get("max_drawdown", "—")),
    ], border="magenta")
    _summary_table(summary, title="Сравнительная таблица показателей")


# ---------------------------------------------------------------------------
# Графики
# ---------------------------------------------------------------------------
def run_charts():
    df = load_processed_data()
    if df is None:
        return
    with ui.spinner("Построение семи графиков..."):
        paths = create_all_charts(df, CHARTS_DIR)
    if not paths:
        ui.warn("Недостаточно данных для построения графиков.")
        return
    ui.success(f"Готово: {len(paths)} графиков в {CHARTS_DIR.relative_to(BASE_DIR)}/")
    names = {
        "price_dynamics.png": "динамика цен (база 100)",
        "period_return.png": "доходность за период",
        "volatility.png": "волатильность",
        "trading_volume.png": "оборот в USDT",
        "max_drawdown.png": "максимальная просадка",
        "risk_return.png": "риск/доходность",
        "drawdown_curve.png": "кривая просадки",
    }
    for p in paths:
        ui.message(f"  {p.name} — {names.get(p.name, '')}")


# ---------------------------------------------------------------------------
# ИИ: два этапа и сравнение провайдеров
# ---------------------------------------------------------------------------
def _provider_status(provider_name):
    try:
        p = get_provider(provider_name)
    except ValueError:
        return provider_name, "неизвестный провайдер", False
    return p.name, p.model, p.is_configured()


def run_ai():
    """Двухэтапный ИИ: этап 1 — анализ, этап 2 — независимая проверка."""
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        ui.warn("Недостаточно данных для ИИ-анализа.")
        return

    s1, s2 = config.AI_STAGE1_PROVIDER, config.AI_STAGE2_PROVIDER
    n1, m1, ok1 = _provider_status(s1)
    n2, m2, ok2 = _provider_status(s2)
    ui.kv_summary("AI-ЭТАПЫ", [
        ("Этап 1 (анализ)", f"{n1} · {m1}" + ("" if ok1 else "  [нет ключа]")),
        ("Этап 2 (проверка)", f"{n2} · {m2}" + ("" if ok2 else "  [нет ключа]")),
    ], border="cyan")
    if not ok1:
        ui.error(f"У провайдера этапа 1 ({n1}) нет ключа — задайте его в .env.")
        return
    if not ok2:
        ui.warn(f"У провайдера этапа 2 ({n2}) нет ключа — проверка может не выполниться.")

    with ui.spinner("Запрос к ИИ (этап 1 → этап 2)..."):
        result = run_two_stage(summary, drawdowns, AI_DIR, volume_dynamics)
    if not result:
        ui.error("Не удалось выполнить ИИ-анализ. Проверьте .env и доступность провайдеров.")
        return

    for key, title, color in (("stage1", "ЭТАП 1 — АНАЛИЗ", "cyan"),
                              ("stage2", "ЭТАП 2 — ПРОВЕРКА", "magenta")):
        st = result["stages"].get(key, {})
        head = f"{title}: {st.get('provider')} · {st.get('model')} [{st.get('status')}]"
        if st.get("status") == "ok" and st.get("answer"):
            ans = st["answer"]
            rows = []
            for label, f in (("Краткий вывод", "summary"), ("Сильнейший актив", "strongest_asset"),
                             ("Слабейший актив", "weakest_asset"),
                             ("Наибольшая волатильность", "highest_volatility_asset"),
                             ("Вердикт", "verdict"), ("Комментарий", "comment"),
                             ("Уверенность", "confidence")):
                if ans.get(f) not in (None, ""):
                    rows.append((label, ans.get(f)))
            if ans.get("risks"):
                rows.append(("Риски", "; ".join(map(str, ans["risks"]))))
            ui.info_panel(rows, title=head, border=color)
        else:
            err = st.get("error") or {}
            ui.error(f"{head} — {err.get('kind')}: {err.get('message', '')}")

    checks = result.get("validation", [])
    if checks:
        rows = [[c["field"], str(c["model_value"]), str(c["computed_value"]),
                 "✓" if c["status"] == "СОВПАДАЕТ" else ("✗" if c["status"] == "РАСХОЖДЕНИЕ" else "—")]
                for c in checks]
        ui.table([("Поле", None), ("Модель", None), ("Расчёт", None), ("Сверка", None)],
                 rows, title="Сверка ответа с расчётами программы")

    verdict = result.get("comparison", {}).get("stage2_verdict")
    if verdict:
        ui.success(f"Вердикт этапа 2: {verdict}")
    ui.message(f"История сохранена: {result.get('history_file', 'N/A')}")


def run_providers():
    """Сравнить всех четырёх провайдеров на одном запросе (диагностика)."""
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        ui.warn("Недостаточно данных.")
        return
    with ui.spinner("Сравнение четырёх провайдеров на одном запросе..."):
        result = run_provider_comparison(summary, drawdowns, AI_DIR, volume_dynamics)

    rows = []
    for r in result["results"]:
        key = "есть" if r.get("key_present") else "нет"
        if r["status"] == "ok":
            ans = r.get("answer") or {}
            rows.append([r["provider"], r["model"], key,
                         f"{r['latency_s']} с", "✓ ok",
                         f"{ans.get('strongest_asset')}/{ans.get('weakest_asset')}/"
                         f"{ans.get('highest_volatility_asset')}"])
        else:
            rows.append([r["provider"], r["model"], key, f"{r['latency_s']} с",
                         f"✗ {r['error_kind']}", (r.get("error_message") or "")[:40]])
    ui.table([("Провайдер", None), ("Модель", None), ("Ключ", None), ("Время", None),
              ("Статус", None), ("С/A/V", None)], rows,
             title="Сравнение AI-провайдеров (strongest/weakest/volatility)",
             justify=["l", "l", "l", "r", "l", "l"], wide=True)
    ui.message(f"История сохранена: {result.get('history_file', 'N/A')}")


# ---------------------------------------------------------------------------
# Отчёт
# ---------------------------------------------------------------------------
def _load_latest_ai_result():
    files = sorted(AI_DIR.glob("ai_analysis_*.json")) if AI_DIR.exists() else []
    if not files:
        return None
    try:
        data = json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None
    data.setdefault("history_file", str(files[-1].relative_to(BASE_DIR)))
    return data


def run_report():
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        ui.warn("Недостаточно данных для отчёта.")
        return
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    ai_result = _load_latest_ai_result()
    with ui.spinner("Формирование отчётов (TXT/CSV/JSON)..."):
        path = save_report(summary, drawdowns, volume_dynamics, RESULTS_DIR,
                           ai_result=ai_result, meta={"period": period})
    ui.success(f"Отчёт сохранён: {path}")
    ui.message("Также: results/summary.csv, results/report.json")
    if ai_result:
        ui.success("В отчёт включены последние сохранённые ответы ИИ.")
    else:
        ui.warn("Ответы ИИ не найдены: раздел ИИ в отчёте помечен как незапущенный.")


# ---------------------------------------------------------------------------
# Меню
# ---------------------------------------------------------------------------
MENU = [
    ("1", "Загрузить данные (Binance)", refresh_data),
    ("2", "Просмотреть данные", show_table),
    ("3", "Сравнить криптовалюты", compare_coins),
    ("4", "Аналитика (сводка + таблица)", run_analysis),
    ("5", "Построить графики (7)", run_charts),
    ("6", "AI-анализ (2 этапа)", run_ai),
    ("7", "Сравнить AI-провайдеры (4)", run_providers),
    ("8", "Сформировать отчёт", run_report),
    ("9", "Загрузить CSV", load_csv_data),
    ("0", "Выход", None),
]


def _status_panel():
    """Компактная панель состояния: данные и ключи ИИ."""
    df = load_processed_data(quiet=True)
    if df is None:
        data_status = "нет данных (пункт 1 или 9)"
    else:
        data_status = f"{len(df)} строк · {df['date'].min().date()} — {df['date'].max().date()}"
    stages = (f"1:{config.AI_STAGE1_PROVIDER} → 2:{config.AI_STAGE2_PROVIDER}")
    ui.info_panel([
        ("Данные", data_status),
        ("Активы", " ".join(config.COINS)),
        ("AI-этапы", stages),
    ], title="СОСТОЯНИЕ", border="green")


def menu():
    ui.header()
    actions = {key: func for key, _label, func in MENU if func}
    while True:
        _status_panel()
        rows = [[key, label] for key, label, _f in MENU]
        ui.table([("Пункт", None), ("Действие", None)], rows, title="ГЛАВНОЕ МЕНЮ",
                 justify=["l", "l"])
        choice = input("Выберите действие: ").strip()
        if choice == "0":
            if _confirm_exit():
                ui.success("Работа программы завершена. До встречи!")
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


def _confirm_exit():
    try:
        answer = input("Выйти из программы? [y/N]: ").strip().lower()
    except EOFError:
        return True
    return answer in ("y", "yes", "д", "да")


if __name__ == "__main__":
    menu()
