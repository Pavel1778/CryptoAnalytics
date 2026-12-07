"""Тесты модуля csv_loader.py"""
import pandas as pd
import numpy as np
from pathlib import Path
from modules.csv_loader import load_csv, save_project_csv


def _project_csv(tmp_path):
    df = pd.DataFrame({
        "date": ["2025-01-01", "2025-01-02", "2025-01-03"],
        "coin": ["BTC", "BTC", "BTC"],
        "coin_name": ["Bitcoin"] * 3,
        "open": [100, 101, 102], "high": [101, 102, 103],
        "low": [99, 100, 101], "close": [100.5, 101.5, 102.5],
        "volume": [10, 11, 12], "quote_volume": [1000, 1100, 1200],
        "trades": [5, 6, 7],
    })
    path = tmp_path / "project.csv"
    df.to_csv(path, index=False)
    return path


def test_load_project_format(tmp_path):
    path = _project_csv(tmp_path)
    result = load_csv(path)
    assert len(result) == 3
    assert result["coin"].iloc[0] == "BTC"
    assert pd.api.types.is_datetime64_any_dtype(result["date"])


def test_load_binance_vision_format(tmp_path):
    # 12 столбцов без заголовка, open_time в микросекундах
    rows = [
        [1735689600000000, "100", "101", "99", "100.5", "10", "1735775999999999", "1000", "5", "5", "500", "0"],
        [1735776000000000, "101", "102", "100", "101.5", "11", "1735862399999999", "1100", "6", "5", "500", "0"],
    ]
    path = tmp_path / "vision.csv"
    pd.DataFrame(rows).to_csv(path, index=False, header=False)  # без заголовка
    result = load_csv(path, coin="BTC")
    assert len(result) == 2
    assert result["coin"].iloc[0] == "BTC"
    assert result["close"].iloc[0] == 100.5


def test_load_binance_vision_without_coin(tmp_path):
    rows = [[1735689600000000, "100", "101", "99", "100.5", "10",
             "1735775999999999", "1000", "5", "5", "500", "0"]]
    path = tmp_path / "vision.csv"
    pd.DataFrame(rows).to_csv(path, index=False, header=False)  # без заголовка
    result = load_csv(path)
    assert result.empty


def test_load_nonexistent(tmp_path):
    result = load_csv(tmp_path / "missing.csv")
    assert result.empty


def test_load_unknown_format(tmp_path):
    path = tmp_path / "unknown.csv"
    pd.DataFrame({"foo": [1, 2], "bar": [3, 4]}).to_csv(path, index=False)
    result = load_csv(path)
    assert result.empty


def test_load_corrupted_csv(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("date,coin,close\n2025-01-01,BTC,not_a_number\n", encoding="utf-8")
    result = load_csv(path)
    assert result.empty  # close не число → отброшено


def test_save_project_csv(tmp_path):
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-01-01"]),
        "coin": ["BTC"], "close": [100.0], "volume": [10.0],
    })
    out = save_project_csv(df, tmp_path / "out.csv")
    assert out.exists()
    reloaded = pd.read_csv(out)
    assert "coin" in reloaded.columns
