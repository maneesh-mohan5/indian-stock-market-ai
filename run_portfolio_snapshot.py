"""Capture a transparent end-of-day portfolio valuation from stored holdings/prices.

No broker connection or order execution. Each holding uses the freshest stored
price available, and the source timestamp is retained in the output log.
"""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from supabase_client import get_supabase_client
from storage import save_records

IST = ZoneInfo("Asia/Kolkata")


def _latest_prices(client, symbol, exchange):
    # Prefer exchange-bhavcopy EOD rows over Yahoo-derived daily bars.
    for status in ("eod", "available"):
        response = (
            client.table("market_observations")
            .select("close_price, observed_at, source, data_status")
            .eq("symbol", symbol)
            .eq("exchange", exchange)
            .eq("timeframe", "1d")
            .eq("data_status", status)
            .order("observed_at", desc=True)
            .limit(2)
            .execute()
        )
        rows = response.data or []
        if rows:
            return rows
    return []


def build_snapshot():
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")

    holdings_response = (
        client.table("portfolio_holdings")
        .select("symbol, exchange, quantity, average_buy_price, current_price_snapshot, snapshot_at")
        .order("symbol")
        .execute()
    )
    holdings = holdings_response.data or []
    if not holdings:
        raise RuntimeError("No portfolio holdings found. Add current holdings first.")

    invested_value = 0.0
    current_value = 0.0
    day_change = 0.0
    day_change_complete = True
    price_sources = []
    holding_results = []

    for holding in holdings:
        symbol = holding["symbol"]
        exchange = holding.get("exchange") or "NSE"
        quantity = float(holding["quantity"])
        average = float(holding["average_buy_price"])
        observations = _latest_prices(client, symbol, exchange)

        market_price = None
        price_time = None
        price_source = None
        previous_close = None

        if observations:
            latest = observations[0]
            market_price = float(latest["close_price"])
            price_time = latest["observed_at"]
            price_source = latest.get("source") or "market_observations"
            if len(observations) > 1:
                previous_close = float(observations[1]["close_price"])

        stored_price = holding.get("current_price_snapshot")
        stored_time = holding.get("snapshot_at")
        # Use the stored manual snapshot only when no market-data bar exists.
        # A newer timestamp alone does not make an unverified price more reliable.
        if market_price is None and stored_price is not None and stored_time:
            market_price = float(stored_price)
            price_time = stored_time
            price_source = "stored portfolio price snapshot (not independently refreshed)"

        if market_price is None or market_price <= 0:
            raise RuntimeError(f"No usable price for {exchange}:{symbol}; snapshot not saved.")

        cost = quantity * average
        value = quantity * market_price
        invested_value += cost
        current_value += value

        if previous_close is not None and price_source != "stored portfolio price snapshot (not independently refreshed)":
            day_change += quantity * (market_price - previous_close)
        else:
            day_change_complete = False

        price_sources.append(f"{exchange}:{symbol}={price_source}@{price_time}")
        holding_results.append({
            "symbol": symbol,
            "exchange": exchange,
            "quantity": quantity,
            "average_buy_price": average,
            "price": market_price,
            "price_as_of": price_time,
            "price_source": price_source,
            "invested_value": round(cost, 2),
            "current_value": round(value, 2),
            "unrealised_pnl": round(value - cost, 2),
            "return_percent": round(((market_price / average) - 1) * 100, 2),
        })

    total_return = current_value - invested_value
    captured_at = datetime.now(IST).isoformat()

    holding_snapshot_records = []
    for row in holding_results:
        holding_snapshot_records.append({
            "captured_at": captured_at,
            "symbol": row["symbol"],
            "exchange": row["exchange"],
            "quantity": row["quantity"],
            "average_buy_price": row["average_buy_price"],
            "market_price": row["price"],
            "invested_value": row["invested_value"],
            "market_value": row["current_value"],
            "unrealised_pnl": row["unrealised_pnl"],
            "return_percent": row["return_percent"],
            "price_as_of": row["price_as_of"],
            "price_source": row["price_source"],
        })
        if row["price_source"] != "stored portfolio price snapshot (not independently refreshed)":
            (
                client.table("portfolio_holdings")
                .update({
                    "current_price_snapshot": row["price"],
                    "snapshot_at": row["price_as_of"],
                })
                .eq("symbol", row["symbol"])
                .eq("exchange", row["exchange"])
                .execute()
            )

    holding_ok, holding_message = save_records(
        "portfolio_holding_snapshots", holding_snapshot_records
    )
    if not holding_ok:
        raise RuntimeError(holding_message)

    snapshot = {
        "captured_at": captured_at,
        "holdings_count": len(holdings),
        "invested_value": round(invested_value, 2),
        "current_value": round(current_value, 2),
        "day_change": round(day_change, 2) if day_change_complete else None,
        "day_change_percent": round((day_change / (current_value - day_change)) * 100, 2)
            if day_change_complete and current_value != day_change else None,
        "total_return": round(total_return, 2),
        "total_return_percent": round((total_return / invested_value) * 100, 2)
            if invested_value else None,
        "source": "Supabase holdings + per-holding price sources: " + json.dumps(price_sources),
    }
    ok, message = save_records("portfolio_snapshots", [snapshot])
    if not ok:
        raise RuntimeError(message)
    log_ok, log_message = save_records("automation_runs", [{
        "module_name": "portfolio_snapshot",
        "completed_at": captured_at,
        "status": "success",
        "records_processed": len(holdings),
        "error_message": None,
    }])
    if not log_ok:
        raise RuntimeError(log_message)

    print("PORTFOLIO SNAPSHOT")
    print(snapshot)
    print("HOLDINGS DETAIL")
    for row in holding_results:
        print(row)
    print("PRICE SOURCES")
    for source in price_sources:
        print(source)
    return snapshot


if __name__ == "__main__":
    build_snapshot()
