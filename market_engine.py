from datetime import datetime
from zoneinfo import ZoneInfo

from market_data import get_market_indices

IST = ZoneInfo("Asia/Kolkata")


def build_market_snapshot():
    raw_data = get_market_indices()
    snapshot = {}

    for name, result in raw_data.items():
        if not result.get("success"):
            snapshot[name] = {
                "status": "UNAVAILABLE",
                "message": result.get("message", "Data unavailable"),
                "source": "Yahoo Finance"
            }
            continue

        data = result["data"]

        if len(data) < 2:
            snapshot[name] = {
                "status": "INSUFFICIENT_DATA",
                "source": result["source"]
            }
            continue

        latest = data.iloc[-1]
        previous = data.iloc[-2]

        close = float(latest["Close"])
        previous_close = float(previous["Close"])

        change = close - previous_close
        change_percent = (
            (change / previous_close) * 100
            if previous_close else None
        )

        snapshot[name] = {
            "status": "AVAILABLE",
            "price": close,
            "previous_close": previous_close,
            "change": change,
            "change_percent": change_percent,
            "source": result["source"],
            "retrieved_at": result["retrieved_at"]
        }

    return {
        "generated_at": datetime.now(IST).isoformat(),
        "market": snapshot
    }
