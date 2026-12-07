"""Графики Matplotlib. Каждый — с заголовком и подписями осей (требование ТЗ)."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def create_all_charts(df, output_dir):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []

    # 1. Динамика цен (индекс, начало периода = 100)
    fig, ax = plt.subplots(figsize=(11, 6))
    for coin, group in df.groupby("coin"):
        group = group.sort_values("date").dropna(subset=["close"])
        if not group.empty and group["close"].iloc[0]:
            ax.plot(group["date"], group["close"] / group["close"].iloc[0] * 100, label=coin)
    ax.set_title("Динамика криптовалют (индекс, начало периода = 100)")
    ax.set_xlabel("Дата")
    ax.set_ylabel("Индекс цены (начало = 100)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.autofmt_xdate()
    paths.append(_save(fig, out / "price_dynamics.png"))

    # 2. Волатильность
    vol = df.groupby("coin")["daily_return_pct"].std().dropna().sort_values()
    fig, ax = plt.subplots(figsize=(9, 5))
    vol.plot(kind="bar", ax=ax)
    ax.set_title("Волатильность криптовалют")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Стандартное отклонение дневной доходности, %")
    ax.grid(axis="y", alpha=0.3)
    paths.append(_save(fig, out / "volatility.png"))

    # 3. Корреляционная матрица
    pivot = df.pivot_table(index="date", columns="coin", values="daily_return_pct")
    corr = pivot.corr(min_periods=3)
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(corr, vmin=-1, vmax=1, cmap="coolwarm")
    ax.set_xticks(range(len(corr.columns)), corr.columns)
    ax.set_yticks(range(len(corr.index)), corr.index)
    ax.set_title("Корреляция дневной доходности")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Криптовалюта")
    for i in range(len(corr.index)):
        for j in range(len(corr.columns)):
            if pd.notna(corr.iloc[i, j]):
                ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=9)
    fig.colorbar(im, ax=ax, label="Коэффициент корреляции")
    paths.append(_save(fig, out / "correlation.png"))

    # 4. Средний дневной объём торгов
    volumes = df.groupby("coin")["volume"].mean().dropna().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    volumes.plot(kind="bar", ax=ax)
    ax.set_title("Средний дневной объём торгов (в базовой монете)")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Объём торгов, базовая монета")
    ax.grid(axis="y", alpha=0.3)
    paths.append(_save(fig, out / "trading_volume.png"))

    # 5. Максимальная просадка
    dd = df.groupby("coin")["drawdown_pct"].min().dropna().sort_values()
    fig, ax = plt.subplots(figsize=(9, 5))
    dd.plot(kind="bar", ax=ax)
    ax.set_title("Максимальная просадка за период")
    ax.set_xlabel("Криптовалюта")
    ax.set_ylabel("Просадка, %")
    ax.grid(axis="y", alpha=0.3)
    paths.append(_save(fig, out / "max_drawdown.png"))

    # 6. RSI по монетам
    if "rsi_14" in df.columns:
        fig, ax = plt.subplots(figsize=(11, 6))
        for coin, group in df.groupby("coin"):
            group = group.sort_values("date").dropna(subset=["rsi_14"])
            if not group.empty:
                ax.plot(group["date"], group["rsi_14"], label=coin)
        ax.axhline(70, color="red", linestyle="--", alpha=0.5, label="Перекупленность (70)")
        ax.axhline(30, color="green", linestyle="--", alpha=0.5, label="Перепроданность (30)")
        ax.set_title("RSI-14 по криптовалютам")
        ax.set_xlabel("Дата")
        ax.set_ylabel("RSI")
        ax.set_ylim(0, 100)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        fig.autofmt_xdate()
        paths.append(_save(fig, out / "rsi.png"))

    return paths


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
