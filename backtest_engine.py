import pandas as pd


def run_sma_backtest(data, initial_capital=100000):
    if data is None or len(data) < 50:
        return {
            "status": "INSUFFICIENT_DATA"
        }

    df = data.copy()

    df["SMA20"] = df["Close"].rolling(20).mean()
    df["SMA50"] = df["Close"].rolling(50).mean()

    df["Signal"] = (
        df["SMA20"] > df["SMA50"]
    ).astype(int)

    df["Market_Return"] = df["Close"].pct_change()

    df["Strategy_Return"] = (
        df["Signal"].shift(1) * df["Market_Return"]
    )

    df = df.dropna()

    if df.empty:
        return {"status": "INSUFFICIENT_DATA"}

    equity = initial_capital * (
        1 + df["Strategy_Return"]
    ).cumprod()

    total_return = (
        equity.iloc[-1] / initial_capital - 1
    ) * 100

    running_peak = equity.cummax()
    drawdown = (equity / running_peak) - 1

    return {
        "status": "COMPLETED",
        "initial_capital": initial_capital,
        "final_capital": round(float(equity.iloc[-1]), 2),
        "total_return_percent": round(float(total_return), 2),
        "maximum_drawdown_percent": round(
            float(drawdown.min() * 100), 2
        ),
        "strategy": "SMA 20/50 crossover",
        "disclaimer": "Historical simulation; excludes brokerage, taxes and slippage."
    }
