# Browser tests

These tests drive the web client in Chromium against a live server ([ADR 0009](../docs/decisions/0009-browser-tests-and-lint.md)). CI runs them on Linux in its `browser` job, and on Windows in its `windows` job.

They cover what the Python tests cannot see:

| File | What it checks |
|---|---|
| `arabic-screens` | no French word is left on the Arabic screens |
| `cannot-be-sent` | an answer that cannot be sent: the error gives 190 and 198 |
| `device-review` | on the smallest phone: nothing too wide, text of 18, targets of 48, and no fault for axe (contrast, screen reader); deleting a profile |
| `disclaimer` | the disclaimer gate, in French and Arabic |
| `home-screen` | the name and the icon on a phone's home screen |
| `hostile` | no network, two tabs or devices, wrong values, the keyboard, large text |
| `idempotency` | the client's `Idempotency-Key` and its retries |
| `own-words`, `what-you-wrote` | what someone writes in their own words, and the emergencies in it |
| `page-policy` | every screen works under the security policy of the page |
| `password-reset` | a forgotten password, from the email to the new password |
| `profile-form`, `typed-numbers` | what the profile form sends, and weights as people type them |
| `quick-taps` | the last button pressed wins, even on a slow network |
| `result-screen` | the result shows all that the server decided |
| `review-fixes` | the faults found by the full review, as a user met them |
| `session` | token renewal and logout |
| `slow-network` | the time and the data of a consultation on 3G |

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
- After a change of screen, wait for something that only the new screen has: `#f` is the form of several screens.
- Use only throwaway data: the accounts are `@example.tn` and the names are made up.
