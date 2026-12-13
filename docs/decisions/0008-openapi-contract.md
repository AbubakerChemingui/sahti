# 8. A generated OpenAPI contract, checked against the real replies

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

NFR-19a: the public API is JSON over HTTPS, documented in OpenAPI 3, with dates in ISO 8601. It is verified by schema validation tests.

FastAPI already generated an OpenAPI 3.1 document at `/openapi.json`, but it did not describe the API:

- it described no reply body. Only `/health` had a schema, a plain object with any fields;
- 25 of the 29 operations listed a 422 "Validation Error" reply. The API never sends one: an invalid request gets 400 with the §9.1 error body ([ADR 0006](0006-api-hardening.md));
- `DELETE /api/v1/me` was listed as 200, although it answers 204;
- the code reads two things from the request itself, so they were missing:
  - the Idempotency-Key header (API-18, API-28, API-29) was named only in the endpoint descriptions;
  - the multipart upload of API-22 was not described at all;
- the document was not kept anywhere. A change to the API could reach the clients unnoticed: the web client today, the Android app later (design ADR-10).

## Decision

1. **The replies are described by models in `app/responses.py`, for the contract only.**
   - Each endpoint names its success reply in `responses=`.
   - The reply is still sent as the code builds it. FastAPI does not filter or check it at run time (there is no `response_model`), so documenting the API cannot change what it sends.
   - Each model forbids the fields it does not list (`additionalProperties: false`).
2. **Errors are one `default` reply on every endpoint: the §9.1 body (`ErrorOut`).**
   - FastAPI then drops its 422 reply and its `HTTPValidationError` schema.
   - The §14 code is in `error.code`. `details` is a list of `{field, issue}`; for E-DATA-003 it holds the failed FR-39 check and its problems instead.
3. **The document is generated and committed** as `docs/api/openapi.json` by `python scripts/export_openapi.py`.
   - Keys are sorted, so the same code always gives the same file.
   - The script builds the app with an in-memory database, so it creates or changes no database file.
   - The file is never edited by hand.
4. **Tests keep it true** (`test_openapi_contract.py`, run by CI with the rest of pytest):
   - the committed file must match the code (`export_openapi.py --check`). The failure names the command that refreshes it;
   - every endpoint lists the status it answers with and, unless it is a 204 with no body, the model of that reply;
   - one scenario reaches every endpoint. Each reply is checked against the model listed for its status, in strict JSON mode. These fail: an extra field, a wrong type, a value outside an enum, a date that is not ISO 8601, and a time without its UTC offset. Errors are checked against the error body;
   - the scenario must reach every documented success reply and give every field of every reply model a value at least once. The main enums must each appear with every value: result types, step types, pending steps, consultation statuses, danger levels, data review statuses, version statuses and actor types. So no documented field goes unchecked.
5. **Two things are described by hand** through `openapi_extra`, because the code reads them from the request itself:
   - the Idempotency-Key header: a UUID, required on API-18 and optional on API-28 and API-29;
   - the multipart body of API-22: one `files` part per CSV.
6. **`DELETE /api/v1/me` declares `status_code=204`**, the status it already answered with.
7. **Not chosen:**
   - `response_model=` on each endpoint. FastAPI would then filter every reply at run time, so a mistake in a model would silently drop a field from a reply, such as a danger notice, instead of failing a test.
   - A document written by hand. It would drift from the code.

## Consequences

- A change to an endpoint, a request body or a reply fails CI until `docs/api/openapi.json` is refreshed and committed with it. Every contract change is therefore visible in review as a diff of that file.
- A field added to a reply must be added to its model in `app/responses.py`, or the scenario fails. A field added to a model must appear in a reply of the scenario.
- The endpoint and model docstrings are part of the document, so editing them also needs a refresh.
- Upgrading FastAPI or Pydantic can change the generated file: refresh it and review the diff.
- The running server shows the same contract at `/openapi.json` and `/docs`.
