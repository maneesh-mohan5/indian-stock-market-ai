"""Database-backed EOD swing screener for the available NSE/BSE universe.

Scores are technical screening signals, not predictions or investment advice.
Only symbols with sufficient stored daily history are eligible.
"""
from datetime import datetime, timezone
import math
import pandas as pd
from supabase_client import get_supabase_client

PAGE_SIZE = 1000
MIN_BARS = 60


def _load_universe(client, limit=None):
    rows, start = [], 0
    while True:
        q = (client.table("instruments")
             .select("symbol,company_name,exchange,sector,industry,active,series")
             .eq("active", True)
             .range(start, start + PAGE_SIZE - 1))
        batch = q.execute().data or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE or (limit and len(rows) >= limit):
            break
        start += PAGE_SIZE
    return rows[:limit] if limit else rows


def _load_all_histories(client, exchanges):
    """Fetch daily bars in pages instead of one request per stock."""
    grouped, offset = {}, 0
    columns = "symbol,exchange,observed_at,open_price,high_price,low_price,close_price,volume,source"
    while True:
        q = client.table("market_observations").select(columns).eq("timeframe", "1d").in_("exchange", list(exchanges))
        batch = q.order("symbol").order("exchange").order("observed_at").range(offset, offset + PAGE_SIZE - 1).execute().data or []
        for row in batch:
            key = (row.get("symbol"), row.get("exchange"))
            grouped.setdefault(key, []).append(row)
        if len(batch) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    histories = {}
    for key, rows in grouped.items():
        frame = pd.DataFrame(rows).drop_duplicates("observed_at").sort_values("observed_at").tail(260)
        for col in ["open_price", "high_price", "low_price", "close_price", "volume"]:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
        histories[key] = frame.dropna(subset=["close_price"])
    return histories


def _load_observations(client, symbol, exchange, limit=260):
    """Small per-symbol loader retained for portfolio-only checks."""
    rows = (client.table("market_observations")
            .select("observed_at,open_price,high_price,low_price,close_price,volume,source")
            .eq("symbol", symbol).eq("exchange", exchange).eq("timeframe", "1d")
            .order("observed_at", desc=True).limit(limit).execute().data or [])
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    frame = frame.drop_duplicates("observed_at").sort_values("observed_at")
    for col in ["open_price", "high_price", "low_price", "close_price", "volume"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame.dropna(subset=["close_price"])

def analyse_history(symbol, exchange, history, instrument=None):
    if history is None or len(history) < MIN_BARS:
        return None
    d = history.copy()
    close, volume = d["close_price"], d["volume"].fillna(0)
    price = float(close.iloc[-1])
    sma20 = float(close.rolling(20).mean().iloc[-1])
    sma50 = float(close.rolling(50).mean().iloc[-1])
    sma200 = float(close.rolling(200).mean().iloc[-1]) if len(d) >= 200 else None
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = -delta.clip(upper=0).rolling(14).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi_value = (100 - 100 / (1 + rs)).iloc[-1]
    if pd.isna(rsi_value):
        rsi_value = 100.0 if float(gain.iloc[-1] or 0) > 0 else 50.0
    rsi = float(rsi_value)
    ema12, ema26 = close.ewm(span=12, adjust=False).mean(), close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    avg_vol = float(volume.rolling(20).mean().iloc[-1])
    vol_ratio = float(volume.iloc[-1] / avg_vol) if avg_vol > 0 else 0
    high20 = float(d["high_price"].tail(20).max())
    low20 = float(d["low_price"].tail(20).min())
    ret20 = float((price / close.iloc[-21] - 1) * 100) if len(d) > 20 and close.iloc[-21] else 0
    ret60 = float((price / close.iloc[-61] - 1) * 100) if len(d) > 60 and close.iloc[-61] else 0
    score = 0
    score += 20 if price > sma20 else 0
    score += 20 if sma20 > sma50 else 0
    score += 10 if sma200 and price > sma200 else 0
    score += 15 if macd.iloc[-1] > signal.iloc[-1] else 0
    score += 10 if 50 <= rsi <= 70 else 0
    score += 10 if vol_ratio >= 1.5 else 0
    score += 10 if ret20 > 0 else 0
    score += 5 if ret60 > 0 else 0
    trend = "BULLISH" if price > sma20 > sma50 else "BEARISH" if price < sma20 < sma50 else "SIDEWAYS"
    setup = "BREAKOUT WATCH" if price >= high20 * 0.98 and vol_ratio >= 1.2 else "PULLBACK WATCH" if trend == "BULLISH" and 40 <= rsi <= 58 else "TREND FOLLOW" if trend == "BULLISH" else "AVOID / WAIT"
    stop = min(sma20, low20) if trend == "BULLISH" else low20
    return {
        "symbol": symbol, "exchange": exchange,
        "company_name": (instrument or {}).get("company_name"),
        "sector": (instrument or {}).get("sector"),
        "price": round(price, 2), "technical_score": score,
        "trend": trend, "setup": setup, "rsi14": round(rsi, 2),
        "sma20": round(sma20, 2), "sma50": round(sma50, 2),
        "sma200": round(sma200, 2) if sma200 else None,
        "volume_ratio20": round(vol_ratio, 2),
        "return20_percent": round(ret20, 2), "return60_percent": round(ret60, 2),
        "resistance20": round(high20, 2), "support20": round(low20, 2),
        "reference_stop": round(stop, 2),
        "data_as_of": d["observed_at"].iloc[-1],
        "data_source": d["source"].iloc[-1] if "source" in d else "unknown",
        "bars": len(d),
        "disclaimer": "EOD technical screen only; not a forecast or a trade instruction."
    }


def run_universe_screener(limit=None, exchanges=("NSE", "BSE")):
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials are not configured.")
    universe = [x for x in _load_universe(client, limit) if x.get("exchange") in exchanges]
    histories = _load_all_histories(client, exchanges)
    results, skipped = [], []
    for item in universe:
        try:
            history = histories.get((item["symbol"], item["exchange"]), pd.DataFrame())
            record = analyse_history(item["symbol"], item["exchange"], history, item)
            if record:
                results.append(record)
            else:
                skipped.append({"symbol": item["symbol"], "exchange": item["exchange"], "reason": "Less than 60 daily bars"})
        except Exception as exc:
            skipped.append({"symbol": item["symbol"], "exchange": item["exchange"], "reason": str(exc)[:250]})
    results.sort(key=lambda x: (x["technical_score"], x["volume_ratio20"]), reverse=True)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "universe_count": len(universe), "eligible_count": len(results),
        "history_symbols": len(histories),
        "history_coverage_percent": round(100 * len(histories) / len(universe), 2) if universe else 0,
        "scanned_count": len(universe),
        "skipped_count": len(skipped), "results": results, "skipped": skipped,
        "data_note": "Only instruments with sufficient stored daily EOD history are scored. Coverage is not the full listed universe until history is backfilled."
    }
