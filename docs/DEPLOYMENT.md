# Deploy FlowSync on Render

This is an optional protected portfolio demo, not a production service. The API uses one shared key, has no user accounts or rate limiting, and all sources are simulated. Never submit real customer, financial or personal data. Do not publish the API key in the README, portfolio, screenshots, videos or Git history.

## Option A: Render web service (manual, recommended)

1. Push the Day 3 commit to the existing GitHub repository. Visit https://dashboard.render.com/ and sign in. Select **New > Web Service**, connect GitHub, and select `MananPatel161203/flowsync` (branch `main`). Grant only the required repository access.
2. Choose a unique service name, Docker runtime, and a region. Select the Free instance plan if available, and verify the pricing before deploying. Leave the root directory and Dockerfile path at their defaults (`Dockerfile` in the repository root). Keep one instance; do not scale horizontally with the local SQLite queue.
3. In environment variables, configure `FLOWSYNC_REQUIRE_KEY=true`, `FLOWSYNC_DB=/app/data/flowsync.db`, and `FLOWSYNC_API_KEY` with a strong random secret. Generate a key on your own computer with PowerShell: `$key = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'); $key` and paste into the Render environment settings. Do not put the value in source files. The app refuses to start with mandatory protection and no key. Render sets PORT automatically; the Dockerfile respects it.
4. Set health check path to `/health`, then deploy. Check logs and open the assigned HTTPS URL. Do not use plain HTTP. The dashboard shell, static assets, `/health` and API docs remain public; all `/api/*` routes require the key.
5. Before creating events, open the URL and verify that the dashboard indicates denied access; a request to `/api/stats` without a key must return 401. Enter your key in the dashboard to verify access, then run a demo, inspect and replay a failure. Confirm analytics and export. Keep the key private; only share it privately with a trusted reviewer if necessary, and rotate it afterward. A public demo video is safer than publishing credentials.

## Option B: Blueprint

The included `render.yaml` describes a free Docker web service with `/health`, mandatory authentication and a generated random API key. In Render choose **New > Blueprint**, connect the same repository, review the proposed resource and pricing, and deploy. Use the generated key from the service environment settings; do not publish it. Use either this option or Option A, not both.

## Data and availability limitations

Free Render web services may spin down and have an ephemeral filesystem: SQLite data can be lost on restart, redeploy or spin-down. Free plans cannot attach a persistent disk. For persistent data, a paid service with a disk mounted at `/app/data` is an option (review cost first). This is intentionally a single-instance application. It does not implement external connectors, distributed queues, user isolation, rate limits, or production-grade auth. Delete or suspend the demo when no longer needed. Docker build and actual Render deployment have not been executed in the development environment.

Official docs: https://render.com/docs/web-services · https://render.com/docs/docker · https://render.com/docs/free · https://render.com/docs/blueprint-spec · https://render.com/docs/disks

## Optional local Docker test

Start Docker Desktop, stop any existing port-8000 server, and run `docker compose up --build` in the repository. Open http://127.0.0.1:8000. The named volume retains data between `docker compose down` and restarts. Do not use `docker compose down -v` unless you intentionally want to delete the volume. To enable protection set the same two environment variables before Compose starts. Do not expose the unprotected local demo to the internet.
