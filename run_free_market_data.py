"""Collect TejHQ's keyless NSE/BSE end-of-day snapshots into Supabase.

TejHQ serves public exchange bhavcopy data. This collector is EOD only;
it is not a real-time/intraday price feed and requires no account or API key.
"""
import json
import math
import re
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import requests

from storage import save_market_observations, save_records

BASE_URL = "https://api.tejhq.dev"
IST = ZoneInfo("Asia/Kolkata")
TIMEOUT = 45
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "indian-stock-market-ai/1.0",
}


def _get_json(path, params=None):
    response = requests.get(
        f"{BASE_URL}{path}", params=params, timeout=TIMEOUT, headers=HEADERS
    )
    response.raise_for_status()
    try:
        body = response.json()
    except ValueError as exc:
        raise RuntimeError(f"TejHQ returned non-JSON content for {path}") from exc
    if not isinstance(body, dict):
        raise RuntimeError(f"Unexpected JSON envelope from {path}: expected object")
    return body


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _latest_trading_date():
    # Documented status envelope: {"trading_date": "YYYY-MM-DD", ...}
    body = _get_json("/v1/status")
    candidate = body.get("trading_date")
    if not candidate:
        raise RuntimeError(
            "TejHQ /v1/status did not return trading_date; "
            f"received keys: {sorted(body.keys())}"
        )
    try:
        parsed = date.fromisoformat(str(candidate)[:10])
    except ValueError as exc:
        raise RuntimeError(f"Invalid TejHQ trading_date: {candidate!r}") from exc
    if parsed > datetime.now(IST).date():
        raise RuntimeError(f"TejHQ returned a future trading date: {parsed}")
    return parsed.isoformat()


def _snapshot(exchange, trading_date):
    body = _get_json(f"/v1/snapshot/{exchange.lower()}", {"date": trading_date})
    rows = body.get("data")
    if not isinstance(rows, list):
        raise RuntimeError(
            f"Unexpected {exchange} snapshot envelope: expected data array; "
            f"received keys: {sorted(body.keys())}"
        )
    meta = body.get("meta")
    if isinstance(meta, dict):
        meta_date = meta.get("date") or meta.get("trading_date")
        if meta_date and str(meta_date)[:10] != trading_date:
            raise RuntimeError(
                f"{exchange} snapshot date mismatch: requested {trading_date}, "
                f"received {meta_date}"
            )
    return rows


def _to_record(row, exchange, trading_date):
    if not isinstance(row, dict):
        return None
    symbol = str(row.get("symbol") or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9&-]{0,29}", symbol):
        return None
    # Keep ordinary listed equity only; exclude BSE mutual-fund units and
    # non-equity series. TejHQ snapshots cover more instruments than our universe.
    isin = str(row.get("isin") or "").strip().upper()
    series = str(row.get("series") or "").strip().upper()
    if not isin.startswith("INE"):
        return None
    if exchange == "NSE" and series != "EQ":
        return None
    if exchange == "BSE" and series not in {"A", "B", "T"}:
        return None

    open_price = _number(row.get("open"))
    high_price = _number(row.get("high"))
    low_price = _number(row.get("low"))
    close_price = _number(row.get("close"))
    prices = (open_price, high_price, low_price, close_price)
    if any(value is None or value <= 0 for value in prices):
        return None
    if high_price < max(open_price, close_price, low_price):
        return None
    if low_price > min(open_price, close_price, high_price):
        return None

    volume_value = _number(row.get("volume"))
    if volume_value is None or volume_value < 0:
        return None

    observed_at = datetime.combine(
        date.fromisoformat(trading_date), time(15, 30), tzinfo=IST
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
        "volume": int(volume_value),
        "source": "TejHQ keyless EOD snapshot",
        "data_status": "eod",
    }


def collect():
    trading_date = _latest_trading_date()
    all_records = []
    exchange_counts = {}

    for exchange in ("NSE", "BSE"):
        rows = _snapshot(exchange, trading_date)
        records = [
            record
            for row in rows
            if (record := _to_record(row, exchange, trading_date)) is not None
        ]
        symbols = [record["symbol"] for record in records]
        if len(symbols) != len(set(symbols)):
            raise RuntimeError(f"{exchange} snapshot contains duplicate symbols")
        if not records:
            raise RuntimeError(
                f"No valid {exchange} rows for {trading_date}; refusing partial run"
            )
        exchange_counts[exchange] = {
            "source_rows": len(rows),
            "valid_rows": len(records),
            "rejected_rows": len(rows) - len(records),
        }
        all_records.extend(records)

    saved = 0
    for start in range(0, len(all_records), 400):
        batch = all_records[start : start + 400]
        ok, message = save_market_observations(batch)
        print(message)
        if not ok:
            raise RuntimeError(f"Supabase upsert failed: {message}")
        saved += len(batch)

    retrieved_at = datetime.now(IST).isoformat()
    log_record = {
        "module_name": "free_eod_market_data",
        "completed_at": retrieved_at,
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
        "retrieved_at": retrieved_at,
        "exchange_counts": exchange_counts,
        "records_upserted": saved,
        "data_type": "end_of_day_not_live",
        "account_required": False,
        "api_key_required": False,
        "paid_subscription_required": False,
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    collect()
