"""Read-only Groww live market-data client.

Never imports or calls Groww order APIs. Credentials are read only from environment.
"""
import hashlib
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

IST = ZoneInfo("Asia/Kolkata")
BASE_URL = "https://api.groww.in"
API_VERSION = "1.0"
TIMEOUT = 15


class GrowwDataError(RuntimeError):
    pass


def _headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "X-API-VERSION": API_VERSION,
    }


def generate_access_token():
    """Generate a short-lived access token using API key + secret.

    Groww requires the key's daily approval on its Cloud API Keys page.
    """
    api_key = os.getenv("GROWW_API_KEY")
    api_secret = os.getenv("GROWW_API_SECRET")
    if not api_key or not api_secret:
        raise GrowwDataError(
            "Missing GROWW_API_KEY or GROWW_API_SECRET repository secrets."
        )

    timestamp = str(int(time.time()))
    checksum = hashlib.sha256((api_secret + timestamp).encode("utf-8")).hexdigest()
    response = requests.post(
        f"{BASE_URL}/v1/token/api/access",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-API-VERSION": API_VERSION,
        },
        json={"key_type": "approval", "checksum": checksum, "timestamp": timestamp},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    body = response.json()
    token = body.get("token")
    if not token:
        raise GrowwDataError(
            "Groww did not return an access token. Check daily API-key approval."
        )
    return token


def fetch_ltp(exchange_symbols, token=None):
    """Fetch live LTPs in batches of at most 50 exchange symbols."""
    token = token or generate_access_token()
    results = {}
    symbols = list(dict.fromkeys(exchange_symbols))
    for start in range(0, len(symbols), 50):
        batch = symbols[start:start + 50]
        response = requests.get(
            f"{BASE_URL}/v1/live-data/ltp",
            params={"segment": "CASH", "exchange_symbols": ",".join(batch)},
            headers=_headers(token),
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("status") != "SUCCESS":
            raise GrowwDataError(f"Groww LTP request failed: {body}")
        results.update(body.get("payload") or {})
        # Stay comfortably below the documented shared live-data rate limit.
        if start + 50 < len(symbols):
            time.sleep(0.25)
    return results


def fetch_quote(exchange, trading_symbol, token=None):
    token = token or generate_access_token()
    response = requests.get(
        f"{BASE_URL}/v1/live-data/quote",
        params={
            "exchange": exchange,
            "segment": "CASH",
            "trading_symbol": trading_symbol,
        },
        headers=_headers(token),
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    body = response.json()
    if body.get("status") != "SUCCESS":
        raise GrowwDataError(f"Groww quote request failed: {body}")
    return body.get("payload") or {}


def get_data_timestamp():
    return datetime.now(IST).isoformat()
