# Sahti-صحتي

> An app that helps adults in Tunisia handle the 20 most common minor illnesses for themselves or their children. It shows natural remedies first, then safe over-the-counter medicines with exact doses, and refers to a doctor whenever something is serious or unclear.

**Team:** Abubaker ([@AbubakerChemingui](https://github.com/AbubakerChemingui)) — solo project: product owner and developer<br>
**Course:** CS 488 — AI-First Software Engineering, MUST University<br>
**Status:** 🚧 MVP ready for the course demo. It runs as a web app with **DRAFT demo data for 20 common illnesses — not for real use**. The Flutter app, the trained models and pharmacist-reviewed data come next ([backlog](docs/backlog.md)).

---

## What it does

People with a minor illness often pick medicines without checking them against their allergies, chronic illnesses and current medicines. In Sahti, the user describes how they feel in French or Modern Standard Arabic, in their own words or by answering simple button questions. The app then suggests the likely illness with a confidence level, and a fixed rules engine selects remedies and over-the-counter medicines with exact doses that are safe for that patient's profile.

The AI has two jobs: it reads the user's own words, and it estimates the illness and chooses the next question. **It never chooses a medicine or a dose.** Today both jobs are done by simple versions, a keyword reader and a naive-Bayes classifier, [measured here](docs/responsible-ai.md#2-measurements). They have the same interfaces as the trained models planned next ([milestone M6](https://github.com/AbubakerChemingui/sahti/milestone/3)).

| In your own words | The likely cause, and why | The exact dose | A sign that can be fatal |
|---|---|---|---|
| <img src="docs/images/user-guide/05_own_words.jpg" alt="The person describes the problem in French" width="175"> | <img src="docs/images/readme/result.jpg" alt="Sore throat, with the confidence and the reasons, then natural remedies" width="175"> | <img src="docs/images/readme/medicines.jpg" alt="Medicines without a prescription, with the dose, the times of the day and the maximum number of days" width="175"> | <img src="docs/images/readme/danger.jpg" alt="Red screen with 190 and 198, and no medicine" width="175"> |

Every screen, in French and Arabic: [user guide](docs/user-guide.md).

## What the MVP covers

The MVP is a web app served by the FastAPI backend. The v1 target is the Flutter Android app; see [ADR 0004](docs/decisions/0004-mvp-web-client-and-technical-choices.md) for why. It covers the core user stories ([backlog](docs/backlog.md)):

- **Sign-up and login.** The sign-up screen has the 18+ check, consent and the disclaimer, and the language choice (Français / العربية, right-to-left) at the bottom.
- **Profiles.** You can create a profile for yourself and for children: allergies, conditions and current medicines. For a child, the app asks "Are you sure of this weight?".
- **Consultations.** "Before we start" checks come first. Then you describe how you feel in your own words, and confirm what the app understood, or you answer the button questions. You can go back one question at any time.
- **Danger notices.** URGENT says "see a doctor"; EMERGENCY says "dangerous" and gives 190 (SAMU) and 198 (civil protection). The notice stays on every screen. A sign that can be fatal, such as trouble breathing or vomiting blood, ends the consultation: call for help, no medicine. After any other sign the consultation continues.
- **Result.** It shows the likely illness, the confidence level and the reasons. Natural remedies come first, then over-the-counter medicines with the exact dose, schedule and maximum days. Medicines that are unsafe for the profile are listed as excluded, with the reason, and the result ends with follow-up advice. The app gives a referral when the child is under 2, the case is out of scope or the result is uncertain.
- **History.** You can re-open past consultations. A consultation left unfinished for 24 hours expires with a one-time message.

**Demo data:** 20 common illnesses, 6 over-the-counter products and 1,020 names of illnesses, allergies and medicines. All of it is a **draft that no pharmacist has reviewed** ([sources](docs/clinical-review/sources-demo-v2.md)). Every screen says so.

## Tech stack

Flutter (Android) app (v1) · web client for the MVP · Python 3.12 + FastAPI backend · SQLite (demo) / PostgreSQL (pilot) · pytest and Playwright · for the AI, a keyword reader and a naive-Bayes classifier today, a fine-tuned multilingual encoder and a trained classifier on our own server later. See [`AI_CONTEXT.md`](AI_CONTEXT.md) and [ADR 0002](docs/decisions/0002-backend-python-fastapi.md).

## System diagram

![On the left what runs today on one laptop: a web browser, one FastAPI process with the simple AI parts and the domain core, and a SQLite database. On the right the version 1 that is not built yet: an Android app, a server with trained models, and PostgreSQL](docs/diagrams/d10_deployment.png)

The domain core (danger signs, rules engine) never calls the AI; a test checks it. More detail: [every module of the backend, drawn from the code](docs/diagrams/d11_components_built.png), and [all the UML diagrams with their source text](docs/diagrams/README.md).

## Documentation

| For | Document |
|---|---|
| **Users** | [User guide](docs/user-guide.md) — every screen, with screenshots, in French and Arabic |
| **Developers** | [Developer guide](docs/developer-guide.md) — architecture, setup, code style, tests, CI, contributing · [Setup](docs/setup.md) · [CONTRIBUTING](CONTRIBUTING.md) |
| **API** | [Every request, and an example](docs/api/README.md) · [`openapi.json`](docs/api/openapi.json) (OpenAPI 3.1), also at http://127.0.0.1:8001/docs |
| **Deployment** | [Steps for a public server](docs/deployment.md): HTTPS, keys, backup, update |
| Requirements | [Proposal](docs/submission/proposal.md) · [Backlog](docs/backlog.md) · [Requirements and their tests](docs/traceability.md) · [RE](docs/reference/RE.md) · [SRS](docs/reference/SRS.md) · [Interview log](docs/reference/interview-log.md) |
| Design | [Architecture](docs/architecture.md) · [SDD](docs/reference/SDD.md) · [UML diagrams](docs/diagrams/README.md) · [ADRs](docs/decisions/): why we chose what we chose |
| Quality | [Refactor & optimization report](docs/refactor-optimization-report.md) · [CHANGELOG](docs/CHANGELOG.md) |
| AI and ethics | [Responsible AI: model card, measurements, data sheet, checklist](docs/responsible-ai.md) · [Ethics & AI reflection](docs/ethics-ai-reflection.md) · [AI usage log](docs/ai-usage-log.md) · [Licences](docs/third-party-licences.md) |
| Course | [Submission index](docs/submission/README.md) — every rubric item and where it is · [Assignments](docs/assignments/) · [Setup report of Lab 6](docs/setup-report.md) · [Rules for the AI assistants](AI_CONTEXT.md) |

## Getting started

You need **Python 3.10 or newer** and **git**. The `.env` file is optional: without it, the app uses safe local defaults.

### Windows (PowerShell)

Open a normal (not administrator) terminal. If it starts in `C:\WINDOWS\system32`, run `cd $HOME\Documents` first: Windows doesn't let you create folders there.

```powershell
# 1. Clone and enter the repo
cd $HOME\Documents
git clone https://github.com/AbubakerChemingui/sahti.git
cd sahti

# 2. Create a virtual environment and install the dependencies
#    (if "python" opens the Microsoft Store, use "py" instead of "python")
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt

# 3. Run the app, then open http://127.0.0.1:8001/ in your browser
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8001

# 4. Run the tests (in a second terminal, inside the sahti folder)
.\.venv\Scripts\python -m pytest
```

These commands call the virtual environment's Python directly, so you don't need to activate it. This also avoids PowerShell's "running scripts is disabled" error.

### macOS / Linux

```bash
git clone https://github.com/AbubakerChemingui/sahti.git
cd sahti
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8001     # then open http://127.0.0.1:8001/
.venv/bin/python -m pytest                                     # in a second terminal
```

### Optional

- **Settings:** copy `.env.example` to `.env` and change the values (`copy .env.example .env` on Windows). Your `.env` is never committed.
- **Real emails for "forgotten password":** fill in the `SAHTI_SMTP_*` lines of your `.env`; the comments there say how with Gmail. Without them, the message is written to the folder `outbox/`.
- **Live reload while coding:** add `--reload` to the uvicorn command.
- **Git hooks for contributors:** run `./scripts/setup.sh` from Git Bash.
- **API health check:** http://127.0.0.1:8001/api/v1/health
- **API contract:** [`docs/api/openapi.json`](docs/api/openapi.json) (OpenAPI 3.1) describes every endpoint, request and reply. It is generated from the code: after changing an endpoint, a request body (`backend/app/schemas.py`) or a reply (`backend/app/responses.py`), run `python scripts/export_openapi.py` and commit the file. The tests fail while it is out of date. The running server shows the same contract at http://127.0.0.1:8001/docs.
- **Browser tests** (needs Node.js): the web client in Chromium against a live server; see [`e2e/README.md`](e2e/README.md). CI runs them on every change.
- **Lint:** `pip install -r requirements-dev.txt`, then `ruff check .` (rules in `ruff.toml`). CI runs it on every change.
- **Logs and metrics** ([ADR 0010](docs/decisions/0010-logs-and-metrics.md)): every request and consultation step writes an event without personal data. `SAHTI_LOG_FORMAT=json` writes JSON lines, the default in a public deployment. `python scripts/metrics_report.py <log file>` prints the SRS §15.2 metrics from such a log, such as results shown under a danger notice, and exits with code 1 on an alert.
- **Optional production build** (needs Node.js): `python scripts/build_web.py`, then start the server with `SAHTI_WEB_DIST=1`. Without that variable, the un-built client is served as usual.
- **Frame meter for performance checks:** open http://127.0.0.1:8001/?fps=1

### Demo credentials

No account is seeded and no password is stored in the repo. Create a user account in the app with **any email** (for example `demo@example.tn`) and a password of 8 characters or more. For the administrator, see *Administration* below. The keys are made at the first start, on your computer.

### Try it (2 minutes)

1. Open http://127.0.0.1:8001/ and create an account. Any email works: none is sent unless you set a mailbox.
2. Create your profile, then click **I feel sick**.
3. Type, for example, *« J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas »*. Confirm what the app understood, then answer the questions. The result is a sore throat with a "may need a prescription" message.
4. To see the emergency ending, answer **Yes** to "Do you have difficulty breathing right now?".
5. Switch to العربية at the bottom of the sign-up screen, or in Settings, to use the app in Arabic.
6. Log out, press **Mot de passe oublié ?** and ask for a code. Open the newest file of the folder `outbox/` to read it.

Data is stored in `sahti.db` in the repo folder, sealed with the key in `sahti.key`. Delete both files to start again. On a phone, through your Wi-Fi, the page is not encrypted on its way: use an invented account.

### Administration (clinical data)

There is no admin screen: the administrator uses a command-line tool (SRS I5-Q7) that calls the admin API (API-22 – API-25). Run it from the repo folder with the server running (on Windows PowerShell, use `$env:PYTHONPATH="backend"` and `$env:SAHTI_ADMIN_TOKEN="..."`):

```bash
export PYTHONPATH=backend
# 1. Create a normal account in the app, then make it an administrator (this needs access to the database).
#    An account with health profiles is refused: an admin account cannot read patient data (SEC-03).
python -m app.admin_cli promote admin@example.tn
# 2. Log in. The command asks for the password and prints the line to run next. The token lasts 15 minutes.
python -m app.admin_cli login admin@example.tn
export SAHTI_ADMIN_TOKEN=...
# 3. Upload a bundle folder. The tool prints VALID or every error with its file, row and column, plus what changed.
python -m app.admin_cli import backend/clinical_data/demo_v2
# 4. Activate it. It is refused (E-DATA-003) for DRAFT data in a public deployment, for an item without safety
#    cases, for a question bank the models don't fit, or for any failing safety case.
python -m app.admin_cli activate <importId>
# 5. Read the audit log. Actions: CLINICAL_DATA_IMPORT, CLINICAL_DATA_ACTIVATE, CLINICAL_DATA_ACTIVATE_REFUSED,
#    ADMIN_ROLE_GRANTED, REGISTER, PASSWORD_CHANGED, CONSENT_GRANTED, CONSENT_WITHDRAWN, DISCLAIMER_ACK,
#    DELETE_ACCOUNT, DANGER_NOTICE (ADR 0007). No event holds personal data.
python -m app.admin_cli audit --action CLINICAL_DATA_ACTIVATE
```

New consultations use the activated version. Consultations already in progress keep the version they started with.

### Security settings

These are on by default ([ADR 0006](docs/decisions/0006-api-hardening.md), [ADR 0014](docs/decisions/0014-data-in-a-stolen-database-and-password-reset.md)):

- **Sign-in:** a 15-minute access token and a 30-day refresh token, which is replaced at each use (SRS SEC-01). The web client renews the access token without asking. Logging out ends the sign-in at once.
- **Wrong passwords:** after 5 failed logins for one email within 15 minutes, that email must wait 15 minutes (SEC-02).
- **Stored data:** emails, profiles and consultations are encrypted, passwords are hashed, and nothing in a copy of the database can be guessed without the key. What is deleted is overwritten.
- **Forgotten password:** a code of 8 digits by email, valid 15 minutes, for one use and 5 tries. Every device is then signed out. The answers do not tell whether an email has an account.
- **Rate limits:** 60 requests a minute per user; 10 a minute per IP address on sign-up, login, token renewal and password reset; 3 reset codes an hour per email; 10 consultations an hour per user (§9.1). Change them with the `SAHTI_*` variables in `.env.example`.
- **Request size:** at most 1 MB per request, or 10 MB for a clinical data upload (SEC-09).

**On a public server** (`SAHTI_PUBLIC_DEPLOYMENT=true`), the server refuses to start without its own secrets and a mailbox, or with a key that does not open its database. It refuses DRAFT data, and every reply tells the browser to use HTTPS only (SEC-06). The steps, and how they were tried: [deployment](docs/deployment.md).

## Project structure

| Folder | What is in it |
|---|---|
| `backend/app/` | The server: the API, the consultation, the danger signs, the rules engine, the AI parts, the encryption |
| `backend/web/` | The web app: HTML, CSS and JavaScript, in French and Arabic |
| `backend/clinical_data/` | The medical data, as CSV files (DRAFT) |
| `backend/tests/`, `e2e/` | The tests of the server (pytest) and of the app in a browser (Playwright) |
| `ml/` | The measurements of the AI, and the kit to train the text reader |
| `docs/` | Every document, and the UML diagrams with their sources |
| `scripts/` | Benchmarks, comparison of two versions, diagrams, PDFs, the pharmacist's questionnaire |
| `.github/` | The automatic checks (CI) and the templates of issues and pull requests |

<details><summary>Every file, two levels deep</summary>

<!-- STRUCTURE:START (auto-generated by scripts/update-structure.sh — do not edit by hand) -->
```
.
.cursor
.cursor/rules
.cursorrules
.editorconfig
.env.example
.gitattributes
.githooks
.githooks/pre-push
.github
.github/ISSUE_TEMPLATE
.github/copilot-instructions.md
.github/pull_request_template.md
.github/workflows
.gitignore
.vscode
.vscode/extensions.json
.vscode/settings.sample.json
AI_CONTEXT.md
CLAUDE.md
CONTRIBUTING.md
LICENSE
README.md
backend
backend/app
backend/clinical_data
backend/tests
backend/web
design-system
design-system/MASTER.md
docs
docs/CHANGELOG.md
docs/README.md
docs/ai-usage-log.md
docs/api
docs/architecture.md
docs/assignments
docs/backlog.md
docs/clinical-review
docs/decisions
docs/deployment.md
docs/developer-guide.md
docs/diagrams
docs/ethics-ai-reflection.md
docs/images
docs/refactor-optimization-report.md
docs/reference
docs/responsible-ai.md
docs/setup-report.md
docs/setup.md
docs/submission
docs/third-party-licences.md
docs/traceability.md
docs/user-guide.md
e2e
e2e/README.md
e2e/package-lock.json
e2e/package.json
e2e/playwright.config.js
e2e/serve.py
e2e/tests
ml
ml/__init__.py
ml/evaluation
ml/text_reader
mobile
mobile/README.md
pytest.ini
requirements-dev.txt
requirements.txt
ruff.toml
scripts
scripts/build_proposal_pdf.py
scripts/build_review_form.py
scripts/build_review_pack.py
scripts/build_submission_pdf.py
scripts/build_web.py
scripts/capture_user_guide.js
scripts/check-docs.sh
scripts/compare_versions.py
scripts/critical_css.py
scripts/export_openapi.py
scripts/metrics_report.py
scripts/perf
scripts/print_review_note.js
scripts/render_diagrams.sh
scripts/review_form.html
scripts/setup.sh
scripts/uml_from_code.py
scripts/update-structure.sh
```
<!-- STRUCTURE:END -->

</details>

## Workflow (short version)

1. Never push to `main`. Create a branch: `git checkout -b feat/short-name`.
2. Commit small, with clear messages.
3. Open a Pull Request; CI must be green before merging (solo project: self-review with the PR checklist).

Full details in [CONTRIBUTING.md](CONTRIBUTING.md).
