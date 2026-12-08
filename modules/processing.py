"""Очистка и подготовка исторических данных к анализу.

Три этапа разделены явно:
1. Получение сырых данных — modules/data_sources.py (сохраняет в data/raw/).
2. Очистка (clean_data) — этот модуль: типы, пробелы, дубликаты, OHLCV-проверки.
   Возвращает очищенный датасет и подробную статистику очистки.
3. Анализ (process_data) — производные показатели (доходность, просадка)
   считаются отдельно по каждой серии (источник + монета).

Сырые данные не изменяются. Отсутствующие рыночные значения не заполняются
искусственно: некорректные строки исключаются с фиксацией причины.
"""
import numpy as np
import pandas as pd

REQUIRED_COLUMNS = ["date", "coin", "close"]
NUMERIC_COLUMNS = ["open", "high", "low", "close", "volume", "quote_volume"]
DATASET_COLUMNS = ["date", "source", "coin", "open", "high", "low", "close",
                   "volume", "quote_volume"]
DERIVED_COLUMNS = ["daily_return_pct", "cumulative_max", "drawdown_pct"]


def validate_structure(df):
    """Проверить наличие обязательных столбцов. Вернуть список проблем."""
    return [f"Отсутствует обязательный столбец '{c}'"
            for c in REQUIRED_COLUMNS if c not in df.columns]


def clean_data(raw):
    """Очистить сырые данные и вернуть (clean_df, stats).

    stats — словарь с фактическими числами по этапам очистки:
    получено строк, пропуски, дубликаты, некорректные типы, некорректные OHLCV,
    удалено строк, итог, а также период, активы и разбивки по источнику/монете.
    """
    stats = {
        "raw_rows": 0, "missing": 0, "duplicates": 0, "bad_types": 0,
        "bad_dates": 0, "bad_ohlcv": 0, "removed": 0, "final_rows": 0,
        "period": None, "coins": 0, "sources": {}, "coins_count": {},
        "operations": [], "reasons": [],
    }
    if raw is None or len(raw) == 0:
        stats["operations"].append("Нет исходных данных.")
        return pd.DataFrame(columns=DATASET_COLUMNS), stats

    df = raw.copy()
    stats["raw_rows"] = len(df)

    # 1. Строковые значения: убрать лишние пробелы, нормализовать регистр.
    if "source" in df.columns:
        df["source"] = df["source"].astype(str).str.strip().str.lower()
    else:
        df["source"] = "binance"
    if "coin" in df.columns:
        df["coin"] = df["coin"].astype(str).str.strip().str.upper()
    stats["operations"].append("Удалены лишние пробелы, нормализованы source и coin.")

    # 2. Даты — в единый формат.
    raw_dates = df["date"]
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed").dt.normalize()
    stats["bad_dates"] = int(raw_dates.notna().sum() - df["date"].notna().sum())
    stats["operations"].append("Даты приведены к единому формату (YYYY-MM-DD).")

    # 3. Числовые столбцы — корректные типы.
    for col in NUMERIC_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan
        before = df[col].notna().sum()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        stats["bad_types"] += int(before - df[col].notna().sum())
    stats["operations"].append("Числовые столбцы приведены к числам (нечисловые → пропуск).")

    # 4. Пропуски в ключевых полях.
    key_cols = ["date", "source", "coin", "close"]
    missing_mask = df[key_cols].isna().any(axis=1)
    stats["missing"] = int(missing_mask.sum())
    stats["operations"].append("Обнаружены и удалены строки с пропусками в ключевых полях.")

    # 4b. Нечисловые значения в любом числовом поле — тоже некорректные строки.
    bad_type_mask = df[NUMERIC_COLUMNS].isna().any(axis=1) & ~missing_mask
    stats["operations"].append("Удалены строки с нечисловыми значениями в числовых полях.")

    # 5. Дубликаты по (date, source, coin) — оставляем последнюю запись.
    dup_mask = df.duplicated(["date", "source", "coin"], keep="last")
    stats["duplicates"] = int(dup_mask.sum())
    stats["operations"].append("Удалены дубликаты по (date, source, coin).")

    # 6. Отрицательные/нулевые цены и объёмы + проверка OHLC.
    price_vol = ["open", "high", "low", "close", "volume", "quote_volume"]
    nonpositive = (df[price_vol] <= 0).any(axis=1)
    # high >= max(open, close), low <= min(open, close), high >= low
    bad_ohlc = (
        (df["high"] < df["low"]) |
        (df["high"] < df[["open", "close"]].max(axis=1)) |
        (df["low"] > df[["open", "close"]].min(axis=1))
    )
    bad_mask = nonpositive | bad_ohlc
    stats["bad_ohlcv"] = int((bad_mask & ~missing_mask & ~dup_mask).sum())
    stats["operations"].append("Проверены цены/объёмы (>0) и корректность OHLC.")

    # Применяем фильтры: удаляем строки с пропусками ключей, некорректными типами,
    # дубликаты и некорректные цены/OHLC.
    before = len(df)
    df = df[~missing_mask]
    df = df[~bad_type_mask.reindex(df.index, fill_value=False)]
    df = df.drop_duplicates(["date", "source", "coin"], keep="last")
    df = df[~bad_mask.reindex(df.index, fill_value=False)]
    df = df[df["close"].notna()]

    # Минимум 2 наблюдения на серию (нужны для дневной доходности).
    counts = df.groupby(["source", "coin"])["close"].transform("count")
    short_mask = counts < 2
    short_removed = int(short_mask.sum())
    df = df[~short_mask]
    if short_removed:
        stats["operations"].append(f"Удалены слишком короткие серии (<2 записей): {short_removed}.")

    stats["removed"] = int(before - len(df))
    if stats["missing"]:
        stats["reasons"].append(f"пропуски в ключевых полях: {stats['missing']}")
    if stats["duplicates"]:
        stats["reasons"].append(f"дубликаты (date, source, coin): {stats['duplicates']}")
    if stats["bad_types"]:
        stats["reasons"].append(f"некорректные типы: {stats['bad_types']}")
    if stats["bad_dates"]:
        stats["reasons"].append(f"некорректные даты: {stats['bad_dates']}")
    if stats["bad_ohlcv"]:
        stats["reasons"].append(f"нарушения OHLCV: {stats['bad_ohlcv']}")
    if short_removed:
        stats["reasons"].append(f"слишком короткие серии (<2 записей): {short_removed}")
    df = df.sort_values(["source", "coin", "date"]).reset_index(drop=True)

    # Итоговая статистика.
    stats["final_rows"] = len(df)
    if not df.empty:
        stats["period"] = f"{df['date'].min().date()} — {df['date'].max().date()}"
        stats["coins"] = int(df["coin"].nunique())
        stats["sources"] = {s: int(n) for s, n in df.groupby("source").size().items()}
        stats["coins_count"] = {c: int(n) for c, n in df.groupby("coin").size().items()}

    return df[DATASET_COLUMNS].reset_index(drop=True), stats


def process_data(clean):
    """Добавить производные показатели по каждой серии (источник + монета).

    Ожидает уже очищенный датасет. Очистку выполняет clean_data.
    """
    if clean is None or len(clean) == 0:
        return pd.DataFrame()
    df = clean.copy().sort_values(["source", "coin", "date"]).reset_index(drop=True)
    grouped = df.groupby(["source", "coin"], group_keys=False)
    df["daily_return_pct"] = grouped["close"].pct_change() * 100
    df["cumulative_max"] = grouped["close"].cummax()
    df["drawdown_pct"] = (df["close"] / df["cumulative_max"] - 1) * 100
    ordered = DATASET_COLUMNS + DERIVED_COLUMNS
    return df[[c for c in ordered if c in df.columns]].reset_index(drop=True)


def data_quality_report(df):
    """Краткая сводка о качестве подготовленных данных (для консоли)."""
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
    return "\n".join(lines)
