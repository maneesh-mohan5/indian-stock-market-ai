from datetime import datetime
from zoneinfo import ZoneInfo

from market_engine import build_market_snapshot
from news_engine import fetch_market_news
from data_quality import validate_market_snapshot


IST = ZoneInfo("Asia/Kolkata")


def run_master_brain():
    market_snapshot = build_market_snapshot()
    news = fetch_market_news()

    quality_report = validate_market_snapshot(market_snapshot)

    valid_indices = {
        name: record
        for name, record in market_snapshot["market"].items()
        if quality_report.get(name, {}).get("valid")
    }

    unavailable_indices = [
        name
        for name in market_snapshot["market"]
        if name not in valid_indices
    ]

    return {
        "generated_at": datetime.now(IST).isoformat(),
        "system": "Indian Stock Market AI",
        "market_data": valid_indices,
        "market_observations": market_snapshot.get("observations", []),
        "unavailable_indices": unavailable_indices,
        "news": news,
        "data_quality": quality_report,
        "recommendations": [],
        "status": (
            "DATA_AVAILABLE"
            if valid_indices
            else "DATA_UNAVAILABLE"
        )
    }
