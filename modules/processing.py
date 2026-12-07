"""Очистка, проверка и подготовка рыночных данных к анализу.

Выполняет требования ТЗ по обработке данных:
- проверка типов и структуры;
- проверка пропусков;
- обработка некорректных значений (нули, отрицательные цены);
- удаление дубликатов;
- фильтрация и сортировка;
- расчёт производных показателей (доходность, просадка, скользящие средние, RSI).
"""
import numpy as np
import pandas as pd

# Столбцы, обязательные для анализа (минимум дата, монета, цена закрытия).
REQUIRED_COLUMNS = ["date", "coin", "close"]
NUMERIC_COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume",
                   "trades", "last_price", "change_24h_pct", "volume_24h",
                   "quote_volume_24h", "high_24h", "low_24h", "trades_24h"]


def validate_structure(df):
    """Проверить наличие обязательных столбцов. Вернуть список проблем."""
    problems = []
    for column in REQUIRED_COLUMNS:
        if column not in df.columns:
            problems.append(f"Отсутствует обязательный столбец '{column}'")
    return problems


def calculate_rsi(close, period=14):
    """RSI Уайлдера по серии цен закрытия. Требует >= period+1 наблюдений."""
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    # Среднее по Уайлдеру (сглаживание)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - 100 / (1 + rs)
    # Если потерь нет вовсе, RSI формально равен 100
    rsi[(avg_loss == 0) & (avg_gain > 0)] = 100.0
    return rsi


def process_data(raw):
    """Очистить данные и добавить производные показатели по каждой монете."""
    if raw.empty:
        return raw.copy()
    df = raw.copy()

    # 1. Типы данных: дата и числовые столбцы
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = np.nan

    # 2. Некорректные значения: цены и объёмы должны быть положительными
    for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
        df.loc[df[col] <= 0, col] = np.nan

    # 3. Пропуски ключевых полей и дубликаты
    df = df.dropna(subset=["date", "coin", "close"])
    df["coin"] = df["coin"].astype(str).str.upper().str.strip()
    df = df.drop_duplicates(["date", "coin"], keep="last")

    # 4. Фильтрация: минимум 2 наблюдения на монету (нужны для расчёта доходности)
    counts = df.groupby("coin")["close"].transform("count")
    df = df[counts >= 2]

    # 5. Сортировка
    df = df.sort_values(["coin", "date"]).reset_index(drop=True)

    # 6. Производные показатели (группируем по монете)
    grouped = df.groupby("coin")
    df["daily_return_pct"] = grouped["close"].pct_change() * 100
    df["drawdown_pct"] = grouped["close"].transform(lambda s: (s / s.cummax() - 1) * 100)
    df["sma_7"] = grouped["close"].transform(lambda s: s.rolling(7, min_periods=7).mean())
    df["sma_30"] = grouped["close"].transform(lambda s: s.rolling(30, min_periods=30).mean())
    df["volume_sma_7"] = grouped["volume"].transform(lambda s: s.rolling(7, min_periods=7).mean())
    df["rsi_14"] = grouped["close"].transform(lambda s: calculate_rsi(s, 14))
    return df


def data_quality_report(df):
    """Краткая сводка о пропусках и объёме данных (для вывода в консоль)."""
    lines = [f"Записей всего: {len(df)}"]
    if df.empty:
        return "\n".join(lines)
    lines.append(f"Активы: {', '.join(sorted(df['coin'].unique()))}")
    lines.append(f"Период: {df['date'].min().date()} — {df['date'].max().date()}")
    missing = df[["close", "volume", "daily_return_pct", "rsi_14"]].isna().sum()
    lines.append("Пропуски: " + ", ".join(f"{k}={v}" for k, v in missing.items()))
    return "\n".join(lines)
