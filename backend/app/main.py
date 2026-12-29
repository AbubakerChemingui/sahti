"""FastAPI application: Sahti MVP API (SRS §9) and the web client.

Run locally:  uvicorn app.main:app --reload --app-dir backend --port 8001   →  http://127.0.0.1:8001/
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import logging
import re
import time
import traceback
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path, PurePosixPath

from typing import Literal, NoReturn

from fastapi import BackgroundTasks, Depends, FastAPI, Query, Request, Security
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBearer
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__, limits, observability, profiles
from app.clinical import BundleError, Snapshot
from app.clinical_service import ActivationRefused, ClinicalDataService, UnknownImport, write_audit
from app.config import DEMO_ENCRYPTION_KEY, Settings, _flag
from app.db import Conflict, Database
from app.engine import consultation as cons, rules
from app.engine.consultation import ConsultationError
from app.mailer import Mailer
from app.responses import (AcknowledgementOut, ActivationOut, AuditLogOut, ConsentOut, ConsultationOut,
                           ConsultationStateOut, DescriptionOut, DisclaimerAckOut, ErrorOut, HealthOut, HistoryOut,
                           ImportCreatedOut, ImportReportOut, LanguageOut, MeOut, PasswordResetRequestedOut,
                           ProfileCreatedOut, ProfileOut, ProfilesOut, RegisterOut, ResultOut, TermSearchOut, TermsOut,
                           TokensOut, VersionOut)
from app.schemas import (AnswerIn, ConfirmationsIn, ConsentGrantIn, DescriptionIn, DisclaimerAckIn, EmptyIn,
                         LanguageIn, LoginIn, LogoutIn, PasswordIn, PasswordResetIn, PasswordResetRequestIn, ProfileIn,
                         ProfileUpdateIn, RefreshIn, RegisterIn, StartIn, TermSearchIn)
from app.security import (ACCESS_SECONDS, RESET_DIGITS, easy_to_guess, hash_password, keyed_hash, new_reset_code,
                          new_token, outdated, password_slot, read_access_token, sign_access_token, token_hash,
                          typed_code, verify_password)
from app.terms import close_names, common_first, matched_name, recognise, search
from app.vault import tidy_email, unlock

CONSENT_VERSION, DISCLAIMER_VERSION = "c-1", "d-1"
EXPIRY_HOURS, REFRESH_DAYS = 24, 30   # SEC-01: refresh tokens last 30 days, rotated on every use
IDEMPOTENCY_HOURS = 24                # stored replies kept for retries (§14.3); a consultation expires after 24 h
# API-04 / API-31 (I11-Q13): 5 tries at 8 digits, 3 codes an hour. Someone who tries without rest is right once in 760 years.
RESET_MINUTES, RESET_TRIES, RESETS_PER_HOUR = 15, 5, 3
MB = 1024 * 1024
MAX_BODY_BYTES = 1 * MB               # SEC-09 [Proposed]: every request body; imports up to MAX_UPLOAD_BYTES
# Clinical data upload (API-22): a bundle is ~20 small CSV files. Larger bodies are refused (TC-SEC-09).
MAX_IMPORT_FILES, MAX_FILE_BYTES, MAX_UPLOAD_BYTES = 40, 2 * MB, 10 * MB
IMPORTS_PATH = "/api/v1/admin/clinical-data/imports"
IMPORTS_PER_HOUR = 5  # API-22 rate limit
HSTS = "max-age=31536000; includeSubDomains"   # SEC-06; one year, as the OWASP HSTS cheat sheet recommends
AUDIT_PAGE_SIZE = 50
WEB_SRC = Path(__file__).resolve().parent.parent / "web"
# The OpenAPI contract (NFR-19a, ADR 0008): docs/api/openapi.json, written by scripts/export_openapi.py. Each
# endpoint names its reply model in `responses=` (app/responses.py): documentation only, the reply itself is
# sent as built and never filtered.
ERROR_REPLY = {"model": ErrorOut, "description": "An error, always with this body (SRS §9.1, codes in §14): 400, "
                                                 "401, 403, 404, 409, 429 (with Retry-After), 500 or 503."}
IMPORT_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["files"], "properties": {"files": {
        "type": "array", "minItems": 1, "maxItems": MAX_IMPORT_FILES,
        "items": {"type": "string", "contentMediaType": "text/csv"},
        "description": f"One part per CSV file of the bundle, manifest.csv included, each under its own file name; "
                       f"at most {MAX_FILE_BYTES // MB} MB a file and {MAX_UPLOAD_BYTES // MB} MB in all."}}}}}}}


def idempotency_header(required: bool) -> dict:
    """§14.3: `idempotency_key()` reads this header itself, so the contract lists it here."""
    return {"parameters": [{
        "name": "Idempotency-Key", "in": "header", "required": required,
        "schema": {"type": "string", "format": "uuid"},
        "description": "A UUID, the same one when the request is sent again: the repeat gets the first reply "
                       "instead of being applied twice."}]}


BROWSER_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                   "Permissions-Policy": "camera=(), microphone=(), geolocation=()"}


@lru_cache(maxsize=2)
def _page_policy(page: Path, _changed: int) -> str:
    """The page may load only this server's files, and run only its own scripts: the files under /static and the inline
    ones that index.html holds, each named by its hash. Injected code would not run."""
    inline = re.findall(r"<script>(.*?)</script>", page.read_text(encoding="utf-8"), re.S)
    hashes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()}'" for code in inline)
    return ("default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
            f"img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' {hashes}")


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
    "E-VAL-004": ("Ce mot de passe est trop facile à deviner. Choisissez-en un autre.",
                  "كلمة المرور هذه سهلة التخمين. اختر كلمة أخرى."),
    "E-AUTH-001": ("Veuillez vous reconnecter.", "يرجى تسجيل الدخول مجددًا."),
    "E-AUTH-002": ("Accès refusé.", "الوصول مرفوض."),
    "E-AUTH-003": ("Email ou mot de passe incorrect.", "البريد الإلكتروني أو كلمة المرور غير صحيحة."),
    "E-AUTH-004": ("Ce compte existe déjà.", "هذا الحساب موجود بالفعل."),
    "E-AUTH-005": ("Cette application est réservée aux adultes.", "هذا التطبيق مخصص للبالغين فقط."),
    "E-AUTH-006": ("Code incorrect ou expiré. Vérifiez-le ou demandez-en un autre.",
                   "الرمز غير صحيح أو انتهت صلاحيته. تحقق منه أو اطلب رمزًا آخر."),
    "E-CONS-001": ("Votre accord est nécessaire pour enregistrer vos données de santé.", "موافقتك ضرورية لحفظ بياناتك الصحية."),
    "E-CONS-002": ("Veuillez lire et accepter l'avertissement.", "يرجى قراءة التنبيه والموافقة عليه."),
    "E-CONS-003": ("Consultation introuvable.", "الاستشارة غير موجودة."),
    "E-CONS-004": ("Profil introuvable.", "الملف غير موجود."),
    "E-CONS-005": ("Cette consultation est terminée.", "هذه الاستشارة منتهية."),
    "E-CONS-006": ("Veuillez d'abord terminer la confirmation.", "يرجى إكمال التأكيد أولًا."),
    "E-CONS-007": ("Ce profil a été modifié entre-temps. Rouvrez-le, puis recommencez.",
                   "تم تعديل هذا الملف في هذه الأثناء. افتحه من جديد ثم أعد المحاولة."),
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


_APP_DIR = Path(__file__).resolve().parent


def _where(exc: BaseException) -> str:
    """Where an unexpected error was raised, for its log line: the frames in the app's own code, then the frame that
    raised it. File, line and function only, never a value (NFR-09)."""
    frames = traceback.extract_tb(exc.__traceback__)
    shown = [f for f in frames if Path(f.filename).resolve().is_relative_to(_APP_DIR)]
    if frames and (not shown or shown[-1] is not frames[-1]):
        shown.append(frames[-1])

    def name(frame) -> str:
        path = Path(frame.filename).resolve()
        return path.relative_to(_APP_DIR.parent).as_posix() if path.is_relative_to(_APP_DIR) else path.name
    return " > ".join(f"{name(f)}:{f.lineno} {f.name}" for f in shown) or "unknown"


class Api:
    """Holds the settings, the database, the vault that seals its records and the active clinical snapshot.

    The active data is the version the database marks ACTIVE (API-24), or else the bundle folder named
    by SAHTI_CLINICAL_BUNDLE (the DRAFT demo). ``snap`` reads it on every use, so an activation done by
    any server process is seen by all of them at once (FR-39: new consultations use the new version).
    """

    def __init__(self, settings: Settings):
        self.settings = settings.check()
        self.db = Database(settings.database_url)
        self.vault = unlock(self.db, settings.encryption_secret, (*settings.former_secrets, DEMO_ENCRYPTION_KEY))
        self.mailer = Mailer(settings)
        self.clinical = ClinicalDataService(self.db, settings.public_deployment, settings.clinical_bundle)
        self.data_error = None
        # Unknown emails are checked against this hash, so a login takes as long whether the account exists or not.
        self.dummy_hash = hash_password(new_token())
        _ = self.snap  # load and validate now, so a problem is logged at start-up

    def seal_profile(self, data: dict, profile_id: str, user_id: str) -> str:
        return self.vault.seal(data, "profiles", profile_id, user_id)

    def open_profile(self, row) -> dict:
        return self.vault.open(row["data_enc"], "profiles", row["id"], row["user_id"])

    def seal_consultation(self, state: dict, consultation_id: str, user_id: str) -> str:
        return self.vault.seal(state, "consultations", consultation_id, user_id)

    def open_consultation(self, row) -> dict:
        """The state, with the status to show: the row says only that it is over, the state says how it ended."""
        state = self.vault.open(row["state_enc"], "consultations", row["id"], row["user_id"])
        return {**state, "status": "ABANDONED"} if row["status"] == "ABANDONED" else state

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
    app = FastAPI(title="Sahti API", version=__version__, responses={"default": ERROR_REPLY})
    app.state.api = api
    log_hash = api.vault.log_hash   # consultationHash and the like (§14.4): never the raw id, never a user id

    def hashed_path(path: str) -> str:
        """A path for a log line, with each id replaced by its hash (NFR-09, §14.4)."""
        return re.sub(r"[0-9a-f]{32}", lambda m: "#" + log_hash(m.group(0)), path)

    app.add_middleware(GZipMiddleware, minimum_size=1024)   # text assets and JSON are sent compressed

    # ------------------------------------------------------------------ errors and logging
    # NFR-09 / §14.4: uvicorn's access log prints the client's IP address and the raw ids in the path. The request
    # log below (_log_requests) replaces it with the ids hashed. uvicorn sets up its loggers before it loads the
    # app (also with --reload, --workers or --factory), so turning that logger off here lasts.
    logging.getLogger("uvicorn.access").disabled = True

    def trace_id(request: Request) -> str:
        """SRS §9.1 / NFR-OBS-01: one id per request, in the X-Trace-Id header, the error body and the log line."""
        if not hasattr(request.state, "trace_id"):
            request.state.trace_id = uuid.uuid4().hex[:16]
        return request.state.trace_id

    def error(request: Request, code: str, status: int, detail: str | None = None, details=None,
              headers: dict | None = None) -> JSONResponse:
        fr, ar = MESSAGES.get(code, MESSAGES["E-SYS-001"])
        # Before anyone is signed in, the language is the one the client asks for (US-10: errors in the user's language).
        lang = getattr(request.state, "lang", None) or request.headers.get("accept-language", "fr")[:2].lower()
        tid = trace_id(request)
        request.state.error_code = code   # for the request's log event (§14.4, §15.1)
        body = {"code": code, "message": ar if lang == "ar" else fr, "traceId": tid}
        if detail:
            body["detail"] = detail
        if details:
            body["details"] = details
        # Set here as well: the catch-all handler runs outside the logging middleware.
        headers = {**(headers or {}), "X-Trace-Id": tid}
        if api.settings.public_deployment:
            headers["Strict-Transport-Security"] = HSTS   # SEC-06
        return JSONResponse({"error": body}, status_code=status, headers=headers)

    @app.exception_handler(ConsultationError)
    async def _cons_error(request: Request, exc: ConsultationError):
        return error(request, exc.code, exc.status, exc.message, getattr(exc, "details", None),
                     getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        """SEC-08: a body or query that does not match its schema → 400 E-VAL-001 with every problem listed (§9.1).
        Only a wrong or missing `language` → E-VAL-003 (§8.5). The issues name the field, never echo its value."""
        details = []
        for err in exc.errors():
            loc = list(err.get("loc") or ())
            if loc and loc[0] in ("body", "query", "path", "header"):
                loc = loc[1:]
            field = "body" if not loc or err.get("type") == "json_invalid" else ".".join(str(part) for part in loc)
            issue = str(err.get("msg") or "invalid value")
            if err.get("type") == "value_error":   # our own checks: drop Pydantic's "Value error, " prefix
                issue = issue.removeprefix("Value error, ")
            details.append({"field": field, "issue": issue})
        language_only = bool(details) and all(d["field"] == "language" for d in details)
        detail = "; ".join(f"{d['field']}: {d['issue']}" for d in details[:3])
        return error(request, "E-VAL-003" if language_only else "E-VAL-001", 400, detail, details[:20])

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        """A body the JSON reader gives up on (e.g. an integer of more than 4,300 digits) is a 400 from FastAPI:
        it gets the §9.1 body like any other unreadable body. Other statuses (unknown path, method) are unchanged.
        TODO(abubaker): an unknown path or method under /api/ answers FastAPI's {"detail": …} body, not the §9.1 one.
        §14.2 has no code for it (E-CONS-003 / E-CONS-004 mean a consultation or profile that is not found), so which
        code should it use?"""
        if exc.status_code == 400:
            issue = "the body could not be read as JSON"
            return error(request, "E-VAL-001", 400, f"body: {issue}", [{"field": "body", "issue": issue}])
        return await http_exception_handler(request, exc)

    def unexpected(request: Request, exc: Exception) -> JSONResponse:
        """NFR-09 / §14.4: an unexpected error is logged once, with its code, the path with ids hashed, its type and
        where it was raised. Never its message, which can hold a value from the request."""
        log.error("unexpected error E-SYS-001 %s %s %s at %s trace=%s", request.method, hashed_path(request.url.path),
                  type(exc).__name__, _where(exc), trace_id(request))
        return error(request, "E-SYS-001", 500)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        """The last resort, for an error in the request middleware itself. The middleware catches every other one,
        so that it never reaches the server, which would log it again with its message."""
        return unexpected(request, exc)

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
        observability.current_trace.set(tid)
        try:
            response = body_too_large(request) or await call_next(request)
        except Exception as exc:   # logged here once, then the request line below with status 500 and latency
            response = unexpected(request, exc)
        response.headers["X-Trace-Id"] = tid
        response.headers.update(BROWSER_HEADERS)
        if api.settings.public_deployment:
            # SEC-06 / NFR-07: browsers then use HTTPS only for this host. TLS itself is ended by the host, which
            # must refuse or redirect plain HTTP. TODO(abubaker): should the app also refuse a request that reached
            # it over HTTP (NFR-07 "HTTP rejected")? It can only tell behind the host's proxy headers, and the SRS
            # names no error code for it.
            response.headers["Strict-Transport-Security"] = HSTS
        path = request.url.path
        if path.startswith(("/static/vendor/", "/static/fonts/")) or _HASHED.search(path):   # names carry the version
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif path.startswith("/static/") or path == "/":
            response.headers["Cache-Control"] = "no-cache"   # revalidate app code on every load
        elif path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"   # health data: never kept by a browser or a proxy
        if request.url.path.startswith("/api/"):
            # Path with ids hashed, status and latency only — never a body (NFR-09).
            path = hashed_path(request.url.path)
            latency = (time.perf_counter() - start) * 1000
            log.info("%s %s %s %.0fms trace=%s", request.method, path, response.status_code, latency, tid,
                     extra=observability.fields_of(
                         "request", endpoint=f"{request.method} {path}", status=response.status_code,
                         latencyMs=round(latency), traceId=tid, errorCode=getattr(request.state, "error_code", None)))
            if response.status_code in (401, 403, 429):   # SEC-13: refused requests are counted from these lines
                security_log.warning("denied %s %s %s trace=%s", response.status_code, request.method, path, tid)
        return response

    # ------------------------------------------------------------------ helpers
    def fail(code: str, status: int, detail: str | None = None) -> NoReturn:
        raise ConsultationError(code, status, detail or code)

    def invalid(field: str, issue: str, code: str = "E-VAL-001"):
        """400 with the §9.1 details list, like a schema error."""
        exc = ConsultationError(code, 400, f"{field}: {issue}")
        exc.details = [{"field": field, "issue": issue}]
        raise exc

    def need_data() -> Snapshot:
        snap = api.snap
        if snap is None:
            fail("E-DATA-002", 503, "no active clinical data")
        return snap

    def current_user(request: Request, need_disclaimer: bool = True, role: str | None = "USER",
                     lookup: bool = False):
        """The caller's account. `role` (SEC-03): patient endpoints need USER, so an ADMIN account cannot read
        patient data; admin endpoints need ADMIN; None = any role (own account, logout, reference lists).
        `lookup`: a search in the lists while the user types, counted apart with four times the limit (I11-Q3)."""
        claims = access_claims(request)
        # The sign-in must still be open (not logged out, not revoked after a replayed refresh token, account
        # not deleted), so a revoked access token stops at once instead of after its 15 minutes.
        row = api.db.one("SELECT u.* FROM users u WHERE u.id = ? AND EXISTS (SELECT 1 FROM refresh_tokens r "
                         "WHERE r.session_id = ? AND r.user_id = u.id AND r.used_at IS NULL AND r.expires_at > ?)",
                         (str(claims.get("sub")), str(claims.get("sid")), _iso(_now()))) if claims else None
        if row is None:
            fail("E-AUTH-001", 401)
        request.state.lang = row["language"]
        bucket, limit = ("lookup:", 4) if lookup else ("user:", 1)
        throttle(bucket + log_hash(row["id"]), limit * api.settings.user_requests_per_minute, 60)
        if role is not None and row["role"] != role:
            fail("E-AUTH-002", 403)
        if need_disclaimer and row["disclaimer_version"] != DISCLAIMER_VERSION:   # FR-05: a new version blocks
            fail("E-CONS-002", 403)
        return row

    bearer = HTTPBearer(auto_error=False)   # names the scheme in the OpenAPI contract; current_user reads the token

    def signed_in(need_disclaimer: bool = True, role: str | None = "USER", need_consent: bool = False,
                  lookup: bool = False):
        """The §9.1 gates as a dependency, so they run before the body is checked: authenticated → role (SEC-03) →
        disclaimer acknowledged (E-CONS-002) → for health-data writes, consent active (E-CONS-001)."""
        def dependency(request: Request, _credentials=Security(bearer)):
            user = current_user(request, need_disclaimer, role, lookup)
            if need_consent and not user["consent_at"]:
                fail("E-CONS-001", 403)
            return user
        return dependency

    PATIENT = Depends(signed_in())                                     # patient endpoints
    PATIENT_WRITE = Depends(signed_in(need_consent=True))              # health-data writes
    ACCOUNT = Depends(signed_in(need_disclaimer=False, role=None))     # own account, any role
    ANY_ROLE = Depends(signed_in(role=None, lookup=True))              # reference lists
    ADMIN = Depends(signed_in(need_disclaimer=False, role="ADMIN"))    # administration (SEC-03)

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

    def account_of(email: str):
        return api.db.one("SELECT * FROM users WHERE email_key = ?", (api.vault.email_key(email),))

    def email_of(user) -> str:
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

    def check_password(account: str, password: str, password_hash: str | None, now: datetime) -> None:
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

    def audit(tx, action: str, actor=None, entity_type: str | None = None, entity_ref: str | None = None,
              summary: dict | None = None, actor_type: str = "USER") -> None:
        """SEC-14 / §8.1: one AuditEvent, in the caller's transaction. With `actor` (the account's row), actorHash is
        the HMAC of the account id with the account's own audit key. The key goes with the account (FR-04), so its
        events can then no longer be linked to anyone. The summary holds codes and versions only (P1, §8.8)."""
        write_audit(tx, actor_type, actor_hash(actor) if actor is not None else None, action, entity_type,
                    entity_ref, summary, _iso(_now()))

    def consent_event(tx, user, text_version: str, language: str) -> str:
        """SEC-14 CONSENT_GRANTED (FR-03); returns the consentId. Only the current text version is written as sent,
        any other as UNKNOWN, so nothing a caller typed reaches the audit log.
        TODO(abubaker): the SRS does not say whether a consent to another text version should be refused."""
        consent_id = uuid.uuid4().hex
        audit(tx, "CONSENT_GRANTED", user, "Consent", consent_id,
              {"textVersion": text_version if text_version == CONSENT_VERSION else "UNKNOWN", "language": language})
        return consent_id

    def disclaimer_event(tx, user) -> str:
        """SEC-14 DISCLAIMER_ACK (FR-05); returns the ackId."""
        ack_id = uuid.uuid4().hex
        audit(tx, "DISCLAIMER_ACK", user, "DisclaimerAck", ack_id, {"version": DISCLAIMER_VERSION})
        return ack_id

    def load_profile_version(user, profile_id: str) -> tuple[dict, int]:
        row = api.db.one("SELECT * FROM profiles WHERE id = ? AND user_id = ?", (profile_id, user["id"]))
        if row is None:
            fail("E-CONS-004", 404, "profile not found")
        return api.open_profile(row), row["version"]

    def load_profile(user, profile_id: str) -> dict:
        return load_profile_version(user, profile_id)[0]

    def oldest_open() -> str:
        """FR-23: an unfinished consultation started before this has expired."""
        return _iso(_now() - timedelta(hours=EXPIRY_HOURS))

    def load_consultation(user, consultation_id: str):
        query = "SELECT * FROM consultations WHERE id = ? AND user_id = ?"
        row = api.db.one(query, (consultation_id, user["id"]))
        if row is not None and row["status"] == "IN_PROGRESS" and row["started_at"] < oldest_open():
            expire_old(user)   # FR-23: also when no one opened Home or History since
            row = api.db.one(query, (consultation_id, user["id"]))
        if row is None:
            fail("E-CONS-003", 404)
        state = api.open_consultation(row)
        if row["status"] == "IN_PROGRESS":   # a finished one stays as it was shown (FR-37)
            state["language"] = user["language"]   # FR-38: changed on the way → the next question follows
        return row, state

    def commit(user, row_id: str, state: dict, version: int, key: str | None = None, fingerprint: str | None = None,
               reply: dict | None = None, raised=()) -> bool:
        """Save the state if nobody changed the consultation since it was read (optimistic check on `version`),
        together with the Idempotency-Key and its reply, and the audit event of the danger signs this step raised.
        False = it changed meanwhile: read it again and retry."""
        now, running = _now(), state["status"] == "IN_PROGRESS"
        with api.db.transaction() as tx:
            saved = tx.execute("UPDATE consultations SET status = ?, completed_at = COALESCE(completed_at, ?), "
                               "state_enc = ?, version = ? WHERE id = ? AND version = ?",
                               ("IN_PROGRESS" if running else "DONE", None if running else _iso(now),
                                api.seal_consultation(state, row_id, user["id"]), version + 1, row_id, version))
            if saved.rowcount != 1:
                return False
            if raised:   # SEC-14 / FR-17: sign codes only, no answers, and nothing that points to a person or to
                # this consultation, which is encrypted health data (P3)
                audit(tx, "DANGER_NOTICE", None, "Consultation", None,
                      {"signCodes": list(raised), "dangerLevel": state["dangerLevel"],
                       "dataVersion": state["dataVersion"]}, actor_type="SYSTEM")
            if key:
                tx.execute("DELETE FROM idempotency_keys WHERE created_at < ?",
                           (_iso(now - timedelta(hours=IDEMPOTENCY_HOURS)),))
                tx.execute("INSERT INTO idempotency_keys (consultation_id, idem_key, request_hash, response_enc, "
                           "created_at) VALUES (?, ?, ?, ?, ?)",
                           (row_id, key, fingerprint, api.vault.seal(reply, "idempotency_keys", row_id, key),
                            _iso(now)))
        return True

    def idempotency_key(request: Request, required: bool) -> str | None:
        """API-18 (required), API-28 and API-29: a UUID, the same one when the client sends the request again."""
        raw = request.headers.get("idempotency-key")
        if raw is None:
            if required:
                invalid("Idempotency-Key", "required: a UUID, the same one when the request is sent again")
            return None
        try:
            return str(uuid.UUID(raw.strip())) if len(raw) <= 64 else invalid("Idempotency-Key", "must be a UUID")
        except ValueError:
            invalid("Idempotency-Key", "must be a UUID")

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

    def unfinished(profile_id: str):
        """FR-13: the unfinished consultation of this profile, if there is one (the newest, for old data)."""
        return api.db.one("SELECT * FROM consultations WHERE profile_id = ? AND status = 'IN_PROGRESS' "
                          "ORDER BY started_at DESC", (profile_id,))

    def known_names(user) -> list:
        rows = api.db.all("SELECT * FROM profiles WHERE user_id = ?", (user["id"],))
        return [api.open_profile(r)["fullName"] for r in rows]

    def expire_old(user) -> None:
        """FR-23: an unfinished consultation older than 24 h becomes ABANDONED."""
        old = api.db.all("SELECT id FROM consultations WHERE user_id = ? AND status = 'IN_PROGRESS' AND started_at < ?",
                         (user["id"], oldest_open()))
        abandoned = []
        with api.db.transaction() as tx:
            for row in old:   # the version goes up, so an answer being processed now cannot bring it back
                if tx.execute("UPDATE consultations SET status = 'ABANDONED', version = version + 1 WHERE id = ? "
                              "AND status = 'IN_PROGRESS'", (row["id"],)).rowcount:
                    abandoned.append(row["id"])
        events_safely(lambda: [observability.emit("consultation.abandoned", consultationHash=log_hash(c))
                               for c in abandoned])

    # ------------------------------------------------------------------ health and auth
    @app.get("/api/v1/health", responses={200: {"model": HealthOut}})
    def health():
        """Liveness check (API-26). Never returns personal data."""
        snap = api.snap
        return {"status": "ok", "activeDataVersion": snap.version if snap else None,
                "dataStatus": snap.review_status if snap else None, "modelVersion": cons.MODEL_VERSION}

    @app.post("/api/v1/auth/register", status_code=201, responses={201: {"model": RegisterOut}},
              dependencies=[Depends(throttle_ip), Depends(password_slot)])
    def register(body: RegisterIn, request: Request):
        """API-01. The schema has checked the fields and the language (E-VAL-003)."""
        lang = request.state.lang = body.language
        email, password = checked_email(body.email), body.password
        check_new_password("password", password, email)
        if body.isAdultConfirmed is not True:
            fail("E-AUTH-005", 403)
        consented = body.consent.granted is True
        if body.disclaimerVersion != DISCLAIMER_VERSION:
            fail("E-CONS-002", 403)
        email_key = api.vault.email_key(email)
        if api.db.one("SELECT id FROM users WHERE email_key = ?", (email_key,)):
            fail("E-AUTH-004", 409)
        user_id, now = uuid.uuid4().hex, _iso(_now())
        account = {"id": user_id, "audit_key": uuid.uuid4().hex}
        password_hash = hash_password(password)   # slow on purpose, so not while the database is locked
        try:
            with api.db.transaction() as tx:   # the account, its audit events (SEC-14) and its first sign-in together
                tx.execute("INSERT INTO users (id, email_key, email_enc, password_hash, language, consent_at, "
                           "disclaimer_at, disclaimer_version, audit_key, created_at) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (user_id, email_key, api.vault.seal(email, "users", user_id), password_hash, lang,
                            now if consented else None, now, DISCLAIMER_VERSION, account["audit_key"], now))
                audit(tx, "REGISTER")
                if consented:
                    consent_event(tx, account, body.consent.textVersion, lang)
                disclaimer_event(tx, account)
                tokens = issue_tokens(user_id, db=tx)
        except Conflict:   # the same email, signed up at the same moment
            fail("E-AUTH-004", 409)
        security_log.info("register account=%s", account_hash(email))
        return {"userId": user_id, **tokens, "consentActive": consented}

    @app.post("/api/v1/auth/login", responses={200: {"model": TokensOut}},
              dependencies=[Depends(throttle_ip), Depends(password_slot)])
    def login(body: LoginIn):
        """API-02, with the lockout of SEC-02."""
        account, now = account_hash(tidy_email(body.email)), _now()
        row = account_of(body.email)
        check_password(account, body.password, row["password_hash"] if row else None, now)
        limits.forget(api.db, account)
        if outdated(row["password_hash"]):   # the password is known at this moment only
            api.db.execute("UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
                           (hash_password(body.password), row["id"], row["password_hash"]))
        api.db.execute("DELETE FROM refresh_tokens WHERE expires_at <= ?", (_iso(now),))   # housekeeping
        security_log.info("login.success account=%s", account)
        return issue_tokens(row["id"])

    @app.post("/api/v1/auth/refresh", responses={200: {"model": TokensOut}}, dependencies=[Depends(throttle_ip)])
    def refresh(body: RefreshIn):
        """API-03: a new pair for a valid refresh token, which is used up (rotation). A used token that comes back
        was copied, so the whole sign-in is revoked (OWASP refresh-token reuse detection)."""
        token = body.refreshToken
        if not token:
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
                security_log.warning("token.reuse session=%s", log_hash(row["session_id"]))
            fail("E-AUTH-001", 401)
        security_log.info("token.refresh session=%s", log_hash(row["session_id"]))
        return pair

    @app.post("/api/v1/auth/logout", status_code=204)
    def logout(request: Request, body: LogoutIn | None = None):
        """Ends the sign-in: its access token stops at once and its refresh token is revoked. The refresh token
        alone is enough, for when the access token has already expired."""
        claims = access_claims(request)
        session_id = str(claims["sid"]) if claims else None
        token = body.refreshToken if body else None
        if session_id is None and token:
            row = api.db.one("SELECT session_id FROM refresh_tokens WHERE token_hash = ?", (token_hash(token),))
            session_id = row["session_id"] if row else None
        if session_id:
            api.db.execute("DELETE FROM refresh_tokens WHERE session_id = ?", (session_id,))
            security_log.info("logout session=%s", log_hash(session_id))
        return Response(status_code=204)

    @app.post("/api/v1/auth/password-reset-requests", status_code=202,
              responses={202: {"model": PasswordResetRequestedOut}}, dependencies=[Depends(throttle_ip)])
    def request_password_reset(body: PasswordResetRequestIn, background: BackgroundTasks):
        """API-04: a code for the email, if it has an account. An email without one gets the same reply, after the same
        work and with the same limit, so nobody learns who uses the app. The message goes out after the reply."""
        email, now = checked_email(body.email), _now()
        account, email_key = account_hash(email), api.vault.email_key(email)
        throttle("reset:" + account, RESETS_PER_HOUR, 3600)
        user, code = account_of(email), new_reset_code()
        # Without an account, the hash of something that nobody can type is kept, so API-31 answers the same as well.
        kept = api.vault.lookup("reset", email_key, code if user else new_token())
        with api.db.transaction() as tx:
            tx.execute("DELETE FROM password_resets WHERE expires_at <= ? OR email_key = ?", (_iso(now), email_key))
            tx.execute("INSERT INTO password_resets (email_key, code_hash, expires_at, tries) VALUES (?, ?, ?, 0)",
                       (email_key, kept, _iso(now + timedelta(minutes=RESET_MINUTES))))
        security_log.info("password.reset_requested account=%s", account)
        if user:
            background.add_task(api.mailer.send_code, email, user["language"], code, RESET_MINUTES)
        return {"codeValidMinutes": RESET_MINUTES, "delivery": api.mailer.delivery}

    @app.post("/api/v1/auth/password-resets", status_code=204, dependencies=[Depends(throttle_ip), Depends(password_slot)])
    def reset_password(body: PasswordResetIn, background: BackgroundTasks):
        """API-31: a new password with the code of the message. The code serves once, for 15 minutes, and allows 5 tries.
        Every device is signed out, and the owner is told by email. A wrong code, an old one, one tried too often and an
        email without an account get the same answer (E-AUTH-006)."""
        email, code, now = checked_email(body.email), typed_code(body.code), _now()
        account, email_key = account_hash(email), api.vault.email_key(email)
        check_new_password("newPassword", body.newPassword, email)
        if len(code) != RESET_DIGITS:   # not a guess: a digit was forgotten
            invalid("code", f"{RESET_DIGITS} digits")
        password_hash = hash_password(body.newPassword)   # slow on purpose, so not while the database is locked
        typed, user = api.vault.lookup("reset", email_key, code), None
        with api.db.transaction() as tx:
            # The try is counted before the code is compared, so sending many at once gives no more tries.
            counted = tx.execute("UPDATE password_resets SET tries = tries + 1 WHERE email_key = ? AND tries < ? "
                                 "AND expires_at > ?", (email_key, RESET_TRIES, _iso(now))).rowcount
            kept = tx.one("SELECT code_hash FROM password_resets WHERE email_key = ?", (email_key,)) if counted else None
            if kept and hmac.compare_digest(kept["code_hash"], typed):
                user = tx.one("SELECT * FROM users WHERE email_key = ?", (email_key,))
            if user:
                tx.execute("DELETE FROM password_resets WHERE email_key = ?", (email_key,))
                tx.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user["id"]))
                tx.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user["id"],))
                audit(tx, "PASSWORD_CHANGED", user)
        if not user:
            security_log.warning("password.reset_failed account=%s", account)
            fail("E-AUTH-006", 401)
        limits.forget(api.db, account)
        security_log.info("password.changed account=%s", account)
        background.add_task(api.mailer.send_changed, email, user["language"])
        return Response(status_code=204, background=background)

    @app.get("/api/v1/me", responses={200: {"model": MeOut}})
    def me(user=ACCOUNT):
        return {"userId": user["id"], "email": email_of(user), "language": user["language"],
                "consentActive": bool(user["consent_at"]),
                "disclaimerVersionAcknowledged": user["disclaimer_version"],
                "currentDisclaimerVersion": DISCLAIMER_VERSION}

    @app.patch("/api/v1/me", responses={200: {"model": LanguageOut}})
    def update_me(body: LanguageIn, user=ACCOUNT):
        """API-06. A language other than fr or ar is refused by the schema with E-VAL-003."""
        api.db.execute("UPDATE users SET language = ? WHERE id = ?", (body.language, user["id"]))
        return {"language": body.language}

    @app.post("/api/v1/me/consent", status_code=201, responses={201: {"model": ConsentOut}})
    def give_consent(body: ConsentGrantIn, user=ACCOUNT):
        """API-07 / FR-03: the consent and its audit event are written together."""
        if body.granted is not True:
            invalid("granted", "must be true")
        now = _iso(_now())
        with api.db.transaction() as tx:
            tx.execute("UPDATE users SET consent_at = ? WHERE id = ?", (now, user["id"]))
            consent_id = consent_event(tx, user, body.textVersion, user["language"])
        security_log.info("consent.granted")
        return {"consentId": consent_id, "grantedAt": now}

    @app.post("/api/v1/me/disclaimer-ack", status_code=201, responses={201: {"model": DisclaimerAckOut}})
    def acknowledge_disclaimer(body: DisclaimerAckIn, user=ACCOUNT):
        """API-08 / FR-05: only the current version can be acknowledged (else 400 E-VAL-002). Open before the
        acknowledgement, like GET /me, so that the app can show a new version and send it. The acknowledgement
        and its audit event are written together."""
        if body.version != DISCLAIMER_VERSION:
            invalid("version", f"must be the current version, {DISCLAIMER_VERSION}", "E-VAL-002")
        with api.db.transaction() as tx:
            tx.execute("UPDATE users SET disclaimer_version = ?, disclaimer_at = ? WHERE id = ?",
                       (DISCLAIMER_VERSION, _iso(_now()), user["id"]))
            ack_id = disclaimer_event(tx, user)
        return {"ackId": ack_id}

    @app.delete("/api/v1/me", status_code=204)
    def delete_me(body: PasswordIn, user=ACCOUNT, _slot=Depends(password_slot)):
        """API-09 / FR-04: with the password, everything of the user is erased in one transaction (AC-03), with the
        consent withdrawal and the deletion audited (SEC-14). The account row goes with its audit key, so its audit
        events, these two included, can no longer be linked to anyone."""
        account = account_hash(email_of(user))
        check_password(account, body.password, user["password_hash"], _now())
        with api.db.transaction() as tx:
            tx.execute("DELETE FROM password_resets WHERE email_key = ?", (user["email_key"],))
            tx.execute("DELETE FROM idempotency_keys WHERE consultation_id IN "
                       "(SELECT id FROM consultations WHERE user_id = ?)", (user["id"],))
            for table, column in (("consultations", "user_id"), ("profiles", "user_id"),
                                  ("refresh_tokens", "user_id"), ("users", "id")):
                tx.execute(f"DELETE FROM {table} WHERE {column} = ?", (user["id"],))
            if user["consent_at"]:
                audit(tx, "CONSENT_WITHDRAWN", user, "Consent")
            audit(tx, "DELETE_ACCOUNT", user)
        limits.forget(api.db, account)
        security_log.info("account.deleted")
        return Response(status_code=204)

    # ------------------------------------------------------------------ reference data and profiles
    def shown_term(term, language: str, q: str = "") -> dict:
        return {"code": term.code, "label": term.label[language], "checked": term.checked, "quick": term.quick,
                "match": matched_name(term, q, language)}

    @app.get("/api/v1/reference/terms", responses={200: {"model": TermsOut}})
    def terms(kind: Literal["ALLERGY", "CONDITION", "MEDICATION"], user=ANY_ROLE):
        """API-10: at most 50 items, the common ones first, labels in the user's language."""
        snap = need_data()
        listed = common_first([t for t in snap.terms.values() if t.kind == kind])
        return {"dataVersion": snap.version, "items": [shown_term(t, user["language"]) for t in listed[:50]]}

    @app.post("/api/v1/reference/terms/search", responses={200: {"model": TermSearchOut}})
    def search_terms(body: TermSearchIn, user=ANY_ROLE):
        """API-30: the terms a typed text can name. `items` contain it; `recognised` is what the profile would save for
        it as it is typed; `close` is what the user may have meant, when nothing else is found."""
        snap, language = need_data(), user["language"]
        items = search(snap.names, snap.terms, body.kind, body.q)
        found = [snap.terms.get(i.get("termCode", "")) for i in recognise(snap.names, body.kind, body.q)]
        groups = {"items": items[:50], "recognised": found if all(found) else [],
                  "close": [] if items else close_names(snap.names, snap.terms, body.kind, body.q)}
        return {"dataVersion": snap.version,
                **{name: [shown_term(t, language, body.q) for t in group] for name, group in groups.items()}}

    @app.get("/api/v1/profiles", responses={200: {"model": ProfilesOut}})
    def list_profiles(user=PATIENT):
        snap = need_data()
        expire_old(user)
        rows = api.db.all("SELECT * FROM profiles WHERE user_id = ? ORDER BY created_at", (user["id"],))
        items = []
        for row in rows:
            data = api.open_profile(row)
            expired = api.db.all("SELECT id, started_at FROM consultations WHERE profile_id = ? AND status = 'ABANDONED' "
                                 "AND expiry_notified = 0", (row["id"],))
            api.db.execute("UPDATE consultations SET expiry_notified = 1 WHERE profile_id = ? AND status = 'ABANDONED'",
                           (row["id"],))
            items.append({**profiles.summary(row["id"], data, snap),
                          "expiredConsultations": [{"consultationId": e["id"], "startedAt": e["started_at"]}
                                                   for e in expired],
                          "missingAnswers": profiles.missing_answers(data),
                          "unfinishedConsultation": unfinished(row["id"]) is not None})
        return {"items": items}

    @app.post("/api/v1/profiles", status_code=201, responses={201: {"model": ProfileCreatedOut}})
    def create_profile(body: ProfileIn, user=PATIENT_WRITE):
        """API-11 (consent checked by PATIENT_WRITE before the body)."""
        clean = profiles.validate(body.model_dump(), need_data())
        profile_id, now = uuid.uuid4().hex, _iso(_now())
        with api.db.transaction() as tx:   # one statement, so two saves at the same moment cannot both add an own profile
            added = tx.execute("INSERT INTO profiles SELECT ?, ?, ?, ?, 1, ?, ? WHERE ? <> 'SELF' OR NOT EXISTS "
                               "(SELECT 1 FROM profiles WHERE user_id = ? AND relation = 'SELF')",
                               (profile_id, user["id"], clean["relation"],
                                api.seal_profile(clean, profile_id, user["id"]), now, now, clean["relation"],
                                user["id"])).rowcount
        if added != 1:
            fail("E-VAL-001", 400, "you already have your own profile")
        return {"profileId": profile_id, "version": 1, **profiles.summary(profile_id, clean, api.snap)}

    @app.get("/api/v1/profiles/{profile_id}", responses={200: {"model": ProfileOut}})
    def get_profile(profile_id: str, user=PATIENT):
        profile, version = load_profile_version(user, profile_id)
        snap = need_data()
        profile = profiles.with_labels(profiles.recognised(profile, snap), snap, user["language"])
        return {"profileId": profile_id, "version": version, **profile}

    @app.put("/api/v1/profiles/{profile_id}", responses={200: {"model": VersionOut}})
    def update_profile(profile_id: str, body: ProfileUpdateIn, user=PATIENT_WRITE):
        """API-14: the same body as API-11; the relation cannot change. `version` is the one the form was filled from:
        a form opened before another device saved is refused, so it cannot erase an allergy added there (I10-Q3)."""
        old, version = load_profile_version(user, profile_id)
        if body.relation is not None and body.relation != old["relation"]:
            invalid("relation", "cannot be changed")
        if body.version != version:
            fail("E-CONS-007", 409, "the profile changed since this version was read")
        clean = profiles.validate(body.model_dump(), need_data(), saved=old)
        data = api.seal_profile(clean, profile_id, user["id"])
        with api.db.transaction() as tx:   # the version is checked again, for two saves at the same moment
            saved = tx.execute("UPDATE profiles SET data_enc = ?, version = ?, updated_at = ? WHERE id = ? AND version = ?",
                               (data, version + 1, _iso(_now()), profile_id, version)).rowcount
        if saved != 1:
            fail("E-CONS-007", 409, "the profile changed while it was being saved")
        return {"version": version + 1}

    @app.delete("/api/v1/profiles/{profile_id}", status_code=204)
    def delete_profile(profile_id: str, user=PATIENT):
        """API-15: the profile and its consultations, in one transaction."""
        load_profile(user, profile_id)
        with api.db.transaction() as tx:
            tx.execute("DELETE FROM idempotency_keys WHERE consultation_id IN "
                       "(SELECT id FROM consultations WHERE profile_id = ?)", (profile_id,))
            tx.execute("DELETE FROM consultations WHERE profile_id = ?", (profile_id,))
            tx.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
        return Response(status_code=204)

    # ------------------------------------------------------------------ consultations
    def consultation_reply(consultation_id: str, state: dict, snap: Snapshot, extra: dict | None = None) -> dict:
        return {"consultationId": consultation_id, "status": state["status"], "pendingStep": state["pendingStep"],
                "dataStatus": state["dataStatus"], "step": cons.step_view(snap, state), **(extra or {})}

    def events_safely(write, *args, **kwargs) -> None:
        """NFR-OBS-01 must never fail a step that is already saved: an error while writing its events is logged (the
        error's type and place only, NFR-09) and the reply goes out. A step without an Idempotency-Key could not be
        sent again. The arguments are passed explicitly, not captured by a lambda, so a call inside a retry loop
        always writes the values of its own attempt."""
        try:
            write(*args, **kwargs)
        except Exception as exc:
            log.error("event not written: %s at %s", type(exc).__name__, _where(exc))

    def started_events(consultation_id: str, state: dict, snap: Snapshot) -> None:
        common = {"consultationHash": log_hash(consultation_id), "dataVersion": state["dataVersion"],
                  "modelVersion": state["modelVersion"]}
        observability.emit("consultation.started", status=state["status"], language=state["language"],
                           uncodedItems=sum(1 for i in state["profile"]["items"] if not i.get("termCode")), **common)
        if state["status"] != "IN_PROGRESS":   # a baby is referred at once (FR-14)
            completed_event(state, snap, common)

    def step_event(step: str, consultation_id: str, state: dict, snap: Snapshot, before_status: str,
                   raised=(), **facts) -> None:
        """NFR-OBS-01 / §15.1: one event per consultation step, and the result's event when the step ends it."""
        common = {"consultationHash": log_hash(consultation_id), "dataVersion": state["dataVersion"],
                  "modelVersion": state["modelVersion"]}
        observability.emit("consultation.step", step=step, status=state["status"], pendingStep=state["pendingStep"],
                           newSigns=list(raised), dangerLevel=state["dangerLevel"], **common, **facts)
        if before_status == "IN_PROGRESS" and state["status"] != "IN_PROGRESS":
            completed_event(state, snap, common)

    def completed_event(state: dict, snap: Snapshot, common: dict) -> None:
        """§15.2: result type, the danger level it was shown under (R-17), questions, stop reason, FR-47."""
        result = state["result"]
        rec, cls = result.get("recommendation") or {}, result.get("classification") or {}
        observability.emit(
            "consultation.completed", resultType=result["resultType"], dangerLevel=state["dangerLevel"],
            questions=sum(1 for e in state["log"] if e["source"] == "BUTTON"), stopReason=state.get("stopReason"),
            screeningComplete=cons.screening_complete(snap, state), language=state["language"],
            illness=result["group"][0] if result["group"] else None, confidence=cls.get("confidence"),
            prescription=rec.get("prescriptionMayBeNeeded"), noSafeMedicine=rec.get("noSafeMedicine"),
            prescriptionIllnesses=(rules.prescription_illnesses(snap, result["group"], state["answers"])
                                   if rec.get("prescriptionMayBeNeeded") else None),
            excluded=len(rec["exclusions"]) if rec else None,
            exclusionReasons=[e["reasonCode"] for e in rec["exclusions"] if e.get("reasonCode")] if rec else None,
            **common)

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

    def resume(row, facts: dict, body: StartIn, user) -> dict | None:
        """FR-13: the profile's unfinished consultation, with the profile as it is now. None = it changed meanwhile."""
        _, state = load_consultation(user, row["id"])
        cons.refresh_profile(state, facts, body.pregnancyReconfirmed)
        if not commit(user, row["id"], state, row["version"]):
            return None
        return consultation_reply(row["id"], state, snap_for(state))

    @app.post("/api/v1/consultations", status_code=201, responses={201: {"model": ConsultationOut}})
    def start_consultation(body: StartIn, user=PATIENT_WRITE):
        """API-16 (consent checked by PATIENT_WRITE before the body). A profile has one unfinished consultation at a
        time: starting again returns that one, at the step where it was left (FR-13)."""
        snap = need_data()
        profile = load_profile(user, body.profileId)
        if body.weightKg is not None:   # SCR-15: weight re-confirmed before this consultation; it feeds the dose bands
            profile["weightKg"] = profiles.reconfirmed_weight(body.weightKg, profile)
        if body.weightUncertain is not None:
            profile["weightUncertain"] = body.weightUncertain
        facts = profiles.for_engine(profile, snap)
        expire_old(user)
        for _attempt in range(3):   # a lost race (a second tap, another device) looks again
            open_row = unfinished(body.profileId)
            if open_row is not None:
                reply = resume(open_row, facts, body, user)
                if reply is not None:
                    return reply
                continue
            starts_limit(user)
            state = cons.start(snap, facts, user["language"], body.pregnancyReconfirmed)
            consultation_id = uuid.uuid4().hex
            data = api.seal_consultation(state, consultation_id, user["id"])
            with api.db.transaction() as tx:
                created = tx.execute(
                    "INSERT INTO consultations (id, user_id, profile_id, status, started_at, "
                    "completed_at, state_enc, version) SELECT ?, ?, ?, 'IN_PROGRESS', ?, NULL, ?, 0 "
                    "WHERE NOT EXISTS (SELECT 1 FROM consultations WHERE profile_id = ? AND status = 'IN_PROGRESS')",
                    (consultation_id, user["id"], body.profileId, _iso(_now()), data, body.profileId)).rowcount
            if created:
                break
        else:
            fail("E-SYS-001", 500)
        # Sets the status (a baby is referred at once); a danger sign raised here is audited too.
        commit(user, consultation_id, state, 0, raised=state["dangerSignCodes"])
        events_safely(lambda: started_events(consultation_id, state, snap))
        return consultation_reply(consultation_id, state, snap)

    @app.get("/api/v1/consultations/{consultation_id}", responses={200: {"model": ConsultationStateOut}})
    def get_consultation(consultation_id: str, user=PATIENT):
        row, state = load_consultation(user, consultation_id)
        if row["status"] == "ABANDONED":
            state["status"] = "ABANDONED"
            return {"consultationId": consultation_id, "status": "ABANDONED"}
        snap = snap_for(state)
        return consultation_reply(consultation_id, state, snap, {
            "answers": [{"seq": e["seq"], "questionCode": e["questionCode"]} for e in state["log"]]})

    def mutate(consultation_id: str, user, action, key: str | None = None, request_id=None, step: str = "",
               facts: dict | None = None) -> dict:
        """One step of a consultation: read, act, save with the version check. With an Idempotency-Key (FR-23,
        §14.3), a request sent again gets the reply stored the first time instead of being applied twice; the key
        is checked before anything else, so the reply comes back even if the consultation finished meanwhile.
        A request that fails stores nothing, so its key can be used again."""
        fingerprint = api.vault.lookup("request", consultation_id, json.dumps(request_id, sort_keys=True, default=str))
        for _attempt in range(3):   # a lost race (another request saved first) reads the consultation again
            row, state = load_consultation(user, consultation_id)
            if key:
                stored = api.db.one("SELECT request_hash, response_enc FROM idempotency_keys "
                                    "WHERE consultation_id = ? AND idem_key = ?", (consultation_id, key))
                if stored is not None:
                    if stored["request_hash"] != fingerprint:
                        invalid("Idempotency-Key", "already used for a different request on this consultation")
                    return api.vault.open(stored["response_enc"], "idempotency_keys", consultation_id, key)
            if row["status"] == "ABANDONED":
                fail("E-CONS-005", 409, "this consultation expired")
            snap = snap_for(state)
            signs = list(state["dangerSignCodes"])
            extra = action(snap, state) or {}
            raised = [code for code in state["dangerSignCodes"] if code not in signs]
            reply = consultation_reply(consultation_id, state, snap, extra)
            if commit(user, consultation_id, state, row["version"], key, fingerprint, reply, raised):
                events_safely(step_event, step, consultation_id, state, snap, row["status"], raised,
                              **(facts or {}))
                return reply
        log.error("consultation #%s kept changing during a step", log_hash(consultation_id))
        fail("E-SYS-001", 500)

    @app.post("/api/v1/consultations/{consultation_id}/description", responses={200: {"model": DescriptionOut}})
    def describe(consultation_id: str, body: DescriptionIn, user=PATIENT):
        """API-27."""
        facts = {}

        def action(snap, state):
            out = cons.describe(snap, state, body.text, known_names(user))
            out.pop("step", None)
            facts.update(converted=len(out.get("converted") or []), fallback=bool(out.get("fallback")),
                         dangerWords=len(out.get("dangerConfirmations") or []))   # counts only, never the text
            return out
        return mutate(consultation_id, user, action, step="own_words", facts=facts)

    @app.post("/api/v1/consultations/{consultation_id}/description/confirmations",
              responses={200: {"model": ConsultationOut}}, openapi_extra=idempotency_header(required=False))
    def confirm(consultation_id: str, body: ConfirmationsIn, request: Request, user=PATIENT):
        """API-28 (Idempotency-Key accepted). Every item sent must come from the conversion result, once."""
        confirmed = [i.questionCode for i in body.items if i.confirmed]
        rejected = [i.questionCode for i in body.items if not i.confirmed]
        facts = {}

        def action(snap, state):
            offered = len(state["converted"])   # items left out of the request count as rejected (API-28)
            cons.confirm_converted(snap, state, confirmed, rejected)
            facts.update(confirmed=len(confirmed), rejected=offered - len(confirmed))
        return mutate(consultation_id, user, action, idempotency_key(request, required=False),
                      ["confirmations", body.model_dump()], step="confirm", facts=facts)

    @app.post("/api/v1/consultations/{consultation_id}/answers", responses={200: {"model": ConsultationOut}},
              openapi_extra=idempotency_header(required=True))
    def answer(consultation_id: str, body: AnswerIn, request: Request, user=PATIENT):
        """API-18 (Idempotency-Key required)."""
        key = idempotency_key(request, required=True)
        facts = {}

        def action(snap, state):
            pending = state["pendingStep"] == "DANGER_CONFIRMATION"
            cons.answer(snap, state, body.questionCode, body.value)
            if pending and not state.get("dangerCheckFailed"):   # §15.2: a danger word confirmed or denied (no text)
                fired = any(s.question == body.questionCode and s.code in state["dangerSignCodes"]
                            for s in snap.danger_signs)
                facts["dangerConfirmation"] = "confirmed" if fired else "denied"
        return mutate(consultation_id, user, action, key, ["answers", body.model_dump()], step="answer", facts=facts)

    @app.post("/api/v1/consultations/{consultation_id}/answers/undo", responses={200: {"model": ConsultationOut}},
              openapi_extra=idempotency_header(required=False))
    def undo(consultation_id: str, request: Request, user=PATIENT):
        """API-29 (Idempotency-Key accepted): an undo sent twice with one key undoes once."""
        return mutate(consultation_id, user, lambda snap, state: cons.undo(snap, state) and None,
                      idempotency_key(request, required=False), ["undo"], step="undo")

    @app.get("/api/v1/consultations/{consultation_id}/result", responses={200: {"model": ResultOut}})
    def result(consultation_id: str, user=PATIENT):
        row, state = load_consultation(user, consultation_id)
        if row["status"] in ("IN_PROGRESS", "ABANDONED"):
            fail("E-CONS-005" if row["status"] == "ABANDONED" else "E-CONS-006", 409, "no result yet")
        try:
            view = cons.result_view(snap_for(state), state)
        except Exception as exc:  # NFR-17 / E-SYS-003: never a bare error screen
            # NFR-09: the error's type and where it was raised, never its message, which can hold a value
            log.error("result assembly failed #%s: %s at %s", log_hash(consultation_id), type(exc).__name__,
                      _where(exc))
            events_safely(lambda: observability.emit("consultation.result_failed", errorCode="E-SYS-003",
                                                     consultationHash=log_hash(consultation_id)))   # §15.8
            lang = state.get("language", "fr")
            view = {"resultType": "REFERRAL_FAILURE", "message": cons.REFERRAL_MESSAGES["REFERRAL_FAILURE"][lang],
                    "remedies": [], "medicines": [], "dangerNotice": cons.danger_notice(state),
                    "disclaimer": cons.DISCLAIMER[lang], "dataStatus": state.get("dataStatus")}
        profile_row = api.db.one("SELECT * FROM profiles WHERE id = ?", (row["profile_id"],))
        name = api.open_profile(profile_row)["fullName"] if profile_row else ""
        return {**view, "consultationId": consultation_id, "status": state["status"], "startedAt": row["started_at"],
                "completedAt": row["completed_at"], "profileName": name}

    @app.post("/api/v1/consultations/{consultation_id}/acknowledgement",
              responses={200: {"model": AcknowledgementOut}})
    def acknowledgement(consultation_id: str, body: EmptyIn | None = None, user=PATIENT):
        """API-20: the request is `{}` (or no body)."""
        for _attempt in range(3):
            row, state = load_consultation(user, consultation_id)
            cons.acknowledge(state)
            if commit(user, consultation_id, state, row["version"]):
                events_safely(step_event, "acknowledge", consultation_id, state, None, row["status"])
                return {"status": "COMPLETED"}
        fail("E-SYS-001", 500)

    @app.get("/api/v1/profiles/{profile_id}/consultations", responses={200: {"model": HistoryOut}})
    def history(profile_id: str, page: int = Query(1, ge=1), user=PATIENT):
        """API-21: 20 per page."""
        load_profile(user, profile_id)
        expire_old(user)
        rows = api.db.all("SELECT * FROM consultations WHERE profile_id = ? ORDER BY started_at DESC",
                          (profile_id,))
        active = api.snap
        items = []
        for row in rows:
            state = api.open_consultation(row)
            res = state.get("result") or {}
            group = res.get("group") or []
            illness = None
            if group and active and group[0] in active.illnesses:
                illness = active.illnesses[group[0]].label[user["language"]]
            items.append({"consultationId": row["id"], "startedAt": row["started_at"], "status": state["status"],
                          "resultType": res.get("resultType"), "illness": illness,
                          "dangerLevel": state.get("dangerLevel", "NONE")})
        size = 20
        return {"items": items[(page - 1) * size: page * size], "page": page, "pageSize": size, "total": len(items)}


    # ------------------------------------------------------------------ administration (API-22 – API-25)
    # No admin screen (I5-Q7): the command-line tool `python -m app.admin_cli` calls these endpoints.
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

    @app.post(IMPORTS_PATH, status_code=202, responses={202: {"model": ImportCreatedOut}}, openapi_extra=IMPORT_BODY)
    async def import_clinical_data(request: Request, admin=ADMIN):
        """API-22: one file per CSV plus manifest.csv. The bundle is checked at once; its report is API-23."""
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
        security_log.info("clinical.import #%s stored", log_hash(import_id))
        return JSONResponse({"importId": import_id}, status_code=202)

    @app.get("/api/v1/admin/clinical-data/imports/{import_id}", responses={200: {"model": ImportReportOut}})
    def clinical_import_report(import_id: str, admin=ADMIN):
        """API-23: VALID or INVALID, every error with file, row and column, and the diff with the active version."""
        try:
            return api.clinical.report(import_id)
        except UnknownImport:
            fail("E-VAL-001", 400, "unknown importId")

    @app.post("/api/v1/admin/clinical-data/imports/{import_id}/activate", responses={200: {"model": ActivationOut}})
    def activate_clinical_data(import_id: str, admin=ADMIN):
        """API-24: the FR-39 gate, then the switch. New consultations use the new version; in-progress ones keep
        theirs (snap_for)."""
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

    @app.get("/api/v1/admin/audit-log", responses={200: {"model": AuditLogOut}})
    def audit_log(page: int = Query(1, ge=1), action: str | None = Query(None, max_length=40),
                  date_from: str | None = Query(None, alias="from"), date_to: str | None = Query(None, alias="to"),
                  admin=ADMIN):
        """API-25: audit events, newest first, 50 per page. Events hold no personal data (P1, §8.8)."""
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
            page = web_dir / "index.html"
            return FileResponse(page, headers={"Content-Security-Policy": _page_policy(page, page.stat().st_mtime_ns)})

    return app


# §15.1: JSON lines in a public deployment, readable text for the local demo; SAHTI_LOG_FORMAT overrides both.
observability.configure_logging(os.getenv("SAHTI_LOG_FORMAT")
                                or ("json" if _flag("SAHTI_PUBLIC_DEPLOYMENT") else "text"))
app = create_app()
