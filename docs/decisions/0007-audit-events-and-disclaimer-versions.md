# 7. Audit events for accounts and danger notices, and disclaimer versions

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

SEC-14 requires an append-only AuditEvent for:

- consent granted and withdrawn;
- disclaimer acknowledgement;
- account deletion;
- clinical data import and activation, refused activations included (done in [ADR 0005](0005-clinical-data-import-and-activation.md));
- model version deployment;
- every danger notice, with its sign codes and no answers.

SRS §8.1 defines the AuditEvent:

- actorType: USER, ADMIN or SYSTEM;
- actorHash: an HMAC-SHA256 of the account id, keyed with a per-account audit key stored on the account row;
- action, entityType, entityRef;
- a summary in JSON, with no personal data.

Deleting the account deletes the key, so its events can no longer be linked to anyone (FR-04, I6-Q5).

FR-05, API-08 and AC-04 version the disclaimer:

- a new version must be acknowledged;
- until then, every endpoint except auth, `GET /me` and API-08 answers E-CONS-002;
- API-08 is `POST /me/disclaimer-ack {"version"}` → 201 `{"ackId"}`, and 400 when the version is not the current one.

Before this change:

- only REGISTER and DELETE_ACCOUNT were audited, both without an actor hash;
- an account kept only the time of its acknowledgement, so a new version could not block anyone;
- API-07 returned a consentId that was stored nowhere.

## Decision

1. **Account events carry actorType USER and the account's actorHash.**
   - `CONSENT_GRANTED`, at sign-up when consent is given and on API-07:
     - entityType `Consent`; entityRef is the consentId returned;
     - summary `{textVersion, language}`. The text version is written as sent only when it is the current one (`c-1`), otherwise as `UNKNOWN`, so no text a caller typed reaches the audit log. Whether another version should be refused is open (`TODO(abubaker)` in `main.py`).
   - `DISCLAIMER_ACK`, at sign-up and on API-08: entityType `DisclaimerAck`; entityRef is the ackId returned; summary `{version}`.
   - `CONSENT_WITHDRAWN` (when consent was active) and `DELETE_ACCOUNT`, on API-09.
     - The audit key is deleted in the same transaction, so from then on none of the account's events can be linked to anyone.
     - Under one pseudonym, they still show that a consent was granted and later withdrawn.
   - `REGISTER` is unchanged: no actor hash.
2. **A danger notice is written by the system, with nothing that points to a person or a consultation.**
   - `DANGER_NOTICE`: actorType `SYSTEM`, no actorHash, entityType `Consultation`, no entityRef.
   - The summary is `{signCodes, dangerLevel, dataVersion}`:
     - the sign codes raised by that step;
     - the notice's level after the step;
     - the clinical data version.

     Never an answer.
   - A consultation is encrypted health data (P3). A plain link from the audit log would expose it in a raw database dump (TC-SEC-03).
   - The event is written in the same transaction as the step that raised the signs, under that step's version check. These write nothing:
     - a reply replayed through an Idempotency-Key;
     - a later step that only carries the notice.
3. **Each event is written in the same transaction as the change it records**:
   - sign-up: the account, its events and its first sign-in together;
   - API-07, API-08 and the erasure;
   - each consultation step.

   If the event cannot be written, the change is rolled back.
4. **The account stores the disclaimer version it acknowledged** (`users.disclaimer_version`, next to `disclaimer_at`).
   - The E-CONS-002 gate compares it with the current version, so a new version blocks every account until it is acknowledged (AC-04). `GET /me` reports it.
   - API-08 accepts only the current version. Any other gets 400 E-VAL-002 with the field `version`.
     - The SRS gives the status, not the code.
     - E-VAL-002 ("value not accepted") is the 400 code that fits; E-CONS-002 is a 403.
   - An existing database gets the column at start-up, set to `d-1` wherever the disclaimer was acknowledged.
     - `d-1` is the only version there has been.
     - The fill runs once, when the column is added, so it never overwrites a later acknowledgement.
   - The exemptions are unchanged. These work before the acknowledgement: `GET /me`, `PATCH /me`, consent, `DELETE /me`, logout and the admin endpoints.
     - FR-05 names only auth, `GET /me` and API-08.
     - Changing the language and deleting the account stay possible on purpose. This is a question for the owner.
5. **The web client acknowledges a new version before anything else.**
   - It reads `GET /me` at login, at sign-up, on page load and on a deep link.
   - When the version acknowledged is not the current one, it shows the disclaimer with "J'ai compris" (in French or Arabic) and sends API-08.
   - Then it opens the screen that was asked for.
   - Logout stays available on that screen.
6. **Not done yet.**
   - The model version deployment event: the models are stand-ins with no deployment step (Phase 3).
   - *Not chosen:* separate `Consent` and `DisclaimerAck` tables, although §8.1 lists them as entities.
     - The account row holds the current state for the gates. The audit events hold the history, under the ids the API returns.
     - Tables would also need a rule for what is kept after an erasure: FR-04 says "set `Consent.withdrawnAt`", while the erasure deletes the account row.
     - This is a question for the owner.

## Consequences

- The audit log covers SEC-14's list, except the model deployment.
- After an erasure, the account's events remain with no link to the person (I6-Q5). The danger notices never had one.
- Changing `DISCLAIMER_VERSION`, together with the text in the clients, makes every account acknowledge again.
- The summaries are fixed sets of codes and versions. Tests check that no email, id, name, password or answer reaches the table (`test_audit_and_disclaimer.py`).
