"""CryptoAnalytics — сравнительный анализ криптовалют."""

import sys

from modules.data_sources import update_dataset
from modules.pipeline import run_pipeline


def show_structure(structure):
    if not structure:
        return
    print("\nСтруктура исходного датасета")
    print(f"Строк: {structure['rows']}, столбцов: {len(structure['columns'])}")
    for column, dtype in structure["dtypes"].items():
        print(f"  {column:<15} {dtype}")


def show_results(result):
    data = result.data
    print("\n" + "=" * 55)
    print("CRYPTOANALYTICS — АНАЛИЗ ЗАВЕРШЁН")
    print("=" * 55)
    print(f"Период:      {data.date.min().date()} — {data.date.max().date()}")
    print(f"Записей:     {len(data)}")
    print(f"Криптовалют: {data.coin.nunique()}")
    print(f"Источников:  {data.source.nunique()}")
    print(f"Графиков:    {len(result.chart_paths)} из 4")
    print(f"Время:       {result.duration_s:.2f} сек.")
    print("\nСохранённые графики:")
    for path in result.chart_paths:
        print(f"  - {path}")


def main():
    if len(sys.argv) > 2 or (
        len(sys.argv) == 2 and sys.argv[1] != "--update"
    ):
        print("Использование: python3 main.py [--update]")
        return 2

    try:
        if len(sys.argv) == 2:
            print("Обновление данных Binance и Bitstamp...")
            updated = update_dataset()
            print(f"Датасет обновлён: {len(updated)} записей")

        print("Выполняется анализ...")
        result = run_pipeline()
        show_structure(result.structure)
        show_results(result)
        return 0

    except Exception as error:
        print(f"Ошибка выполнения: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())