"""Multi-source Indian market news and official-announcement collector.

Feeds are public RSS/XML sources. Published timestamps are retained in UTC;
retrieval timestamps are recorded separately. RSS delivery can be delayed.
"""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import requests


FEEDS = [
    {
        "name": "NSE",
        "url": "https://archives.nseindia.com/content/RSS/Online_announcements.xml",
        "event_type": "exchange_announcement",
    },
    {
        "name": "BSE",
        "url": "https://www.bseindia.com/data/xml/announcements.xml",
        "event_type": "exchange_announcement",
    },
    {
        "name": "Moneycontrol",
        "url": "https://www.moneycontrol.com/rss/marketreports.xml",
        "event_type": "market_news",
    },
    {
        "name": "Economic Times",
        "url": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
        "event_type": "market_news",
    },
    {
        "name": "PIB",
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1",
        "event_type": "government_economic_update",
    },
]
TIMEOUT = 20
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; IndianStockMarketAI/1.0)",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


def _text(item, tag):
    value = item.findtext(tag)
    return value.strip() if value else ""


def _published(raw):
    if not raw:
        return None
    try:
        value = parsedate_to_datetime(raw)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _feed_articles(feed):
    response = requests.get(
        feed["url"], timeout=TIMEOUT, headers=HEADERS
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)

    # RSS 2.0 feeds use item; Atom feeds use entry and namespaced children.
    items = root.findall(".//item")
    if not items:
        items = [
            element for element in root.iter()
            if element.tag.rsplit("}", 1)[-1] == "entry"
        ]

    articles = []
    retrieved_at = datetime.now(timezone.utc).isoformat()
    for item in items:
        title = _text(item, "title")
        link = _text(item, "link")
        if not link:
            for element in item:
                if element.tag.rsplit("}", 1)[-1] == "link":
                    link = element.attrib.get("href", "")
                    if link:
                        break
        pub_date = (
            _text(item, "pubDate")
            or _text(item, "published")
            or _text(item, "updated")
        )
        if title and link:
            articles.append({
                "title": title,
                "url": link,
                "published_at": _published(pub_date),
                "source": feed["name"],
                "event_type": feed["event_type"],
                "retrieved_at": retrieved_at,
            })
    return articles


def fetch_market_news(limit=40):
    """Return newest deduplicated articles and report feed failures to logs."""
    articles = []
    seen = set()
    failures = []

    for feed in FEEDS:
        try:
            for article in _feed_articles(feed):
                url = article["url"]
                if url in seen:
                    continue
                seen.add(url)
                articles.append(article)
        except (requests.RequestException, ET.ParseError, ValueError) as exc:
            failures.append(f'{feed["name"]}: {type(exc).__name__}: {exc}')
            continue

    articles.sort(
        key=lambda article: article["published_at"] or "",
        reverse=True,
    )
    if failures:
        print("News feed warnings: " + " | ".join(failures))
    print(
        f"News collection: {len(articles)} unique articles from "
        f"{len(FEEDS) - len(failures)}/{len(FEEDS)} feeds."
    )
    return articles[:limit]
