"""Accounts: sign-up, sign-in, forgotten password, consent, disclaimer and deletion (API-01 – API-09, API-31)."""
from __future__ import annotations

import hmac
import logging
import re
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import Response

from app import audit, clock, limits
from app.db import Conflict
from app.errors import fail, invalid, too_many
from app.gates import ACCOUNT, access_claims, throttle, throttle_ip
from app.responses import (ConsentOut, DisclaimerAckOut, LanguageOut, MeOut, PasswordResetRequestedOut, RegisterOut,
                           TokensOut)
from app.schemas import (ConsentGrantIn, DisclaimerAckIn, LanguageIn, LoginIn, LogoutIn, PasswordIn, PasswordResetIn,
                         PasswordResetRequestIn, RefreshIn, RegisterIn)
from app.security import (ACCESS_SECONDS, RESET_DIGITS, easy_to_guess, hash_password, keyed_hash, new_reset_code,
                          new_token, outdated, password_slot, sign_access_token, token_hash, typed_code, verify_password)
from app.state import API, Api
from app.vault import tidy_email

router = APIRouter(prefix="/api/v1")
security_log = logging.getLogger("sahti.security")   # SEC-13: hashed ids only, never an email or a user id
REFRESH_DAYS = 30   # SEC-01: refresh tokens last 30 days, rotated on every use
# API-04 / API-31 (I11-Q13): 5 tries at 8 digits, 3 codes an hour. Someone who tries without rest is right once in 760 years.
RESET_MINUTES, RESET_TRIES, RESETS_PER_HOUR = 15, 5, 3
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]+$")


def account_hash(api: Api, email: str) -> str:
    """The email's hash for the lockout counters and the security log (SEC-02, SEC-13)."""
    return keyed_hash(api.settings.jwt_secret, "account:" + email)


def account_of(api: Api, email: str):
    return api.db.one("SELECT * FROM users WHERE email_key = ?", (api.vault.email_key(email),))


def email_of(api: Api, user) -> str:
    return api.vault.open(user["email_enc"], "users", user["id"])


def checked_email(typed: str) -> str:
    """§8.5: the email as it is stored and written to."""
    email = tidy_email(typed)
    if len(email) > 254 or not _EMAIL.match(email):
        invalid("email", "a valid email address of at most 254 characters")
    return email


def check_new_password(field: str, password: str, email: str) -> None:
    """§8.5. Only when a password is chosen: an older one still opens its account."""
    if not 8 <= len(password) <= 128:
        invalid(field, "8–128 characters")
    if easy_to_guess(password, email):
        invalid(field, "among the first ones that are tried", "E-VAL-004")


def check_password(api: Api, account: str, password: str, password_hash: str | None, now: datetime) -> None:
    """SEC-02: 5 wrong passwords for an account within 15 min lock it for 15 min (429 E-SYS-002), wherever the
    password is asked. `password_hash` is None for an unknown email, which gets the same answer in the same time."""
    wait = limits.locked_for(api.db, account, now)
    if wait:   # even the right password waits, so the lockout cannot be used to test passwords
        security_log.warning("login.blocked account=%s", account)
        too_many(wait, "too many failed logins: try again later")
    if verify_password(password, password_hash or api.dummy_hash) and password_hash:
        return
    security_log.info("login.failure account=%s", account)
    if limits.record_failure(api.db, account, now):
        security_log.warning("login.locked account=%s", account)
    fail("E-AUTH-003", 401)


def issue_tokens(api: Api, user_id: str, session_id: str | None = None, db=None) -> dict:
    """API-02 / API-03: a 15-minute access token and a 30-day refresh token for one sign-in (`sid`).
    Only the refresh token's hash is stored; the access token is checked by its signature."""
    now, refresh = clock.now(), new_token()
    session_id = session_id or uuid.uuid4().hex
    (db or api.db).execute("INSERT INTO refresh_tokens (token_hash, session_id, user_id, expires_at, used_at) "
                           "VALUES (?, ?, ?, ?, NULL)",
                           (token_hash(refresh), session_id, user_id, clock.iso(now + timedelta(days=REFRESH_DAYS))))
    epoch = int(now.timestamp())
    access = sign_access_token(api.settings.jwt_secret,
                               {"sub": user_id, "sid": session_id, "iat": epoch, "exp": epoch + ACCESS_SECONDS})
    return {"accessToken": access, "refreshToken": refresh, "expiresIn": ACCESS_SECONDS}


# ------------------------------------------------------------------ sign-up and sign-in
@router.post("/auth/register", status_code=201, responses={201: {"model": RegisterOut}},
             dependencies=[Depends(throttle_ip), Depends(password_slot)])
def register(body: RegisterIn, request: Request, api: Api = API):
    """API-01. The schema has checked the fields and the language (E-VAL-003)."""
    lang = request.state.lang = body.language
    email, password = checked_email(body.email), body.password
    check_new_password("password", password, email)
    if body.isAdultConfirmed is not True:
        fail("E-AUTH-005", 403)
    consented = body.consent.granted is True
    if body.disclaimerVersion != audit.DISCLAIMER_VERSION:
        fail("E-CONS-002", 403)
    email_key = api.vault.email_key(email)
    if api.db.one("SELECT id FROM users WHERE email_key = ?", (email_key,)):
        fail("E-AUTH-004", 409)
    user_id, now = uuid.uuid4().hex, clock.iso(clock.now())
    account = {"id": user_id, "audit_key": uuid.uuid4().hex}
    password_hash = hash_password(password)   # slow on purpose, so not while the database is locked
    try:
        with api.db.transaction() as tx:   # the account, its audit events (SEC-14) and its first sign-in together
            tx.execute("INSERT INTO users (id, email_key, email_enc, password_hash, language, consent_at, "
                       "disclaimer_at, disclaimer_version, audit_key, created_at) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (user_id, email_key, api.vault.seal(email, "users", user_id), password_hash, lang,
                        now if consented else None, now, audit.DISCLAIMER_VERSION, account["audit_key"], now))
            audit.record(tx, "REGISTER")
            if consented:
                audit.consent_event(tx, account, body.consent.textVersion, lang)
            audit.disclaimer_event(tx, account)
            tokens = issue_tokens(api, user_id, db=tx)
    except Conflict:   # the same email, signed up at the same moment
        fail("E-AUTH-004", 409)
    security_log.info("register account=%s", account_hash(api, email))
    return {"userId": user_id, **tokens, "consentActive": consented}


@router.post("/auth/login", responses={200: {"model": TokensOut}}, dependencies=[Depends(throttle_ip), Depends(password_slot)])
def login(body: LoginIn, api: Api = API):
    """API-02, with the lockout of SEC-02."""
    account, now = account_hash(api, tidy_email(body.email)), clock.now()
    row = account_of(api, body.email)
    check_password(api, account, body.password, row["password_hash"] if row else None, now)
    limits.forget(api.db, account)
    if outdated(row["password_hash"]):   # the password is known at this moment only
        api.db.execute("UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
                       (hash_password(body.password), row["id"], row["password_hash"]))
    api.db.execute("DELETE FROM refresh_tokens WHERE expires_at <= ?", (clock.iso(now),))   # housekeeping
    security_log.info("login.success account=%s", account)
    return issue_tokens(api, row["id"])


@router.post("/auth/refresh", responses={200: {"model": TokensOut}}, dependencies=[Depends(throttle_ip)])
def refresh(body: RefreshIn, api: Api = API):
    """API-03: a new pair for a valid refresh token, which is used up (rotation). A used token that comes back
    was copied, so the whole sign-in is revoked (OWASP refresh-token reuse detection)."""
    token = body.refreshToken
    if not token:
        fail("E-AUTH-001", 401)
    now, pair, row = clock.iso(clock.now()), None, None
    with api.db.transaction() as tx:
        row = tx.one("SELECT * FROM refresh_tokens WHERE token_hash = ?", (token_hash(token),))
        if row is not None and row["expires_at"] > now:
            used = tx.execute("UPDATE refresh_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL",
                              (now, row["token_hash"]))
            if used.rowcount == 1:
                pair = issue_tokens(api, row["user_id"], row["session_id"], tx)
            else:   # replayed: revoke every token of this sign-in
                tx.execute("DELETE FROM refresh_tokens WHERE session_id = ?", (row["session_id"],))
    if pair is None:
        if row is not None and row["expires_at"] > now:
            security_log.warning("token.reuse session=%s", api.log_hash(row["session_id"]))
        fail("E-AUTH-001", 401)
    security_log.info("token.refresh session=%s", api.log_hash(row["session_id"]))
    return pair


@router.post("/auth/logout", status_code=204)
def logout(request: Request, body: LogoutIn | None = None, api: Api = API):
    """Ends the sign-in: its access token stops at once and its refresh token is revoked. The refresh token
    alone is enough, for when the access token has already expired."""
    claims = access_claims(api, request)
    session_id = str(claims["sid"]) if claims else None
    token = body.refreshToken if body else None
    if session_id is None and token:
        row = api.db.one("SELECT session_id FROM refresh_tokens WHERE token_hash = ?", (token_hash(token),))
        session_id = row["session_id"] if row else None
    if session_id:
        api.db.execute("DELETE FROM refresh_tokens WHERE session_id = ?", (session_id,))
        security_log.info("logout session=%s", api.log_hash(session_id))
    return Response(status_code=204)


# ------------------------------------------------------------------ forgotten password
@router.post("/auth/password-reset-requests", status_code=202,
             responses={202: {"model": PasswordResetRequestedOut}}, dependencies=[Depends(throttle_ip)])
def request_password_reset(body: PasswordResetRequestIn, background: BackgroundTasks, api: Api = API):
    """API-04: a code for the email, if it has an account. An email without one gets the same reply, after the same
    work and with the same limit, so nobody learns who uses the app. The message goes out after the reply."""
    email, now = checked_email(body.email), clock.now()
    account, email_key = account_hash(api, email), api.vault.email_key(email)
    throttle(api, "reset:" + account, RESETS_PER_HOUR, 3600)
    user, code = account_of(api, email), new_reset_code()
    # Without an account, the hash of something that nobody can type is kept, so API-31 answers the same as well.
    kept = api.vault.lookup("reset", email_key, code if user else new_token())
    with api.db.transaction() as tx:
        tx.execute("DELETE FROM password_resets WHERE expires_at <= ? OR email_key = ?", (clock.iso(now), email_key))
        tx.execute("INSERT INTO password_resets (email_key, code_hash, expires_at, tries) VALUES (?, ?, ?, 0)",
                   (email_key, kept, clock.iso(now + timedelta(minutes=RESET_MINUTES))))
    security_log.info("password.reset_requested account=%s", account)
    if user:
        background.add_task(api.mailer.send_code, email, user["language"], code, RESET_MINUTES)
    return {"codeValidMinutes": RESET_MINUTES, "delivery": api.mailer.delivery}


@router.post("/auth/password-resets", status_code=204, dependencies=[Depends(throttle_ip), Depends(password_slot)])
def reset_password(body: PasswordResetIn, background: BackgroundTasks, api: Api = API):
    """API-31: a new password with the code of the message. The code serves once, for 15 minutes, and allows 5 tries.
    Every device is signed out, and the owner is told by email. A wrong code, an old one, one tried too often and an
    email without an account get the same answer (E-AUTH-006)."""
    email, code, now = checked_email(body.email), typed_code(body.code), clock.now()
    account, email_key = account_hash(api, email), api.vault.email_key(email)
    check_new_password("newPassword", body.newPassword, email)
    if len(code) != RESET_DIGITS:   # not a guess: a digit was forgotten
        invalid("code", f"{RESET_DIGITS} digits")
    password_hash = hash_password(body.newPassword)   # slow on purpose, so not while the database is locked
    typed, user = api.vault.lookup("reset", email_key, code), None
    with api.db.transaction() as tx:
        # The try is counted before the code is compared, so sending many at once gives no more tries.
        counted = tx.execute("UPDATE password_resets SET tries = tries + 1 WHERE email_key = ? AND tries < ? "
                             "AND expires_at > ?", (email_key, RESET_TRIES, clock.iso(now))).rowcount
        kept = tx.one("SELECT code_hash FROM password_resets WHERE email_key = ?", (email_key,)) if counted else None
        if kept and hmac.compare_digest(kept["code_hash"], typed):
            user = tx.one("SELECT * FROM users WHERE email_key = ?", (email_key,))
        if user:
            tx.execute("DELETE FROM password_resets WHERE email_key = ?", (email_key,))
            tx.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user["id"]))
            tx.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user["id"],))
            audit.record(tx, "PASSWORD_CHANGED", user)
    if not user:
        security_log.warning("password.reset_failed account=%s", account)
        fail("E-AUTH-006", 401)
    limits.forget(api.db, account)
    security_log.info("password.changed account=%s", account)
    background.add_task(api.mailer.send_changed, email, user["language"])
    return Response(status_code=204, background=background)


# ------------------------------------------------------------------ the account itself
@router.get("/me", responses={200: {"model": MeOut}})
def me(user=ACCOUNT, api: Api = API):
    return {"userId": user["id"], "email": email_of(api, user), "language": user["language"],
            "consentActive": bool(user["consent_at"]),
            "disclaimerVersionAcknowledged": user["disclaimer_version"],
            "currentDisclaimerVersion": audit.DISCLAIMER_VERSION}


@router.patch("/me", responses={200: {"model": LanguageOut}})
def update_me(body: LanguageIn, user=ACCOUNT, api: Api = API):
    """API-06. A language other than fr or ar is refused by the schema with E-VAL-003."""
    api.db.execute("UPDATE users SET language = ? WHERE id = ?", (body.language, user["id"]))
    return {"language": body.language}


@router.post("/me/consent", status_code=201, responses={201: {"model": ConsentOut}})
def give_consent(body: ConsentGrantIn, user=ACCOUNT, api: Api = API):
    """API-07 / FR-03: the consent and its audit event are written together."""
    if body.granted is not True:
        invalid("granted", "must be true")
    now = clock.iso(clock.now())
    with api.db.transaction() as tx:
        tx.execute("UPDATE users SET consent_at = ? WHERE id = ?", (now, user["id"]))
        consent_id = audit.consent_event(tx, user, body.textVersion, user["language"])
    security_log.info("consent.granted")
    return {"consentId": consent_id, "grantedAt": now}


@router.post("/me/disclaimer-ack", status_code=201, responses={201: {"model": DisclaimerAckOut}})
def acknowledge_disclaimer(body: DisclaimerAckIn, user=ACCOUNT, api: Api = API):
    """API-08 / FR-05: only the current version can be acknowledged (else 400 E-VAL-002). Open before the
    acknowledgement, like GET /me, so that the app can show a new version and send it. The acknowledgement
    and its audit event are written together."""
    if body.version != audit.DISCLAIMER_VERSION:
        invalid("version", f"must be the current version, {audit.DISCLAIMER_VERSION}", "E-VAL-002")
    with api.db.transaction() as tx:
        tx.execute("UPDATE users SET disclaimer_version = ?, disclaimer_at = ? WHERE id = ?",
                   (audit.DISCLAIMER_VERSION, clock.iso(clock.now()), user["id"]))
        ack_id = audit.disclaimer_event(tx, user)
    return {"ackId": ack_id}


@router.delete("/me", status_code=204)
def delete_me(body: PasswordIn, user=ACCOUNT, _slot=Depends(password_slot), api: Api = API):
    """API-09 / FR-04: with the password, everything of the user is erased in one transaction (AC-03), with the
    consent withdrawal and the deletion audited (SEC-14). The account row goes with its audit key, so its audit
    events, these two included, can no longer be linked to anyone."""
    account = account_hash(api, email_of(api, user))
    check_password(api, account, body.password, user["password_hash"], clock.now())
    with api.db.transaction() as tx:
        tx.execute("DELETE FROM password_resets WHERE email_key = ?", (user["email_key"],))
        tx.execute("DELETE FROM idempotency_keys WHERE consultation_id IN "
                   "(SELECT id FROM consultations WHERE user_id = ?)", (user["id"],))
        for table, column in (("consultations", "user_id"), ("profiles", "user_id"),
                              ("refresh_tokens", "user_id"), ("users", "id")):
            tx.execute(f"DELETE FROM {table} WHERE {column} = ?", (user["id"],))
        if user["consent_at"]:
            audit.record(tx, "CONSENT_WITHDRAWN", user, "Consent")
        audit.record(tx, "DELETE_ACCOUNT", user)
    limits.forget(api.db, account)
    security_log.info("account.deleted")
    return Response(status_code=204)
