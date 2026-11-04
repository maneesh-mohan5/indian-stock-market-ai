from supabase_client import get_supabase_client


def calculate_holding_metrics(quantity, average_price, current_price):
    investment = float(quantity) * float(average_price)
    current_value = float(quantity) * float(current_price)
    profit_loss = current_value - investment
    return {
        "quantity": float(quantity),
        "average_price": float(average_price),
        "current_price": float(current_price),
        "investment": round(investment, 2),
        "current_value": round(current_value, 2),
        "profit_loss": round(profit_loss, 2),
        "profit_loss_percent": round(profit_loss / investment * 100, 2) if investment else 0,
    }


def calculate_portfolio_summary(holdings):
    total_investment = sum(float(item["investment"]) for item in holdings)
    total_value = sum(float(item["current_value"]) for item in holdings)
    total_profit_loss = total_value - total_investment
    return {
        "total_investment": round(total_investment, 2),
        "total_value": round(total_value, 2),
        "total_profit_loss": round(total_profit_loss, 2),
        "profit_loss_percent": round(total_profit_loss / total_investment * 100, 2) if total_investment else 0,
    }


def fetch_portfolio_holdings():
    """Use latest verified EOD prices where available; otherwise retain screenshot reference."""
    client = get_supabase_client()
    if client is None:
        return []

    result = (
        client.table("portfolio_holdings")
        .select("symbol,exchange,company_name,quantity,average_buy_price,current_price_snapshot,snapshot_at,notes")
        .order("symbol")
        .execute()
    )
    rows = result.data or []
    symbols = list({row["symbol"] for row in rows})
    latest_prices = {}

    if symbols:
        market_result = (
            client.table("market_observations")
            .select("symbol,exchange,close_price,observed_at,source,data_status")
            .in_("symbol", symbols)
            .eq("timeframe", "1d")
            .order("observed_at", desc=True)
            .limit(1000)
            .execute()
        )
        for market_row in market_result.data or []:
            key = (market_row["symbol"], market_row.get("exchange"))
            if key not in latest_prices and market_row.get("close_price") is not None:
                latest_prices[key] = market_row

    holdings = []
    for row in rows:
        key = (row["symbol"], row.get("exchange"))
        market_row = latest_prices.get(key)
        if market_row:
            price = market_row["close_price"]
            price_source = market_row.get("source") or "Market data"
            price_timestamp = market_row.get("observed_at")
            price_status = market_row.get("data_status") or "unknown"
        else:
            price = row.get("current_price_snapshot")
            price_source = "User screenshot reference"
            price_timestamp = row.get("snapshot_at")
            price_status = "reference_only"

        if price is None:
            continue

        holdings.append({
            **row,
            **calculate_holding_metrics(row["quantity"], row["average_buy_price"], price),
            "price_source": price_source,
            "price_timestamp": price_timestamp,
            "price_status": price_status,
        })
    return holdings


def fetch_latest_portfolio_snapshot():
    """Return the latest user-submitted portfolio summary, if available."""
    client = get_supabase_client()
    if client is None:
        return None
    result = (
        client.table("portfolio_snapshots")
        .select("captured_at,holdings_count,invested_value,current_value,day_change,day_change_percent,total_return,total_return_percent,source")
        .order("captured_at", desc=True)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    return rows[0] if rows else None
