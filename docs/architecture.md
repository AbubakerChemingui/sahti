# Architecture

> Living summary of the Lab 4/5 design. The full design is [reference/SDD.md](reference/SDD.md) (v0.7) and the decisions are in [reference/decisions-and-quality-scenarios.md](reference/decisions-and-quality-scenarios.md). When code and this file disagree, fix one of them in the same PR.

## 1. Overview

Sahti is a **client–server** system: a client talks over HTTPS/JSON (`/api/v1`) to one Python **modular monolith** (FastAPI) with a relational database (SQLite for the course demo, PostgreSQL from the pilot). The client of the course demo is the web app in `backend/web/`; the Android app of the design, in Flutter, comes later ([ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md)). The backend has four layers:
1. an API layer;
2. application services (auth, profiles, consultation orchestrator, history, clinical data);
3. a **deterministic domain core** (danger-sign checker and rules engine, no AI);
4. an **AI module** (text reader + illness classifier), with infrastructure (repositories with field encryption, audit log, logs/metrics, scheduled jobs).

All medical content — illnesses, questions, danger signs, medicines, dose bands, rules, remedies — is **versioned data**, imported as a CSV bundle and activated only after the safety test suite passes.

## 2. Component diagram

![Component diagram](diagrams/d1_components.png)

**Use cases.** Four actors and the seven use cases of [RE §10](reference/RE.md): ![Use-case diagram](diagrams/d0_use_cases.png)

**Deployment.** Where each part runs: the course demo as built (one laptop, one worker, SQLite, AI stand-ins) and the v1 pilot target (phone, TLS host, several workers, PostgreSQL, model runtime): ![Deployment view](diagrams/d10_deployment.png)

Every diagram's source text and PNG are listed in [`diagrams/README.md`](diagrams/README.md).

## 3. Key modules

| Module of the design | Responsibility | Requirements | In `backend/app/` |
|---|---|---|---|
| API layer | Auth check, consent/disclaimer gates, schema validation, rate limits, error format | NFR-08, SEC-01 – SEC-09 | `routes/`, `gates.py`, `errors.py`, `middleware.py`, `schemas.py` |
| `auth` | Accounts (email + password), tokens, consent, disclaimer, deletion | FR-01 – FR-05 | `routes/account.py`, `security.py`, `limits.py`, `mailer.py` |
| `profiles` | Patient profiles, encrypted health fields, uncertain child weight | FR-06 – FR-12, FR-44 | `profiles.py`, `routes/profiles.py`, `terms.py` |
| `consultation` | Orchestrator: every answer → store → danger check → next step; pending confirmations; undo | FR-13 – FR-23, FR-41 – FR-43, FR-47 | `engine/consultation.py`, `routes/consultations.py`, `store.py` |
| `danger_signs` | Deterministic danger signs, danger words, age rule; persistent notice | FR-14, FR-17, FR-18, FR-42, AI-09 | `engine/danger.py` |
| `triage` (AI) | Redaction, text reader, classifier, screening gate, stop rule, question selection, reasons | AI-01 – AI-20, FR-16, FR-21, FR-47 | `engine/reader.py`, `engine/classifier.py` |
| `rules_engine` | Safety filters, dose bands, remedies, uncertain path, prescription patterns, remedies first | FR-22, FR-24 – FR-34, FR-43, FR-45, FR-46 | `engine/rules.py` |
| `clinical_data` | Bundle import, validation, activation gate (DRAFT, coverage, model compatibility, safety suite) | FR-39, FR-40, NFR-15, NFR-16 | `clinical.py`, `clinical_service.py`, `engine/safety_suite.py` |
| `history`, `audit`, `observability` | Past consultations; append-only audit; logs and metrics without personal data | FR-35 – FR-37, FR-40, NFR-09 | `routes/consultations.py`, `audit.py`, `events.py`, `observability.py`, `vault.py` |
| Mobile app | Screens SCR-02 – SCR-15, RTL Arabic, current-question cache | FR-38, NFR-11 – NFR-14 | `backend/web/` today; the Flutter app is [#57](https://github.com/AbubakerChemingui/sahti/issues/57) |

The picture of these files and of their dependencies is drawn from the code: ![Components as built](diagrams/d11_components_built.png)

Where each class of the design ended up: [design and code](diagrams/README.md#design-and-code).

## 4. Data model

Full attributes in [SRS §8](reference/SRS.md). Overview:

![Data model](diagrams/d8_er.png)

## 5. Key flows

**Button answers → result (SD-01, UC-03).** Every answer goes through the same path: store, then danger check, then the next step. Danger questions come first (screening gate). A danger sign adds a notice that stays on every later screen; one that can be fatal ends the consultation there, with nothing to take.

![Sequence diagram SD-01](diagrams/d5_seq_consult.png)

**Own words (SD-02, UC-03/UC-04).** A matched danger word is confirmed **before** any conversion. Converted answers are used only after the user confirms them.

![Sequence diagram SD-02](diagrams/d6_seq_ownwords.png)

Other diagrams (classes, clinical data, data update, screen flow): PNG files and their sources in [`docs/diagrams/`](diagrams/README.md).

## 6. The AI-assisted component

| Model | What goes in | What comes out | If it fails |
|---|---|---|---|
| **Text reader** — fine-tuned multilingual encoder (mmBERT-base, chosen after the bake-off) | Own-words text without the phone numbers, the emails and the names it knows; the question bank | One yes / no / not-mentioned label per bank question (precision ≥ 0.90); numbers read by fixed patterns | Timeout (3 s) or invalid output → fall back to button questions (E-AI-004) |
| **Illness classifier** — fast trained classifier (e.g. logistic regression / gradient boosting), calibrated | Age band, sex, pregnancy, language, confirmed answers (no identity data) | Probabilities over the 20 illnesses + out-of-scope, a confidence of 0–100, 2–4 reasons; next question by expected information gain | Timeout (2 s), exception or invalid output → `REFERRAL_FAILURE`, no medicines (NFR-17) |

Both models run in the backend on our own server; no text or health data goes to an external AI service. Neither model can produce a medicine, dose or remedy: the rules engine chooses those from the clinical data.

**What runs today.** The app doesn't contain these two models yet. Two simple stand-ins with the same inputs and outputs do their work ([ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md)): a reader that looks for key words, and a Bayes calculation over the likelihood tables of the clinical data. The first test training of mmBERT-base ([ADR 0012](decisions/0012-text-reader-base-model.md)) found fewer of the symptoms than the key words do (55 % against 65 %). Its kit is in `ml/text_reader/`: 300 draft labelled descriptions, a frozen test set and a notebook for a free GPU. The ≥ 1,000 reviewed descriptions and the classifier's set of cases (SRS §10.4) don't exist yet.

## 7. Known trade-offs / open questions

- **The clinical data is a draft** (OQ-01 – OQ-05): the bundle `demo_v2` covers the 20 illnesses, but no pharmacist has reviewed it. Every screen says so, and the server refuses a DRAFT bundle in a public deployment.
- **Only the danger signs that can be fatal stop the consultation** (design ADR-31, owner's decisions `I7-Q4` and `I10-Q6`): after any other sign the notice persists, but medicines can be shown under it — risk RE R-17, to review with the clinical reviewer.
- **Trained models not deployed**: the reader's speed, size and accuracy were measured ([ADR 0012](decisions/0012-text-reader-base-model.md)). The classifier is not trained, so its figures are still estimates (AR-1, AR-2).
- **SQLite → PostgreSQL** later: no database-specific SQL allowed until then.
- **Flutter project** not generated yet; CI runs the backend, Lab 4 and browser tests.
