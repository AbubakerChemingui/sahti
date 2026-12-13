# Browser tests

These tests drive the web client in Chromium against a live server ([ADR 0009](../docs/decisions/0009-browser-tests-and-lint.md)). CI runs them in its `browser` job.

They cover what the Python tests cannot see:
- the client's `Idempotency-Key` and retries (`idempotency.spec.js`);
- the bodies the profile form sends (`profile-form.spec.js`);
- the disclaimer gate in French and Arabic (`disclaimer.spec.js`);
- token renewal and logout (`session.spec.js`);
- the result screen when the reply to the own-words text is already a result (`own-words.spec.js`).

## Run them

You need Node.js 20 or later, and the Python virtual environment of the main [README](../README.md) with `requirements.txt` installed.

```bash
# once
cd e2e
npm ci
npx playwright install chromium

# each time, with the virtual environment active (source .venv/bin/activate, or .venv\Scripts\activate on Windows)
npx playwright test
```

Playwright starts the app itself (`serve.py`) on http://127.0.0.1:8090, with a database of its own in `e2e/.tmp/`. That database starts empty at each run, so the tests never touch your `sahti.db`. The server stops when the tests end.

Settings:
- `SAHTI_E2E_PYTHON`: the Python that runs the app, if `python` is not the virtual environment's. For example `SAHTI_E2E_PYTHON=../.venv/bin/python` (macOS/Linux) or `..\.venv\Scripts\python` (Windows). A path with spaces works too.
- `SAHTI_E2E_PORT`: another port than 8090.

Useful options: `npx playwright test --headed` shows the browser, `npx playwright test session` runs one file, and `--debug` steps through a test.

## Writing a test

- Each test makes its own account (`register` in `tests/helpers.js`), so the tests never depend on each other.
- Wait for a reply or an element (`page.waitForResponse`, `expect(locator)`), not for a fixed time. The one exception is a check that nothing happens, such as "no second attempt".
- Use only throwaway data: the accounts are `@example.tn` and the names are made up.
