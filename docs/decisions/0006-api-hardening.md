# 6. API hardening: sign-in tokens, lockout, rate limits, body size and the security log

- **Status:** Accepted
- **Date:** 2026-12-12

## Context

ADR 0004 left out several v1 requirements to ship the MVP:

- SEC-01, API-02, API-03: a 15-minute JWT access token and a 30-day refresh token, rotated on use and stored hashed, as design ADR-15 proposed ([decisions and quality scenarios](../reference/decisions-and-quality-scenarios.md)). The MVP used opaque 12-hour session tokens;
- SEC-02, TC-SEC-07: after 5 failed logins for an email within 15 minutes, a 15-minute wait;
- §9.1 and SEC-12: 60 requests a minute per user, 10 a minute per IP address on the auth endpoints, 10 consultation starts an hour per user. All [Proposed], answered with 429 E-SYS-002 and `Retry-After`;
- SEC-09, TC-SEC-09: CORS disabled; bodies at most 1 MB, imports at most 10 MB [Proposed];
- SEC-13: security events logged with hashed ids only;
- SEC-07: secrets come only from the environment.

The server can run as several processes (ADR 0005 made the active clinical data work that way), and the project has no budget for extra services.

## Decision

1. **Access tokens are JWTs signed with HS256, written with the standard library** (`app/security.py`, about 30 lines).
   - The claims are `sub` (account id), `sid` (sign-in id), `iat` and `exp`, with `exp = iat + 900`. They hold no email or other personal data. The key is `SAHTI_JWT_SECRET`.
   - A token is accepted only if its header is, byte for byte, the one this server writes (`{"alg":"HS256","typ":"JWT"}`). So `alg: none` and algorithm swaps fail without any special case. The signature is compared in constant time.
   - Each request also checks that the sign-in is still open. That is one indexed query, made with the account lookup the server needs anyway for language, role and disclaimer. So logout, a revoked sign-in and account deletion stop an access token at once, not up to 15 minutes later.
   - *Not chosen:* PyJWT. It would add a dependency for a few lines of code, and its many options (algorithms, keys) are exactly what the fixed header removes.
2. **Refresh tokens are random values, stored only as SHA-256 hashes** (`refresh_tokens`).
   - Each one is 32 random bytes and lasts 30 days. `POST /auth/refresh` marks it used and returns a new pair for the same sign-in (rotation).
   - A used token that comes back must have been copied, so every token of that sign-in is deleted (reuse detection, as OWASP recommends). The use and the replacement are one transaction, and an `UPDATE … WHERE used_at IS NULL` decides which of two concurrent uses wins.
   - Used tokens are kept until they expire, so a replay is still recognised. Expired rows are deleted at each login.
   - Logout accepts the access token or the refresh token alone, because the access token may already have expired.
   - The `sessions` table of the MVP is dropped, so every user signs in again once.
3. **The lockout counts failures per email, over a sliding 15 minutes** (`app/limits.py`).
   - The key is an HMAC of the email, never the email itself. The 5th failure locks the email for 15 minutes, starting at that failure.
   - The lock is checked before the password, so even the right password waits and a locked email cannot be used to test passwords.
   - Unknown emails are counted and locked the same way. An unknown email is checked against a dummy password hash, so a login takes as long whether the account exists or not (SEC-01: no account enumeration).
   - A successful login clears the failures.
   - *Accepted risk:* anyone can lock someone else's email for 15 minutes. SEC-02 chose this; the 10-a-minute IP limit slows it down.
4. **Rate limits are counted in the database**, so all server processes share them.
   - Each limit is a fixed window in `rate_counters`. One `INSERT … ON CONFLICT … DO UPDATE` opens a window or adds to it. SQLite ≥ 3.24 and PostgreSQL both accept it (ADR-13). The keys are hashes.
   - The limits are:
     - 60 requests a minute per user, on every authenticated endpoint;
     - 10 a minute per IP address on register, login and refresh;
     - 10 consultation starts an hour per user, counted from the stored consultations, so no counter is needed;
     - 5 imports an hour per admin, counted from the audit log as before (ADR 0005).
   - The values are [Proposed] in the SRS, so the first three can be changed with `SAHTI_USER_REQUESTS_PER_MINUTE`, `SAHTI_AUTH_REQUESTS_PER_MINUTE` and `SAHTI_CONSULTATIONS_PER_HOUR`.
   - A fixed window can let up to twice the limit through at a window edge. That is accepted for these values.
   - The IP address is the one the server sees. Behind a reverse proxy, run uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy address>`. Otherwise every user shares the proxy's address and its 10-a-minute limit.
   - *Not chosen:* counters in memory (each process would count alone); Redis (an extra service, against the zero budget).
5. **The body size is checked from `Content-Length` before the body is read.**
   - At most 1 MB, or 10 MB on the import endpoint (was 16 MB). The server stops reading at the declared length, so the declaration bounds the body.
   - A chunked body has no declared length and is refused. The app, the web client and the admin tool never send one.
   - The answer is 400 E-VAL-001, or E-DATA-001 on the import endpoint, because the SRS error catalogue (§14) has no 413 code.
6. **CORS stays off.** No CORS middleware, so no `Access-Control-Allow-Origin` header is ever sent; a test checks this. The app and the admin tool are not browser origins (I5-Q7), and the web client is served from the API's own origin.
7. **The security log is the `sahti.security` logger.**
   - It records register, login success, failure, lock and blocked attempt, token refresh and reuse, logout, consent, account deletion, clinical import and activation, and every 401, 403 and 429 as `denied <status>`. The 401/403/429 counts come from these lines.
   - An account appears as an HMAC of its email, and a sign-in as a short hash of its id. Never an email, an account id or a token.
8. **A public deployment refuses the demo secrets.** With `SAHTI_PUBLIC_DEPLOYMENT=true`, the server does not start if `SAHTI_JWT_SECRET` or `SAHTI_FIELD_ENCRYPTION_KEY` is shorter than 12 characters or contains `change-me` (the demo defaults and the `.env.example` placeholders).

## Consequences

- No new dependency. Four tables are added (`refresh_tokens`, `login_failures`, `login_locks`, `rate_counters`) and `sessions` is dropped.
- The web client keeps both tokens. On E-AUTH-001 it refreshes once and repeats the request, with one refresh at a time, because a second use of the same refresh token would end the sign-in. Logout sends the refresh token too.
- The admin tool's token lasts 15 minutes; `login` again after that.
- Changing `SAHTI_JWT_SECRET` signs everyone out and resets the lockout counters, whose keys depend on it.
- Each authenticated request makes one small write (its rate counter) and one extra read (the sign-in check). That is fine for SQLite at course-demo scale. At pilot scale the counters can move to their own store without changing the API.
