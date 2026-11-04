"""Run an SMA backtest using historical daily bars stored in Supabase."""
import json
import os
import sys

import pandas as pd

from backtest_engine import run_sma_backtest
from supabase_client import get_supabase_client


def load_history(client, symbol, exchange, timeframe="1d"):
    rows = []
    page_size = 1000
    start = 0
    while True:
        response = (
            client.table("market_observations")
            .select("observed_at,close_price")
            .eq("symbol", symbol)
            .eq("exchange", exchange)
            .eq("timeframe", timeframe)
            .in_("data_status", ["available", "eod"])
            .order("observed_at")
            .range(start, start + page_size - 1)
            .execute()
        )
        batch = response.data or []
        rows.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size

    if not rows:
        return pd.DataFrame()
    frame = pd.DataFrame(rows)
    frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
    frame["Close"] = pd.to_numeric(frame["close_price"], errors="coerce")
    frame = frame.dropna(subset=["Close"]).set_index("observed_at").sort_index()
    return frame[["Close"]]


def main():
    symbol = os.getenv("BACKTEST_SYMBOL", "20MICRONS").strip().upper()
    exchange = os.getenv("BACKTEST_EXCHANGE", "NSE").strip().upper()
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")

    history = load_history(client, symbol, exchange)
    print(f"Loaded {len(history)} daily bars for {exchange}:{symbol}")
    if history.empty:
        raise RuntimeError("No historical bars found. Run the market-data pilot first.")

    result = run_sma_backtest(
        history,
        initial_capital=float(os.getenv("BACKTEST_CAPITAL", "100000")),
        fast_window=int(os.getenv("BACKTEST_FAST_WINDOW", "20")),
        slow_window=int(os.getenv("BACKTEST_SLOW_WINDOW", "50")),
        brokerage_bps=float(os.getenv("BACKTEST_BROKERAGE_BPS", "5")),
        slippage_bps=float(os.getenv("BACKTEST_SLIPPAGE_BPS", "5")),
    )
    result["symbol"] = symbol
    result["exchange"] = exchange
    print("BACKTEST_RESULT_JSON:")
    print(json.dumps(result, indent=2, default=str))
    if result.get("status") != "COMPLETED":
        sys.exit(1)


if __name__ == "__main__":
    main()
