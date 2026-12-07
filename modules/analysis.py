"""Аналитические расчёты на основе Pandas и NumPy.

Покрывает требования ТЗ (минимум три аналитические операции) и добавляет:
- доходность за выбранный период;
- средняя дневная доходность;
- волатильность (стд. отклонение дневной доходности);
- максимальная просадка;
- корреляция дневной доходности;
- скользящие средние SMA-7 и SMA-30;
- динамика объёмов;
- RSI-14;
- сравнение изменения цен между монетами.
"""
import numpy as np
import pandas as pd


def build_summary(df):
    """Сводная статистика по каждой монете."""
    rows = []
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date")
        prices = group["close"].dropna()
        returns = group["daily_return_pct"].dropna()
        volumes = group["volume"].dropna()
        if prices.empty:
            continue
        start_price, last_price = prices.iloc[0], prices.iloc[-1]
        row = {
            "coin": coin,
            "start_price_usd": start_price,
            "latest_price_usd": last_price,
            "change_period_pct": (last_price / start_price - 1) * 100 if start_price else np.nan,
            "average_daily_return_pct": returns.mean() if len(returns) else np.nan,
            "volatility_pct": returns.std(ddof=1) if len(returns) > 1 else np.nan,
            "max_price_usd": prices.max(),
            "min_price_usd": prices.min(),
            "max_drawdown_pct": group["drawdown_pct"].min(),
            "average_volume_usd": volumes.mean() if len(volumes) else np.nan,
            "latest_volume_usd": volumes.iloc[-1] if len(volumes) else np.nan,
            "volume_change_pct": (volumes.iloc[-1] / volumes.iloc[0] - 1) * 100
                if len(volumes) > 1 and volumes.iloc[0] else np.nan,
            "rsi_latest": group["rsi_14"].dropna().iloc[-1] if "rsi_14" in group.columns and not group["rsi_14"].dropna().empty else np.nan,
            "sma_7": group["sma_7"].dropna().iloc[-1] if "sma_7" in group.columns and not group["sma_7"].dropna().empty else np.nan,
            "sma_30": group["sma_30"].dropna().iloc[-1] if "sma_30" in group.columns and not group["sma_30"].dropna().empty else np.nan,
            "records": len(group),
        }
        rows.append(row)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("change_period_pct", ascending=False).reset_index(drop=True)


def compare_api_sources(df):
    """Сравнение столбцов close для разных источников (если есть)."""
    close_cols = [c for c in ["close", "last_price", "binance_close", "cg_price"] if c in df.columns]
    if len(close_cols) < 2:
        return pd.DataFrame(columns=["coin", "average_difference_pct", "maximum_difference_pct"])
    primary, secondary = close_cols[0], close_cols[1]
    merged = df[["date", "coin", primary, secondary]].dropna(subset=[primary, secondary])
    if merged.empty:
        return pd.DataFrame(columns=["coin", "average_difference_pct", "maximum_difference_pct"])
    merged["difference_pct"] = (merged[primary] - merged[secondary]).abs() / merged[secondary].replace(0, np.nan) * 100
    result = merged.groupby("coin", as_index=False).agg(
        average_difference_pct=("difference_pct", "mean"),
        maximum_difference_pct=("difference_pct", "max"),
        matched_days=("difference_pct", "count"),
    )
    return result.sort_values("average_difference_pct")


def calculate_correlations(df):
    """Корреляция дневной доходности между монетами (мин_periods=3)."""
    if df.empty or "daily_return_pct" not in df.columns:
        return pd.DataFrame()
    pivot = df.pivot_table(index="date", columns="coin", values="daily_return_pct")
    return pivot.corr(min_periods=3)


def calculate_drawdowns(df):
    """Максимальная просадка по каждой монете."""
    if df.empty or "drawdown_pct" not in df.columns:
        return pd.DataFrame(columns=["coin", "max_drawdown_pct"])
    return df.groupby("coin", as_index=False).agg(
        max_drawdown_pct=("drawdown_pct", "min"),
    )


def calculate_volume_dynamics(df):
    """Динамика объёмов: средние за первую и вторую половины периода."""
    if df.empty or "volume" not in df.columns:
        return pd.DataFrame()
    result = []
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date")
        volumes = group["volume"].dropna()
        if len(volumes) < 2:
            continue
        mid = len(volumes) // 2
        result.append({
            "coin": coin,
            "volume_first_half_avg": volumes.iloc[:mid].mean(),
            "volume_second_half_avg": volumes.iloc[mid:].mean(),
            "volume_trend_pct": (volumes.iloc[-1] / volumes.iloc[0] - 1) * 100
                if volumes.iloc[0] else np.nan,
        })
    return pd.DataFrame(result) if result else pd.DataFrame()


def calculate_rolling_metrics(df, window=30):
    """Дневные метрики за скользящее окно: средняя доходность и волатильность."""
    metrics = []
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date")
        ret = group["daily_return_pct"].dropna()
        if len(ret) < window:
            continue
        metrics.append({
            "coin": coin,
            "rolling_avg_return": ret.iloc[-window:].mean(),
            "rolling_volatility": ret.iloc[-window:].std(ddof=1),
            "min_price_period": group["close"].min(),
            "max_price_period": group["close"].max(),
            "price_range_pct": (group["close"].max() / group["close"].min() - 1) * 100,
        })
    return pd.DataFrame(metrics) if metrics else pd.DataFrame()


def print_analysis(summary, api_comparison, correlations, drawdowns, volume_dynamics=None):
    """Вывести все расчёты в консоль."""
    print("\n=== СВОДНАЯ СТАТИСТИКА ===")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))
    print("\n=== РАСХОЖДЕНИЯ ИСТОЧНИКОВ ===")
    if not api_comparison.empty:
        print(api_comparison.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))
    else:
        print("Нет нескольких источников для сравнения.")
    print("\n=== КОРРЕЛЯЦИЯ ДНЕВНОЙ ДОХОДНОСТИ ===")
    print(correlations.to_string(float_format=lambda x: f"{x:,.3f}"))
    print("\n=== МАКСИМАЛЬНЫЕ ПРОСАДКИ ===")
    print(drawdowns.to_string(index=False, float_format=lambda x: f"{x:,.3f}"))
    if volume_dynamics is not None and not volume_dynamics.empty:
        print("\n=== ДИНАМИКА ОБЪЁМОВ ===")
        print(volume_dynamics.to_string(index=False, float_format=lambda x: f"{x:,.4f}"))
    print("\nИсторические результаты не гарантируют будущую доходность.")
