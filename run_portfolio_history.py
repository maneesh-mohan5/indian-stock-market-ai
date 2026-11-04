"""Backfill and refresh two years of EOD history for manually stored portfolio holdings."""
import math
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from supabase_client import get_supabase_client
from storage import save_market_observations, save_records

IST = ZoneInfo("Asia/Kolkata")


def safe_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def collect_portfolio_history(period="2y"):
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")

    result = (
        client.table("portfolio_holdings")
        .select("symbol,exchange,company_name")
        .execute()
    )
    holdings = result.data or []
    if not holdings:
        raise RuntimeError("No portfolio holdings found in Supabase.")

    records = []
    failures = []
    successful = []

    for holding in holdings:
        symbol = holding["symbol"]
        exchange = (holding.get("exchange") or "NSE").upper()
        ticker = f"{symbol}.NS" if exchange == "NSE" else f"{symbol}.BO"
        try:
            frame = yf.Ticker(ticker).history(
                period=period,
                interval="1d",
                auto_adjust=True,
                actions=False,
                timeout=30,
            )
            if frame.empty:
                failures.append(f"{symbol}: no historical data ({ticker})")
                continue

            added = 0
            for timestamp, bar in frame.iterrows():
                close = safe_float(bar.get("Close"))
                if close is None or close <= 0:
                    continue
                ts = pd.Timestamp(timestamp)
                if ts.tzinfo is None:
                    ts = ts.tz_localize(IST)
                else:
                    ts = ts.tz_convert(IST)
                volume = safe_float(bar.get("Volume"))
                records.append({
                    "symbol": symbol,
                    "exchange": exchange,
                    "timeframe": "1d",
                    "observed_at": ts.isoformat(),
                    "open_price": safe_float(bar.get("Open")),
                    "high_price": safe_float(bar.get("High")),
                    "low_price": safe_float(bar.get("Low")),
                    "close_price": close,
                    "volume": int(volume or 0),
                    "source": "Yahoo Finance",
                    "data_status": "available",
                })
                added += 1
            if added:
                successful.append(f"{symbol}:{added}")
            else:
                failures.append(f"{symbol}: no valid price bars")
        except Exception as exc:
            failures.append(f"{symbol}: {type(exc).__name__}: {exc}")

    saved = 0
    for start in range(0, len(records), 400):
        batch = records[start:start + 400]
        ok, message = save_market_observations(batch)
        print(message)
        if not ok:
            raise RuntimeError(message)
        saved += len(batch)

    status = "success" if successful else "failed"
    log = {
        "module_name": "portfolio_history_backfill",
        "completed_at": datetime.now(IST).isoformat(),
        "status": status,
        "records_processed": saved,
        "error_message": "; ".join(failures)[:4000] if failures else None,
    }
    ok, message = save_records("automation_runs", [log])
    print("Automation log:", message)
    if not ok:
        raise RuntimeError(message)
    if not successful:
        raise RuntimeError("No portfolio history was collected.")

    print({
        "status": status,
        "holdings": len(holdings),
        "successful_symbols": successful,
        "failed_symbols": failures,
        "records_saved": saved,
        "period": period,
    })


if __name__ == "__main__":
    collect_portfolio_history()
