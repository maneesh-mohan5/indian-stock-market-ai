import json
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from master_brain import run_master_brain
from storage import (
    save_market_observations,
    save_news_events,
    save_records,
)

IST = ZoneInfo("Asia/Kolkata")


def _news_records(articles):
    records = []

    for article in articles:
        source_url = article.get("url")
        hostname = urlparse(source_url).netloc.lower() if source_url else ""
        if hostname.startswith("www."):
            hostname = hostname[4:]

        if "moneycontrol" in hostname:
            publisher = "Moneycontrol"
        elif "economictimes" in hostname:
            publisher = "Economic Times"
        else:
            publisher = hostname or article.get("source", "Unknown")

        records.append({
            "headline": article.get("title", "").strip(),
            "source": publisher,
            "source_url": source_url,
            "published_at": article.get("published_at"),
            "related_symbols": [],
            "event_type": article.get("event_type", "market_news")
        })

    return [record for record in records if record["headline"]]


def main():
    print("Starting Indian Stock Market AI...")

    report = run_master_brain()
    print(json.dumps(report, indent=2, default=str))

    market_observations = report.get("market_observations", [])
    news_records = _news_records(report.get("news", []))

    market_ok, market_message = save_market_observations(market_observations)
    news_ok, news_message = save_news_events(news_records)

    print("Market data:", market_message)
    print("News data:", news_message)

    records_processed = len(market_observations) + len(news_records)
    errors = []
    if not market_ok:
        errors.append("Market data: " + market_message)
    if not news_ok:
        errors.append("News data: " + news_message)

    log_record = {
        "module_name": "market_watcher",
        "completed_at": datetime.now(IST).isoformat(),
        "status": "success" if not errors else "failed",
        "records_processed": records_processed,
        "error_message": "; ".join(errors) if errors else None
    }

    log_ok, log_message = save_records("automation_runs", [log_record])
    print("Automation log:", log_message)

    if not log_ok:
        raise RuntimeError("Could not save automation log: " + log_message)

    if errors:
        raise RuntimeError("; ".join(errors))

    print("Market intelligence run completed successfully.")


if __name__ == "__main__":
    main()
