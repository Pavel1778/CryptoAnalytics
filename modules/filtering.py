"""Фильтрация и сортировка подготовленного датасета (Pandas).

Модуль даёт явные операции фильтрации и сортировки, доступные пользователю.
Здесь — чистые функции над DataFrame; консольный ввод/вывод — в main.py.
"""
import pandas as pd


def filter_data(df, coin=None, source=None, date_from=None, date_to=None,
                price_min=None, price_max=None):
    """Отфильтровать датасет по активу/источнику/диапазону дат/цене.

    Параметры None означают «не фильтровать». Возвращает новый DataFrame.
    Использует .loc и .query по назначению.
    """
    if df is None or df.empty:
        return df
    out = df
    if coin:
        out = out.loc[out["coin"] == coin.upper()]
    if source:
        out = out.loc[out["source"] == source.lower()]
    if date_from is not None:
        out = out.loc[out["date"] >= pd.Timestamp(date_from)]
    if date_to is not None:
        out = out.loc[out["date"] <= pd.Timestamp(date_to)]
    if price_min is not None:
        out = out.loc[out["close"] >= float(price_min)]
    if price_max is not None:
        out = out.loc[out["close"] <= float(price_max)]
    return out.reset_index(drop=True)


def sort_data(df, by="date", ascending=True):
    """Отсортировать по дате/цене/объёму/названию актива.

    Допустимые ключи: date, close, quote_volume, coin.
    """
    mapping = {"date": "date", "close": "close", "price": "close",
               "quote_volume": "quote_volume", "volume": "quote_volume",
               "coin": "coin"}
    col = mapping.get(str(by).lower())
    if col is None or col not in df.columns:
        raise ValueError(f"Нельзя сортировать по '{by}'. "
                         f"Доступно: date, close, quote_volume, coin")
    return df.sort_values(col, ascending=ascending).reset_index(drop=True)


def parse_date(text):
    """Разобрать дату из строки. ValueError при некорректном вводе."""
    if text is None or not str(text).strip():
        return None
    return pd.to_datetime(str(text).strip(), errors="raise").normalize()


def parse_number(text):
    """Разобрать число из строки. ValueError при некорректном вводе."""
    if text is None or not str(text).strip():
        return None
    return float(str(text).strip().replace(",", "."))
