from supabase_client import get_supabase_client


def save_records(table_name, records):
    if not records:
        return False, "No records to save."

    try:
        client = get_supabase_client()
        client.table(table_name).insert(records).execute()
        return True, "Records saved successfully."

    except Exception as error:
        return False, str(error)


def fetch_records(table_name, limit=100):
    try:
        client = get_supabase_client()

        result = (
            client.table(table_name)
            .select("*")
            .limit(limit)
            .execute()
        )

        return result.data

    except Exception as error:
        return []


def save_market_observations(records):
    return save_records("market_observations", records)


def save_news_events(records):
    return save_records("news_events", records)


def save_stock_research(records):
    return save_records("stock_research", records)


def save_ai_decision(record):
    return save_records("ai_decisions", [record])
