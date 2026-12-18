# Day 3: Dashboard and deployment

## Upgrade the existing repository (Windows PowerShell)

Stop the running server with Ctrl+C. From the existing repository, run `git status --short` and `git pull --ff-only origin main` (only if the working tree is clean). Back up local modifications before copying. Extract FlowSync-Day3.zip to your OneDrive Desktop. Adjust these paths if needed:

```powershell
$src = "$HOME\OneDrive\Desktop\FlowSync-Day3\flowsync"
$dst = "$HOME\OneDrive\Desktop\FlowSync-GitHub-Ready\flowsync"
Test-Path "$src\app\main.py"
Test-Path "$dst\.git"
```

Both must return True. Copy without deleting your database, virtual environment or Git history:

```powershell
robocopy $src $dst /E /XD .git .venv data __pycache__ .pytest_cache /XF *.db *.db-* *.sqlite* .env .env.*
Set-Location $dst
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Robocopy exit codes 0–7 are nonfatal; 8+ means stop and investigate. Expected test count: 26. Open http://127.0.0.1:8000 and refresh with Ctrl+F5. Do not run git init or recreate the repo.

## Manual browser checks

1. Overview: run a demo batch. Each batch produces 12 events, including one persistent simulated failure and two temporary failures. Existing database counts are cumulative.
2. Transactions: filter failed events, inspect the history and replay. Verify they eventually succeed. Test search, pagination (requires >50 matching rows) and export CSV.
3. New transaction: generate a reference, choose GBP and normal delivery, and submit. Submit again with the same source/reference; duplicate should be true. Try transient and permanent modes with fresh references. Inspect results.
4. Analytics: choose 24h, 7d, 30d, click/focus bars and toggle the outcome breakdown. Buckets are UTC arrival cohorts, current status, not historical completion counts. Last bucket is partial; average latency excludes unsuccessful events.
5. System health: verify database, worker and key status. Source statistics are simulated, not real uptime checks.
6. Toggle light mode, reload, and check responsive layout. Theme persists; key does not. Re-enter key after reload if protected.
7. Test protection by setting `$env:FLOWSYNC_API_KEY = [guid]::NewGuid().ToString('N')` and `$env:FLOWSYNC_REQUIRE_KEY = 'true'` before starting the server in the same terminal. Missing/wrong key must be denied; correct key must work. Never screenshot or commit the key. To restore local demo mode, stop the server, remove both environment variables (`Remove-Item Env:FLOWSYNC_API_KEY,Env:FLOWSYNC_REQUIRE_KEY -ErrorAction SilentlyContinue`) and restart.

## Optional browser automation

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/browser_smoke.py --screenshots docs/screenshots
```

This uses a temporary database/server and checks protected access, demo processing, recovery, form, duplicate prevention, search/export, charts, navigation, theme and mobile width. A browser installation is required. The development environment blocked Chromium navigation (ERR_BLOCKED_BY_ADMINISTRATOR), so these checks remain unverified until run locally. Use the manual checklist if installation is unavailable. The script uses only disposable simulated data. Do not commit private screenshots.

## GitHub update

```powershell
git remote -v
git status --short
git add app tests scripts docs README.md Dockerfile compose.yaml render.yaml
git diff --cached --stat
git diff --cached --check
git commit -m "Build multipage operations dashboard and deployment configuration"
git push origin main
```

Check https://github.com/MananPatel161203/flowsync/actions. Keep using the same repository. Capture your own screenshots after manual verification and update the README on Day 4.

## Cloud deployment

See [DEPLOYMENT.md](DEPLOYMENT.md). Deploy only with mandatory API key protection and simulated data. Cloud deployment is optional; a local demonstration video is a valid alternative.
