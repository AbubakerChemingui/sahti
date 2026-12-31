# Developer guide

Everything a developer needs to work on Sahti's backend and web client: architecture, setup, code style, tests, CI, and how to contribute. The rules for AI assistants are in [`AI_CONTEXT.md`](../AI_CONTEXT.md). **Read §5 (safety rules) before changing any code.**

| If you want to… | Read |
|---|---|
| run the app in 2 minutes | [README → Getting started](../README.md#getting-started) |
| set up from scratch, troubleshoot | [setup.md](setup.md) |
| understand the system | [architecture.md](architecture.md), then [reference/SDD.md](reference/SDD.md) |
| see the diagrams | [diagrams/README.md](diagrams/README.md) |
| know why something is the way it is | [decisions/](decisions/) (ADR 0001 – 0014) |
| call the API | [api/README.md](api/README.md), or http://127.0.0.1:8001/docs on a running server |
| put it on a server | [deployment.md](deployment.md) |
| know what a requirement says | [reference/SRS.md](reference/SRS.md) (FR / NFR / AI / BR / SEC IDs) |
| open a PR | [CONTRIBUTING.md](../CONTRIBUTING.md) |

---

## 1. Architecture in one page

- **Client–server.** The MVP client is a web app (`backend/web/`, plain HTML/CSS/JS) served by the backend. The v1 client will be a Flutter Android app ([ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md)).
- **Backend:** a FastAPI modular monolith, REST JSON under `/api/v1`, with SQLite for the demo and PostgreSQL from the pilot. No database-specific SQL.

![Component diagram, drawn from the code](diagrams/d11_components_built.png)

More pictures, and where each class of the design ended up: [diagrams](diagrams/README.md).

| File in `backend/app/` | Layer | Responsibility |
|---|---|---|
| `main.py` | API | Puts the application together: settings, middleware, error replies, routes |
| `routes/` | API | The endpoints: `account.py`, `profiles.py`, `consultations.py`, `admin.py`, and `web.py` for the web client |
| `gates.py`, `errors.py`, `middleware.py` | API | Who may call and how often; the codes and the error body of SRS §14; the size limit, headers and log line of every request |
| `state.py`, `store.py` | Application | What the server holds while it runs; profiles and consultations read with their owner and saved with their version, idempotency, expiry after 24 hours, deletion of what is no longer needed |
| `audit.py`, `events.py` | Application | Audit events (SEC-14); consultation events for logs and metrics |
| `schemas.py`, `responses.py` | API | Request and reply models (they generate the OpenAPI contract) |
| `security.py`, `limits.py`, `config.py`, `clock.py` | Infrastructure | Passwords (scrypt) and sign-in tokens (JWT), rate limits, settings, the time |
| `db.py`, `vault.py` | Infrastructure | Data access layer, portable SQL; what is stored is sealed (AES-256-GCM) or hashed with the key |
| `mailer.py` | Infrastructure | The code for a forgotten password, by email or in the folder `outbox/` |
| `profiles.py` | Application | Profile validation and the rules engine's view of a profile |
| `engine/consultation.py` | Application | Orchestrator: every answer → store → danger check → next step; the danger notice that stays; undo |
| `engine/danger.py` | **Domain core (no AI)** | Danger signs, danger words |
| `engine/rules.py` | **Domain core (no AI)** | Contraindications, exact dose bands, remedies, uncertain path |
| `clinical.py`, `terms.py` | **Domain core (no AI)** | The medical data in memory, read from the CSV files and checked; the names of illnesses, allergies and medicines recognised in a typed text |
| `engine/classifier.py` | AI module | Naive-Bayes stand-in: illness probabilities, next question by information gain, reasons |
| `engine/reader.py` | AI module | Keyword stand-in for the fine-tuned text reader (own words → yes/no answers) |
| `engine/model_registry.py` | AI module | Says which question bank the models were trained on; the stand-ins fit any |
| `clinical_service.py` | Application | Versions of the medical data, import, the activation gate (FR-39) |
| `engine/safety_suite.py` | Application | Safety cases generated from the active data; must pass 100 % before activation |
| `observability.py` | Infrastructure | Structured events without personal data; metrics report |
| `admin_cli.py` | Tool | Command line for the administrator (import, activate, audit) |

**The rule that shapes everything:** the AI module returns only question codes and probabilities. Medicines, doses and remedies come from `rules.py`, which reads them in the clinical data. The domain core imports nothing of the AI, and the AI does not import the rules engine: `test_uml_diagrams.py` checks both. Illnesses, questions, danger signs, medicines, doses and thresholds are **data** (`backend/clinical_data/<bundle>/*.csv`), never code.

## 2. Setup

```bash
git clone https://github.com/AbubakerChemingui/sahti.git && cd sahti
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                    # app + ruff + coverage
./scripts/setup.sh                                     # optional: the docs-reminder git hook
uvicorn app.main:app --reload --app-dir backend --port 8001
```

Environment variables are listed in [`.env.example`](../.env.example). The defaults are safe for local work. A public deployment (`SAHTI_PUBLIC_DEPLOYMENT=true`) refuses to start with the demo secrets and refuses DRAFT clinical data ([deployment.md](deployment.md)).

**Demo accounts and credentials.** No account is seeded and no secret is in the repo.
- **User:** sign up in the app with any email; nothing is sent.
- **Administrator:** promote an account from the command line, then log in to get a 15-minute token (README → *Administration*).

## 3. Code style

- **Lint:** `ruff check .` must report 0 findings. The rules are in [`ruff.toml`](../ruff.toml):
  - pyflakes and pycodestyle errors;
  - bugbear, comprehensions, simplify, pyupgrade (Python 3.10 syntax), returns;
  - complexity ≤ 15 per function ([ADR 0011](decisions/0011-stricter-lint-and-complexity-limit.md)).
  Formatting is not enforced; `.editorconfig` sets indentation and line endings.
- **Conventions** (`AI_CONTEXT.md` §4):
  - Python `snake_case` and `PascalCase`; JSON fields in `camelCase`;
  - cite the SRS ID in docstrings and test names (`"""SRS FR-28 …"""`, `test_fr28_…`);
  - comments explain *why*, not *what*.
- **Dependencies:** standard library first. A new library needs a note in the PR. No paid services.
- **Errors:** use the SRS codes (`E-VAL-001`, `E-CONS-006`, …) and the error body of SRS §14.
- **Personal data:** never in logs, metrics or AI inputs. An event field must be in `observability.FIELDS`, or it is dropped.

## 4. Tests

| Command | What it runs |
|---|---|
| `pytest` | All backend tests, more than 1,800 (about a minute) |
| `pytest backend/tests/test_safety_*.py backend/tests/test_clinical_data.py` | The **safety suite** (TC-SAFE-*), with the AI replaced by a stub |
| `coverage run --branch -m pytest && coverage report --include='backend/app/*'` | Coverage (about 95 %) |
| `cd e2e && npm ci && npx playwright test` | Browser tests of the web client in Chromium against a live server ([e2e/README.md](../e2e/README.md)) |
| `python scripts/perf/bench_classifier.py` · `python scripts/perf/bench_api.py` | Performance benchmarks ([report](refactor-optimization-report.md)) |
| `python scripts/perf/load_test.py` · `node scripts/perf/slow_network.js` | 100 people for 10 minutes; waits and data on 3G ([report §8](refactor-optimization-report.md#8-speed-on-a-slow-network-and-under-load-27-december-2026)) |

Rules:
- **Safety code is written test-first:** danger signs, the rules engine, dose bands and the screening gate.
- Every rule and every dose-band edge in the data gets a generated case (`test_safety_per_item.py`), so new data is tested without new code.
- A refactor of safety code must show that nothing changed, not only that the tests pass. Compare it with the old code on random inputs (report §2; `test_classifier_speedup.py` is an example), or replay random visits on both versions: `python scripts/compare_versions.py ../before .`

## 5. CI pipeline

`.github/workflows/ci.yml` runs on every push to `main` and on every pull request. **A PR is merged only when its three jobs are green.**

| Job · step | What it checks | Fails the build? |
|---|---|---|
| `checks` · Lint (ruff) | 0 findings under `ruff.toml` | yes |
| `checks` · Safety suite | TC-SAFE-* and bundle validation, run first so a safety failure is visible at a glance | yes |
| `checks` · All tests with branch coverage | every pytest test | yes |
| `checks` · Coverage gate on the whole backend | `backend/app` ≥ 90 % (course minimum: 60 %) | yes |
| `checks` · Classifier benchmark | question selection still runs at demo and v1 size | yes, if it crashes |
| `checks` · Coverage gate on the safety modules | `rules.py`, `danger.py`, `safety_suite.py` ≥ 95 % branch coverage (NFR-16a) | yes |
| `checks` · Docs reminder | code changed without a docs change | no (reminder only) |
| `checks` · Lab 4 assignment tests | the exercises of the course still pass | yes |
| `browser` · Browser tests | Playwright tests in Chromium; the report is kept for 7 days on failure | yes |
| `windows` | the README's commands install and start the app on Windows, then every pytest test and every browser test runs there | yes |

The OpenAPI contract has its own test: `test_openapi_contract.py` fails while `docs/api/openapi.json` is out of date. Regenerate it with `python scripts/export_openapi.py`.

## 6. Common tasks

- **Change an endpoint:**
  1. edit its module in `backend/app/routes/`, and `schemas.py` / `responses.py` if needed;
  2. run `python scripts/export_openapi.py`, and for a new endpoint add its row to `docs/api/README.md` (a test compares them);
  3. add tests;
  4. update `docs/CHANGELOG.md`.
- **Change clinical data:**
  1. edit the CSV files of a bundle;
  2. run `python -m app.admin_cli import <folder>`: it lists every error with file, row and column;
  3. activate. Activation is refused unless the safety suite passes at 100 %.
  Never present data as VALIDATED without a pharmacist's review (`docs/clinical-review/`).
- **Add or move a module, a class or a table:** run `python scripts/uml_from_code.py`, then `scripts/render_diagrams.sh`. A test fails until then.
- **Add a screen to the web client** (`backend/web/app.js`):
  1. begin with `setPath()`, so the address follows;
  2. read what it shows with `read()`: a reply is dropped when another screen was asked for meanwhile, so the last button pressed wins;
  3. when it cannot be read, end with `notOpened(ex)`: it says so and offers to try again;
  4. write every text in French and Arabic, and add a browser test.
- **Change a diagram of the design:** edit its source in `docs/diagrams/src/` (PlantUML), run `scripts/render_diagrams.sh`, and commit the source with its PNG. The documents show the PNG.
- **Record a decision:** copy `docs/decisions/TEMPLATE.md` to the next number.
- **Update the user-guide screenshots:** see the header of `scripts/capture_user_guide.js`.

## 7. Contributing

- **Branches:** `feat/`, `fix/`, `docs/`, `chore/`, `refactor/`.
- **Commits:** Conventional Commits, one logical change each.
- **PRs:** fill in the template, including the **"AI assistance used"** section, and keep each PR to one concern. Details: [CONTRIBUTING.md](../CONTRIBUTING.md).
- Sahti is a one-person project, so there is no second reviewer. The checklist of the template, the tests and the three CI jobs take that place.
- AI-written code belongs to the author of the project: he must be able to explain every line at the defense. The AI's share of the work is logged in [ai-usage-log.md](ai-usage-log.md).
