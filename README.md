# FlowSync

A small event-driven integration monitor built with Python, FastAPI, SQLite and JavaScript. It simulates order, payment and inventory events, processes them in the background and tracks delivery outcomes in a dashboard.

## Dashboard

![FlowSync dashboard running locally with simulated transactions](docs/screenshots/dashboard.webp)

## Features

- REST API with input validation and interactive API docs
- Persistent SQLite queue and background worker
- Duplicate prevention using source and external event ID
- Automatic retries with exponential backoff (three attempts total)
- Failed-event replay and event history
- Payload normalization (USD, EUR, INR and GBP) and local delivery storage
- Live dashboard with status and source filters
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

The queue, event history, and local delivery sink share a database. A database transaction protects each processing operation. The API rejects invalid input and returns the existing event ID for repeated source/external-ID pairs. The frontend polls once per second.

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

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Optional Docker setup

With Docker Desktop running, execute `docker compose up --build`. Open the same local URL. Stop with `docker compose down`. The database persists in a named volume. Docker configuration is provided but was not executed in the development environment.

## Limitations

This is a local portfolio MVP, not a production integration service. The three sources and downstream failures are simulated. Deliveries are stored locally, not sent to real external systems. The SQLite queue is not RabbitMQ, and the dashboard uses polling, not WebSockets. There is no authentication or access control. Do not expose this demo publicly or submit sensitive data. A production version would need authentication, authorization, a separate durable broker, external connectors, secrets management, monitoring and load testing.
