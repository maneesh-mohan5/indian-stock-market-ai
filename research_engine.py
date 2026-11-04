import pandas as pd
from market_data import get_market_data


def analyse_stock(symbol):
    result = get_market_data(
        symbol,
        period="6mo",
        interval="1d"
    )

    if not result["success"]:
        return {
            "symbol": symbol,
            "status": "UNAVAILABLE",
            "reason": result["message"]
        }

    data = result["data"]

    if len(data) < 50:
        return {
            "symbol": symbol,
            "status": "INSUFFICIENT_DATA"
        }

    data["SMA20"] = data["Close"].rolling(20).mean()
    data["SMA50"] = data["Close"].rolling(50).mean()

    latest = data.iloc[-1]
    previous = data.iloc[-2]

    price = float(latest["Close"])
    sma20 = float(latest["SMA20"])
    sma50 = float(latest["SMA50"])

    trend = (
        "BULLISH"
        if price > sma20 > sma50
        else "BEARISH"
        if price < sma20 < sma50
        else "NEUTRAL"
    )

    return {
        "symbol": symbol,
        "status": "AVAILABLE",
        "price": round(price, 2),
        "daily_change_percent": round(
            (price / float(previous["Close"]) - 1) * 100, 2
        ),
        "sma20": round(sma20, 2),
        "sma50": round(sma50, 2),
        "trend": trend,
        "source": result["source"],
        "retrieved_at": result["retrieved_at"],
        "disclaimer": "Technical screening only, not a buy/sell recommendation."
    }


def screen_stocks(symbols):
    return [analyse_stock(symbol) for symbol in symbols]
