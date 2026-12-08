"""Очистка и подготовка исторических данных к анализу.

Данные обрабатываются отдельно по каждой паре (источник, монета), чтобы
цены разных бирж и разных активов не смешивались.
"""
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["date", "coin", "close"]
NUMERIC_COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume"]
DERIVED_COLUMNS = ["daily_return_pct", "cumulative_max", "drawdown_pct"]


def validate_structure(df):
    """Проверить наличие обязательных столбцов. Вернуть список проблем."""
    return [f"Отсутствует обязательный столбец '{c}'"
            for c in REQUIRED_COLUMNS if c not in df.columns]


def process_data(raw):
    """Очистить данные и добавить производные показатели по каждой серии."""
    if raw is None or raw.empty:
        return pd.DataFrame()
    df = raw.copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    if "source" not in df.columns:
        df["source"] = "binance"
    df["source"] = df["source"].astype(str).str.lower().str.strip()
    df["coin"] = df["coin"].astype(str).str.upper().str.strip()
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce") if col in df.columns else np.nan

    # Некорректные значения: цены и объёмы должны быть положительными.
    for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
        df.loc[df[col] <= 0, col] = np.nan

    df = df.dropna(subset=["date", "coin", "close"])
    df = df.drop_duplicates(["date", "source", "coin"], keep="last")

    # Минимум 2 наблюдения на серию (нужно для дневной доходности).
    counts = df.groupby(["source", "coin"])["close"].transform("count")
    df = df[counts >= 2]
    df = df.sort_values(["source", "coin", "date"]).reset_index(drop=True)

    grouped = df.groupby(["source", "coin"], group_keys=False)
    df["daily_return_pct"] = grouped["close"].pct_change() * 100
    df["cumulative_max"] = grouped["close"].cummax()
    df["drawdown_pct"] = (df["close"] / df["cumulative_max"] - 1) * 100

    ordered = (["date", "source", "coin", "open", "high", "low", "close",
                "volume", "quote_volume"] + DERIVED_COLUMNS)
    return df[[c for c in ordered if c in df.columns]].reset_index(drop=True)


def data_quality_report(df):
    """Краткая сводка о качестве данных (для вывода в консоль)."""
    if df is None or df.empty:
        return "Записей нет."
    lines = [
        f"Записей всего: {len(df)}",
        f"Источники: {', '.join(sorted(df['source'].unique()))}",
        f"Активы: {', '.join(sorted(df['coin'].unique()))}",
        f"Период: {df['date'].min().date()} — {df['date'].max().date()}",
    ]
    counts = df.groupby(["source", "coin"]).size()
    lines.append("Записей по сериям: " + ", ".join(f"{s}/{c}={n}" for (s, c), n in counts.items()))
    missing = df[["close", "quote_volume", "daily_return_pct"]].isna().sum()
    lines.append("Пропуски: " + ", ".join(f"{k}={v}" for k, v in missing.items()))
    lines.append(f"Дубликаты (date, source, coin): {int(df.duplicated(['date', 'source', 'coin']).sum())}")
    return "\n".join(lines)
