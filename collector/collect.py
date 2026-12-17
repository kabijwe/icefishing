#!/usr/bin/env python3
"""Authorized Ice Fishing JSON feed collector.
Set ICE_FISHING_FEED_URL to a feed you are licensed/authorized to access.
The feed must return JSON containing an array or results/rounds/data/history array.
"""
import json, os, time, hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

URL = os.environ.get("ICE_FISHING_FEED_URL", "").strip()
TOKEN = os.environ.get("ICE_FISHING_FEED_TOKEN", "").strip()
OUT = Path(os.environ.get("ICE_FISHING_OUTPUT", "data/results.json"))
INTERVAL = max(5, int(os.environ.get("ICE_FISHING_INTERVAL", "15")))

def fetch():
    if not URL:
        raise RuntimeError("ICE_FISHING_FEED_URL is not configured.")
    headers = {"Accept": "application/json", "User-Agent": "IceFishingObserver/1.0"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = Request(URL, headers=headers)
    with urlopen(req, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = next((payload[k] for k in ("results", "rounds", "data", "history") if isinstance(payload.get(k), list)), None)
    else:
        rows = None
    if not isinstance(rows, list):
        raise ValueError("Feed must be a JSON array or contain results/rounds/data/history array.")
    return rows

def normalize(row):
    if not isinstance(row, dict):
        row = {"outcome": str(row)}
    outcome = str(row.get("outcome") or row.get("result") or row.get("sector") or row.get("name") or "").strip()
    if not outcome:
        return None
    rid = str(row.get("roundId") or row.get("round_id") or row.get("id") or row.get("gameId") or "")
    ts = str(row.get("timestamp") or row.get("time") or row.get("createdAt") or row.get("date") or "")
    mult = row.get("multiplier", row.get("extraMultiplier", row.get("extra_multiplier", "")))
    key = rid or hashlib.sha256((ts + "|" + outcome + "|" + json.dumps(row, sort_keys=True)).encode()).hexdigest()
    return {"key": key, "roundId": rid or key[:12], "time": ts, "outcome": outcome, "multiplier": mult, "raw": row}

def collect_once():
    incoming = [x for x in (normalize(r) for r in fetch()) if x]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(OUT.read_text()) if OUT.exists() else {"results": []}
    old = existing.get("results", []) if isinstance(existing, dict) else []
    by_key = {x["key"]: x for x in old if isinstance(x, dict) and x.get("key")}
    before = len(by_key)
    for item in incoming:
        by_key[item["key"]] = item
    results = list(by_key.values())[-10000:]
    document = {"source": "configured-authorized-feed", "updated_at": datetime.now(timezone.utc).isoformat(), "results": results}
    OUT.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    print(f"Fetched {len(incoming)} records; {len(results)-before} new/updated; stored {len(results)} total.")

if __name__ == "__main__":
    if os.environ.get("ICE_FISHING_ONCE") == "1":
        collect_once()
    else:
        while True:
            try:
                collect_once()
            except Exception as exc:
                print(f"Collector error: {exc}", flush=True)
            time.sleep(INTERVAL)
