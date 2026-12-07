from pathlib import Path
import pandas as pd

from config import COINS, HISTORY_DAYS
from modules.api import collect_market_data
from modules.processing import process_data
from modules.analysis import (
    build_summary, compare_api_sources, calculate_correlations,
    calculate_drawdowns, print_analysis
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
        print("\nСначала получите данные через пункт 1.")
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
    print("\nПолучение данных из CoinGecko и Binance...")
    raw = collect_market_data(COINS, HISTORY_DAYS)
    if raw.empty:
        print("Не удалось получить данные. Проверьте подключение и доступность API.")
        return
    DATA_DIR.mkdir(exist_ok=True)
    raw.to_csv(RAW_FILE, index=False)
    processed = process_data(raw)
    processed.to_csv(PROCESSED_FILE, index=False)
    print(f"\nПолучено строк: {len(raw)}; после обработки: {len(processed)}")
    print(f"Исходные данные: {RAW_FILE}")
    print(f"Обработанные данные: {PROCESSED_FILE}")


def show_table():
    df = load_processed_data()
    if df is None:
        return
    latest = df.sort_values("date").groupby("coin", as_index=False).tail(1)
    columns = ["coin", "date", "cg_price", "market_cap", "cg_volume",
               "binance_close", "source_difference_pct"]
    print("\nПоследние доступные показатели:")
    print(latest[columns].to_string(index=False, float_format=lambda x: f"{x:,.4f}"))


def get_analysis(df):
    summary = build_summary(df)
    api_comparison = compare_api_sources(df)
    correlations = calculate_correlations(df)
    drawdowns = calculate_drawdowns(df)
    return summary, api_comparison, correlations, drawdowns


def run_analysis():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns = get_analysis(df)
    print_analysis(summary, api_comparison, correlations, drawdowns)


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
    for path in paths:
        print(f" - {path}")


def run_ai():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns = get_analysis(df)
    if summary.empty:
        print("Недостаточно данных для ИИ-анализа.")
        return
    print("\nЗапуск двух независимых ИИ-моделей...")
    result = run_two_model_analysis(summary, api_comparison, correlations, drawdowns,
                                    RESULTS_DIR / "ai_history")
    if not result:
        print("Не удалось получить полноценные ответы. Проверьте .env и доступность провайдеров.")
        return
    for model_name, answer in result["models"].items():
        print(f"\n--- {model_name} ---")
        print(answer.get("summary", "Нет краткого вывода."))
        print("Сильнейший актив:", answer.get("strongest_asset", "не определён"))
        print("Слабейший актив:", answer.get("weakest_asset", "не определён"))
        print("Наибольшая волатильность:", answer.get("highest_volatility_asset", "не определена"))
        print("Оценка уверенности:", answer.get("confidence", "не указана"))
    print("\n--- Сопоставление ---")
    print("Совпадение по сильнейшему активу:", result["comparison"]["strongest_asset_agreement"])
    print("Совпадение по слабейшему активу:", result["comparison"]["weakest_asset_agreement"])
    print("Совпадение по волатильности:", result["comparison"]["volatility_agreement"])
    print("Проверка фактических полей:")
    for item in result["validation"]:
        print(f"- {item['model']}: {item['field']} — {item['status']} ({item['detail']})")
    print("История сохранена:", result["history_file"])


def run_report():
    df = load_processed_data()
    if df is None:
        return
    summary, api_comparison, correlations, drawdowns = get_analysis(df)
    path = save_report(summary, api_comparison, correlations, drawdowns, RESULTS_DIR)
    print(f"\nОтчёт сохранён: {path}")


def menu():
    actions = {"1": refresh_data, "2": show_table, "3": compare_coins,
               "4": run_analysis, "5": run_charts, "6": run_ai, "7": run_report}
    while True:
        print("""
========================================
             CRYPTOANALYTICS 2.0
       Сравнительный анализ криптовалют
========================================
1. Получить актуальные и исторические данные
2. Просмотреть таблицу криптовалют
3. Сравнить две криптовалюты
4. Провести статистический анализ
5. Построить графики
6. Запустить сравнение двух ИИ
7. Сформировать итоговый отчёт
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
