# 5. Clinical data import and activation: storage, the runtime safety gate and the admin tool

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

FR-39, FR-40, NFR-15 and AC-18 require the administrator to import a new clinical data bundle, see every problem per row, and activate it with no code change, behind a gate:

1. DRAFT data is refused in a public deployment;
2. every item has its minimum safety cases;
3. the question bank fits the deployed models;
4. the safety suite passes at 100 %.

In-progress consultations keep their version, and every import and activation is audited in the same transaction. ADR 0004 deferred all this: the MVP loaded one bundle folder at start-up. The SRS leaves several implementation choices open. I5-Q7 says a command-line tool and no admin screen, but not how admin accounts are created or where versions are stored.

## Decision

1. **Versions are stored in the database.**
   - The uploaded files go into `clinical_files` and their metadata into `clinical_versions`. Version statuses: IMPORTED, ACTIVE, RETIRED, REJECTED (SRS §8.1).
   - An invalid import is kept as REJECTED with its errors, so its report can still be read (API-23). It uses up a version number.
   - Versions are named `v<number>`. The SRS says `version int`; the prefix keeps database versions apart from the shipped folder bundle (`demo_v1`) in `dataVersion`.
   - The folder bundle (`SAHTI_CLINICAL_BUNDLE`) stays the active data until a first version is activated, so the course demo needs no setup.
2. **One loader for both sources.**
   - `clinical.load_files({name: bytes})` checks every §8.7 rule and collects **every** problem with file, row (spreadsheet numbering, header = row 1) and column, instead of stopping at the first.
   - It also refuses cells that a spreadsheet would run as a formula (`= + - @`, tab, CR; TC-ADV-04), files that are not UTF-8, missing or unexpected files and columns, duplicate codes, and missing or non-numeric settings.
   - The text reader's keywords now live in the snapshot, so a version stored in the database works like a folder.
3. **The gate's safety suite is generated at activation** (`app/engine/safety_suite.py`).
   - Cases are built from the version being activated: danger signs (6 each), danger terms (2), screening questions (1+), dose bands (6+), contraindication rules, remedy rules and prescription patterns (2).
   - Coverage = every item reached its minimum. An item for which no case can be built (a rule on a medicine no illness offers, a danger sign no accepted answer can fire or that every answer fires) blocks activation.
   - Any exception in a case is a failure, never a crash.
   - The pytest suite (`test_safety_per_item.py`) keeps the same cases for the shipped bundle, plus the groups that don't depend on the data (AGE, OOS, UNCERTAIN, FAIL, UNCODED).
   - Mutation checks in `test_safety_suite_runtime.py` prove that the generated suite catches a broken engine, not only bad data.
4. **Model compatibility.** The stand-in classifier and keyword reader are built from the bundle itself, so they fit any question bank. `model_registry.TRAINED_BANK_HASH` stays `None` until a trained model is deployed (ADR-04, OQ-07); then it pins the bank hash (codes, answer types, classes), and a version with another bank is refused.
5. **Roles and provisioning.**
   - `users.role` is USER or ADMIN (SEC-03). Patient endpoints need USER, so an ADMIN account cannot read patient data; admin endpoints need ADMIN. A wrong role gets 403 E-AUTH-002.
   - No API can grant ADMIN. `python -m app.admin_cli promote <email>` sets it directly in the database (direct provisioning). It refuses an account that already holds health profiles.
6. **The admin tool** (`app/admin_cli.py`, standard library only): `promote`, `login`, `import`, `report`, `activate`, `audit`. It prints the per-row errors and, on refusal, the failed check with the problems it found.
7. **Audit.**
   - An audit event (`actorType`, `actorHash` = HMAC of the admin id with the admin's own audit key, `entityType`, `entityRef`, JSON summary) is written in the same transaction as the import or the switch. If it cannot be written, nothing is stored or switched (DR-05).
   - The summary carries the diff per file, the content hash (the same SHA-256 the review workbook prints, for the reviewer to sign), the previous version and the suite totals.
   - A refused activation is also recorded (`CLINICAL_DATA_ACTIVATE_REFUSED`), with the failed check.
8. **Limits.** API-22 accepts at most 40 files of 2 MB each, 16 MB in total, files only. It is rate-limited to 5 imports per hour per admin, in memory and per process.
9. **Error codes where the SRS gives none:**
   - an unknown `importId` → 400 E-VAL-001;
   - activating an INVALID import → 409 E-DATA-003 with `failedCheck: VALIDATION` ("409 if invalid", API-24);
   - activating the active version again → 409 E-DATA-003 with `failedCheck: ALREADY_ACTIVE`.

## Consequences

- AC-18 can be demonstrated end to end. Import, report and activation take well under a second on the demo bundle.
- Activation cannot skip a safety case: adding a rule, band or danger sign adds its cases automatically, and an item the generator cannot test blocks activation until the data or the generator is fixed.
- The runtime suite duplicates logic that is also in the pytest suite. Both must be updated when the engine gains a feature (for example a new rule target type).
- The rate limit is per server process and resets on restart. A multi-process deployment needs a shared store.
- Open points for Abubaker (marked `TODO(abubaker)` in the code):
  - the §16.2 minimums are [Proposed];
  - SRS §8.7's file list differs from the files the engine uses (no `substances.csv`, `names.csv` or `illness_defaults.csv` yet; `symptom_likelihoods.csv` and `reader_keywords.csv` are not listed);
  - the meaning of the `MEDICINE`, `AGE_ABOVE_MONTHS` and `SUBSTANCE` rule targets is still open.
