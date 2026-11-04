import yfinance as yf
import pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo


IST = ZoneInfo("Asia/Kolkata")


def get_market_data(symbol, period="5d", interval="1d"):
    try:
        ticker = yf.Ticker(symbol)
        data = ticker.history(
            period=period,
            interval=interval,
            auto_adjust=True
        )

        if data.empty:
            return {
                "success": False,
                "symbol": symbol,
                "message": "No market data available."
            }

        data = data.reset_index()

        return {
            "success": True,
            "symbol": symbol,
            "data": data,
            "retrieved_at": datetime.now(IST).isoformat(),
            "source": "Yahoo Finance"
        }

    except Exception as error:
        return {
            "success": False,
            "symbol": symbol,
            "message": str(error)
        }


def get_market_indices():
    indices = {
        "NIFTY 50": "^NSEI",
        "BANK NIFTY": "^NSEBANK",
        "INDIA VIX": "^INDIAVIX"
    }

    results = {}

    for name, symbol in indices.items():
        results[name] = get_market_data(symbol)

    return results
