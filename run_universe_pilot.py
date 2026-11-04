"""Two-year historical-data pilot for a small NSE/BSE sample."""
import math
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from supabase_client import get_supabase_client
from storage import save_market_observations

IST = ZoneInfo("Asia/Kolkata")


def _load_sample(client, exchange, limit):
    query = (
        client.table("instruments")
        .select("symbol,exchange,security_code,active")
        .eq("exchange", exchange)
        .eq("active", True)
        .order("symbol")
        .limit(limit)
    )
    if exchange == "BSE":
        query = query.eq("listing_segment", "A")
    result = query.execute()
    return result.data or []


def _safe_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _ticker_for(row):
    exchange = row["exchange"]
    if exchange == "NSE":
        return f'{row["symbol"]}.NS'
    # Yahoo Finance BSE tickers use the BSE Security Id (symbol), not the numeric scrip code.
    symbol = (row.get("symbol") or "").strip()
    return f"{symbol}.BO" if symbol else None


def _extract_ticker_frame(downloaded, ticker):
    if downloaded is None or downloaded.empty:
        return pd.DataFrame()
    if isinstance(downloaded.columns, pd.MultiIndex):
        if ticker in downloaded.columns.get_level_values(0):
            return downloaded[ticker].dropna(how="all")
        if ticker in downloaded.columns.get_level_values(1):
            return downloaded.xs(ticker, axis=1, level=1).dropna(how="all")
        return pd.DataFrame()
    return downloaded.dropna(how="all")


def collect_sample(limit_per_exchange=10):
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")

    instruments = []
    for exchange in ("NSE", "BSE"):
        instruments.extend(_load_sample(client, exchange, limit_per_exchange))

    ticker_map = {}
    for row in instruments:
        ticker = _ticker_for(row)
        if ticker:
            ticker_map[ticker] = row

    if not ticker_map:
        raise RuntimeError("No eligible instruments found for the pilot.")

    tickers = list(ticker_map)
    print(f"Testing {len(tickers)} symbols: {len([x for x in ticker_map.values() if x['exchange']=='NSE'])} NSE / {len([x for x in ticker_map.values() if x['exchange']=='BSE'])} BSE")

    downloaded = yf.download(
        tickers=tickers,
        period="2y",
        interval="1d",
        auto_adjust=True,
        group_by="ticker",
        threads=4,
        progress=False,
        timeout=30,
    )

    records = []
    successes = []
    failures = []
    for ticker, row in ticker_map.items():
        frame = _extract_ticker_frame(downloaded, ticker)
        if frame.empty:
            failures.append(f"{row['exchange']}:{row['symbol']} ({ticker})")
            continue

        for timestamp, bar in frame.iterrows():
            close = _safe_float(bar.get("Close"))
            if close is None:
                continue
            ts = pd.Timestamp(timestamp)
            if ts.tzinfo is None:
                ts = ts.tz_localize(IST)
            else:
                ts = ts.tz_convert(IST)
            observed_at = ts.isoformat()
            volume = _safe_float(bar.get("Volume"))
            records.append({
                "symbol": row["symbol"],
                "exchange": row["exchange"],
                "timeframe": "1d",
                "observed_at": observed_at,
                "open_price": _safe_float(bar.get("Open")),
                "high_price": _safe_float(bar.get("High")),
                "low_price": _safe_float(bar.get("Low")),
                "close_price": close,
                "volume": int(volume or 0),
                "source": "Yahoo Finance",
                "data_status": "available",
            })
        successes.append(f"{row['exchange']}:{row['symbol']}")

    if records:
        # Keep each Supabase upsert request small and retry-safe.
        for start in range(0, len(records), 400):
            batch = records[start:start + 400]
            ok, message = save_market_observations(batch)
            if not ok:
                raise RuntimeError(f"Supabase write failed at record {start}: {message}")
            print(message)

    print(f"Successful symbols: {len(successes)}/{len(ticker_map)}")
    print(f"Failed symbols: {len(failures)}")
    if failures:
        print("Failed:", ", ".join(failures))
    if not records:
        raise RuntimeError("Pilot produced no valid price records.")
    return {
        "symbols_requested": len(ticker_map),
        "symbols_successful": len(successes),
        "symbols_failed": len(failures),
        "records_saved": len(records),
    }


if __name__ == "__main__":
    result = collect_sample(limit_per_exchange=10)
    print("PILOT_RESULT:", result)
