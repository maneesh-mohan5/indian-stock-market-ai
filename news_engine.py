import requests
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


RSS_URLS = [
    "https://www.moneycontrol.com/rss/marketreports.xml",
    "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"
]


def fetch_market_news(limit=15):
    articles = []
    seen = set()

    for url in RSS_URLS:
        try:
            response = requests.get(
                url,
                timeout=15,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            response.raise_for_status()

            import xml.etree.ElementTree as ET
            root = ET.fromstring(response.content)

            for item in root.findall(".//item"):
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                pub_date = item.findtext("pubDate", "").strip()

                if not title or link in seen:
                    continue

                seen.add(link)

                try:
                    published = parsedate_to_datetime(pub_date)
                    published = published.astimezone(timezone.utc).isoformat()
                except Exception:
                    published = None

                articles.append({
                    "title": title,
                    "url": link,
                    "published_at": published,
                    "source": url,
                    "retrieved_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                })

        except Exception:
            continue

    articles.sort(
        key=lambda x: x["published_at"] or "",
        reverse=True
    )

    return articles[:limit]
