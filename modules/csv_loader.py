"""Загрузка исторических котировок из локальных CSV-файлов.

Поддерживаются два формата:

1. Формат проекта (результат работы modules/api.py):
   date, coin, coin_name, open, high, low, close, volume, quote_volume, trades
   coin — тикер (BTC, ETH, ...), date — ISO-дата.

2. Binance Daily Klines CSV (data.binance.vision, открытый источник
   без API-ключа): столбцы без заголовка
   open_time, open, high, low, close, volume, close_time, quote_volume,
   count, taker_buy_base, taker_buy_quote, ignore
   open_time в миллисекундах (или микросекундах в архивах vision).

Формат определяется автоматически. Данные не выдумываются: файл либо
содержит реальные котировки, либо загрузка завершается ошибкой.
"""
from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_FORMAT_COLUMNS = {"date", "coin", "close"}

BINANCE_VISION_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume",
    "close_time", "quote_volume", "count",
    "taker_buy_base", "taker_buy_quote", "ignore",
]


def load_csv(path, coin=None):
    """Загрузить CSV с котировками и вернуть DataFrame в формате проекта.

    coin — тикер, который нужно присвоить строкам (обязателен для формата
    Binance vision, где тикера нет в столбцах).
    При ошибке возвращает пустой DataFrame, печатая причину.
    """
    path = Path(path)
    if not path.exists():
        print(f"Файл не найден: {path}")
        return pd.DataFrame()
    try:
        # Читаем первую строку как набор имён столбцов (header по умолчанию)
        head = pd.read_csv(path, nrows=0)
    except Exception as exc:
        print(f"Не удалось прочитать CSV: {exc}")
        return pd.DataFrame()

    columns = [str(c).strip().lower() for c in head.columns]
    column_set = set(columns)
    vision_columns = {c.lower() for c in BINANCE_VISION_COLUMNS}
    # Определяем, является ли первая строка заголовком (все имена не числовые).
    try:
        numeric_columns = all(float(c) is not None for c in columns)
    except (ValueError, TypeError):
        numeric_columns = False

    if PROJECT_FORMAT_COLUMNS <= column_set:
        # Проектный формат (с заголовком date,coin,close,...)
        frame = _load_project_format(path)
    elif "open_time" in column_set or (not numeric_columns and column_set <= vision_columns):
        # Формат Binance vision с заголовком
        frame = _load_binance_vision(path, coin, has_header=True)
    elif numeric_columns and len(columns) == len(BINANCE_VISION_COLUMNS):
        # Формат Binance vision без заголовка (12 числовых столбцов)
        frame = _load_binance_vision(path, coin, has_header=False)
    else:
        print("Неизвестный формат CSV. Ожидаются столбцы date,coin,close "
              "или формат Binance daily klines (open_time,open,high,low,close,...).")
        return pd.DataFrame()

    if frame.empty:
        print("Файл не содержит корректных строк с котировками.")
    else:
        print(f"Загружено {len(frame)} записей: {', '.join(sorted(frame['coin'].unique()))}")
    return frame


def _load_project_format(path):
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        print(f"Ошибка чтения CSV (проектный формат): {exc}")
        return pd.DataFrame()
    df.columns = [str(c).strip().lower() for c in df.columns]
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["coin"] = df["coin"].astype(str).str.upper().str.strip()
    for col in ["open", "high", "low", "close", "volume", "quote_volume", "trades"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = np.nan
    df = df.dropna(subset=["date", "coin", "close"])
    df = df[df["close"] > 0]
    keep = ["date", "coin", "coin_name", "open", "high", "low", "close",
            "volume", "quote_volume", "trades"]
    for col in ["coin_name"] + keep:
        if col not in df.columns:
            df[col] = np.nan
    return df[keep].sort_values(["coin", "date"]).reset_index(drop=True)


def _load_binance_vision(path, coin, has_header=True):
    if not coin:
        print("Для формата Binance vision укажите тикер, например: BTC")
        return pd.DataFrame()
    try:
        if has_header:
            df = pd.read_csv(path)
            df.columns = [str(c).strip().lower() for c in df.columns]
        else:
            df = pd.read_csv(path, header=None, names=BINANCE_VISION_COLUMNS)
    except Exception as exc:
        print(f"Ошибка чтения CSV (Binance vision): {exc}")
        return pd.DataFrame()

    for col in ["open", "high", "low", "close", "volume", "quote_volume", "count"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    timestamps = pd.to_numeric(df["open_time"], errors="coerce")
    # data.binance.vision использует микросекунды, api.binance.com — миллисекунды
    unit = "us" if timestamps.dropna().astype("int64").mean() > 1e14 else "ms"
    df["date"] = pd.to_datetime(timestamps, unit=unit, utc=True).dt.normalize()
    df["coin"] = coin.upper()
    df["coin_name"] = coin.upper()
    df = df.rename(columns={"count": "trades"})
    df = df.dropna(subset=["date", "close"])
    df = df[df["close"] > 0]
    return df[["date", "coin", "coin_name", "open", "high", "low", "close",
               "volume", "quote_volume", "trades"]].sort_values("date").reset_index(drop=True)


def save_project_csv(df, path):
    """Сохранить DataFrame в проектном CSV-формате."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keep = [c for c in ["date", "coin", "coin_name", "open", "high", "low",
                        "close", "volume", "quote_volume", "trades"] if c in df.columns]
    df[keep].to_csv(path, index=False)
    return path
