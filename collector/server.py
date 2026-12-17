#!/usr/bin/env python3
"""Local dashboard + inbound webhook receiver for authorized GamblingCounting data."""
import json, os, threading
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DB_FILE = ROOT / "data" / "results.json"
HOST = os.environ.get("ICE_FISHING_HOST", "127.0.0.1")
PORT = int(os.environ.get("ICE_FISHING_PORT", "8000"))
WEBHOOK_TOKEN = os.environ.get("ICE_FISHING_WEBHOOK_TOKEN", "")

def read_db():
    if not DB_FILE.exists():
        return {"source": "waiting-for-gamblingcounting-webhook", "updated_at": None, "results": []}
    try:
        return json.loads(DB_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"source": "local-webhook", "updated_at": None, "results": []}

def unwrap(payload):
    """Accept a single round, a list, or common wrapper keys; preserve each raw record."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "results", "rounds", "history", "items", "payload"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
            if isinstance(value, dict) and any(k in value for k in ("outcome", "result", "segment", "roundId", "id")):
                return [value]
        if any(k in payload for k in ("outcome", "result", "segment", "roundId", "id")):
            return [payload]
    raise ValueError("Unrecognized webhook JSON shape. Ask GamblingCounting for its Ice Fishing POST payload schema.")

def normalize(row, index):
    if not isinstance(row, dict):
        row = {"raw_value": row}
    nested = row.get("data") if isinstance(row.get("data"), dict) else {}
    outcome = row.get("outcome") or row.get("result") or row.get("segment") or nested.get("segment") or ""
    if not outcome:
        return None
    rid = row.get("id") or row.get("roundId") or row.get("round_id") or row.get("gameId")
    timestamp = row.get("settledAt") or row.get("timestamp") or row.get("time") or row.get("createdAt") or row.get("date") or ""
    mult = nested.get("bonusResult", {}).get("multiplier") if isinstance(nested.get("bonusResult"), dict) else None
    mult = mult or nested.get("wheelMultiplier") or row.get("multiplier") or row.get("extraMultiplier") or ""
    key = str(rid or (str(timestamp) + "|" + str(outcome) + "|" + str(index)))
    return {"key": key, "roundId": str(rid or key[:16]), "time": str(timestamp), "outcome": str(outcome), "multiplier": mult, "raw": row}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlparse(self.path).path == "/api/results":
            self.send_json(200, read_db())
        else:
            if urlparse(self.path).path == "/":
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/webhook":
            return self.send_json(404, {"error": "Use POST /webhook"})
        supplied = self.headers.get("X-Webhook-Token", "")
        auth = self.headers.get("Authorization", "")
        if WEBHOOK_TOKEN and supplied != WEBHOOK_TOKEN and auth != "Bearer " + WEBHOOK_TOKEN:
            return self.send_json(401, {"error": "Invalid webhook token"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 5_000_000:
                return self.send_json(413, {"error": "Payload must be between 1 byte and 5 MB"})
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            incoming = [x for i, row in enumerate(unwrap(payload)) if (x := normalize(row, i))]
            if not incoming:
                return self.send_json(422, {"error": "No recognized round records in payload"})
            DB_FILE.parent.mkdir(parents=True, exist_ok=True)
            current = read_db()
            by_id = {str(x.get("key")): x for x in current.get("results", []) if x.get("key")}
            before = len(by_id)
            for item in incoming:
                by_id[item["key"]] = item
            results = list(by_id.values())[-10000:]
            doc = {"source": "GamblingCounting webhook (provider payload)", "updated_at": datetime.now(timezone.utc).isoformat(), "results": results}
            tmp = DB_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            tmp.replace(DB_FILE)
            return self.send_json(200, {"ok": True, "received": len(incoming), "new_or_updated": len(by_id)-before, "total": len(results)})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return self.send_json(400, {"error": str(exc)})

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)

if __name__ == "__main__":
    if HOST not in ("127.0.0.1", "localhost") and not WEBHOOK_TOKEN:
        raise SystemExit("Refusing public bind without ICE_FISHING_WEBHOOK_TOKEN.")
    print(f"Ice Fishing dashboard: http://{HOST}:{PORT}/")
    print(f"Webhook endpoint: http://{HOST}:{PORT}/webhook")
    print("Configure GamblingCounting to POST its Ice Fishing round payload to /webhook.")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
