# Day 2 — Advanced backend

## Upgrade an existing checkout (Windows)

Stop the running server with Ctrl+C. Extract the ZIP in a separate directory. Keep the existing Git checkout, its `.git` folder, `.venv` and `data` directory. From the existing checkout in VS Code PowerShell, run `git status --short` and confirm the working tree is clean (commit or back up any personal changes before copying). The new files replace their Day 1 counterparts, so review the diff if you made your own changes.

Copy all files and subfolders from the extracted `flowsync` into the existing checkout (including `.github` and dotfiles). Do not delete the destination or copy a new `.git` directory. The ZIP contains no `.git`, `.venv`, or database files. Example if both extraction directories are on your OneDrive Desktop:

```powershell
$src = "$HOME\OneDrive\Desktop\FlowSync-Day2\flowsync"
$dst = "$HOME\OneDrive\Desktop\FlowSync-GitHub-Ready\flowsync"
Test-Path "$src\app\main.py"
Test-Path "$dst\.git"
```

Both checks must print True. Adjust the paths otherwise. Then:

```powershell
robocopy $src $dst /E /XD .git .venv data __pycache__ .pytest_cache /XF *.db *.db-* .env
if ($LASTEXITCODE -ge 8) { throw 'Copy failed; inspect robocopy output' }
Set-Location $dst
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Expected: 17 passed (dependency warnings may appear). No schema migration required. Existing data remains in place. The original CI workflow is retained; its runtime warnings are not addressed in this release.

## Manual tests (no Swagger JSON pasting required)

Start the server in a terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second PowerShell terminal, run the following in local demo mode. If key protection is enabled, add `-Headers @{ 'X-API-Key' = '<your local key>' }` to each Invoke-RestMethod/Invoke-WebRequest command. Do not put the actual key in screenshots or commits.

```powershell
$base = 'http://127.0.0.1:8000'
$prefix = 'DAY2-' + [guid]::NewGuid().ToString('N').Substring(0,8)
$events = @(1..3 | ForEach-Object {
    @{source='orders'; external_id="$prefix-$_"; payload=@{customer='Demo'; amount_cents=1500; currency='usd'}}
})
$body = @{events=$events} | ConvertTo-Json -Depth 6
Invoke-RestMethod "$base/api/events/bulk" -Method Post -ContentType 'application/json' -Body $body
Invoke-RestMethod "$base/api/events/bulk" -Method Post -ContentType 'application/json' -Body $body
Invoke-RestMethod "$base/api/events?search=$prefix&limit=2&offset=0" | ConvertTo-Json -Depth 6
```

Expect accepted=3 on the first request and duplicates=3 on the second. Search returns two of three matching records due to the limit. Open the dashboard, search the prefix and export CSV. Inspect the downloaded CSV, test filters and take a screenshot. The dashboard shows the latest 100 matching events; pagination is available through the API.

## Authentication check

Stop the server. Generate a temporary key in the server terminal:

```powershell
$env:FLOWSYNC_API_KEY = [guid]::NewGuid().ToString('N')
$env:FLOWSYNC_API_KEY
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open the dashboard. Without a key it should report 401/key required. Enter the generated key and click Apply key. The dashboard should reconnect. In Swagger, click Authorize and enter the same key. Refreshing the dashboard clears the in-memory key. Do not screenshot the key itself. To return to local demo mode, stop the server and use `Remove-Item Env:FLOWSYNC_API_KEY -ErrorAction SilentlyContinue`, then restart.

## Benchmark and commit

```powershell
.\.venv\Scripts\python.exe scripts/benchmark.py --events 500
 git status --short
 git diff --stat
```

Save your actual benchmark output in `docs/` if desired (no keys or personal paths). Check `git remote -v`, then stage and review the changes before committing:

```powershell
git add app tests docs README.md
git diff --cached --stat
git commit -m "Add API key security, bulk ingestion, search and CSV export"
git push origin main
```

Check the Actions tab for the new run. The Day 2 release passed 17 tests locally; the GitHub run is only confirmed after pushing. Never force push or initialize a replacement repository for this update.
