
"""Очистка, проверка и фильтрация данных."""

import pandas as pd

from config import REQUIRED_COLUMNS


def clean_data(data):
    missing = set(REQUIRED_COLUMNS) - set(data.columns)

    if missing:
        raise ValueError(
            f"Отсутствуют столбцы: {', '.join(sorted(missing))}"
        )

    data = data[REQUIRED_COLUMNS].copy()

    # Нормализация текстовых полей
    for column in ["coin", "source"]:
        data[column] = (
            data[column]
            .astype("string")
            .str.strip()
        )

    # Преобразование типов
    data["date"] = pd.to_datetime(
        data["date"], errors="coerce"
    )

    numeric = [
        "open", "high", "low", "close",
        "volume", "quote_volume"
    ]

    for column in numeric:
        data[column] = pd.to_numeric(
            data[column], errors="coerce"
        )

    data["coin"] = data["coin"].str.upper()
    data["source"] = data["source"].str.lower()

    # Удаление пропусков и пустых строк
    data = data.dropna(subset=REQUIRED_COLUMNS)

    data = data[
        (data["coin"] != "")
        & (data["source"] != "")
    ]

    # Проверка корректности рыночных значений
    data = data[
        (data["open"] > 0)
        & (data["high"] > 0)
        & (data["low"] > 0)
        & (data["close"] > 0)
        & (data["high"] >= data["low"])
        & (data["high"] >= data["open"])
        & (data["high"] >= data["close"])
        & (data["low"] <= data["open"])
        & (data["low"] <= data["close"])
        & (data["volume"] >= 0)
        & (data["quote_volume"] >= 0)
    ]

    # Удаление повторов по ключу наблюдения
    data = data.drop_duplicates(
        ["date", "source", "coin"],
        keep="last"
    )

    # Сортировка
    return data.sort_values(
        ["coin", "source", "date"]
    ).reset_index(drop=True)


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
