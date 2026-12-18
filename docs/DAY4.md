# Day 4 — Final release

## Update without losing Git history

Stop the app and back up the original FlowSync folder if you have local changes. Extract the final release ZIP to a separate folder. Copy the contents of its flowsync folder into your existing GitHub checkout (the folder with app, tests and .git). Keep the existing .git, .venv and data directories. Confirm overwrite. The ZIP has no local database, credentials, virtual environment or .git history.

In VS Code open the existing FlowSync checkout. Run:

```powershell
git status
git remote -v
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/api_smoke.py
.\.venv\Scripts\python.exe scripts/benchmark.py --events 500
.\.venv\Scripts\python.exe scripts/benchmark.py --events 1000
```

Expected: 26 pytest passes and six API smoke groups. If mandatory protection variables were set in the terminal for a demo, remove them for the test run: Remove-Item Env:FLOWSYNC_REQUIRE_KEY,Env:FLOWSYNC_API_KEY -ErrorAction SilentlyContinue. Never share or commit real keys.

## Collect your own evidence

Start the app and verify the five pages. Run a batch, inspect and recover a failed event, test search and export, change theme and time range. Save an actual Overview screenshot in docs/screenshots/overview-v3.png; update README's screenshot path and caption to match. Record your actual benchmark results in docs/BENCHMARK.md without replacing the reference runs unless you identify the new environment. Do not include secrets or personal information.

Optional: run the browser automation instructions from DAY3.md, or record a manual screen demo. The cloud demo is optional; see DEPLOYMENT.md. Keep the service protected and the key private.

## Push

```powershell
git add README.md docs scripts/api_smoke.py
git diff --cached --stat
git diff --cached --check
git status
git commit -m "Finalize FlowSync documentation and validation"
git push origin main
```

Verify the new Actions run at https://github.com/MananPatel161203/flowsync/actions. Confirm your source and docs are public, no data or secrets are staged, and the README links work. Pin the repository on your GitHub profile.

The separate recruiter kit accompanies the ZIP outside the repository folder; use it when preparing your portfolio, resume and demonstration.
