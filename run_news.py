"""Scheduled RSS news ingestion for NSE/BSE and market publishers."""
from datetime import datetime
from zoneinfo import ZoneInfo

from news_engine import fetch_market_news
from storage import save_news_events, save_records

IST = ZoneInfo("Asia/Kolkata")


def main():
    articles = fetch_market_news(limit=100)
    records = []
    for article in articles:
        records.append({
            "headline": article.get("title", "").strip(),
            "source": article.get("source", "Unknown"),
            "source_url": article.get("url"),
            "published_at": article.get("published_at"),
            "related_symbols": [],
            "event_type": article.get("event_type", "market_news"),
            "summary": article.get("summary"),
        })
    records = [r for r in records if r["headline"] and r["source_url"]]
    ok, message = save_news_events(records)
    print("News ingestion:", message)
    if not ok:
        raise RuntimeError(message)

    log = {
        "module_name": "market_news_ingestion",
        "completed_at": datetime.now(IST).isoformat(),
        "status": "success",
        "records_processed": len(records),
        "error_message": None,
    }
    log_ok, log_message = save_records("automation_runs", [log])
    print("Automation log:", log_message)
    if not log_ok:
        raise RuntimeError(log_message)


if __name__ == "__main__":
    main()
