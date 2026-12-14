
"""Загрузка, очистка, фильтрация и сортировка данных."""

import pandas as pd

from config import REQUIRED_COLUMNS

NUMERIC_COLUMNS = [
    "open", "high", "low", "close", "volume", "quote_volume"
]

KEY_COLUMNS = ["date", "source", "coin"]
OTHER_COLUMNS = [
    column for column in REQUIRED_COLUMNS
    if column not in KEY_COLUMNS
]


def dataset_structure(data):
    """Компактное описание структуры исходного датасета."""
    return {
        "rows": len(data),
        "columns": list(data.columns),
        "dtypes": {column: str(dtype) for column, dtype in data.dtypes.items()},
    }


def load_dataset(path):
    """Загрузка CSV и проверка обязательных столбцов."""
    data = pd.read_csv(path)

    missing = set(REQUIRED_COLUMNS) - set(data.columns)
    if missing:
        raise ValueError(
            f"Отсутствуют столбцы: {', '.join(sorted(missing))}"
        )

    return data


def clean_data(data, verbose=True):
    """Очистка данных. Возвращает (очищенные данные, статистика).

    Стратегия дубликатов детерминирована: из группы строк с одинаковым
    ключом (date, source, coin) выбирается строка с максимальным
    quote_volume — это наиболее полная (наиболее актуальная) свеча.
    Конфликтующие группы (разные значения при одном ключе) не удаляются
    молча, а учитываются в статистике.
    """
    stats = {"rows_before": len(data)}
    data = data[REQUIRED_COLUMNS].copy()

    # Нормализация текстовых полей и преобразование типов
    data["coin"] = data["coin"].astype("string").str.strip().str.upper()
    data["source"] = data["source"].astype("string").str.strip().str.lower()
    data["date"] = pd.to_datetime(data["date"], errors="coerce")

    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    # Пропуски: ключевые поля и прочие обязательные значения считаются
    # раздельно, чтобы строки не учитывались дважды.
    missing_key = data[KEY_COLUMNS].isna().any(axis=1)
    missing_other = data[OTHER_COLUMNS].isna().any(axis=1) & ~missing_key
    stats["missing_key"] = int(missing_key.sum())
    stats["missing_other"] = int(missing_other.sum())
    stats["missing"] = stats["missing_key"] + stats["missing_other"]
    data = data.dropna(subset=REQUIRED_COLUMNS)

    # Проверка корректности рыночных значений: цены > 0, объёмы >= 0, OHLC
    valid = (
        (data[["open", "high", "low", "close"]] > 0).all(axis=1)
        & (data[["volume", "quote_volume"]] >= 0).all(axis=1)
        & (data["high"] >= data[["open", "close"]].max(axis=1))
        & (data["low"] <= data[["open", "close"]].min(axis=1))
        & (data["high"] >= data["low"])
    )
    stats["invalid_values"] = int((~valid).sum())
    data = data[valid]

    # Дубликаты по ключу (date, source, coin)
    rows_before_dedup = len(data)
    key = data.set_index(KEY_COLUMNS)

    # Конфликтующие группы: один ключ, но разные значения close
    close_variants = (
        key["close"].groupby(level=KEY_COLUMNS).nunique()
    )
    conflicting_keys = set(close_variants[close_variants > 1].index)
    stats["conflicting_groups"] = len(conflicting_keys)

    # Детерминированное разрешение: строка с максимальным quote_volume
    data = (
        data.sort_values("quote_volume")
        .drop_duplicates(KEY_COLUMNS, keep="last")
    )
    stats["duplicates_removed"] = rows_before_dedup - len(data)
    stats["rows_after"] = len(data)

    if verbose:
        print("Очистка данных:")
        print(f"  строк до очистки:        {stats['rows_before']}")
        print(f"  пропусков в ключах:      {stats['missing_key']}")
        print(f"  пропусков в значениях:   {stats['missing_other']}")
        print(f"  некорректных значений:   {stats['invalid_values']}")
        print(f"  удалено дубликатов:      {stats['duplicates_removed']}")
        print(f"  конфликтующих групп:     {stats['conflicting_groups']}"
              " (оставлена строка с наибольшим quote_volume)")
        print(f"  строк после очистки:     {stats['rows_after']}")

    # Сортировка
    return data.sort_values(
        ["coin", "source", "date"]
    ).reset_index(drop=True), stats


def filter_data(data, coin=None, source=None, start=None, end=None):
    result = data.copy()

    if coin:
        result = result[result["coin"] == coin.strip().upper()]

    if source:
        result = result[result["source"] == source.strip().lower()]

    if start:
        result = result[result["date"] >= pd.Timestamp(start)]

    if end:
        result = result[result["date"] <= pd.Timestamp(end)]

    return result.reset_index(drop=True)
