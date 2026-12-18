# Final release verification

Day 4 is a documentation and validation release. It preserves the Day 3 application code and 26-test suite, and adds an isolated API smoke check.

| Check | Status |
|---|---|
| Day 3 backend regression suite | Previously passed 26/26 when packaging Day 3 |
| Day 4 full pytest rerun | Not completed; pytest is not available in the current environment and installation was unavailable |
| Day 4 API smoke check | Passed six scenario groups using the available FastAPI 0.141.1, Pydantic 2.13.4 and httpx 0.28.1 |
| JavaScript syntax | Passed node --check |
| Direct SQLite benchmark | 500 and 1,000 normal events fully delivered in separate runs |
| Browser test | Attempted; unavailable Chromium executable prevented execution |
| Docker and Render | Configured, not deployed or tested in this environment |
| Final GitHub Actions | Confirm after pushing this release |

Run the pinned dependency installation and pytest locally before pushing. The API smoke test verifies protected routes, frontend route responses, demo processing and replay, bulk/duplicate/invalid requests, search/pagination/CSV, analytics and worker health. It uses a temporary database and a disposable key. It does not exercise browser interaction.

For the final screenshot, use the current Overview page with only synthetic events. Save to docs/screenshots/overview-v3.png and replace the original screenshot reference in README.md only after confirming the image exists.
