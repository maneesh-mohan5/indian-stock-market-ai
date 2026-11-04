import math
from datetime import datetime
from zoneinfo import ZoneInfo

from market_data import get_market_indices

IST = ZoneInfo("Asia/Kolkata")


def _number(value):
    """Convert pandas/numpy numeric values to JSON-safe Python numbers."""
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def _timestamp(value):
    """Return an ISO timestamp with timezone information."""
    timestamp = value.to_pydatetime() if hasattr(value, "to_pydatetime") else value
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=IST)
    return timestamp.isoformat()


def build_market_snapshot():
    raw_data = get_market_indices()
    snapshot = {}
    observations = []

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

        close = _number(latest.get("Close"))
        previous_close = _number(previous.get("Close"))

        if close is None or previous_close is None or previous_close == 0:
            snapshot[name] = {
                "status": "INVALID_DATA",
                "source": result["source"]
            }
            continue

        change = close - previous_close
        change_percent = (change / previous_close) * 100

        snapshot[name] = {
            "status": "AVAILABLE",
            "price": close,
            "previous_close": previous_close,
            "change": change,
            "change_percent": change_percent,
            "source": result["source"],
            "retrieved_at": result["retrieved_at"]
        }

        for _, row in data.iterrows():
            observed_at = _timestamp(row["Date"])
            observations.append({
                "symbol": result["symbol"],
                "exchange": "NSE",
                "timeframe": "1d",
                "observed_at": observed_at,
                "open_price": _number(row.get("Open")),
                "high_price": _number(row.get("High")),
                "low_price": _number(row.get("Low")),
                "close_price": _number(row.get("Close")),
                "volume": int(_number(row.get("Volume")) or 0),
                "source": result["source"],
                "data_status": "available"
            })

    return {
        "generated_at": datetime.now(IST).isoformat(),
        "market": snapshot,
        "observations": observations
    }
