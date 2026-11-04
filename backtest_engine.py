"""Daily-bar backtesting with next-bar execution and explicit trading costs."""
import math
import pandas as pd


def run_sma_backtest(
    data,
    initial_capital=100000,
    fast_window=20,
    slow_window=50,
    brokerage_bps=5.0,
    slippage_bps=5.0,
    other_cost_bps=0.0,
    annual_risk_free_rate=0.06,
    benchmark_data=None,
):
    """Long/cash SMA crossover backtest.

    Signals formed on a close are applied to the following bar via shift(1),
    preventing same-bar look-ahead. Costs are charged on position turnover.
    The model is long-only and assumes fractional shares/no market impact.
    """
    required = {"Close"}
    if data is None or len(data) < max(slow_window + 2, 60):
        return {"status": "INSUFFICIENT_DATA", "message": "Not enough daily bars."}
    if not required.issubset(data.columns):
        return {"status": "INVALID_DATA", "message": "Data must contain a Close column."}
    if initial_capital <= 0 or fast_window <= 0 or slow_window <= fast_window:
        return {"status": "INVALID_PARAMETERS"}

    df = data.copy()
    df["Close"] = pd.to_numeric(df["Close"], errors="coerce")
    df = df.dropna(subset=["Close"]).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    if len(df) < slow_window + 2 or (df["Close"] <= 0).any():
        return {"status": "INSUFFICIENT_DATA", "message": "Insufficient valid positive prices."}

    df["SMA_fast"] = df["Close"].rolling(fast_window, min_periods=fast_window).mean()
    df["SMA_slow"] = df["Close"].rolling(slow_window, min_periods=slow_window).mean()
    df["Target_Position"] = (df["SMA_fast"] > df["SMA_slow"]).astype(float)
    df["Position"] = df["Target_Position"].shift(1).fillna(0.0)
    df["Market_Return"] = df["Close"].pct_change().fillna(0.0)
    df["Turnover"] = df["Position"].diff().abs()
    if len(df):
        df.iloc[0, df.columns.get_loc("Turnover")] = abs(float(df["Position"].iloc[0]))

    total_cost_bps = max(0.0, brokerage_bps) + max(0.0, slippage_bps) + max(0.0, other_cost_bps)
    cost_rate = total_cost_bps / 10000.0
    df["Trading_Cost"] = df["Turnover"].fillna(0.0) * cost_rate
    df["Gross_Strategy_Return"] = df["Position"] * df["Market_Return"]
    df["Strategy_Return"] = df["Gross_Strategy_Return"] - df["Trading_Cost"]

    # Start compounding once the slow moving average is available.
    test = df.loc[df["SMA_slow"].notna()].copy()
    if len(test) < 2:
        return {"status": "INSUFFICIENT_DATA", "message": "Not enough test-period observations."}

    test["Equity"] = initial_capital * (1.0 + test["Strategy_Return"]).cumprod()
    test["BuyHold_Equity"] = initial_capital * (1.0 + test["Market_Return"]).cumprod()
    peak = test["Equity"].cummax()
    drawdown = test["Equity"] / peak - 1.0
    total_return = float(test["Equity"].iloc[-1] / initial_capital - 1.0)
    benchmark_return = float(test["BuyHold_Equity"].iloc[-1] / initial_capital - 1.0)

    elapsed_days = max((pd.Timestamp(test.index[-1]) - pd.Timestamp(test.index[0])).days, 1)
    years = elapsed_days / 365.25
    cagr = (float(test["Equity"].iloc[-1]) / initial_capital) ** (1.0 / years) - 1.0
    daily = test["Strategy_Return"].dropna()
    volatility = float(daily.std(ddof=1) * math.sqrt(252)) if len(daily) > 1 else 0.0
    sharpe = None
    if len(daily) > 1 and float(daily.std(ddof=1)) > 0:
        daily_rf = (1.0 + annual_risk_free_rate) ** (1.0 / 252.0) - 1.0
        sharpe = float(((daily - daily_rf).mean() / daily.std(ddof=1)) * math.sqrt(252))

    # Count completed long trades from position transitions.
    changes = test["Position"].diff().fillna(test["Position"])
    entries = int((changes > 0).sum())
    exits = int((changes < 0).sum())
    trade_returns = []
    entry_price = None
    for _, row in test.iterrows():
        pos = float(row["Position"])
        if pos > 0 and entry_price is None:
            entry_price = float(row["Close"])
        elif pos == 0 and entry_price is not None:
            trade_returns.append(float(row["Close"]) / entry_price - 1.0)
            entry_price = None
    if entry_price is not None:
        trade_returns.append(float(test["Close"].iloc[-1]) / entry_price - 1.0)
    wins = sum(1 for value in trade_returns if value > 0)
    win_rate = (wins / len(trade_returns) * 100.0) if trade_returns else 0.0

    return {
        "status": "COMPLETED",
        "strategy": f"SMA {fast_window}/{slow_window} long/cash",
        "initial_capital": round(float(initial_capital), 2),
        "final_capital": round(float(test["Equity"].iloc[-1]), 2),
        "total_return_percent": round(total_return * 100.0, 2),
        "cagr_percent": round(cagr * 100.0, 2),
        "buy_and_hold_return_percent": round(benchmark_return * 100.0, 2),
        "maximum_drawdown_percent": round(float(drawdown.min()) * 100.0, 2),
        "annualized_volatility_percent": round(volatility * 100.0, 2),
        "sharpe_ratio": round(sharpe, 3) if sharpe is not None else None,
        "completed_trades_including_open_trade": len(trade_returns),
        "entries": entries,
        "exits": exits,
        "win_rate_percent": round(win_rate, 2),
        "estimated_total_cost_bps_per_turnover": round(total_cost_bps, 2),
        "test_start": str(test.index[0]),
        "test_end": str(test.index[-1]),
        "observations": int(len(test)),
        "disclaimer": "Illustrative long/cash daily-bar simulation. Costs are estimated; taxes, circuit limits, liquidity, lot sizes, corporate actions and market impact are not fully modelled. Validate out of sample before using real capital.",
    }
