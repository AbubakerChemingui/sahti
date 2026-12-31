# API

JSON over HTTP, every address under `/api/v1`. The complete contract, with each field of each request and reply, is [`openapi.json`](openapi.json) (OpenAPI 3.1). It is generated from the code, and tests check that it is up to date and that real replies match it ([ADR 0008](../decisions/0008-openapi-contract.md)). The running server also shows it at http://127.0.0.1:8001/docs, where every request can be tried.

## Rules for every request

| | |
|---|---|
| **Sign-in** | Send `Authorization: Bearer <accessToken>`. The token lasts 15 minutes; `POST /auth/refresh` gives a new one |
| **Who may ask** | A user reaches only his own profiles and consultations. For those of somebody else the answer is 404, as if they did not exist. An administrator cannot reach any patient data |
| **Errors** | One form for all: `{"error": {"code": "E-VAL-001", "message": "Vérifiez ce champ.", "traceId": "…"}}`, with the fields that are wrong. The message is in French or Arabic. The codes are in [SRS §14](../reference/SRS.md) |
| **Sending again** | After a lost connection, send the request again with the same `Idempotency-Key` (a UUID): it counts once. Required for an answer, accepted for a confirmation and an undo |
| **Limits** | 60 requests a minute for a user, 10 a minute for an address on sign-up, sign-in and password reset, 10 consultations an hour. Above: 429, with `Retry-After` |
| **Finding a problem** | Every reply has an `X-Trace-Id`, which is also in the log of the server |

## The requests

| Without sign-in | What it does | SRS |
|---|---|---|
| `POST /auth/register` | Creates an account, for adults only, with the consent and the disclaimer | API-01 |
| `POST /auth/login` | Gives the two tokens. After 5 wrong passwords the account waits 15 minutes | API-02 |
| `POST /auth/refresh` | Exchanges the refresh token for two new tokens | API-03 |
| `POST /auth/logout` | Ends the sign-in at once | [ADR 0006](../decisions/0006-api-hardening.md) |
| `POST /auth/password-reset-requests` | Sends a code by email. The reply is the same when the email has no account | API-04 |
| `POST /auth/password-resets` | Sets a new password with the code, and signs out every device | API-31 |
| `GET /health` | Says that the server runs, and with which medical data and model | API-26 |

| The account | What it does | SRS |
|---|---|---|
| `GET /me` | The email, the language, the consent | API-05 |
| `PATCH /me` | Changes the language | API-06 |
| `DELETE /me` | Deletes the account with everything it holds. Asks for the password | API-09 |
| `POST /me/consent` | Gives the consent to store health data | API-07 |
| `POST /me/disclaimer-ack` | Records that the disclaimer was read | API-08 |

| Profiles and lists | What it does | SRS |
|---|---|---|
| `GET /profiles` | The profiles of the user: himself and his children | API-12 |
| `POST /profiles` | Creates a profile | API-11 |
| `GET /profiles/{id}` | One profile, with its allergies, illnesses and medicines | API-13 |
| `PUT /profiles/{id}` | Changes it. Refused when another device changed it in the meantime | API-14 |
| `DELETE /profiles/{id}` | Deletes it with its consultations | API-15 |
| `GET /profiles/{id}/consultations` | The history, 20 on a page | API-21 |
| `GET /reference/terms` | The common allergies, illnesses or medicines, to choose from | API-10 |
| `POST /reference/terms/search` | The names that a typed text can mean | API-30 |

| A consultation | What it does | SRS |
|---|---|---|
| `POST /consultations` | Starts one, or returns the unfinished one, with its question | API-16 |
| `GET /consultations/{id}` | Where it stands, to continue after a break | API-17 |
| `POST /consultations/{id}/description` | Reads the person's own words and returns what it understood | API-27 |
| `POST /consultations/{id}/description/confirmations` | Says which of these answers are right | API-28 |
| `POST /consultations/{id}/answers` | Answers a question. Returns the next question, a danger notice or the end | API-18 |
| `POST /consultations/{id}/answers/undo` | Takes the last answer back | API-29 |
| `GET /consultations/{id}/result` | The likely illness, the reasons, the remedies, the medicines with their dose, and what was left out | API-19 |
| `POST /consultations/{id}/acknowledgement` | "I understand", after an advice to see a doctor | API-20 |

| The administrator | What it does | SRS |
|---|---|---|
| `POST /admin/clinical-data/imports` | Uploads a version of the medical data and checks it | API-22 |
| `GET /admin/clinical-data/imports/{id}` | Its report: every error with its file and row, and what changed | API-23 |
| `POST /admin/clinical-data/imports/{id}/activate` | Makes it the active version, if the safety suite passes at 100 % | API-24 |
| `GET /admin/audit-log` | What was done and when, without personal data | API-25 |

## An example: trouble breathing

With the server of the [README](../../README.md#getting-started) running, in a terminal of macOS, Linux or Git Bash. The replies are shortened.

```bash
API=http://127.0.0.1:8001/api/v1; JSON='Content-Type: application/json'

curl $API/auth/register -H "$JSON" -d '{"email": "demo@example.tn", "password": "correct-horse-1",
  "language": "fr", "isAdultConfirmed": true, "disclaimerVersion": "d-1",
  "consent": {"granted": true, "textVersion": "c-1"}}'
# {"userId": "e5ed…", "accessToken": "eyJh…", "refreshToken": "jAuY…", "expiresIn": 900}

ME="Authorization: Bearer <the accessToken>"
curl $API/profiles -H "$ME" -H "$JSON" -d '{"relation": "SELF", "fullName": "Demo", "sex": "M",
  "dateOfBirth": "1990-05-01", "weightKg": 75, "smokingStatus": "NEVER", "alcoholUse": "NONE",
  "allergiesNone": true, "conditionsNone": true, "medicationsNone": true}'
# {"profileId": "d883…", "version": 1, "ageYears": 36, "eligible": true}

curl $API/consultations -H "$ME" -H "$JSON" -d '{"profileId": "<the profileId>"}'
# {"consultationId": "31ce…", "dataStatus": "DRAFT", "step": {"type": "QUESTION", "question":
#   {"code": "Q_BREATHING_DIFFICULTY", "text": "Avez-vous du mal à respirer en ce moment ?"}}}

curl $API/consultations/<the consultationId>/answers -H "$ME" -H "$JSON" \
  -H "Idempotency-Key: 7d5e2c1a-3b4f-4a6d-9c8e-1f2a3b4c5d6e" \
  -d '{"questionCode": "Q_BREATHING_DIFFICULTY", "value": "YES"}'
# {"status": "AWAITING_ACK", "step": {"type": "RESULT", "dangerNotice": {"level": "EMERGENCY",
#   "emergencyNumbers": [190, 198]}}}

curl $API/consultations/<the consultationId>/result -H "$ME"
# {"resultType": "REFERRAL_DANGER", "remedies": [], "medicines": []}
```
