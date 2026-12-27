"""Administration: import and activate clinical data, read the audit log (API-22 – API-25, SEC-03).

No admin screen (I5-Q7): the command-line tool `python -m app.admin_cli` calls these endpoints.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from app import clock
from app.audit import actor_hash
from app.clinical_service import ActivationRefused, UnknownImport
from app.engine.consultation import ConsultationError
from app.errors import fail
from app.gates import ADMIN
from app.middleware import MAX_UPLOAD_BYTES, MB
from app.responses import ActivationOut, AuditLogOut, ImportCreatedOut, ImportReportOut
from app.state import API, Api

router = APIRouter(prefix="/api/v1/admin")
security_log = logging.getLogger("sahti.security")   # SEC-13: hashed ids only
MAX_IMPORT_FILES, MAX_FILE_BYTES = 40, 2 * MB
IMPORTS_PER_HOUR = 5  # API-22 rate limit
AUDIT_PAGE_SIZE = 50
IMPORT_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["files"], "properties": {"files": {
        "type": "array", "minItems": 1, "maxItems": MAX_IMPORT_FILES,
        "items": {"type": "string", "contentMediaType": "text/csv"},
        "description": f"One part per CSV file of the bundle, manifest.csv included, each under its own file name; "
                       f"at most {MAX_FILE_BYTES // MB} MB a file and {MAX_UPLOAD_BYTES // MB} MB in all."}}}}}}}


def rate_limit(api: Api, user) -> None:
    """API-22 / SRS §9.1: 5 imports per hour per administrator, counted from the audit log (so every server
    process shares it); over the limit → 429 E-SYS-002 with Retry-After."""
    recent = api.clinical.recent_imports(actor_hash(user))
    if len(recent) >= IMPORTS_PER_HOUR:
        oldest = recent[-IMPORTS_PER_HOUR]
        wait = int((oldest + timedelta(hours=1) - clock.now()).total_seconds()) + 1
        exc = ConsultationError("E-SYS-002", 429, f"at most {IMPORTS_PER_HOUR} imports per hour")
        exc.headers = {"Retry-After": str(min(max(wait, 1), 3600))}
        raise exc


@router.post("/clinical-data/imports", status_code=202, responses={202: {"model": ImportCreatedOut}}, openapi_extra=IMPORT_BODY)
async def import_clinical_data(request: Request, admin=ADMIN, api: Api = API):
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
    rate_limit(api, admin)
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
    security_log.info("clinical.import #%s stored", api.log_hash(import_id))
    return JSONResponse({"importId": import_id}, status_code=202)


@router.get("/clinical-data/imports/{import_id}", responses={200: {"model": ImportReportOut}})
def clinical_import_report(import_id: str, admin=ADMIN, api: Api = API):
    """API-23: VALID or INVALID, every error with file, row and column, and the diff with the active version."""
    try:
        return api.clinical.report(import_id)
    except UnknownImport:
        fail("E-VAL-001", 400, "unknown importId")


@router.post("/clinical-data/imports/{import_id}/activate", responses={200: {"model": ActivationOut}})
def activate_clinical_data(import_id: str, admin=ADMIN, api: Api = API):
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
    return clock.iso(moment.astimezone(timezone.utc))


@router.get("/audit-log", responses={200: {"model": AuditLogOut}})
def audit_log(page: int = Query(1, ge=1), action: str | None = Query(None, max_length=40),
              date_from: str | None = Query(None, alias="from"), date_to: str | None = Query(None, alias="to"),
              admin=ADMIN, api: Api = API):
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
