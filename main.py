"""CryptoAnalytics — консольное меню и координация сценариев.

Порядок работы: загрузка дневных свечей Binance → сохранение исходных данных →
очистка (Pandas) → расчёты (NumPy/Pandas) → аналитические таблицы → графики →
двухэтапный ИИ-анализ (анализ + независимая проверка) → отчёт.
"""
import json
from pathlib import Path

import pandas as pd

from config import (COINS, HISTORY_DAYS, AI_STAGE1_PROVIDER, AI_STAGE2_PROVIDER)
from modules.api import collect_market_data
from modules.csv_loader import load_csv, save_project_csv
from modules.processing import process_data, data_quality_report, validate_structure
from modules.analysis import build_summary, calculate_drawdowns, calculate_volume_dynamics, print_analysis
from modules.ai_analysis import run_two_stage, run_provider_comparison
from modules.visualization import create_all_charts
from modules.report import save_report

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
CHARTS_DIR = RESULTS_DIR / "charts"
AI_DIR = RESULTS_DIR / "ai_history"
RAW_FILE = DATA_DIR / "raw_data.csv"
PROCESSED_FILE = DATA_DIR / "processed_data.csv"


def load_processed_data():
    if not PROCESSED_FILE.exists():
        print("\nФайл обработанных данных не найден. Загрузите данные через пункт 1 или 8.")
        return None
    try:
        df = pd.read_csv(PROCESSED_FILE, parse_dates=["date"])
    except Exception as exc:
        print(f"\nНе удалось прочитать данные: {exc}")
        return None
    if df.empty:
        print("\nФайл с обработанными данными пуст.")
        return None
    return df


def get_analysis(df):
    summary = build_summary(df)
    drawdowns = calculate_drawdowns(df)
    volume_dynamics = calculate_volume_dynamics(df)
    return summary, drawdowns, volume_dynamics


def refresh_data():
    print("\nЗагрузка данных из Binance...")
    print(f"Период: {HISTORY_DAYS} дней; активы: {', '.join(COINS)}")
    raw = collect_market_data(COINS, HISTORY_DAYS)
    if raw.empty:
        print("Не удалось получить данные из Binance. Проверьте подключение к интернету.")
        return
    problems = validate_structure(raw)
    if problems:
        print("Структура данных некорректна:")
        for problem in problems:
            print(f"  - {problem}")
        return
    DATA_DIR.mkdir(exist_ok=True)
    # Исходные данные сохраняются ДО очистки и без производных показателей.
    raw.to_csv(RAW_FILE, index=False)
    print(f"\nИсходные данные: {RAW_FILE} ({len(raw)} строк)")

    print("\nОчистка и подготовка данных...")
    processed = process_data(raw)
    if processed.empty:
        print("Данные не удалось подготовить (слишком мало записей).")
        return
    processed.to_csv(PROCESSED_FILE, index=False)
    print(data_quality_report(processed))
    print(f"Обработанные данные: {PROCESSED_FILE}")


def load_csv_data():
    """Загрузить CSV с котировками, сохранить исходные и обработанные данные."""
    path = input("\nПуть к CSV-файлу: ").strip().strip('"')
    if not path:
        print("Путь не указан.")
        return
    coin = input("Тикер монеты (для формата Binance vision, иначе Enter): ").strip().upper() or None
    df = load_csv(path, coin)
    if df.empty:
        print("Загрузка не удалась.")
        return
    DATA_DIR.mkdir(exist_ok=True)
    save_project_csv(df, RAW_FILE)
    processed = process_data(df)
    if processed.empty:
        print("Не удалось подготовить данные из файла.")
        return
    processed.to_csv(PROCESSED_FILE, index=False)
    print(f"\nИсходные данные: {RAW_FILE}")
    print(f"Обработанные данные: {PROCESSED_FILE}")
    print(data_quality_report(processed))


def show_table():
    df = load_processed_data()
    if df is None:
        return
    latest = df.sort_values("date").groupby("coin", as_index=False).tail(1)
    cols = [c for c in ["coin", "date", "close", "quote_volume", "daily_return_pct",
                        "drawdown_pct", "sma_7", "sma_30"] if c in latest.columns]
    print("\nПоследние доступные показатели:")
    print(latest[cols].to_string(index=False, float_format=lambda x: f"{x:,.4f}"))


def compare_coins():
    df = load_processed_data()
    if df is None:
        return
    available = sorted(df["coin"].dropna().unique())
    print("\nДоступные активы:", ", ".join(available))
    first = input("Первая криптовалюта: ").strip().upper()
    second = input("Вторая криптовалюта: ").strip().upper()
    if first == second or first not in available or second not in available:
        print("Выберите две разные криптовалюты из списка.")
        return
    summary = build_summary(df[df["coin"].isin([first, second])])
    print(summary.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))


def run_analysis():
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных для анализа.")
        return
    print_analysis(summary, drawdowns, volume_dynamics)


def run_charts():
    df = load_processed_data()
    if df is None:
        return
    paths = create_all_charts(df, CHARTS_DIR)
    if not paths:
        print("Недостаточно данных для построения графиков.")
        return
    print("\nГрафики сохранены:")
    for p in paths:
        print(f"  {p}")


def run_ai():
    """Двухэтапный ИИ: этап 1 — анализ, этап 2 — независимая проверка."""
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных для ИИ-анализа.")
        return
    print(f"\nЭтап 1 (анализ): {AI_STAGE1_PROVIDER} | "
          f"Этап 2 (проверка): {AI_STAGE2_PROVIDER}")
    result = run_two_stage(summary, drawdowns, AI_DIR, volume_dynamics)
    if not result:
        print("Не удалось выполнить ИИ-анализ. Проверьте .env и доступность провайдеров.")
        return

    for key, title in (("stage1", "ЭТАП 1 — АНАЛИЗ"), ("stage2", "ЭТАП 2 — ПРОВЕРКА")):
        st = result["stages"].get(key, {})
        print(f"\n=== {title} ({st.get('provider')} · {st.get('model')}) ===")
        if st.get("status") == "ok" and st.get("answer"):
            ans = st["answer"]
            for f in ("summary", "strongest_asset", "weakest_asset",
                      "highest_volatility_asset", "verdict", "comment", "confidence"):
                if ans.get(f) not in (None, ""):
                    print(f"  {f}: {ans.get(f)}")
            if ans.get("risks"):
                print(f"  risks: {ans.get('risks')}")
        else:
            err = st.get("error") or {}
            print(f"  ✗ {st.get('status')}: {err.get('kind')}: {err.get('message', '')}")

    print("\n=== Проверка ответа этапа 1 с расчётами программы ===")
    for item in result.get("validation", []):
        print(f"  {item['field']}: {item['status']} "
              f"(модель={item['model_value']}, расчёт={item['computed_value']})")

    if result.get("comparison", {}).get("stage2_verdict"):
        print("\nВердикт этапа 2:", result["comparison"]["stage2_verdict"])

    print(f"\nИстория сохранена: {result.get('history_file', 'N/A')}")


def run_providers():
    """Сравнить всех провайдеров на одном запросе (диагностика/документация)."""
    df = load_processed_data()
    if df is None:
        return
    summary, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных.")
        return
    print("\nСравнение провайдеров на одном запросе...")
    result = run_provider_comparison(summary, drawdowns, AI_DIR, volume_dynamics)
    print("\n=== Сводка по провайдерам ===")
    for r in result["results"]:
        key = "есть" if r.get("key_present") else "нет"
        if r["status"] == "ok":
            print(f"  {r['provider']:11} ключ={key} ✓ {r['latency_s']}s "
                  f"strongest={r['answer'].get('strongest_asset')}")
        else:
            print(f"  {r['provider']:11} ключ={key} ✗ {r['error_kind']}: {r['error_message']}")
    print(f"\nИстория сохранена: {result.get('history_file', 'N/A')}")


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
        print("Недостаточно данных для отчёта.")
        return
    period = f"{df['date'].min().date()} — {df['date'].max().date()}"
    ai_result = _load_latest_ai_result()
    path = save_report(summary, drawdowns, volume_dynamics, RESULTS_DIR,
                       ai_result=ai_result, meta={"period": period})
    print(f"\nОтчёт сохранён: {path}")
    if ai_result:
        print("В отчёт включены последние сохранённые ответы ИИ.")
    else:
        print("Ответы ИИ не найдены: раздел ИИ в отчёте помечен как незапущенный.")


def menu():
    actions = {
        "1": refresh_data,
        "2": show_table,
        "3": compare_coins,
        "4": run_analysis,
        "5": run_charts,
        "6": run_ai,
        "7": run_report,
        "8": load_csv_data,
        "9": run_providers,
    }
    while True:
        print("""
========================================
          CRYPTOANALYTICS
    Сравнительный анализ криптовалют
========================================
 1. Загрузить данные из Binance
 2. Просмотреть таблицу криптовалют
 3. Сравнить две криптовалюты
 4. Провести статистический анализ
 5. Построить графики (5 графиков)
 6. ИИ-анализ: этап 1 (анализ) + этап 2 (проверка)
 7. Сформировать итоговый отчёт
 8. Загрузить данные из CSV-файла
 9. Сравнить всех ИИ-провайдеров
 0. Выход
""")
        choice = input("Выберите действие: ").strip()
        if choice == "0":
            print("Работа программы завершена.")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except KeyboardInterrupt:
                print("\nОперация прервана пользователем.")
            except Exception as exc:
                print(f"\nОшибка выполнения операции: {exc}")
        else:
            print("Неизвестный пункт меню.")
        input("\nНажмите Enter, чтобы продолжить...")


if __name__ == "__main__":
    menu()
