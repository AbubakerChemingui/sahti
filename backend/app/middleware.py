"""What every request goes through: the size of its body, its log line, and the headers that protect the browser."""
from __future__ import annotations

import logging
import re
import time

from fastapi import Request
from fastapi.responses import JSONResponse

from app import observability
from app.errors import HSTS, error_reply, trace_id, unexpected
from app.state import Api

MB = 1024 * 1024
MAX_BODY_BYTES = 1 * MB               # SEC-09 [Proposed]: every request body; imports up to MAX_UPLOAD_BYTES
MAX_UPLOAD_BYTES = 10 * MB            # clinical data (API-22): a bundle is ~20 small CSV files (TC-SEC-09)
IMPORTS_PATH = "/api/v1/admin/clinical-data/imports"
BROWSER_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                   "Permissions-Policy": "camera=(), microphone=(), geolocation=()"}
log = logging.getLogger("sahti")
security_log = logging.getLogger("sahti.security")   # SEC-13: hashed ids only, never an email or a user id
_HASHED = re.compile(r"\.[0-9a-f]{8}\.(?:js|css)$")


def body_too_large(request: Request) -> JSONResponse | None:
    """SEC-09 / TC-SEC-09: bodies over 1 MB (imports: 10 MB) are refused before they are read. The size must be
    declared: the server stops reading at Content-Length, so a declared size bounds the body. Chunked bodies
    have no declared size and are refused (the app, the web client and the admin tool never send them)."""
    if not request.url.path.startswith("/api/"):
        return None
    upload = request.url.path == IMPORTS_PATH
    limit, code = (MAX_UPLOAD_BYTES, "E-DATA-001") if upload else (MAX_BODY_BYTES, "E-VAL-001")
    if "transfer-encoding" in request.headers:
        return error_reply(request, code, 400, "send the body with a Content-Length header (chunked bodies are refused)")
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > limit):
        return error_reply(request, code, 400, f"the request body is larger than {limit // MB} MB")
    return None


async def log_requests(request: Request, call_next):
    api: Api = request.app.state.api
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
        # must refuse or redirect plain HTTP. TODO(abubaker), issue #59: should the app also refuse a request that reached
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
        path = api.hashed_path(request.url.path)
        latency = (time.perf_counter() - start) * 1000
        log.info("%s %s %s %.0fms trace=%s", request.method, path, response.status_code, latency, tid,
                 extra=observability.fields_of(
                     "request", endpoint=f"{request.method} {path}", status=response.status_code,
                     latencyMs=round(latency), traceId=tid, errorCode=getattr(request.state, "error_code", None)))
        if response.status_code in (401, 403, 429):   # SEC-13: refused requests are counted from these lines
            security_log.warning("denied %s %s %s trace=%s", response.status_code, request.method, path, tid)
    return response
