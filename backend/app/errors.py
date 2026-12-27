"""Errors: the codes and messages of SRS §14.2, the body that every error has (§9.1), and how one is raised or caught.

An endpoint calls `fail`, `invalid` or `too_many`. `install` turns whatever is raised into a reply, and an error that
nobody expected into one log line without any value in it (NFR-09).
"""
from __future__ import annotations

import logging
import traceback
import uuid
from pathlib import Path
from typing import NoReturn

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.engine.consultation import ConsultationError

log = logging.getLogger("sahti")
HSTS = "max-age=31536000; includeSubDomains"   # SEC-06; one year, as the OWASP HSTS cheat sheet recommends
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


# ------------------------------------------------------------------ raised by an endpoint
def fail(code: str, status: int, detail: str | None = None) -> NoReturn:
    raise ConsultationError(code, status, detail or code)


def invalid(field: str, issue: str, code: str = "E-VAL-001") -> NoReturn:
    """400 with the §9.1 details list, like a schema error."""
    exc = ConsultationError(code, 400, f"{field}: {issue}")
    exc.details = [{"field": field, "issue": issue}]
    raise exc


def too_many(wait: int, detail: str) -> NoReturn:
    """§9.1: 429 E-SYS-002 with Retry-After (seconds)."""
    exc = ConsultationError("E-SYS-002", 429, detail)
    exc.headers = {"Retry-After": str(wait)}
    raise exc


# ------------------------------------------------------------------ turned into a reply
def trace_id(request: Request) -> str:
    """SRS §9.1 / NFR-OBS-01: one id per request, in the X-Trace-Id header, the error body and the log line."""
    if not hasattr(request.state, "trace_id"):
        request.state.trace_id = uuid.uuid4().hex[:16]
    return request.state.trace_id


def error_reply(request: Request, code: str, status: int, detail: str | None = None, details=None,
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
    if request.app.state.api.settings.public_deployment:
        headers["Strict-Transport-Security"] = HSTS   # SEC-06
    return JSONResponse({"error": body}, status_code=status, headers=headers)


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
    return error_reply(request, "E-VAL-003" if language_only else "E-VAL-001", 400, detail, details[:20])


async def _http_error(request: Request, exc: StarletteHTTPException):
    """A body the JSON reader gives up on (e.g. an integer of more than 4,300 digits) is a 400 from FastAPI:
    it gets the §9.1 body like any other unreadable body. Other statuses (unknown path, method) are unchanged.
    TODO(abubaker): an unknown path or method under /api/ answers FastAPI's {"detail": …} body, not the §9.1 one.
    §14.2 has no code for it (E-CONS-003 / E-CONS-004 mean a consultation or profile that is not found), so which
    code should it use?"""
    if exc.status_code == 400:
        issue = "the body could not be read as JSON"
        return error_reply(request, "E-VAL-001", 400, f"body: {issue}", [{"field": "body", "issue": issue}])
    return await http_exception_handler(request, exc)


_APP_DIR = Path(__file__).resolve().parent


def where(exc: BaseException) -> str:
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


def unexpected(request: Request, exc: Exception) -> JSONResponse:
    """NFR-09 / §14.4: an unexpected error is logged once, with its code, the path with ids hashed, its type and
    where it was raised. Never its message, which can hold a value from the request."""
    log.error("unexpected error E-SYS-001 %s %s %s at %s trace=%s", request.method, request.app.state.api.hashed_path(request.url.path),
              type(exc).__name__, where(exc), trace_id(request))
    return error_reply(request, "E-SYS-001", 500)


async def _raised(request: Request, exc: ConsultationError):
    return error_reply(request, exc.code, exc.status, exc.message, getattr(exc, "details", None), getattr(exc, "headers", None))


async def _unexpected(request: Request, exc: Exception):
    """The last resort, for an error in the request middleware itself. The middleware catches every other one,
    so that it never reaches the server, which would log it again with its message."""
    return unexpected(request, exc)


def install(app: FastAPI) -> None:
    app.add_exception_handler(ConsultationError, _raised)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected)
