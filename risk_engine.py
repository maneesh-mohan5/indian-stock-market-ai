def calculate_risk(holdings):
    total_value = sum(
        item.get("current_value", 0)
        for item in holdings
    )

    if total_value <= 0:
        return {
            "status": "NO_PORTFOLIO_DATA",
            "concentration": {},
            "risk_level": "UNKNOWN"
        }

    concentration = {}

    for item in holdings:
        symbol = item.get("symbol", "UNKNOWN")
        value = item.get("current_value", 0)

        concentration[symbol] = round(
            value / total_value * 100, 2
        )

    highest_weight = max(concentration.values(), default=0)

    risk_level = (
        "HIGH"
        if highest_weight >= 40
        else "MODERATE"
        if highest_weight >= 25
        else "LOW"
    )

    return {
        "status": "AVAILABLE",
        "portfolio_value": round(total_value, 2),
        "concentration": concentration,
        "largest_holding_percent": highest_weight,
        "risk_level": risk_level,
        "method": "Single-stock concentration screening",
        "disclaimer": "This is a basic concentration indicator, not a complete risk model."
    }
