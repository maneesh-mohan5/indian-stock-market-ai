from supabase_client import get_supabase_client


def save_records(table_name, records):
    if not records:
        return True, "No new records to save."

    try:
        client = get_supabase_client()
        if client is None:
            return False, "Supabase credentials are not configured."

        client.table(table_name).insert(records).execute()
        return True, f"Saved {len(records)} record(s) to {table_name}."

    except Exception as error:
        return False, str(error)


def fetch_records(table_name, limit=100):
    try:
        client = get_supabase_client()
        if client is None:
            return []

        result = (
            client.table(table_name)
            .select("*")
            .limit(limit)
            .execute()
        )
        return result.data or []

    except Exception:
        return []


def save_market_observations(records):
    if not records:
        return True, "No market observations to save."

    try:
        client = get_supabase_client()
        if client is None:
            return False, "Supabase credentials are not configured."

        result = (
            client.table("market_observations")
            .upsert(
                records,
                on_conflict="symbol,exchange,timeframe,observed_at"
            )
            .execute()
        )
        count = len(result.data or [])
        return True, f"Upserted {count} market observation(s)."

    except Exception as error:
        return False, str(error)


def save_news_events(records):
    if not records:
        return True, "No news events to save."

    try:
        client = get_supabase_client()
        if client is None:
            return False, "Supabase credentials are not configured."

        urls = [record.get("source_url") for record in records if record.get("source_url")]
        existing_urls = set()

        # Check existing URLs in batches to avoid inserting duplicate RSS items.
        for start in range(0, len(urls), 100):
            batch = urls[start:start + 100]
            result = (
                client.table("news_events")
                .select("source_url")
                .in_("source_url", batch)
                .execute()
            )
            existing_urls.update(
                row.get("source_url")
                for row in (result.data or [])
                if row.get("source_url")
            )

        new_records = [
            record for record in records
            if not record.get("source_url")
            or record.get("source_url") not in existing_urls
        ]

        if not new_records:
            return True, "No new news articles; existing URLs were skipped."

        client.table("news_events").insert(new_records).execute()
        return True, f"Inserted {len(new_records)} new news article(s)."

    except Exception as error:
        return False, str(error)


def save_stock_research(records):
    return save_records("stock_research", records)


def save_ai_decision(record):
    return save_records("ai_decisions", [record])
