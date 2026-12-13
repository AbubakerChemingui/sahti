# 9. Browser tests and a linter in CI

- **Status:** Accepted
- **Date:** 2026-12-13

## Context

The Python tests drive the API, not the web client. Several client behaviours matter for safety or privacy and were checked only by hand, with Playwright scripts that were never committed:
- the `Idempotency-Key` on answers, confirmations and undo, and the retries after 1, 2 and 4 s (§14.3, ADR 0006);
- the disclaimer gate in French and Arabic (FR-05, ADR 0007);
- token renewal and logout (SEC-01);
- the bodies the profile form sends to the strict schemas (SEC-08).

A change to `backend/web/app.js` could break any of these without a test failing.

There was also no linter: `CLAUDE.md` listed ruff as planned.

## Decision

1. **The browser tests live in `e2e/`, written with Playwright Test (Node.js).**
   - The repo's other browser scripts already use Node.js and Playwright (`scripts/perf/leak_check.js`, `scripts/print_review_note.js`).
   - `@playwright/test` is pinned to an exact version in `e2e/package.json` and `package-lock.json`, so CI installs what was tested.
   - Playwright starts the app itself (`e2e/serve.py`) on a database that each run starts empty. Each test makes its own account.
   - The tests run one at a time, against one server. They wait for replies and elements, not for fixed times, and are not retried: a flaky test is fixed.
2. **CI runs them in a job of its own, `browser`,** alongside the Python job. A browser failure is then told apart from a Python one, and the report of a failed run is kept for 7 days.
3. **ruff lints the Python code (`ruff check .`), as a step of the Python job.**
   - The rules are named in `ruff.toml`: pyflakes (`F`) and the pycodestyle errors that are not about layout (`E4`, `E7`, `E9`).
   - ruff's own defaults are not used, because they change between versions; the version is pinned in `requirements-dev.txt`.
   - Formatting is not checked.
   - The course's lab exercises in `docs/` are left out.
4. **Not chosen:**
   - Browser tests in Python (pytest-playwright). They would need a second Playwright install next to the Node.js one the repo already uses. On machines without a browser, the main `pytest` run would also have to skip them.
   - A broader rule set (bugbear, import order, modern syntax). It can be added later, one rule family at a time, each with its own clean-up.

## Consequences

- A change to the web client that drops a key, a retry, the disclaimer gate or the logout call fails CI. This was checked by breaking each one on purpose.
- Running the browser tests locally needs Node.js and a one-time `npx playwright install chromium`; see `e2e/README.md`.
- The `browser` job runs alongside the Python job, so it adds little to CI's total time. Most of its time goes to installing Chromium; the tests themselves take about 10 seconds.
- An unused import or an undefined name fails CI.
