"""FastAPI application: Sahti MVP API (SRS §9) and the web client.

Run locally:  uvicorn app.main:app --reload --app-dir backend --port 8001   →  http://127.0.0.1:8001/
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import logging
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile

from app import __version__, limits, profiles
from app.clinical import BundleError, Snapshot
from app.clinical_service import ActivationRefused, ClinicalDataService, UnknownImport
from app.config import Settings
from app.db import Database
from app.engine import consultation as cons
from app.engine.consultation import ConsultationError
from app.security import (ACCESS_SECONDS, FieldCipher, hash_password, keyed_hash, new_token, read_access_token,
                          sign_access_token, token_hash, verify_password)

CONSENT_VERSION, DISCLAIMER_VERSION = "c-1", "d-1"
EXPIRY_HOURS, REFRESH_DAYS = 24, 30   # SEC-01: refresh tokens last 30 days, rotated on every use
MB = 1024 * 1024
MAX_BODY_BYTES = 1 * MB               # SEC-09 [Proposed]: every request body; imports up to MAX_UPLOAD_BYTES
# Clinical data upload (API-22): a bundle is ~20 small CSV files. Larger bodies are refused (TC-SEC-09).
MAX_IMPORT_FILES, MAX_FILE_BYTES, MAX_UPLOAD_BYTES = 40, 2 * MB, 10 * MB
IMPORTS_PATH = "/api/v1/admin/clinical-data/imports"
IMPORTS_PER_HOUR = 5  # API-22 rate limit
AUDIT_PAGE_SIZE = 50
WEB_SRC = Path(__file__).resolve().parent.parent / "web"


def _web_dir() -> Path:
    """The un-built client is the default. SAHTI_WEB_DIST=1 serves the optional build, unless it is stale."""
    dist = WEB_SRC / "dist"
    if os.getenv("SAHTI_WEB_DIST", "").lower() not in {"1", "true", "yes"}:
        return WEB_SRC
    if not (dist / "index.html").exists():
        log.warning("SAHTI_WEB_DIST is set but backend/web/dist is missing; serving the source")
        return WEB_SRC
    newest_src = max(f.stat().st_mtime for f in WEB_SRC.rglob("*") if f.is_file() and dist not in f.parents)
    if newest_src > (dist / "build.json").stat().st_mtime:
        log.warning("backend/web/dist is older than the source; serving the source (run scripts/build_web.py)")
        return WEB_SRC
    return dist
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]+$")
MESSAGES = {  # SRS §14.2 (drafts; Arabic needs native review, DQ-03)
    "E-VAL-001": ("Vérifiez ce champ.", "يرجى التحقق من هذا الحقل."),
    "E-VAL-002": ("Cette valeur n'est pas acceptée.", "هذه القيمة غير مقبولة."),
    "E-VAL-003": ("Langue non prise en charge.", "اللغة غير مدعومة."),
    "E-AUTH-001": ("Veuillez vous reconnecter.", "يرجى تسجيل الدخول مجددًا."),
    "E-AUTH-002": ("Accès refusé.", "الوصول مرفوض."),
    "E-AUTH-003": ("Email ou mot de passe incorrect.", "البريد الإلكتروني أو كلمة المرور غير صحيحة."),
    "E-AUTH-004": ("Ce compte existe déjà.", "هذا الحساب موجود بالفعل."),
    "E-AUTH-005": ("Cette application est réservée aux adultes.", "هذا التطبيق مخصص للبالغين فقط."),
    "E-CONS-001": ("Votre accord est nécessaire pour enregistrer vos données de santé.", "موافقتك ضرورية لحفظ بياناتك الصحية."),
    "E-CONS-002": ("Veuillez lire et accepter l'avertissement.", "يرجى قراءة التنبيه والموافقة عليه."),
    "E-CONS-003": ("Consultation introuvable.", "الاستشارة غير موجودة."),
    "E-CONS-004": ("Profil introuvable.", "الملف غير موجود."),
    "E-CONS-005": ("Cette consultation est terminée.", "هذه الاستشارة منتهية."),
    "E-CONS-006": ("Veuillez d'abord terminer la confirmation.", "يرجى إكمال التأكيد أولًا."),
    "E-DATA-001": ("Import des données cliniques invalide.", "استيراد البيانات السريرية غير صالح."),  # admin only
    "E-DATA-002": ("Service temporairement indisponible.", "الخدمة غير متاحة مؤقتًا."),
    "E-DATA-003": ("Activation refusée.", "تم رفض التفعيل."),  # admin only: the detail names the failed check
    "E-SYS-002": ("Trop de demandes. Réessayez plus tard.", "طلبات كثيرة. حاول لاحقًا."),
    "E-SYS-001": ("Erreur technique. Réessayez.", "خطأ تقني. حاول مرة أخرى."),
}
log = logging.getLogger("sahti")
security_log = logging.getLogger("sahti.security")   # SEC-13: hashed ids only, never an email or a user id
_HASHED = re.compile(r"\.[0-9a-f]{8}\.(?:js|css)$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _short_hash(value: str) -> str:
    """consultationHash for logs (SRS §14.4): never the raw id, never a user id."""
    return hashlib.sha256(value.encode()).hexdigest()[:12]


class Api:
    """Holds the settings, the database, the cipher and the active clinical snapshot.

    The active data is the version the database marks ACTIVE (API-24), or else the bundle folder named
    by SAHTI_CLINICAL_BUNDLE (the DRAFT demo). ``snap`` reads it on every use, so an activation done by
    any server process is seen by all of them at once (FR-39: new consultations use the new version).
    """

    def __init__(self, settings: Settings):
        self.settings = settings.check()
        self.db = Database(settings.database_url)
        self.cipher = FieldCipher(settings.encryption_secret)
        self.clinical = ClinicalDataService(self.db, settings.public_deployment, settings.clinical_bundle)
        self.data_error = None
        # Unknown emails are checked against this hash, so a login takes as long whether the account exists or not.
        self.dummy_hash = hash_password(new_token())
        _ = self.snap  # load and validate now, so a problem is logged at start-up

    @property
    def snap(self) -> Snapshot | None:
        try:
            snap = self.clinical.load_active()
        except (BundleError, OSError) as exc:
            if str(exc) != self.data_error:  # log each new problem once, not on every request
                log.error("clinical data not active: %s", exc)
            self.data_error = str(exc)
            return None
        self.data_error = None
        return snap


def create_app(settings: Settings | None = None) -> FastAPI:
    api = Api(settings or Settings.from_env())
    app = FastAPI(title="Sahti API", version=__version__)
    app.state.api = api
    app.add_middleware(GZipMiddleware, minimum_size=1024)   # text assets and JSON are sent compressed

    # ------------------------------------------------------------------ errors and logging
    def trace_id(request: Request) -> str:
        """SRS §9.1 / NFR-OBS-01: one id per request, in the X-Trace-Id header, the error body and the log line."""
        if not hasattr(request.state, "trace_id"):
            request.state.trace_id = uuid.uuid4().hex[:16]
        return request.state.trace_id

    def error(request: Request, code: str, status: int, detail: str | None = None, details=None,
              headers: dict | None = None) -> JSONResponse:
        fr, ar = MESSAGES.get(code, MESSAGES["E-SYS-001"])
        lang = getattr(request.state, "lang", "fr")
        tid = trace_id(request)
        body = {"code": code, "message": ar if lang == "ar" else fr, "traceId": tid}
        if detail:
            body["detail"] = detail
        if details:
            body["details"] = details
        # Set here as well: the catch-all handler runs outside the logging middleware.
        return JSONResponse({"error": body}, status_code=status, headers={**(headers or {}), "X-Trace-Id": tid})

    @app.exception_handler(ConsultationError)
    async def _cons_error(request: Request, exc: ConsultationError):
        return error(request, exc.code, exc.status, exc.message, getattr(exc, "details", None),
                     getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return error(request, "E-VAL-001", 400)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        log.exception("unexpected error on %s trace=%s", request.url.path, trace_id(request))
        return error(request, "E-SYS-001", 500)

    def body_too_large(request: Request) -> JSONResponse | None:
        """SEC-09 / TC-SEC-09: bodies over 1 MB (imports: 10 MB) are refused before they are read. The size must be
        declared: the server stops reading at Content-Length, so a declared size bounds the body. Chunked bodies
        have no declared size and are refused (the app, the web client and the admin tool never send them)."""
        if not request.url.path.startswith("/api/"):
            return None
        upload = request.url.path == IMPORTS_PATH
        limit, code = (MAX_UPLOAD_BYTES, "E-DATA-001") if upload else (MAX_BODY_BYTES, "E-VAL-001")
        if "transfer-encoding" in request.headers:
            return error(request, code, 400, "send the body with a Content-Length header (chunked bodies are refused)")
        declared = request.headers.get("content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > limit):
            return error(request, code, 400, f"the request body is larger than {limit // MB} MB")
        return None

    @app.middleware("http")
    async def _log_requests(request: Request, call_next):
        start = time.perf_counter()
        tid = trace_id(request)
        response = body_too_large(request) or await call_next(request)
        response.headers["X-Trace-Id"] = tid
        path = request.url.path
        if path.startswith(("/static/vendor/", "/static/fonts/")) or _HASHED.search(path):   # names carry the version
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.startswith("/static/") or path == "/":
            response.headers["Cache-Control"] = "no-cache"   # revalidate app code on every load
        if request.url.path.startswith("/api/"):
            # Path with ids hashed, status and latency only — never a body (NFR-09).
            path = re.sub(r"[0-9a-f]{32}", lambda m: "#" + _short_hash(m.group(0)), request.url.path)
            log.info("%s %s %s %.0fms trace=%s", request.method, path, response.status_code,
                     (time.perf_counter() - start) * 1000, tid)
            if response.status_code in (401, 403, 429):   # SEC-13: refused requests are counted from these lines
                security_log.warning("denied %s %s %s trace=%s", response.status_code, request.method, path, tid)
        return response

    # ------------------------------------------------------------------ helpers
    def fail(code: str, status: int, detail: str | None = None):
        raise ConsultationError(code, status, detail or code)

    def need_data() -> Snapshot:
        snap = api.snap
        if snap is None:
            fail("E-DATA-002", 503, "no active clinical data")
        return snap

    def current_user(request: Request, need_disclaimer: bool = True, role: str | None = "USER"):
        """The caller's account. `role` (SEC-03): patient endpoints need USER, so an ADMIN account cannot read
        patient data; admin endpoints need ADMIN; None = any role (own account, logout, reference lists)."""
        claims = access_claims(request)
        # The sign-in must still be open (not logged out, not revoked after a replayed refresh token, account
        # not deleted), so a revoked access token stops at once instead of after its 15 minutes.
        row = api.db.one("SELECT u.* FROM users u WHERE u.id = ? AND EXISTS (SELECT 1 FROM refresh_tokens r "
                         "WHERE r.session_id = ? AND r.user_id = u.id AND r.used_at IS NULL AND r.expires_at > ?)",
                         (str(claims.get("sub")), str(claims.get("sid")), _iso(_now()))) if claims else None
        if row is None:
            fail("E-AUTH-001", 401)
        request.state.lang = row["language"]
        throttle("user:" + _short_hash(row["id"]), api.settings.user_requests_per_minute, 60)
        if role is not None and row["role"] != role:
            fail("E-AUTH-002", 403)
        if need_disclaimer and not row["disclaimer_at"]:
            fail("E-CONS-002", 403)
        return row

    def actor_hash(user) -> str:
        """AuditEvent.actorHash (§8.1): HMAC of the account id with the account's own audit key."""
        return hmac.new(user["audit_key"].encode(), user["id"].encode(), hashlib.sha256).hexdigest()

    def access_claims(request: Request) -> dict | None:
        header = request.headers.get("authorization", "")
        token = header[7:] if header.lower().startswith("bearer ") else ""
        return read_access_token(api.settings.jwt_secret, token, int(_now().timestamp())) if token else None

    def issue_tokens(user_id: str, session_id: str | None = None, db=None) -> dict:
        """API-02 / API-03: a 15-minute access token and a 30-day refresh token for one sign-in (`sid`).
        Only the refresh token's hash is stored; the access token is checked by its signature."""
        now, refresh = _now(), new_token()
        session_id = session_id or uuid.uuid4().hex
        (db or api.db).execute("INSERT INTO refresh_tokens (token_hash, session_id, user_id, expires_at, used_at) "
                               "VALUES (?, ?, ?, ?, NULL)",
                               (token_hash(refresh), session_id, user_id, _iso(now + timedelta(days=REFRESH_DAYS))))
        epoch = int(now.timestamp())
        access = sign_access_token(api.settings.jwt_secret,
                                   {"sub": user_id, "sid": session_id, "iat": epoch, "exp": epoch + ACCESS_SECONDS})
        return {"accessToken": access, "refreshToken": refresh, "expiresIn": ACCESS_SECONDS}

    def too_many(wait: int, detail: str):
        """§9.1: 429 E-SYS-002 with Retry-After (seconds)."""
        exc = ConsultationError("E-SYS-002", 429, detail)
        exc.headers = {"Retry-After": str(wait)}
        raise exc

    def throttle(bucket: str, limit: int, window_seconds: int) -> None:
        wait = limits.hit(api.db, bucket, limit, window_seconds, _now())
        if wait:
            too_many(wait, f"at most {limit} requests per {window_seconds} seconds")

    def throttle_ip(request: Request) -> None:
        """§9.1: auth endpoints, 10 requests per minute per IP address. Behind a reverse proxy, run uvicorn with
        --proxy-headers so that this is the caller's address, not the proxy's."""
        ip = request.client.host if request.client else "unknown"
        throttle("ip:" + keyed_hash(api.settings.jwt_secret, ip), api.settings.auth_requests_per_minute, 60)

    def account_hash(email: str) -> str:
        """The email's hash for the lockout counters and the security log (SEC-02, SEC-13)."""
        return keyed_hash(api.settings.jwt_secret, "account:" + email)

    def audit(action: str, summary: str = "") -> None:
        """Account events: no actor hash, so they cannot be linked to a person once the account is erased."""
        api.db.execute("INSERT INTO audit_events (actor_type, actor_hash, action, summary, created_at) "
                       "VALUES (?, ?, ?, ?, ?)", ("USER", None, action, summary, _iso(_now())))

    def load_profile(user, profile_id: str) -> dict:
        row = api.db.one("SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user["id"]))
        if row is None:
            fail("E-CONS-004", 404, "profile not found")
        return api.cipher.decrypt(row["data_enc"])

    def load_consultation(user, consultation_id: str):
        row = api.db.one("SELECT * FROM consultations WHERE id = ? AND user_id = ?", (consultation_id, user["id"]))
        if row is None:
            fail("E-CONS-003", 404)
        return row, api.cipher.decrypt(row["state_enc"])

    def save_consultation(row_id: str, state: dict, version: int) -> None:
        completed = _iso(_now()) if state["status"] != "IN_PROGRESS" else None
        result_type = (state.get("result") or {}).get("resultType")
        api.db.execute("UPDATE consultations SET status = ?, result_type = ?, completed_at = COALESCE(completed_at, ?), "
                       "state_enc = ?, version = ? WHERE id = ?",
                       (state["status"], result_type, completed, api.cipher.encrypt(state), version + 1, row_id))

    def snap_for(state: dict) -> Snapshot:
        """In-progress consultations keep their data version (FR-39)."""
        snap = need_data()
        if snap.version != state["dataVersion"]:
            try:
                return api.clinical.load_version(state["dataVersion"])
            except (BundleError, OSError):
                log.error("data version %s of an in-progress consultation cannot be loaded", state["dataVersion"])
                fail("E-DATA-002", 503)
        return snap

    def known_names(user) -> list:
        rows = api.db.all("SELECT data_enc FROM profiles WHERE user_id = ?", (user["id"],))
        return [api.cipher.decrypt(r["data_enc"])["fullName"] for r in rows]

    def expire_old(user) -> None:
        """FR-23: an unfinished consultation older than 24 h becomes ABANDONED."""
        limit = _iso(_now() - timedelta(hours=EXPIRY_HOURS))
        api.db.execute("UPDATE consultations SET status = 'ABANDONED' WHERE user_id = ? AND status = 'IN_PROGRESS' "
                       "AND started_at < ?", (user["id"], limit))

    # ------------------------------------------------------------------ health and auth
    @app.get("/api/v1/health")
    def health() -> dict:
        """Liveness check (API-26). Never returns personal data."""
        snap = api.snap
        return {"status": "ok", "activeDataVersion": snap.version if snap else None,
                "dataStatus": snap.review_status if snap else None, "modelVersion": cons.MODEL_VERSION}

    @app.post("/api/v1/auth/register", status_code=201)
    def register(body: dict, request: Request):
        throttle_ip(request)
        lang = body.get("language")
        request.state.lang = lang if lang in ("fr", "ar") else "fr"
        if lang not in ("fr", "ar"):
            fail("E-VAL-003", 400)
        email = str(body.get("email", "")).strip().lower()
        password = str(body.get("password", ""))
        if len(email) > 254 or not _EMAIL.match(email):
            fail("E-VAL-001", 400, "email")
        if not 8 <= len(password) <= 128:
            fail("E-VAL-001", 400, "password must be 8–128 characters")
        if body.get("isAdultConfirmed") is not True:
            fail("E-AUTH-005", 403)
        consent = body.get("consent") or {}
        if body.get("disclaimerVersion") != DISCLAIMER_VERSION:
            fail("E-CONS-002", 403)
        if api.db.one("SELECT id FROM users WHERE email = ?", (email,)):
            fail("E-AUTH-004", 409)
        user_id, now = uuid.uuid4().hex, _iso(_now())
        api.db.execute("INSERT INTO users (id, email, password_hash, language, consent_at, disclaimer_at, audit_key, "
                       "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (user_id, email, hash_password(password), lang,
                        now if consent.get("granted") is True else None, now, uuid.uuid4().hex, now))
        audit("REGISTER")
        security_log.info("register account=%s", account_hash(email))
        return {"userId": user_id, **issue_tokens(user_id), "consentActive": consent.get("granted") is True}

    @app.post("/api/v1/auth/login")
    def login(body: dict, request: Request):
        """API-02. SEC-02: 5 failed logins for an email within 15 min lock it for 15 min (429 E-SYS-002)."""
        throttle_ip(request)
        email = str(body.get("email", "")).strip().lower()
        account, now = account_hash(email), _now()
        wait = limits.locked_for(api.db, account, now)
        if wait:   # even the right password waits, so the lockout cannot be used to test passwords
            security_log.warning("login.blocked account=%s", account)
            too_many(wait, "too many failed logins: try again later")
        row = api.db.one("SELECT * FROM users WHERE email = ?", (email,))
        password_ok = verify_password(str(body.get("password", "")), row["password_hash"] if row else api.dummy_hash)
        if row is None or not password_ok:
            security_log.info("login.failure account=%s", account)
            if limits.record_failure(api.db, account, now):
                security_log.warning("login.locked account=%s", account)
            fail("E-AUTH-003", 401)  # same answer for unknown email and wrong password
        limits.forget(api.db, account)
        api.db.execute("DELETE FROM refresh_tokens WHERE expires_at <= ?", (_iso(now),))   # housekeeping
        security_log.info("login.success account=%s", account)
        return issue_tokens(row["id"])

    @app.post("/api/v1/auth/refresh")
    def refresh(body: dict, request: Request):
        """API-03: a new pair for a valid refresh token, which is used up (rotation). A used token that comes back
        was copied, so the whole sign-in is revoked (OWASP refresh-token reuse detection)."""
        throttle_ip(request)
        token = body.get("refreshToken")
        if not isinstance(token, str) or not token:
            fail("E-AUTH-001", 401)
        now, pair, row = _iso(_now()), None, None
        with api.db.transaction() as tx:
            row = tx.one("SELECT * FROM refresh_tokens WHERE token_hash = ?", (token_hash(token),))
            if row is not None and row["expires_at"] > now:
                used = tx.execute("UPDATE refresh_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL",
                                  (now, row["token_hash"]))
                if used.rowcount == 1:
                    pair = issue_tokens(row["user_id"], row["session_id"], tx)
                else:   # replayed: revoke every token of this sign-in
                    tx.execute("DELETE FROM refresh_tokens WHERE session_id = ?", (row["session_id"],))
        if pair is None:
            if row is not None and row["expires_at"] > now:
                security_log.warning("token.reuse session=%s", _short_hash(row["session_id"]))
            fail("E-AUTH-001", 401)
        security_log.info("token.refresh session=%s", _short_hash(row["session_id"]))
        return pair

    @app.post("/api/v1/auth/logout", status_code=204)
    def logout(request: Request, body: dict | None = None):
        """Ends the sign-in: its access token stops at once and its refresh token is revoked. The refresh token
        alone is enough, for when the access token has already expired."""
        claims = access_claims(request)
        session_id = str(claims["sid"]) if claims else None
        token = (body or {}).get("refreshToken")
        if session_id is None and isinstance(token, str) and token:
            row = api.db.one("SELECT session_id FROM refresh_tokens WHERE token_hash = ?", (token_hash(token),))
            session_id = row["session_id"] if row else None
        if session_id:
            api.db.execute("DELETE FROM refresh_tokens WHERE session_id = ?", (session_id,))
            security_log.info("logout session=%s", _short_hash(session_id))
        return Response(status_code=204)

    @app.get("/api/v1/me")
    def me(request: Request):
        user = current_user(request, need_disclaimer=False, role=None)
        return {"userId": user["id"], "email": user["email"], "language": user["language"],
                "consentActive": bool(user["consent_at"]),
                "disclaimerVersionAcknowledged": DISCLAIMER_VERSION if user["disclaimer_at"] else None,
                "currentDisclaimerVersion": DISCLAIMER_VERSION}

    @app.patch("/api/v1/me")
    def update_me(body: dict, request: Request):
        user = current_user(request, need_disclaimer=False, role=None)
        if body.get("language") not in ("fr", "ar"):
            fail("E-VAL-003", 400)
        api.db.execute("UPDATE users SET language = ? WHERE id = ?", (body["language"], user["id"]))
        return {"language": body["language"]}

    @app.post("/api/v1/me/consent", status_code=201)
    def give_consent(body: dict, request: Request):
        user = current_user(request, need_disclaimer=False, role=None)
        if body.get("granted") is not True:
            fail("E-VAL-001", 400)
        now = _iso(_now())
        api.db.execute("UPDATE users SET consent_at = ? WHERE id = ?", (now, user["id"]))
        security_log.info("consent.granted")
        return {"consentId": uuid.uuid4().hex, "grantedAt": now}

    @app.delete("/api/v1/me")
    def delete_me(body: dict, request: Request):
        """API-09 / FR-04: with the password, everything of the user is erased (AC-03)."""
        user = current_user(request, need_disclaimer=False, role=None)
        if not verify_password(str(body.get("password", "")), user["password_hash"]):
            fail("E-AUTH-003", 401)
        for table, column in (("consultations", "user_id"), ("profiles", "user_id"), ("refresh_tokens", "user_id"),
                              ("users", "id")):
            api.db.execute(f"DELETE FROM {table} WHERE {column} = ?", (user["id"],))
        limits.forget(api.db, account_hash(user["email"]))
        audit("DELETE_ACCOUNT")
        security_log.info("account.deleted")
        return Response(status_code=204)

    # ------------------------------------------------------------------ reference data and profiles
    @app.get("/api/v1/reference/terms")
    def terms(request: Request, kind: str, q: str = ""):
        user = current_user(request, role=None)
        snap = need_data()
        lang = user["language"]
        q = q.strip().lower()
        items = [{"code": t.code, "label": t.label[lang]} for t in snap.terms.values() if t.kind == kind
                 and (not q or q in t.label["fr"].lower() or q in t.label["ar"] or any(q in s for s in t.synonyms))]
        return {"dataVersion": snap.version, "items": items[:50]}

    @app.get("/api/v1/profiles")
    def list_profiles(request: Request):
        user = current_user(request)
        snap = need_data()
        expire_old(user)
        rows = api.db.all("SELECT * FROM profiles WHERE user_id = ? ORDER BY created_at", (user["id"],))
        items = []
        for row in rows:
            data = api.cipher.decrypt(row["data_enc"])
            expired = api.db.all("SELECT id, started_at FROM consultations WHERE profile_id = ? AND status = 'ABANDONED' "
                                 "AND expiry_notified = 0", (row["id"],))
            api.db.execute("UPDATE consultations SET expiry_notified = 1 WHERE profile_id = ? AND status = 'ABANDONED'",
                           (row["id"],))
            items.append({**profiles.summary(row["id"], data, snap),
                          "expiredConsultations": [{"consultationId": e["id"], "startedAt": e["started_at"]}
                                                   for e in expired]})
        return {"items": items}

    @app.post("/api/v1/profiles", status_code=201)
    def create_profile(body: dict, request: Request):
        user = current_user(request)
        if not user["consent_at"]:
            fail("E-CONS-001", 403)
        clean = profiles.validate(body, need_data())
        if clean["relation"] == "SELF" and api.db.one(
                "SELECT id FROM profiles WHERE user_id = ? AND relation = 'SELF'", (user["id"],)):
            fail("E-VAL-001", 400, "you already have your own profile")
        profile_id, now = uuid.uuid4().hex, _iso(_now())
        api.db.execute("INSERT INTO profiles VALUES (?, ?, ?, ?, 1, ?, ?)",
                       (profile_id, user["id"], clean["relation"], api.cipher.encrypt(clean), now, now))
        return {"profileId": profile_id, "version": 1, **profiles.summary(profile_id, clean, api.snap)}

    @app.get("/api/v1/profiles/{profile_id}")
    def get_profile(profile_id: str, request: Request):
        user = current_user(request)
        return {"profileId": profile_id, **load_profile(user, profile_id)}

    @app.put("/api/v1/profiles/{profile_id}")
    def update_profile(profile_id: str, body: dict, request: Request):
        user = current_user(request)
        if not user["consent_at"]:
            fail("E-CONS-001", 403)
        old = load_profile(user, profile_id)
        clean = profiles.validate(body, need_data(), relation=old["relation"])
        row = api.db.one("SELECT version FROM profiles WHERE id = ?", (profile_id,))
        api.db.execute("UPDATE profiles SET data_enc = ?, version = ?, updated_at = ? WHERE id = ?",
                       (api.cipher.encrypt(clean), row["version"] + 1, _iso(_now()), profile_id))
        return {"version": row["version"] + 1}

    @app.delete("/api/v1/profiles/{profile_id}", status_code=204)
    def delete_profile(profile_id: str, request: Request):
        user = current_user(request)
        load_profile(user, profile_id)
        api.db.execute("DELETE FROM consultations WHERE profile_id = ?", (profile_id,))
        api.db.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
        return Response(status_code=204)

    # ------------------------------------------------------------------ consultations
    def consultation_reply(consultation_id: str, state: dict, snap: Snapshot, extra: dict | None = None) -> dict:
        return {"consultationId": consultation_id, "status": state["status"], "pendingStep": state["pendingStep"],
                "dataStatus": state["dataStatus"], "step": cons.step_view(snap, state), **(extra or {})}

    def starts_limit(user) -> None:
        """SEC-12 / §9.1: 10 consultations per hour per user, counted from the stored consultations so every server
        process agrees."""
        limit, now = api.settings.consultations_per_hour, _now()
        recent = api.db.all("SELECT started_at FROM consultations WHERE user_id = ? AND started_at > ? "
                            "ORDER BY started_at", (user["id"], _iso(now - timedelta(hours=1))))
        if len(recent) >= limit:
            oldest = datetime.fromisoformat(recent[-limit]["started_at"])
            too_many(int((oldest + timedelta(hours=1) - now).total_seconds()) + 1,
                     f"at most {limit} consultations per hour")

    @app.post("/api/v1/consultations", status_code=201)
    def start_consultation(body: dict, request: Request):
        user = current_user(request)
        if not user["consent_at"]:
            fail("E-CONS-001", 403)
        snap = need_data()
        profile = load_profile(user, str(body.get("profileId")))
        starts_limit(user)
        if body.get("weightKg") is not None:  # SCR-15: weight re-confirmed before this consultation
            try:
                profile["weightKg"] = float(body["weightKg"])
            except (TypeError, ValueError):
                fail("E-VAL-001", 400, "weightKg")
        if "weightUncertain" in body:
            profile["weightUncertain"] = bool(body["weightUncertain"])
        reconfirmed = body.get("pregnancyReconfirmed")
        if reconfirmed not in (None, "YES", "NO", "NOT_SURE"):
            fail("E-VAL-001", 400, "pregnancyReconfirmed")
        state = cons.start(snap, profiles.for_engine(profile), user["language"], reconfirmed)
        consultation_id, now = uuid.uuid4().hex, _iso(_now())
        api.db.execute("INSERT INTO consultations (id, user_id, profile_id, status, result_type, started_at, "
                       "completed_at, state_enc, version) VALUES (?, ?, ?, ?, NULL, ?, NULL, ?, 0)",
                       (consultation_id, user["id"], body["profileId"], "IN_PROGRESS", now, api.cipher.encrypt(state)))
        save_consultation(consultation_id, state, 0)
        log.info("consultation started #%s", _short_hash(consultation_id))
        return consultation_reply(consultation_id, state, snap)

    @app.get("/api/v1/consultations/{consultation_id}")
    def get_consultation(consultation_id: str, request: Request):
        user = current_user(request)
        row, state = load_consultation(user, consultation_id)
        if row["status"] == "ABANDONED":
            state["status"] = "ABANDONED"
            return {"consultationId": consultation_id, "status": "ABANDONED"}
        snap = snap_for(state)
        return consultation_reply(consultation_id, state, snap, {
            "answers": [{"seq": e["seq"], "questionCode": e["questionCode"]} for e in state["log"]]})

    def mutate(consultation_id: str, request: Request, action):
        user = current_user(request)
        row, state = load_consultation(user, consultation_id)
        if row["status"] == "ABANDONED":
            fail("E-CONS-005", 409, "this consultation expired")
        snap = snap_for(state)
        extra = action(snap, state, user) or {}
        save_consultation(consultation_id, state, row["version"])
        return consultation_reply(consultation_id, state, snap, extra)

    @app.post("/api/v1/consultations/{consultation_id}/description")
    def describe(consultation_id: str, body: dict, request: Request):
        def action(snap, state, user):
            out = cons.describe(snap, state, str(body.get("text", "")), known_names(user))
            out.pop("step", None)
            return out
        return mutate(consultation_id, request, action)

    @app.post("/api/v1/consultations/{consultation_id}/description/confirmations")
    def confirm(consultation_id: str, body: dict, request: Request):
        items = body.get("items") or []
        confirmed = [i.get("questionCode") for i in items if i.get("confirmed") is True]
        return mutate(consultation_id, request, lambda snap, state, user: cons.confirm_converted(snap, state, confirmed) and None)

    @app.post("/api/v1/consultations/{consultation_id}/answers")
    def answer(consultation_id: str, body: dict, request: Request):
        return mutate(consultation_id, request,
                      lambda snap, state, user: cons.answer(snap, state, body.get("questionCode"), body.get("value")) and None)

    @app.post("/api/v1/consultations/{consultation_id}/answers/undo")
    def undo(consultation_id: str, request: Request):
        return mutate(consultation_id, request, lambda snap, state, user: cons.undo(snap, state) and None)

    @app.get("/api/v1/consultations/{consultation_id}/result")
    def result(consultation_id: str, request: Request):
        user = current_user(request)
        row, state = load_consultation(user, consultation_id)
        if row["status"] in ("IN_PROGRESS", "ABANDONED"):
            fail("E-CONS-005" if row["status"] == "ABANDONED" else "E-CONS-006", 409, "no result yet")
        try:
            view = cons.result_view(snap_for(state), state)
        except Exception:  # NFR-17 / E-SYS-003: never a bare error screen
            log.exception("result assembly failed #%s", _short_hash(consultation_id))
            lang = state.get("language", "fr")
            view = {"resultType": "REFERRAL_FAILURE", "message": cons.REFERRAL_MESSAGES["REFERRAL_FAILURE"][lang],
                    "remedies": [], "medicines": [], "dangerNotice": cons.danger_notice(state),
                    "disclaimer": cons.DISCLAIMER[lang], "dataStatus": state.get("dataStatus")}
        profile_row = api.db.one("SELECT data_enc FROM profiles WHERE id = ?", (row["profile_id"],))
        name = api.cipher.decrypt(profile_row["data_enc"])["fullName"] if profile_row else ""
        return {**view, "consultationId": consultation_id, "status": row["status"], "startedAt": row["started_at"],
                "completedAt": row["completed_at"], "profileName": name}

    @app.post("/api/v1/consultations/{consultation_id}/acknowledgement")
    def acknowledgement(consultation_id: str, request: Request):
        user = current_user(request)
        row, state = load_consultation(user, consultation_id)
        cons.acknowledge(state)
        save_consultation(consultation_id, state, row["version"])
        return {"status": "COMPLETED"}

    @app.get("/api/v1/profiles/{profile_id}/consultations")
    def history(profile_id: str, request: Request, page: int = 1):
        user = current_user(request)
        load_profile(user, profile_id)
        expire_old(user)
        rows = api.db.all("SELECT * FROM consultations WHERE profile_id = ? ORDER BY started_at DESC",
                          (profile_id,))
        active = api.snap
        items = []
        for row in rows:
            state = api.cipher.decrypt(row["state_enc"])
            res = state.get("result") or {}
            group = res.get("group") or []
            illness = None
            if group and active and group[0] in active.illnesses:
                illness = active.illnesses[group[0]].label[user["language"]]
            items.append({"consultationId": row["id"], "startedAt": row["started_at"], "status": row["status"],
                          "resultType": row["result_type"], "illness": illness,
                          "dangerLevel": state.get("dangerLevel", "NONE")})
        size = 20
        return {"items": items[(page - 1) * size: page * size], "page": page, "pageSize": size, "total": len(items)}


    # ------------------------------------------------------------------ administration (API-22 – API-25)
    # No admin screen (I5-Q7): the command-line tool `python -m app.admin_cli` calls these endpoints.
    def admin_user(request: Request):
        return current_user(request, need_disclaimer=False, role="ADMIN")

    def rate_limit(user) -> None:
        """API-22 / SRS §9.1: 5 imports per hour per administrator, counted from the audit log (so every server
        process shares it); over the limit → 429 E-SYS-002 with Retry-After."""
        recent = api.clinical.recent_imports(actor_hash(user))
        if len(recent) >= IMPORTS_PER_HOUR:
            oldest = recent[-IMPORTS_PER_HOUR]
            wait = int((oldest + timedelta(hours=1) - _now()).total_seconds()) + 1
            exc = ConsultationError("E-SYS-002", 429, f"at most {IMPORTS_PER_HOUR} imports per hour")
            exc.headers = {"Retry-After": str(min(max(wait, 1), 3600))}
            raise exc

    @app.post(IMPORTS_PATH, status_code=202)
    async def import_clinical_data(request: Request):
        """API-22: one file per CSV plus manifest.csv. The bundle is checked at once; its report is API-23."""
        admin = admin_user(request)
        if not request.headers.get("content-type", "").startswith("multipart/form-data"):
            fail("E-DATA-001", 400, "send the bundle as multipart/form-data, one file per CSV")
        # The size must be declared, and the server cuts the body at the declared length: without this, a chunked
        # upload would be spooled to disk in full before the per-file limit below could refuse it (TC-SEC-09).
        try:
            declared = int(request.headers["content-length"])
        except (KeyError, ValueError):
            fail("E-DATA-001", 400, "send the upload with a Content-Length header (chunked uploads are refused)")
        if declared > MAX_UPLOAD_BYTES:
            fail("E-DATA-001", 400, f"the upload is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
        rate_limit(admin)
        try:
            form = await request.form(max_files=MAX_IMPORT_FILES, max_fields=0, max_part_size=MAX_FILE_BYTES)
        except Exception:
            fail("E-DATA-001", 400, f"not a valid multipart upload (at most {MAX_IMPORT_FILES} files, files only)")
        files, total = {}, 0
        try:
            for _field, part in form.multi_items():
                if not isinstance(part, UploadFile) or not part.filename:
                    fail("E-DATA-001", 400, "only files are accepted")
                name = PurePosixPath(part.filename.replace("\\", "/")).name
                if name in files:
                    fail("E-DATA-001", 400, f"{name} is sent twice")
                data = await part.read(MAX_FILE_BYTES + 1)
                if len(data) > MAX_FILE_BYTES:
                    fail("E-DATA-001", 400, f"{name} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
                total += len(data)
                if total > MAX_UPLOAD_BYTES:
                    fail("E-DATA-001", 400, "the upload is too large")
                files[name] = data
        finally:
            await form.close()
        if not files:
            fail("E-DATA-001", 400, "no file was sent")
        import_id = api.clinical.import_bundle(files, actor_hash(admin))
        security_log.info("clinical.import #%s stored", _short_hash(import_id))
        return JSONResponse({"importId": import_id}, status_code=202)

    @app.get("/api/v1/admin/clinical-data/imports/{import_id}")
    def clinical_import_report(import_id: str, request: Request):
        """API-23: VALID or INVALID, every error with file, row and column, and the diff with the active version."""
        admin_user(request)
        try:
            return api.clinical.report(import_id)
        except UnknownImport:
            fail("E-VAL-001", 400, "unknown importId")

    @app.post("/api/v1/admin/clinical-data/imports/{import_id}/activate")
    def activate_clinical_data(import_id: str, request: Request):
        """API-24: the FR-39 gate, then the switch. New consultations use the new version; in-progress ones keep
        theirs (snap_for)."""
        admin = admin_user(request)
        try:
            snap, activated_at = api.clinical.activate(import_id, actor_hash(admin))
        except UnknownImport:
            fail("E-VAL-001", 400, "unknown importId")
        except ActivationRefused as refused:
            api.clinical.record_refusal(import_id, actor_hash(admin), refused)
            exc = ConsultationError("E-DATA-003", 409, f"{refused.check}: {refused.detail}")
            exc.details = {"failedCheck": refused.check, "problems": refused.details}
            raise exc from None
        security_log.info("clinical.activate version=%s (%s)", snap.version, snap.review_status)
        return {"dataVersion": snap.version, "activatedAt": activated_at}

    def _bound(value: str | None, name: str, end_of_day: bool) -> str | None:
        if value is None:
            return None
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            fail("E-VAL-001", 400, f"{name} must be an ISO 8601 date or date-time")
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        if end_of_day and len(value) == 10:  # a date alone: the whole day is included
            moment += timedelta(days=1) - timedelta(seconds=1)
        return _iso(moment.astimezone(timezone.utc))

    @app.get("/api/v1/admin/audit-log")
    def audit_log(request: Request, page: int = 1, action: str | None = None,
                  date_from: str | None = Query(None, alias="from"), date_to: str | None = Query(None, alias="to")):
        """API-25: audit events, newest first, 50 per page. Events hold no personal data (P1, §8.8)."""
        admin_user(request)
        if page < 1:
            fail("E-VAL-001", 400, "page")
        where, params = [], []
        if action:
            where.append("action = ?")
            params.append(action)
        start, end = _bound(date_from, "from", False), _bound(date_to, "to", True)
        if start:
            where.append("created_at >= ?")
            params.append(start)
        if end:
            where.append("created_at <= ?")
            params.append(end)
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        total = api.db.one(f"SELECT COUNT(*) AS n FROM audit_events{clause}", tuple(params))["n"]
        rows = api.db.all(f"SELECT * FROM audit_events{clause} ORDER BY id DESC LIMIT ? OFFSET ?",
                          (*params, AUDIT_PAGE_SIZE, (page - 1) * AUDIT_PAGE_SIZE))

        def summary(text):
            try:
                return json.loads(text) if text else None
            except ValueError:
                return text
        items = [{"id": r["id"], "createdAt": r["created_at"], "actorType": r["actor_type"], "actorHash": r["actor_hash"],
                  "action": r["action"], "entityType": r["entity_type"], "entityRef": r["entity_ref"],
                  "summary": summary(r["summary"])} for r in rows]
        return {"items": items, "page": page, "pageSize": AUDIT_PAGE_SIZE, "total": total}

    # ------------------------------------------------------------------ web client
    web_dir = _web_dir()
    if web_dir.exists():
        app.mount("/static", StaticFiles(directory=web_dir), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(web_dir / "index.html")

    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = create_app()
