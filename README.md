# Ice Fishing Observer

A read-only Ice Fishing round collector and analysis dashboard. It stores round IDs, settlement timestamps, outcomes, multipliers and raw payloads; shows theoretical odds and observed frequencies; and exports CSV.

## Automatic public live-results collection\n\nThe dashboard now uses the public LynxMetrics Ice Fishing page as a separately labelled secondary source: https://lynxmetrics.com/en/live/ice-fishing. GitHub Actions runs `collector/collect_public_tracker.py` on a 5-minute schedule, parses only visible public round rows from the page HTML, and commits new records to `data/results.json`. The browser dashboard rereads that file every 15 seconds. This is periodic collection, not second-by-second streaming; GitHub scheduled jobs can be delayed, and a change to the public page markup may pause collection. The collector does not sign in, inspect hidden endpoints, or use private APIs.\n\nThe original GamblingCounting feed is not connected. Its records must remain separate unless an authorized feed is configured and identified.\n\n## Connect GamblingCounting (intended source)

GamblingCounting's public Ice Fishing tracker page displays recent rounds and waiting-history statistics, but its page content does not expose a documented public JSON endpoint. GamblingCounting separately advertises a live-data API that sends real-time data to your server by HTTP POST; its published minimum price is €150/month. Contact GamblingCounting and request Ice Fishing round data plus the exact POST payload schema and delivery/authentication options: https://gamblingcounting.com/api

This repository includes an inbound receiver at `POST /webhook`. It accepts JSON round payloads in common wrapper shapes and stores normalized results in `data/results.json`. The exact payload schema must be confirmed with GamblingCounting; do not assume the integration is active until a test POST is received.

## Run dashboard and webhook receiver

1. Install Python 3.10+ (no third-party packages required).
2. On your PC, run:
   ```bash
   cd icefishing
   python collector/server.py
   ```
3. Open `http://127.0.0.1:8000`. The dashboard reads `/api/results` and refreshes every 15 seconds.
4. For a remote GamblingCounting POST, deploy this receiver on a public HTTPS server/domain. Set a strong webhook token if GamblingCounting supports a custom header:
   ```bash
   export ICE_FISHING_HOST=0.0.0.0
   export ICE_FISHING_PORT=8000
   export ICE_FISHING_WEBHOOK_TOKEN='use-a-long-random-secret'
   python collector/server.py
   ```
   Put it behind HTTPS using a reverse proxy. Do not expose the receiver publicly without authentication/rate limiting. If GamblingCounting cannot send a custom header, use a secret webhook URL or reverse-proxy authentication agreed with the provider.
5. Give GamblingCounting your HTTPS endpoint `https://YOUR-DOMAIN/webhook` and configure its Ice Fishing POST integration. Confirm the actual JSON schema with a test event.

The receiver preserves raw records, de-duplicates by round ID, and keeps the latest 10,000 records. The dashboard stores a browser-side copy in IndexedDB.

## Optional outbound JSON feed collector

If you have another authorized JSON endpoint, set `ICE_FISHING_FEED_URL` and optionally `ICE_FISHING_FEED_TOKEN`, then run `python collector/collect.py`. This is separate from the GamblingCounting webhook integration.

## GitHub Pages

GitHub Pages can host the static dashboard, but it cannot receive inbound POST webhooks or run a persistent Python server. Host `collector/server.py` on an always-on PC/VPS with HTTPS; then set the dashboard data source to your server's public `/api/results` URL (the server must allow browser CORS if the dashboard is on a different domain), or host the dashboard from the same server.

## Probability and prediction limitations

The wheel model currently uses the 53-segment configuration: Leaf 1 = 23, Leaf 2 = 23, Lil Blues = 4, Big Oranges = 2, Huge Reds = 1. The corresponding theoretical probabilities are 43.40%, 43.40%, 7.55%, 3.77%, and 1.89%.

The dashboard compares historical frequencies with theoretical odds. These are descriptive statistics, not a reliable way to predict the next independent spin. It does not promise a winning bet, recommend stakes, or automate wagering.


## Inspect the free public tracker (no API key)

The public tracker is client-rendered and the web-readable page view currently exposes the tracker sections but not the actual round rows. To avoid guessing a hidden endpoint or scraping protected data, first inspect only the page's rendered public DOM:

1. Install Python 3.10+ and Playwright:
   ```bash
   python -m pip install playwright
   python -m playwright install chromium
   ```
2. Run from the repository root:
   ```bash
   python collector/discover_public_tracker.py
   ```
3. The script writes `data/public_tracker_inspection.json` with visible page text, public HTML table rows, and likely result elements. It does not sign in, inspect network traffic, or call undocumented APIs.

Once the actual public row markup is confirmed, a DOM-only reader can be added with stable selectors and a visible-page polling interval. If the tracker does not expose round rows in its public DOM, the free page alone is not a usable automated source; use manual JSON import or request the provider's authorized feed. The public LynxMetrics page collector is configured; verify its first successful GitHub Actions run before treating the stored results as populated. The GamblingCounting feed remains unconnected.
