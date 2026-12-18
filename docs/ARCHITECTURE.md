# FlowSync architecture

## System boundaries

FlowSync simulates integration events arriving from order management, payments and inventory. The destination is a normalized local SQLite record, not a third-party service. The app has a browser UI, one FastAPI service and one background worker running within the service.

```mermaid
sequenceDiagram
    participant C as Client or dashboard
    participant A as FastAPI
    participant DB as SQLite
    participant W as Worker
    C->>A: Submit event (source, reference, payload)
    A->>A: Validate body and optional API key
    A->>DB: Begin transaction, check unique reference
    alt Existing source/reference
        DB-->>A: Existing event
        A-->>C: 200 duplicate true
    else New event
        DB-->>A: Commit queued event and history
        A-->>C: 202 accepted
    end
    W->>DB: Select eligible queued or retrying event
    alt Delivery succeeds
        W->>DB: Save normalized delivery, success and history atomically
    else Simulated downstream error
        W->>DB: Record attempt, schedule retry or mark failed
    end
    C->>A: Poll status and inspect history
    A->>DB: Read current records
    A-->>C: Event and delivery state
```

## Data model

| Table | Contents |
|---|---|
| events | ID, source, external ID, JSON payload, mode, status, attempts, timing and error |
| deliveries | One normalized payload and timestamp per delivered event |
| history | Append-only application history of queued, retrying, failed and success transitions |

The unique source/external ID constraint prevents duplicate accepted events; the delivery table's primary key prevents duplicate local deliveries. SQLite uses WAL and write transactions. There is no claim of exactly-once delivery to external services. Reusing an ID with changed payload returns the original event rather than updating it.

## Failure handling

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> success: Delivery succeeds
    queued --> retrying: Failure on first attempt
    retrying --> retrying: Failure, attempt limit not reached
    retrying --> success: Retry succeeds
    retrying --> failed: Third failed attempt
    failed --> queued: Manual replay
    success --> [*]
```

There are up to three attempts. Retry scheduling uses exponential backoff (one and two seconds after the first and second failures, plus worker scheduling time). A permanent simulated failure stays failed until replay; replay resets the attempt count and switches the simulation to normal mode. The history remains available.

## API behavior

- Single ingestion returns 202 for a new event, 200 for a duplicate and 422 for invalid input.
- Bulk ingestion validates the whole batch before writing up to 100 events in one database transaction. Valid batches return received, accepted and duplicate counts.
- Search uses bound SQL parameters, escaping literal LIKE wildcards; offset pagination is not a stable snapshot under concurrent writes.
- Export returns up to 5,000 matching metadata rows per request, with count and truncation headers. It excludes original payloads and prefixes potentially dangerous spreadsheet formulas with an apostrophe.
- Authentication is optional for localhost. If configured, all /api routes require the X-API-Key header. Mandatory-key mode refuses startup if no key is configured. Web UI, static files, docs and health remain reachable without a key.
- Analytics group current outcomes by original UTC arrival buckets (24 hourly, seven daily, or 30 daily buckets). The last bucket is partial. Average latency includes successful events only and measures submission-to-completion time.

## Tradeoffs and extensions

| Current design | Reason | Production extension |
|---|---|---|
| SQLite, single instance | Easy to run and durable locally | PostgreSQL, durable broker and distributed workers |
| Simulated events | Safe, reproducible demo | Real connectors, webhooks and downstream idempotency |
| 1-second polling | Simple dashboard behavior | SSE or WebSockets if needed |
| Shared API key | Small protected demo | User accounts, role permissions, rate limits and TLS |
| Local benchmarks | Repeatable queue experiment | HTTP load tests, latency percentiles and concurrent users |

## Code map

- app/main.py: REST endpoints, models, worker lifecycle and authentication
- app/store.py: queue, transactions, retry scheduling, normalized delivery and analytics
- app/static/: five browser views, data fetching, charts and theme
- tests/: regression tests
- scripts/: direct storage benchmark plus API and browser smoke checks
