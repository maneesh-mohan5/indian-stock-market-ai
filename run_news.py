"""Scheduled RSS news ingestion with instrument-aware symbol tagging."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from supabase_client import get_supabase_client
from news_engine import fetch_market_news
from storage import save_news_events, save_records

IST = ZoneInfo("Asia/Kolkata")


def load_instrument_matchers():
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")

    response = (
        client.table("instruments")
        .select("symbol, company_name")
        .eq("active", True)
        .execute()
    )
    matchers = []
    seen = set()
    for row in response.data or []:
        symbol = (row.get("symbol") or "").strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            matchers.append((symbol, re.compile(r"(?<![A-Z0-9])" + re.escape(symbol) + r"(?![A-Z0-9])", re.I)))
        company = (row.get("company_name") or "").strip()
        if len(company) >= 5:
            # Company names are matched as literal phrases, not loose tokens.
            matchers.append((symbol, re.compile(r"(?<![A-Z0-9])" + re.escape(company) + r"(?![A-Z0-9])", re.I)))
    return matchers


def tag_symbols(article, matchers):
    text = " ".join([
        article.get("title") or "",
        article.get("summary") or "",
    ])
    related = []
    for symbol, pattern in matchers:
        if symbol and symbol not in related and pattern.search(text):
            related.append(symbol)
    return related[:20]


def main():
    articles = fetch_market_news(limit=150)
    matchers = load_instrument_matchers()
    records = []
    for article in articles:
        headline = (article.get("title") or "").strip()
        url = article.get("url")
        if not headline or not url:
            continue
        records.append({
            "headline": headline,
            "source": article.get("source", "Unknown"),
            "source_url": url,
            "published_at": article.get("published_at"),
            "related_symbols": tag_symbols(article, matchers),
            "event_type": article.get("event_type", "market_news"),
            "summary": article.get("summary"),
        })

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
