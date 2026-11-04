"""Multi-source Indian market news and official-announcement collector.

Feeds are public RSS/XML sources. Published timestamps are retained in UTC;
retrieval timestamps are recorded separately. RSS delivery can be delayed.
"""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import requests


FEEDS = [
    {"name": "NSE", "url": "https://archives.nseindia.com/content/RSS/Online_announcements.xml", "event_type": "exchange_announcement"},
    {"name": "BSE", "url": "https://www.bseindia.com/data/xml/announcements.xml", "event_type": "exchange_announcement"},
    {"name": "Moneycontrol", "url": "https://www.moneycontrol.com/rss/marketreports.xml", "event_type": "market_news"},
    {"name": "Economic Times", "url": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms", "event_type": "market_news"},
    {"name": "PIB", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1", "event_type": "government_economic_update"},
]
TIMEOUT = 20
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; IndianStockMarketAI/1.0)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
}


def _local_name(element):
    return element.tag.rsplit("}", 1)[-1].lower()


def _child_text(item, *names):
    wanted = {name.lower() for name in names}
    for child in item:
        if _local_name(child) in wanted:
            value = "".join(child.itertext()).strip()
            if value:
                return value
    return ""


def _published(raw):
    if not raw:
        return None
    try:
        value = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        try:
            value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError):
            return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _feed_articles(feed):
    response = requests.get(feed["url"], timeout=TIMEOUT, headers=HEADERS)
    response.raise_for_status()
    root = ET.fromstring(response.content)

    items = [element for element in root.iter() if _local_name(element) in {"item", "entry"}]
    articles = []
    retrieved_at = datetime.now(timezone.utc).isoformat()

    for item in items:
        title = _child_text(item, "title")
        link = ""
        for element in item:
            if _local_name(element) == "link":
                link = (element.text or "").strip() or element.attrib.get("href", "").strip()
                if link:
                    break
        if not link:
            link = _child_text(item, "guid", "id")

        pub_date = _child_text(item, "pubDate", "published", "updated", "date")
        summary = _child_text(item, "description", "summary", "content")
        if title and link:
            articles.append({
                "title": title,
                "url": link,
                "published_at": _published(pub_date),
                "summary": summary[:2000] if summary else None,
                "source": feed["name"],
                "event_type": feed["event_type"],
                "retrieved_at": retrieved_at,
            })
    return articles


def fetch_market_news(limit=100):
    """Return newest deduplicated articles and report feed failures to logs."""
    articles = []
    seen = set()
    failures = []
    successful_feeds = 0

    for feed in FEEDS:
        try:
            feed_articles = _feed_articles(feed)
            successful_feeds += 1
            for article in feed_articles:
                url = article["url"]
                if url in seen:
                    continue
                seen.add(url)
                articles.append(article)
            print(f'{feed["name"]}: {len(feed_articles)} items parsed.')
        except (requests.RequestException, ET.ParseError, ValueError) as exc:
            failures.append(f'{feed["name"]}: {type(exc).__name__}: {exc}')
            print(f'Feed warning: {failures[-1]}')

    articles.sort(key=lambda article: article["published_at"] or "", reverse=True)
    print(f"News collection: {len(articles)} unique articles from {successful_feeds}/{len(FEEDS)} feeds.")
    if failures and successful_feeds == 0:
        raise RuntimeError("All market-news feeds failed: " + " | ".join(failures))
    return articles[:limit]
