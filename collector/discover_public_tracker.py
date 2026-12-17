#!/usr/bin/env python3
"""Inspect the publicly rendered GamblingCounting tracker DOM.

This diagnostic visits only the public page, does not log in, inspect network
requests, call private APIs, or bypass access controls. It saves visible text,
HTML table summaries, and likely result-row elements so a parser can be built
against the page's actual public markup.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://gamblingcounting.com/ice-fishing"
OUT = Path("data/public_tracker_inspection.json")

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(12000)  # allow client-rendered public widgets to settle
        report = page.evaluate("""() => {
          const visible = el => {
            const s = getComputedStyle(el), r = el.getBoundingClientRect();
            return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
          };
          const tables = [...document.querySelectorAll('table')].filter(visible).map((t, i) => ({
            index: i, text: (t.innerText || '').slice(0, 12000),
            headers: [...t.querySelectorAll('thead th')].map(x => x.innerText.trim()),
            rows: [...t.querySelectorAll('tr')].slice(0, 30).map(tr =>
              [...tr.querySelectorAll('th,td')].map(td => td.innerText.trim()))
          }));
          const candidates = [...document.querySelectorAll('tr,[role=row],li,article')].filter(visible)
            .map(el => ({tag:el.tagName, role:el.getAttribute('role'), cls:String(el.className||'').slice(0,240),
              text:(el.innerText||'').trim().slice(0,1000)}))
            .filter(x => /leaf|huge|orange|blue|round|snowball|multiplier/i.test(x.text))
            .slice(0,150);
          const images = [...document.images].filter(visible).map(x => ({alt:x.alt,src:x.currentSrc||x.src})).slice(0,100);
          return {url:location.href,title:document.title, capturedAt:new Date().toISOString(),
            visibleText:(document.body.innerText||'').slice(0,30000),tables,candidates,images};
        }""")
        browser.close()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved public-page inspection to {OUT}")
    print(f"Visible text: {len(report['visibleText'])} chars; tables: {len(report['tables'])}; candidate elements: {len(report['candidates'])}")
    print("Review the JSON and share it (remove any personal data; this script does not sign in).")

if __name__ == "__main__":
    main()
