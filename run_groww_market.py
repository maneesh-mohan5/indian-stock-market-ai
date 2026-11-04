"""One-shot read-only Groww live LTP collection for configured symbols."""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from groww_market_data import fetch_ltp, get_data_timestamp
from storage import save_market_observations

IST = ZoneInfo("Asia/Kolkata")


def main():
    raw = os.getenv(
        "GROWW_EXCHANGE_SYMBOLS",
        "NSE_NIFTY,NSE_BANKNIFTY,NSE_RELIANCE,NSE_HDFCBANK,NSE_ICICIBANK,"
        "NSE_INFY,NSE_TCS,NSE_SBIN,NSE_BHARTIARTL,NSE_ITC"
    )
    symbols = [item.strip().upper() for item in raw.split(",") if item.strip()]
    tokenless_result = fetch_ltp(symbols)
    retrieved_at = get_data_timestamp()
    records = []
    for exchange_symbol, price in tokenless_result.items():
        if "_" not in exchange_symbol or price is None:
            continue
        exchange, symbol = exchange_symbol.split("_", 1)
        records.append({
            "symbol": symbol,
            "exchange": exchange,
            "timeframe": "ltp",
            "observed_at": retrieved_at,
            "close_price": float(price),
            "source": "Groww Trading API",
            "data_status": "available",
        })

    if not records:
        raise RuntimeError("Groww returned no valid LTP observations.")
    ok, message = save_market_observations(records)
    print(message)
    if not ok:
        raise RuntimeError(message)
    print(json.dumps({
        "status": "SUCCESS",
        "source": "Groww Trading API",
        "retrieved_at": retrieved_at,
        "symbols_requested": len(symbols),
        "symbols_received": len(records),
        "order_execution": "DISABLED",
    }, indent=2))


if __name__ == "__main__":
    main()
