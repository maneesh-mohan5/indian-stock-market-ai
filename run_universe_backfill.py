"""Rolling Yahoo Finance daily-history backfill in deterministic universe batches."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import yfinance as yf
from supabase_client import get_supabase_client
from storage import save_market_observations, save_records

IST = ZoneInfo("Asia/Kolkata")
PAGE, BATCH, CHUNK = 1000, 200, 25

def universe(client):
    rows, offset = [], 0
    while True:
        part = (client.table("instruments").select("symbol,exchange,active,listing_segment")
                .eq("active", True).order("exchange").order("symbol")
                .range(offset, offset + PAGE - 1).execute().data or [])
        rows.extend(part)
        if len(part) < PAGE:
            break
        offset += PAGE
    return [r for r in rows if r.get("exchange") == "NSE" or
            (r.get("exchange") == "BSE" and r.get("listing_segment") in {"A","B","T"})]

def ticker(row):
    return row["symbol"] + (".NS" if row["exchange"] == "NSE" else ".BO")

def frame_for(data, symbol):
    if data is None or data.empty:
        return pd.DataFrame()
    if isinstance(data.columns, pd.MultiIndex):
        for level in range(data.columns.nlevels):
            if symbol in data.columns.get_level_values(level):
                return data.xs(symbol, axis=1, level=level).dropna(how="all")
        return pd.DataFrame()
    return data.dropna(how="all")

def number(value):
    try:
        result = float(value)
        return result if pd.notna(result) and abs(result) != float("inf") else None
    except (TypeError, ValueError):
        return None

def main():
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase credentials missing.")
    rows = universe(client)
    total = max(1, (len(rows) + BATCH - 1) // BATCH)
    slot = max(0, int(os.getenv("BACKFILL_SLOT", "0")))
    index = (datetime.now(ZoneInfo("UTC")).date().toordinal() * 4 + slot) % total
    chosen = rows[index * BATCH:(index + 1) * BATCH]
    mapping = {ticker(r): r for r in chosen}
    symbols = list(mapping)
    saved = successes = failures = 0
    for pos in range(0, len(symbols), CHUNK):
        group = symbols[pos:pos + CHUNK]
        try:
            data = yf.download(group, period="2y", interval="1d", auto_adjust=True,
                               group_by="ticker", threads=True, progress=False, timeout=35)
        except Exception as exc:
            print("Download batch failed:", str(exc)[:250])
            failures += len(group)
            continue
        records = []
        for symbol in group:
            row = mapping[symbol]
            frame = frame_for(data, symbol)
            if frame.empty:
                failures += 1
                continue
            added = False
            for ts, bar in frame.iterrows():
                o,h,l,c = [number(bar.get(k)) for k in ("Open","High","Low","Close")]
                if any(v is None or v <= 0 for v in (o,h,l,c)) or h < max(o,l,c) or l > min(o,h,c):
                    continue
                stamp = pd.Timestamp(ts)
                stamp = stamp.tz_localize(IST) if stamp.tzinfo is None else stamp.tz_convert(IST)
                records.append({"symbol":row["symbol"],"exchange":row["exchange"],"timeframe":"1d",
                    "observed_at":stamp.isoformat(),"open_price":o,"high_price":h,"low_price":l,
                    "close_price":c,"volume":int(max(0,number(bar.get("Volume")) or 0)),
                    "source":"Yahoo Finance historical backfill","data_status":"available"})
                added = True
            successes += int(added)
            failures += int(not added)
        for start in range(0, len(records), 400):
            ok, msg = save_market_observations(records[start:start+400])
            if not ok:
                raise RuntimeError(msg)
            saved += len(records[start:start+400])
    log = {"module_name":"universe_history_backfill","completed_at":datetime.now(IST).isoformat(),
           "status":"success" if saved else "partial","records_processed":saved,
           "error_message":None if saved else "No history saved"}
    ok,msg = save_records("automation_runs",[log])
    print("Automation log:",msg)
    if not ok: raise RuntimeError(msg)
    print({"batch":index+1,"of":total,"selected":len(chosen),"successful":successes,
           "failed":failures,"records_saved":saved})
    if not saved: raise RuntimeError("No historical records saved")

if __name__ == "__main__":
    main()
