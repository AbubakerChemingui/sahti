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
   - Versions are named `v<number>`. The number is taken inside the import transaction with portable SQL (ADR-13). The SRS says `version int`; the prefix keeps database versions apart from the shipped folder bundle (`demo_v1`) in `dataVersion`.
   - The folder bundle (`SAHTI_CLINICAL_BUNDLE`) stays the active data until a first version is activated, so the course demo needs no setup.
   - **The database is the only record of the active version.** Every request reads it (one small query; parsed versions are cached by name), so an activation reaches every server process at once, and two concurrent activations cannot leave a process serving a version other than the one the database marks ACTIVE.
2. **One loader for both sources.**
   - `clinical.load_files({name: bytes})` checks every §8.7 rule and collects **every** problem with file, row (spreadsheet numbering, header = row 1) and column, instead of stopping at the first.
   - A `manifest.csv` without exactly one data row is refused. In a public deployment, any review status other than `VALIDATED`, including an empty one, is refused at activation and at start-up.
   - It also refuses cells that a spreadsheet would run as a formula (`= + - @`, tab, CR; TC-ADV-04), files that are not UTF-8, missing or unexpected files and columns, duplicate codes, and missing or non-numeric settings.
   - The text reader's keywords now live in the snapshot, so a version stored in the database works like a folder.
3. **The gate's safety suite is generated at activation** (`app/engine/safety_suite.py`).
   - Cases are built from the version being activated: danger signs (6 each), danger terms (2), screening questions (1+), dose bands (6+), contraindication rules, remedy rules and prescription patterns (2).
   - Each contraindication rule is tested on its own, as each dose band is, so another valid rule on the same medicine (an age limit, say) cannot fail its control case.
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
   - The activation event's diff is computed at activation time, against the version it replaces (not the one that was active when the bundle was imported).
   - The summary carries the diff per file, the content hash (the same SHA-256 the review workbook prints, for the reviewer to sign), the previous version and the suite totals.
   - A refused activation is also recorded (`CLINICAL_DATA_ACTIVATE_REFUSED`), with the failed check.
8. **Limits.** API-22 accepts at most 40 files of 2 MB each, 16 MB in total, files only. The upload must declare its size (`Content-Length`): a chunked upload is refused before it is read, because its files would otherwise be spooled to disk in full before the per-file check. It is rate-limited to 5 imports per hour per admin. The count comes from the audit log, so it holds across processes and restarts. Over the limit: 429 E-SYS-002 with `Retry-After` (§9.1).
9. **Error codes where the SRS gives none:**
   - an unknown `importId` → 400 E-VAL-001;
   - activating an INVALID import → 409 E-DATA-003 with `failedCheck: VALIDATION` ("409 if invalid", API-24);
   - activating the active version again → 409 E-DATA-003 with `failedCheck: ALREADY_ACTIVE`.

## Consequences

- AC-18 can be demonstrated end to end. Import, report and activation take well under a second on the demo bundle.
- Activation cannot skip a safety case: adding a rule, band or danger sign adds its cases automatically, and an item the generator cannot test blocks activation until the data or the generator is fixed.
- The runtime suite duplicates logic that is also in the pytest suite. Both must be updated when the engine gains a feature (for example a new rule target type).
- The rate limit is checked before the upload is read, so two uploads at the very same moment can both pass as the fifth.
- Open points for Abubaker (marked `TODO(abubaker)` in the code):
  - §8.7 rule 10 (an URGENT duration danger sign for every illness) is not checked, because danger signs have no illness column. The demo has one global duration sign;
  - the §16.2 minimums are [Proposed];
  - SRS §8.7's file list differs from the files the engine uses (no `substances.csv`, `names.csv` or `illness_defaults.csv` yet; `symptom_likelihoods.csv` and `reader_keywords.csv` are not listed). *Settled on 2026-12-31: §8.7 lists the files as they are; only `substances.csv` is still to come (OQ-17)*;
  - the meaning of the `MEDICINE`, `AGE_ABOVE_MONTHS` and `SUBSTANCE` rule targets is still open.
