# FlowSync

[![Tests](https://github.com/MananPatel161203/flowsync/actions/workflows/tests.yml/badge.svg)](https://github.com/MananPatel161203/flowsync/actions/workflows/tests.yml)

A small event-driven integration monitor built with Python, FastAPI, SQLite and JavaScript. It simulates order, payment and inventory events, processes them in the background and tracks delivery outcomes in a dashboard.

## Dashboard

Original local dashboard (Day 1). Version 3 adds a five-page workspace; see the Day 3 guide for capturing updated screenshots:

![FlowSync dashboard running locally with simulated transactions](docs/screenshots/dashboard.webp)

## Features

- REST API with input validation and interactive API docs
- Persistent SQLite queue and background worker
- Duplicate prevention using source and external event ID
- Automatic retries with exponential backoff (three attempts total)
- Failed-event replay and event history
- Payload normalization (USD, EUR, INR and GBP) and local delivery storage
- Live dashboard with status and source filters
- Optional API-key protection for all transaction and dashboard API routes
- Atomic bulk submission of up to 100 events with duplicate detection
- Literal reference/ID search and offset pagination
- Filtered CSV export (up to 5,000 rows per request) with spreadsheet formula escaping
- Five-page responsive workspace, persistent light/dark theme, validated transaction form
- Interactive UTC analytics and runtime health metrics
- Automated tests and a GitHub Actions workflow

## Run locally

Use Python 3.12 or 3.13. From the project folder on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

Open http://127.0.0.1:8000 and click **Run demo batch**. The 12 simulated events include nine normal deliveries, two temporary failures that recover, and one permanent failure. After about four seconds, expect 11 successful deliveries and one failed event. Replay the failed event to simulate a restored downstream service. The expected final result is 12 successful deliveries.

API docs: http://127.0.0.1:8000/docs

## Architecture

```mermaid
flowchart TD
    A[Simulated source systems] --> B[FastAPI validation]
    B --> C[(SQLite event queue)]
    C --> D[Background worker]
    D -->|Success| E[(Normalized local deliveries)]
    D -->|Temporary failure| C
    D -->|Retry limit reached| F[Failed event state]
    F -->|Manual replay| C
    C --> G[Dashboard API]
    E --> G
    G --> H[Browser dashboard]
```

The queue, event history, and local delivery sink share a database. A database transaction protects each processing operation. The API rejects invalid input and returns the existing event ID for repeated source/external-ID pairs. The frontend polls the active page once per second; navigation uses browser history.

## API example

In `/docs`, open `POST /api/events`, select **Try it out**, and use:

```json
{
  "source": "orders",
  "external_id": "ORDER-001",
  "payload": {
    "customer": "Demo Customer",
    "amount_cents": 2599,
    "currency": "usd"
  },
  "mode": "transient"
}
```

Submit the same request again to check duplicate prevention. Inspect the event in the dashboard to view its normalized payload and retry history.

## Day 2 API additions

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/events/bulk` | Submit 1–100 validated events in one transaction |
| GET | `/api/events?search=ORDER&limit=20&offset=0` | Search reference or event ID and paginate |
| GET | `/api/events/export.csv?status=success` | Export filtered transaction metadata |

The CSV excludes input payloads. `X-Export-Count` and `X-Export-Truncated` report the number of rows and whether more are available. Use `offset` or narrower filters for additional results. Search treats `%` and `_` literally. Offset pagination is not a stable snapshot while new events arrive.

Bulk requests use an `events` array containing the same objects accepted by the single-event endpoint. Invalid input rejects the entire batch. A valid batch returns HTTP 202 with received, accepted and duplicate counts; acceptance is not confirmation of delivery.

## Optional API key

Local demo mode is unchanged when no key is configured. To enable protection, stop the server and run in PowerShell:

```powershell
$env:FLOWSYNC_API_KEY = [guid]::NewGuid().ToString('N')
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In the same terminal before launching, you can view the generated key with `$env:FLOWSYNC_API_KEY`. Enter it in the dashboard's API key field and click **Apply key**, or use **Authorize** in Swagger. The dashboard keeps the key in page memory, not browser storage. Missing and incorrect keys return HTTP 401. `/`, `/health`, static files and API documentation remain public. Never commit or share the key. To disable protection locally, stop the server, run `Remove-Item Env:FLOWSYNC_API_KEY -ErrorAction SilentlyContinue`, and restart.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Benchmark

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --events 500
```

The benchmark uses a temporary database and direct Store calls, not HTTP. One development-environment run delivered 500/500 normal events in 2.498 seconds of processing (200.1 events/s), excluding enqueue time (2.419 seconds). Results are environment-dependent; rerun locally. The script does not modify your dashboard database.

See [Day 2 guide](docs/DAY2.md) and [Day 3 guide](docs/DAY3.md) for upgrade and manual checks.

## Version 3

| Page | Purpose |
|---|---|
| `/` | Overview, demo batch, recent events |
| `/transactions` | Search, filter, paginate, export and replay |
| `/analytics` | Actual event counts and average latency in UTC buckets |
| `/submit` | Validated transaction form |
| `/system` | Database, worker, uptime and API protection status |

New protected APIs: `GET /api/analytics?window=24h` (also `7d` and `30d`) and `GET /api/system`. Analytics group by arrival bucket and current outcome; the latest bucket is partial. Latency is measured only for successful events. Runtime health is local, not external service uptime. API key is held in page memory across navigation and cleared on reload. Only the selected theme is stored in browser storage.

See [deployment guide](docs/DEPLOYMENT.md) for optional Render deployment, mandatory key configuration and free-plan storage limitations. `FLOWSYNC_REQUIRE_KEY=true` makes the application refuse startup when no key is configured.

## Optional Docker setup

With Docker Desktop running, execute `docker compose up --build`. Open the same local URL. Stop with `docker compose down`. The database persists in a named volume. Docker configuration is provided but was not executed in the development environment.

## Limitations

This is a local portfolio MVP, not a production integration service. The three sources and downstream failures are simulated. Deliveries are stored locally, not sent to real external systems. The SQLite queue is not RabbitMQ, and the dashboard uses polling, not WebSockets. API-key protection is optional and uses one shared key; there are no user accounts, roles, rate limits or TLS termination. Do not expose an unprotected demo publicly or submit sensitive data. A protected cloud demo is optional; share credentials only privately and rotate them. A production version would need stronger authentication and authorization, TLS, a separate durable broker, external connectors, secrets management, monitoring and load testing. Version 3: 26 backend tests passed and JavaScript syntax was checked. Browser automation was attempted but blocked by the development environment; Docker and cloud deployment remain unverified.
