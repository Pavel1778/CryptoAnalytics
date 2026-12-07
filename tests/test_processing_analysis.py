import pandas as pd
from modules.processing import process_data
from modules.analysis import build_summary, calculate_correlations, calculate_drawdowns


def sample_raw():
    dates=pd.date_range("2025-01-01",periods=5,tz="UTC")
    rows=[]
    for coin,prices in {"BTC":[100,102,101,105,104],"ETH":[50,51,52,50,53]}.items():
        for date,price in zip(dates,prices):
            rows.append({"date":date.date(),"coin":coin,"coin_name":coin,"cg_price":price,
                "market_cap":price*1000,"cg_volume":price*100,"binance_close":price*1.001,
                "binance_volume":10,"binance_quote_volume":price*10})
    return pd.DataFrame(rows)


def test_processing_adds_returns_and_drawdowns():
    df=process_data(sample_raw())
    assert len(df)==10
    assert "daily_return_pct" in df.columns
    assert "drawdown_pct" in df.columns
    assert df["source_difference_pct"].notna().all()


def test_summary_and_correlation():
    df=process_data(sample_raw())
    summary=build_summary(df)
    corr=calculate_correlations(df)
    dd=calculate_drawdowns(df)
    assert set(summary["coin"])=={"BTC","ETH"}
    assert corr.shape==(2,2)
    assert len(dd)==2
