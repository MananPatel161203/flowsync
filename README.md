# FlowSync

[![Tests](https://github.com/MananPatel161203/flowsync/actions/workflows/tests.yml/badge.svg)](https://github.com/MananPatel161203/flowsync/actions/workflows/tests.yml)

FlowSync is an event-driven integration monitoring application for simulated order, payment and inventory systems. It accepts transactions through a REST API, processes them in a persistent queue, and makes failures visible and recoverable through a web dashboard.

**Stack:** Python · FastAPI · SQLite · JavaScript · Pytest · Docker · GitHub Actions

## Features

- Validated single and bulk ingestion (up to 100 events per batch)
- Persistent event queue, duplicate prevention and normalized local deliveries
- Automatic retries, failure history and manual replay
- Five-page dashboard with live metrics, transaction search, pagination and CSV export
- Interactive analytics, dark/light mode, transaction submission and runtime health
- Optional API-key protection; mandatory-key mode for protected deployment

## Dashboard

The original local demonstration is shown below. The current interface has five pages, navigation, analytics and a transaction form.

![Original FlowSync dashboard](docs/screenshots/dashboard.webp)

## Quick start

Python 3.12 or 3.13 is recommended. In Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS or Linux, use `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`.

Open [the dashboard](http://127.0.0.1:8000) or [API docs](http://127.0.0.1:8000/docs).

Click **Run demo batch**. A fresh batch queues 12 events: nine ordinary deliveries, two temporary failures that retry successfully, and one simulated permanent failure. After processing, inspect and replay the failed event to recover it. Counts accumulate across runs.

## Architecture

```mermaid
flowchart LR
    A[Simulated source systems] --> B[FastAPI validation]
    B --> C[(SQLite event queue)]
    C --> D[Background worker]
    D -->|Success| E[(Normalized deliveries)]
    D -->|Retry scheduled| C
    D -->|Attempt limit| F[Failed event]
    F -->|Operator replay| C
    C --> G[Dashboard API]
    E --> G
    G --> H[Web dashboard]
```

Events, deliveries and history share the same database. Transactional updates protect the queue and a unique source/reference constraint supports idempotency. The UI polls the active page once per second. See [architecture and design decisions](docs/ARCHITECTURE.md).

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Basic database connectivity |
| POST | `/api/events` | Submit one event |
| POST | `/api/events/bulk` | Submit a batch |
| GET | `/api/events` | Filter, search, paginate |
| GET | `/api/events/{eid}` | Inspect an event |
| POST | `/api/events/{eid}/replay` | Recover a failed event |
| GET | `/api/events/export.csv` | Export matching metadata |
| GET | `/api/stats` | Current outcomes and latency |
| GET | `/api/analytics?window=7d` | UTC arrival-cohort analytics |
| GET | `/api/system` | Runtime health |
| POST | `/api/demo` | Generate simulated events |

Use the New transaction page or submit this JSON to `POST /api/events`:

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

A new event returns HTTP 202; a repeated source/reference returns HTTP 200 with the existing ID. See [API behavior](docs/ARCHITECTURE.md#api-behavior).

## Tests and benchmark

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/api_smoke.py
.\.venv\Scripts\python.exe scripts/benchmark.py --events 500
.\.venv\Scripts\python.exe scripts/benchmark.py --events 1000
```

The Day 3 release passed 26 backend tests. A separate API smoke check is provided for final validation. Benchmarks use temporary SQLite databases rather than HTTP load; see [measured results and methodology](docs/BENCHMARK.md). Results vary by machine. The smoke check and benchmark do not alter the dashboard database.

## Deployment

For a local Docker run, start Docker Desktop and run `docker compose up --build`.

Optional cloud instructions are in [DEPLOYMENT.md](docs/DEPLOYMENT.md). Set a strong `FLOWSYNC_API_KEY` and `FLOWSYNC_REQUIRE_KEY=true` for any protected remote demo. Keep credentials private. Without a configured key, local demo mode leaves API access open. Docker and cloud execution have not been verified in this release.

## Scope

This is a portfolio MVP using simulated systems and a local delivery sink. SQLite runs on a single instance; polling is not streaming, and shared-key authentication is not individual user management. It does not implement real payment processing, external connectors or production-grade security. Free cloud hosting may lose its local database. Use simulated data only.

## Documentation

- [Architecture and design decisions](docs/ARCHITECTURE.md)
- [Performance results](docs/BENCHMARK.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Day 2 implementation notes](docs/DAY2.md)
- [Day 3 implementation notes](docs/DAY3.md)
- [Final release verification](docs/VERIFICATION.md)
- [Day 4 final release steps](docs/DAY4.md)
