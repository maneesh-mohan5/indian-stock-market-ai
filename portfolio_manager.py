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
    """Read manually maintained holdings from Supabase; no broker connection."""
    client = get_supabase_client()
    if client is None:
        return []
    result = (
        client.table("portfolio_holdings")
        .select("symbol,exchange,company_name,quantity,average_buy_price,current_price_snapshot,snapshot_at,notes")
        .order("symbol")
        .execute()
    )
    holdings = []
    for row in result.data or []:
        price = row.get("current_price_snapshot")
        if price is None:
            continue
        holdings.append({
            **row,
            **calculate_holding_metrics(row["quantity"], row["average_buy_price"], price),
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
