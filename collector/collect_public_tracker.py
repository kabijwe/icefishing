#!/usr/bin/env python3
"""Collect visible public Ice Fishing round rows from LynxMetrics.
No login, private endpoints, browser cookies, or hidden network APIs are used.
"""
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

URL = "https://lynxmetrics.com/en/live/ice-fishing"
OUT = Path("data/results.json")
SOURCE = "LynxMetrics public live page"

class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.cell = ""
        self.row = []
        self.rows = []
    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.in_table = True
        elif self.in_table and tag == "tr":
            self.in_row, self.row = True, []
        elif self.in_table and self.in_row and tag in ("td", "th"):
            self.in_cell, self.cell = True, ""
    def handle_data(self, data):
        if self.in_table and self.in_row and self.in_cell:
            self.cell += data
    def handle_endtag(self, tag):
        if self.in_table and self.in_row and tag in ("td", "th") and self.in_cell:
            self.row.append(" ".join(self.cell.split()))
            self.in_cell = False
        elif self.in_table and tag == "tr" and self.in_row:
            if self.row:
                self.rows.append(self.row)
            self.in_row = False
        elif tag == "table" and self.in_table:
            self.in_table = False

def fetch_rows():
    req = Request(URL, headers={"User-Agent": "Mozilla/5.0 (compatible; IceFishingObserver/1.0)", "Accept": "text/html"})
    with urlopen(req, timeout=25) as response:
        html = response.read().decode("utf-8", "replace")
    parser = TableParser()
    parser.feed(html)
    today = datetime.now(timezone.utc).date().isoformat()
    found = []
    for cells in parser.rows:
        joined = " | ".join(cells)
        if not cells or not re.search(r"\b\d{1,2}:\d{2}:\d{2}\b", joined):
            continue
        if len(cells) < 3:
            continue
        tm = re.search(r"\b(\d{1,2}:\d{2}:\d{2})\b", cells[0])
        if not tm:
            continue
        result_text = cells[1] if len(cells) > 1 else ""
        low = result_text.lower()
        if "huge red" in low or re.search(r"\bhr\b", low):
            outcome = "Huge Reds"
        elif "big orange" in low or re.search(r"\bbo\b", low):
            outcome = "Big Oranges"
        elif "lil" in low and "blue" in low or re.search(r"\blb\b", low):
            outcome = "Lil Blues"
        elif "leaf 1" in low or re.search(r"\bl1\b", low):
            outcome = "Leaf 1"
        elif "leaf 2" in low or re.search(r"\bl2\b", low):
            outcome = "Leaf 2"
        else:
            continue
        mult = cells[2] if len(cells) > 2 else ""
        payout = cells[3] if len(cells) > 3 else ""
        stamp = f"{today}T{tm.group(1)}+00:00"
        key = f"{stamp}|{outcome}|{mult}|{payout}"
        found.append({
            "key": key, "roundId": key, "time": stamp, "outcome": outcome,
            "multiplier": mult, "payout": payout, "source": SOURCE,
            "raw": {"visible_cells": cells, "source_url": URL}
        })
    if not found:
        raise RuntimeError("No visible Ice Fishing round rows found in the public page HTML; existing history was left unchanged.")
    return found

def main():
    incoming = fetch_rows()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(OUT.read_text()) if OUT.exists() else {}
    old = existing.get("results", []) if isinstance(existing, dict) else []
    by_key = {r.get("key"): r for r in old if isinstance(r, dict) and r.get("key")}
    before = len(by_key)
    for row in incoming:
        by_key[row["key"]] = row
    results = sorted(by_key.values(), key=lambda r: r.get("time", ""))[-10000:]
    document = {
        "source": SOURCE,
        "source_url": URL,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "results": results
    }
    OUT.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    print(f"Public tracker rows parsed: {len(incoming)}; new records: {len(by_key)-before}; total stored: {len(results)}")

if __name__ == "__main__":
    main()
