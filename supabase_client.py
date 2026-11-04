import os
import streamlit as st
from supabase import create_client


def get_supabase_client():
    """Create a server-side Supabase connection."""

    try:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_SECRET_KEY"]
    except Exception:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SECRET_KEY")

    if not url or not key:
        return None

    return create_client(url, key)


def test_connection():
    """Test whether the Supabase database is reachable."""

    try:
        client = get_supabase_client()

        if client is None:
            return False, "Database credentials not configured."

        client.table("instruments").select("id").limit(1).execute()

        return True, "Supabase connection successful."

    except Exception as error:
        return False, f"Connection failed: {error}"
