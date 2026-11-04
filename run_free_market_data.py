"""Free NSE/BSE end-of-day market-data collector using TejHQ's keyless personal-use API.

The provider publishes exchange bhavcopy data after the close. This is NOT a live feed.
No broker connection, API key, paid plan, or trading endpoints are used.
"""
import json
import math
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from storage import save_market_observations, save_records

BASE_URL = "https://api.tejhq.dev"
IST = ZoneInfo("Asia/Kolkata")
TIMEOUT = 45


def _get_json(url, params=None):
    response = requests.get(url, params=params, timeout=TIMEOUT,
                            headers={"Accept": "application/json", "User-Agent": "indian-stock-market-ai/1.0"})
    response.raise_for_status()
    body = response.json()
    if not isinstance(body, dict):
        raise RuntimeError(f"Unexpected JSON response from {url}")
    return body


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _latest_trading_date():
    body = _get_json(f"{BASE_URL}/v1/status")
    candidates = [body.get("trading_date")]
    for key in ("data", "status", "meta"):
        value = body.get(key)
        if isinstance(value, dict):
            candidates.append(value.get("trading_date"))
    for candidate in candidates:
        if candidate:
            return str(candidate)[:10]
    raise RuntimeError(f"TejHQ status did not include trading_date: {body}")


def _snapshot(exchange, trading_date):
    body = _get_json(
        f"{BASE_URL}/v1/snapshot/{exchange.lower()}",
        params={"date": trading_date},
    )
    rows = body.get("data")
    if not isinstance(rows, list):
        raise RuntimeError(f"Unexpected {exchange} snapshot format: missing data array")
    return rows


def _to_record(row, exchange, trading_date):
    symbol = str(row.get("symbol") or "").strip().upper()
    if not symbol:
        return None
    open_price = _number(row.get("open"))
    high_price = _number(row.get("high"))
    low_price = _number(row.get("low"))
    close_price = _number(row.get("close"))
    if None in (open_price, high_price, low_price, close_price):
        return None
    if close_price <= 0 or high_price < low_price:
        return None
    volume = _number(row.get("volume")) or 0
    observed_at = datetime.fromisoformat(
        f"{trading_date}T15:30:00+05:30"
    ).isoformat()
    return {
        "symbol": symbol,
        "exchange": exchange,
        "timeframe": "1d",
        "observed_at": observed_at,
        "open_price": open_price,
        "high_price": high_price,
        "low_price": low_price,
        "close_price": close_price,
        "volume": max(0, int(volume)),
        "source": "TejHQ (NSE/BSE exchange bhavcopy)",
        "data_status": "available",
    }


def collect():
    trading_date = _latest_trading_date()
    all_records = []
    exchange_counts = {}

    for exchange in ("NSE", "BSE"):
        rows = _snapshot(exchange, trading_date)
        records = [
            record for row in rows
            if (record := _to_record(row, exchange, trading_date)) is not None
        ]
        exchange_counts[exchange] = {
            "source_rows": len(rows),
            "valid_rows": len(records),
        }
        all_records.extend(records)

    if not all_records:
        raise RuntimeError(
            f"No valid EOD rows received for {trading_date}. "
            "Provider may not have published the latest bhavcopy yet."
        )

    saved = 0
    for start in range(0, len(all_records), 400):
        ok, message = save_market_observations(all_records[start:start + 400])
        print(message)
        if not ok:
            raise RuntimeError(f"Supabase upsert failed: {message}")
        saved += len(all_records[start:start + 400])

    log_record = {
        "module_name": "free_eod_market_data",
        "completed_at": datetime.now(IST).isoformat(),
        "status": "success",
        "records_processed": saved,
        "error_message": None,
    }
    log_ok, log_message = save_records("automation_runs", [log_record])
    print("Automation log:", log_message)
    if not log_ok:
        raise RuntimeError(log_message)

    result = {
        "status": "SUCCESS",
        "provider": "TejHQ keyless API",
        "trading_date": trading_date,
        "retrieved_at": datetime.now(IST).isoformat(),
        "exchange_counts": exchange_counts,
        "records_upserted": saved,
        "data_type": "end_of_day_not_live",
        "broker_access": "NONE",
        "paid_data_subscription": "NONE",
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    collect()
