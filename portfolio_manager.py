def calculate_holding_metrics(quantity, average_price, current_price):
    investment = quantity * average_price
    current_value = quantity * current_price
    profit_loss = current_value - investment

    return {
        "quantity": quantity,
        "average_price": average_price,
        "current_price": current_price,
        "investment": round(investment, 2),
        "current_value": round(current_value, 2),
        "profit_loss": round(profit_loss, 2),
        "profit_loss_percent": round(
            (profit_loss / investment) * 100, 2
        ) if investment else 0
    }


def calculate_portfolio_summary(holdings):
    total_investment = sum(
        item["investment"] for item in holdings
    )
    total_value = sum(
        item["current_value"] for item in holdings
    )
    total_profit_loss = total_value - total_investment

    return {
        "total_investment": round(total_investment, 2),
        "total_value": round(total_value, 2),
        "total_profit_loss": round(total_profit_loss, 2),
        "profit_loss_percent": round(
            total_profit_loss / total_investment * 100, 2
        ) if total_investment else 0
    }
