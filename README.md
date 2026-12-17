# Ice Fishing Observer

A read-only result observer for Evolution Ice Fishing. It stores imported/fetched rounds, displays the wheel's theoretical probabilities, compares those odds with observed historical frequencies, and exports collected results as CSV.

## Important data-source requirement

The public GamblingCounting tracker page does not expose its live result data as a documented free JSON endpoint. GamblingCounting advertises a paid real-time API (minimum €150/month at the time this project was prepared). This project does **not** bypass access controls, scrape private endpoints, log into casino accounts, or place bets.

To enable automatic collection, configure an authorized JSON feed that you own or are permitted to use. The feed should return either a JSON array or an object containing one of these arrays: `results`, `rounds`, `data`, or `history`. Each record should contain an outcome/result/sector field and preferably a stable roundId/id and timestamp/time. Optional multiplier fields are supported.

## Run locally (PC)

1. Install Python 3.10 or newer.
2. Set the authorized feed URL:
   - Linux/macOS: `export ICE_FISHING_FEED_URL='https://your-authorized-feed/results.json'`
   - PowerShell: `$env:ICE_FISHING_FEED_URL='https://your-authorized-feed/results.json'`
3. Optional bearer token: set `ICE_FISHING_FEED_TOKEN` in your environment. Do not commit tokens.
4. Run: `python collector/collect.py`
5. Open `index.html` through a local web server, for example `python -m http.server 8000`, then visit `http://localhost:8000`.

The local collector polls every 15 seconds by default. Override with `ICE_FISHING_INTERVAL=10`. It writes `data/results.json`; the dashboard polls the feed every 15 seconds while open. The dashboard also stores results in browser IndexedDB and supports JSON import and CSV export.

## GitHub Pages + scheduled collection

1. In repository **Settings → Secrets and variables → Actions**, add:
   - `ICE_FISHING_FEED_URL` — authorized JSON endpoint.
   - `ICE_FISHING_FEED_TOKEN` — optional bearer token.
2. Enable GitHub Actions and grant workflow permission to write repository contents.
3. Enable GitHub Pages from the `main` branch, root folder.
4. The workflow runs every five minutes (GitHub scheduled workflow timing is approximate) and updates `data/results.json`. Open the Pages site; it refreshes the data while the page is open.

For near-real-time collection, run the local collector continuously on an always-on PC/server. GitHub scheduled workflows are not a 10-second live streaming service.

## Probability model

The displayed theoretical model uses the 53-segment wheel composition configured here: Leaf 1 = 23, Leaf 2 = 23, Lil Blues = 4, Big Oranges = 2, Huge Reds = 1. The resulting probabilities are 43.40%, 43.40%, 7.55%, 3.77%, and 1.89%.

Historical frequency is descriptive, not a reliable next-spin forecast. If spins are independent, previous results do not change the next outcome's odds. This tool does not recommend stakes, promise wins, or automate betting.

## Feed record example

```json
{
  "results": [
    {"roundId": "round-1001", "timestamp": "2026-12-17T10:00:00Z", "outcome": "Leaf 1", "multiplier": "2x"}
  ]
}
```
