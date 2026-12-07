"""CryptoAnalytics 2.0 — консольное меню и координация сценариев."""
import sys
from pathlib import Path
import pandas as pd

from config import COINS, HISTORY_DAYS, OPENROUTER_MODEL_1, OPENROUTER_MODEL_2
from modules.api import collect_market_data
from modules.csv_loader import load_csv, save_project_csv
from modules.processing import process_data, data_quality_report
from modules.analysis import (
    build_summary, compare_api_sources, calculate_correlations,
    calculate_drawdowns, calculate_volume_dynamics, print_analysis,
)
from modules.ai_analysis import run_two_model_analysis
from modules.visualization import create_all_charts
from modules.report import save_report

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
RAW_FILE = DATA_DIR / "raw_data.csv"
PROCESSED_FILE = DATA_DIR / "processed_data.csv"


def load_processed_data():
    if not PROCESSED_FILE.exists():
        print("\nФайл обработанных данных не найден. Загрузите данные через пункт 1.")
        return None
    try:
        df = pd.read_csv(PROCESSED_FILE, parse_dates=["date"])
        if df.empty:
            print("\nФайл с обработанными данными пуст.")
            return None
        return df
    except Exception as exc:
        print(f"\nНе удалось прочитать данные: {exc}")
        return None


def refresh_data():
    print("\nЗагрузка данных из Binance...")
    print(f"Период: {HISTORY_DAYS} дней")
    print(f"Активы: {', '.join(COINS)}")
    raw = collect_market_data(COINS, HISTORY_DAYS)
    if raw.empty:
        print("Не удалось получить данные из Binance. Проверьте подключение к интернету.")
        return
    DATA_DIR.mkdir(exist_ok=True)
    raw.to_csv(RAW_FILE, index=False)
    print("\nОчистка и подготовка данных...")
    processed = process_data(raw)
    if processed.empty:
        print("Данные не удалось подготовить (слишком мало записей).")
        return
    processed.to_csv(PROCESSED_FILE, index=False)
    print(f"\n{data_quality_report(processed)}")
    print(f"Исходные данные: {RAW_FILE}")
    print(f"Обработанные данные: {PROCESSED_FILE}")


def load_csv_data():
    """Пользователь загружает CSV-файл с историческими котировками."""
    path = input("\nПуть к CSV-файлу: ").strip().strip('"')
    if not path:
        print("Путь не указан.")
        return
    coin_input = input("Тикер монеты (например, BTC): ").strip().upper()
    coin = coin_input or None
    df = load_csv(path, coin)
    if df.empty:
        print("Загрузка не удалась.")
        return
    DATA_DIR.mkdir(exist_ok=True)
    save_project_csv(df, PROCESSED_FILE)
    print(f"\nДанные сохранены в {PROCESSED_FILE}")
    print(f"Записей: {len(df)}; Активы: {', '.join(sorted(df['coin'].unique()))}")
    print(f"Период: {df['date'].min().date()} — {df['date'].max().date()}")


def show_table():
    df = load_processed_data()
    if df is None:
        return
    latest = df.sort_values("date").groupby("coin", as_index=False).tail(1)
    available_cols = ["coin", "date", "close", "volume", "daily_return_pct",
                      "volatility_pct", "rsi_14", "sma_7", "sma_30"]
    show_cols = [c for c in available_cols if c in latest.columns]
    print("\nПоследние доступные показатели:")
    print(latest[show_cols].to_string(index=False, float_format=lambda x: f"{x:,.4f}"))


def get_analysis(df):
    summary = build_summary(df)
    api_comparison = compare_api_sources(df)
    correlations = calculate_correlations(df)
    drawdowns = calculate_drawdowns(df)
    volume_dynamics = calculate_volume_dynamics(df)
    return summary, api_comparison, correlations, drawdowns, volume_dynamics


def run_analysis():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных для анализа.")
        return
    print_analysis(summary, api_comparison, correlations, drawdowns, volume_dynamics)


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


def run_charts():
    df = load_processed_data()
    if df is None:
        return
    paths = create_all_charts(df, RESULTS_DIR / "charts")
    print("\nГрафики сохранены:")
    for p in paths:
        print(f"  {p}")


def run_ai():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns, volume_dynamics = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных для ИИ-анализа.")
        return
    print(f"\nИИ-модели: {OPENROUTER_MODEL_1}  |  {OPENROUTER_MODEL_2}")
    print("Запуск двух независимых ИИ-моделей...")
    result = run_two_model_analysis(summary, correlations, drawdowns,
                                    RESULTS_DIR / "ai_history", volume_dynamics)
    if not result:
        print("Не удалось получить ответы от обеих моделей. Проверьте .env и доступность OpenRouter.")
        return
    print("\n=== Результаты ===")
    for model_id, answer in result["models"].items():
        print(f"\n--- {model_id} ---")
        print("Краткий вывод:", answer.get("summary", "Нет краткого вывода."))
        print("Сильнейший актив:", answer.get("strongest_asset", "не определён"))
        print("Слабейший актив:", answer.get("weakest_asset", "не определён"))
        print("Наибольшая волатильность:", answer.get("highest_volatility_asset", "не определена"))
        print("Наиболее перспективный:", answer.get("most_promising", "не определён"))
        print("Наиболее рискованный:", answer.get("riskiest_asset", "не определён"))
        print("Уверенность:", answer.get("confidence", "не указана"))

    print("\n=== Сопоставление ответов ===")
    comp = result["comparison"]
    for field, status in comp.get("agreements", comp).items():
        if field != "note" and field != "available_models":
            print(f"  {field}: {status}")
    if "note" in comp:
        print("  Примечание:", comp["note"])

    print("\n=== Проверка ключевых полей ===")
    for item in result.get("validation", []):
        print(f"  [{item['model']}] {item['field']}: {item['status']} — {item['detail']}")

    if result.get("errors"):
        print("\n=== Ошибки моделей ===")
        for model_id, err in result["errors"].items():
            print(f"  {model_id}: {err.get('kind')}: {err.get('message')}")

    print(f"\nИстория сохранена: {result.get('history_file', 'N/A')}")


def run_report():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns, volume_dynamics = get_analysis(df)
    path = save_report(summary, api_comparison, correlations, drawdowns, RESULTS_DIR, volume_dynamics)
    print(f"\nОтчёт сохранён: {path}")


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
    }
    while True:
        print("""
========================================
         CRYPTOANALYTICS 2.0
    Сравнительный анализ криптовалют
========================================
 1. Загрузить данные из Binance
 2. Просмотреть таблицу криптовалют
 3. Сравнить две криптовалюты
 4. Провести статистический анализ
 5. Построить графики
 6. Запустить ИИ-анализ (2 модели)
 7. Сформировать итоговый отчёт
 8. Загрузить данные из CSV-файла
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
                import traceback; traceback.print_exc()
        else:
            print("Неизвестный пункт меню.")
        input("\nНажмите Enter, чтобы продолжить...")


if __name__ == "__main__":
    menu()
