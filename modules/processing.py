"""Очистка, проверка и подготовка рыночных данных к анализу.

Требования ТЗ по обработке данных:
- проверка типов и структуры;
- проверка пропусков;
- обработка некорректных значений (нули, отрицательные цены);
- удаление дубликатов;
- фильтрация и сортировка;
- расчёт производных показателей отдельно по каждой монете.
"""
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["date", "coin", "close"]
NUMERIC_COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume", "trades"]

DERIVED_COLUMNS = ["daily_return_pct", "cumulative_max", "drawdown_pct",
                   "sma_7", "sma_30", "quote_volume_sma_7"]


def validate_structure(df):
    """Проверить наличие обязательных столбцов. Вернуть список проблем."""
    problems = []
    for column in REQUIRED_COLUMNS:
        if column not in df.columns:
            problems.append(f"Отсутствует обязательный столбец '{column}'")
    return problems


def process_data(raw):
    """Очистить данные и добавить производные показатели по каждой монете."""
    if raw is None or raw.empty:
        return pd.DataFrame()
    df = raw.copy()

    # 1. Типы данных
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan
    for col in ["coin", "coin_name"]:
        if col not in df.columns:
            df[col] = np.nan

    # 2. Некорректные значения: цены и объёмы должны быть положительными
    for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
        df.loc[df[col] <= 0, col] = np.nan

    # 3. Пропуски ключевых полей и дубликаты
    df = df.dropna(subset=["date", "coin", "close"])
    df["coin"] = df["coin"].astype(str).str.upper().str.strip()
    df = df.drop_duplicates(["date", "coin"], keep="last")

    # 4. Фильтрация: минимум 2 наблюдения на монету (нужны для доходности)
    counts = df.groupby("coin")["close"].transform("count")
    df = df[counts >= 2]

    # 5. Сортировка — строго по монете и дате
    df = df.sort_values(["coin", "date"]).reset_index(drop=True)

    # 6. Производные показатели (только внутри каждой монеты)
    grouped = df.groupby("coin", group_keys=False)
    df["daily_return_pct"] = grouped["close"].pct_change() * 100
    df["cumulative_max"] = grouped["close"].cummax()
    df["drawdown_pct"] = (df["close"] / df["cumulative_max"] - 1) * 100
    df["sma_7"] = grouped["close"].transform(lambda s: s.rolling(7, min_periods=7).mean())
    df["sma_30"] = grouped["close"].transform(lambda s: s.rolling(30, min_periods=30).mean())
    df["quote_volume_sma_7"] = grouped["quote_volume"].transform(
        lambda s: s.rolling(7, min_periods=7).mean())

    # Колонки в предсказуемом порядке
    ordered = (["date", "coin", "coin_name", "open", "high", "low", "close",
                "volume", "quote_volume", "trades"] + DERIVED_COLUMNS)
    return df[[c for c in ordered if c in df.columns]].reset_index(drop=True)


def data_quality_report(df):
    """Краткая сводка о пропусках и объёме данных (для вывода в консоль)."""
    lines = [f"Записей всего: {len(df)}"]
    if df is None or df.empty:
        return "\n".join(lines)
    lines.append(f"Активы: {', '.join(sorted(df['coin'].unique()))}")
    lines.append(f"Период: {df['date'].min().date()} — {df['date'].max().date()}")
    per_coin = df.groupby("coin").size()
    lines.append("Записей по активам: " + ", ".join(f"{c}={n}" for c, n in per_coin.items()))
    missing = df[["close", "quote_volume", "daily_return_pct"]].isna().sum()
    lines.append("Пропуски: " + ", ".join(f"{k}={v}" for k, v in missing.items()))
    lines.append(f"Дубликаты (date, coin): {int(df.duplicated(['date', 'coin']).sum())}")
    return "\n".join(lines)
