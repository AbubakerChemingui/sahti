"""One consultation, step by step, its result and the history (API-16 – API-21, API-27 – API-29)."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Query, Request

from app import clock, observability, profiles
from app.clinical import Snapshot
from app.engine import consultation as cons
from app.engine.consultation import ConsultationError
from app.errors import fail, invalid, too_many, where
from app.events import events_safely, started_events, step_event
from app.gates import PATIENT, PATIENT_WRITE
from app.responses import (AcknowledgementOut, ConsultationOut, ConsultationStateOut, DescriptionOut, HistoryOut,
                           ResultOut)
from app.schemas import AnswerIn, ConfirmationsIn, DescriptionIn, EmptyIn, StartIn
from app.state import API, Api
from app.store import commit, expire_old, known_names, load_consultation, load_profile, unfinished

router = APIRouter(prefix="/api/v1")
log = logging.getLogger("sahti")


def idempotency_header(required: bool) -> dict:
    """§14.3: `idempotency_key()` reads this header itself, so the contract lists it here."""
    return {"parameters": [{
        "name": "Idempotency-Key", "in": "header", "required": required,
        "schema": {"type": "string", "format": "uuid"},
        "description": "A UUID, the same one when the request is sent again: the repeat gets the first reply "
                       "instead of being applied twice."}]}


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


def consultation_reply(consultation_id: str, state: dict, snap: Snapshot, extra: dict | None = None) -> dict:
    return {"consultationId": consultation_id, "status": state["status"], "pendingStep": state["pendingStep"],
            "dataStatus": state["dataStatus"], "step": cons.step_view(snap, state), **(extra or {})}


def starts_limit(api: Api, user) -> None:
    """SEC-12 / §9.1: 10 consultations per hour per user, counted from the stored consultations so every server
    process agrees."""
    limit, now = api.settings.consultations_per_hour, clock.now()
    recent = api.db.all("SELECT started_at FROM consultations WHERE user_id = ? AND started_at > ? "
                        "ORDER BY started_at", (user["id"], clock.iso(now - timedelta(hours=1))))
    if len(recent) >= limit:
        oldest = datetime.fromisoformat(recent[-limit]["started_at"])
        too_many(int((oldest + timedelta(hours=1) - now).total_seconds()) + 1,
                 f"at most {limit} consultations per hour")


def resume(api: Api, row, facts: dict, body: StartIn, user) -> dict | None:
    """FR-13: the profile's unfinished consultation, with the profile as it is now. None = it changed meanwhile."""
    _, state = load_consultation(api, user, row["id"])
    cons.refresh_profile(state, facts, body.pregnancyReconfirmed)
    if not commit(api, user, row["id"], state, row["version"]):
        return None
    return consultation_reply(row["id"], state, api.snapshot_of(state))


@router.post("/consultations", status_code=201, responses={201: {"model": ConsultationOut}})
def start_consultation(body: StartIn, user=PATIENT_WRITE, api: Api = API):
    """API-16 (consent checked by PATIENT_WRITE before the body). A profile has one unfinished consultation at a
    time: starting again returns that one, at the step where it was left (FR-13)."""
    snap = api.need_data()
    profile = load_profile(api, user, body.profileId)
    if body.weightKg is not None:   # SCR-15: weight re-confirmed before this consultation; it feeds the dose bands
        profile["weightKg"] = profiles.reconfirmed_weight(body.weightKg, profile)
    if body.weightUncertain is not None:
        profile["weightUncertain"] = body.weightUncertain
    facts = profiles.for_engine(profile, snap)
    expire_old(api, user)
    for _attempt in range(3):   # a lost race (a second tap, another device) looks again
        open_row = unfinished(api, body.profileId)
        if open_row is not None:
            reply = resume(api, open_row, facts, body, user)
            if reply is not None:
                return reply
            continue
        starts_limit(api, user)
        state = cons.start(snap, facts, user["language"], body.pregnancyReconfirmed)
        consultation_id = uuid.uuid4().hex
        data = api.seal_consultation(state, consultation_id, user["id"])
        with api.db.transaction() as tx:
            created = tx.execute(
                "INSERT INTO consultations (id, user_id, profile_id, status, started_at, "
                "completed_at, state_enc, version) SELECT ?, ?, ?, 'IN_PROGRESS', ?, NULL, ?, 0 "
                "WHERE NOT EXISTS (SELECT 1 FROM consultations WHERE profile_id = ? AND status = 'IN_PROGRESS')",
                (consultation_id, user["id"], body.profileId, clock.iso(clock.now()), data, body.profileId)).rowcount
        if created:
            break
    else:
        fail("E-SYS-001", 500)
    # Sets the status (a baby is referred at once); a danger sign raised here is audited too.
    commit(api, user, consultation_id, state, 0, raised=state["dangerSignCodes"])
    events_safely(lambda: started_events(api, consultation_id, state, snap))
    return consultation_reply(consultation_id, state, snap)


@router.get("/consultations/{consultation_id}", responses={200: {"model": ConsultationStateOut}})
def get_consultation(consultation_id: str, user=PATIENT, api: Api = API):
    row, state = load_consultation(api, user, consultation_id)
    if row["status"] == "ABANDONED":
        state["status"] = "ABANDONED"
        return {"consultationId": consultation_id, "status": "ABANDONED"}
    snap = api.snapshot_of(state)
    return consultation_reply(consultation_id, state, snap, {
        "answers": [{"seq": e["seq"], "questionCode": e["questionCode"]} for e in state["log"]]})


def mutate(api: Api, consultation_id: str, user, action, key: str | None = None, request_id=None, step: str = "",
           facts: dict | None = None) -> dict:
    """One step of a consultation: read, act, save with the version check. With an Idempotency-Key (FR-23,
    §14.3), a request sent again gets the reply stored the first time instead of being applied twice; the key
    is checked before anything else, so the reply comes back even if the consultation finished meanwhile.
    A request that fails stores nothing, so its key can be used again."""
    fingerprint = api.vault.lookup("request", consultation_id, json.dumps(request_id, sort_keys=True, default=str))
    for _attempt in range(3):   # a lost race (another request saved first) reads the consultation again
        row, state = load_consultation(api, user, consultation_id)
        if key:
            stored = api.db.one("SELECT request_hash, response_enc FROM idempotency_keys "
                                "WHERE consultation_id = ? AND idem_key = ?", (consultation_id, key))
            if stored is not None:
                if stored["request_hash"] != fingerprint:
                    invalid("Idempotency-Key", "already used for a different request on this consultation")
                return api.vault.open(stored["response_enc"], "idempotency_keys", consultation_id, key)
        if row["status"] == "ABANDONED":
            fail("E-CONS-005", 409, "this consultation expired")
        snap = api.snapshot_of(state)
        signs = list(state["dangerSignCodes"])
        extra = action(snap, state) or {}
        raised = [code for code in state["dangerSignCodes"] if code not in signs]
        reply = consultation_reply(consultation_id, state, snap, extra)
        if commit(api, user, consultation_id, state, row["version"], key, fingerprint, reply, raised):
            events_safely(step_event, api, step, consultation_id, state, snap, row["status"], raised, **(facts or {}))
            return reply
    log.error("consultation #%s kept changing during a step", api.log_hash(consultation_id))
    raise ConsultationError("E-SYS-001", 500, "the consultation kept changing")


@router.post("/consultations/{consultation_id}/description", responses={200: {"model": DescriptionOut}})
def describe(consultation_id: str, body: DescriptionIn, user=PATIENT, api: Api = API):
    """API-27."""
    facts = {}

    def action(snap, state):
        out = cons.describe(snap, state, body.text, known_names(api, user))
        out.pop("step", None)
        facts.update(converted=len(out.get("converted") or []), fallback=bool(out.get("fallback")),
                     dangerWords=len(out.get("dangerConfirmations") or []))   # counts only, never the text
        return out
    return mutate(api, consultation_id, user, action, step="own_words", facts=facts)


@router.post("/consultations/{consultation_id}/description/confirmations",
             responses={200: {"model": ConsultationOut}}, openapi_extra=idempotency_header(required=False))
def confirm(consultation_id: str, body: ConfirmationsIn, request: Request, user=PATIENT, api: Api = API):
    """API-28 (Idempotency-Key accepted). Every item sent must come from the conversion result, once."""
    confirmed = [i.questionCode for i in body.items if i.confirmed]
    rejected = [i.questionCode for i in body.items if not i.confirmed]
    facts = {}

    def action(snap, state):
        offered = len(state["converted"])   # items left out of the request count as rejected (API-28)
        cons.confirm_converted(snap, state, confirmed, rejected)
        facts.update(confirmed=len(confirmed), rejected=offered - len(confirmed))
    return mutate(api, consultation_id, user, action, idempotency_key(request, required=False),
                  ["confirmations", body.model_dump()], step="confirm", facts=facts)


@router.post("/consultations/{consultation_id}/answers", responses={200: {"model": ConsultationOut}},
             openapi_extra=idempotency_header(required=True))
def answer(consultation_id: str, body: AnswerIn, request: Request, user=PATIENT, api: Api = API):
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
    return mutate(api, consultation_id, user, action, key, ["answers", body.model_dump()], step="answer", facts=facts)


@router.post("/consultations/{consultation_id}/answers/undo", responses={200: {"model": ConsultationOut}},
             openapi_extra=idempotency_header(required=False))
def undo(consultation_id: str, request: Request, user=PATIENT, api: Api = API):
    """API-29 (Idempotency-Key accepted): an undo sent twice with one key undoes once."""
    return mutate(api, consultation_id, user, lambda snap, state: cons.undo(snap, state) and None,
                  idempotency_key(request, required=False), ["undo"], step="undo")


@router.get("/consultations/{consultation_id}/result", responses={200: {"model": ResultOut}})
def result(consultation_id: str, user=PATIENT, api: Api = API):
    row, state = load_consultation(api, user, consultation_id)
    if row["status"] in ("IN_PROGRESS", "ABANDONED"):
        fail("E-CONS-005" if row["status"] == "ABANDONED" else "E-CONS-006", 409, "no result yet")
    try:
        view = cons.result_view(api.snapshot_of(state), state)
    except Exception as exc:  # NFR-17 / E-SYS-003: never a bare error screen
        # NFR-09: the error's type and where it was raised, never its message, which can hold a value
        log.error("result assembly failed #%s: %s at %s", api.log_hash(consultation_id), type(exc).__name__,
                  where(exc))
        events_safely(lambda: observability.emit("consultation.result_failed", errorCode="E-SYS-003",
                                                 consultationHash=api.log_hash(consultation_id)))   # §15.8
        lang = state.get("language", "fr")
        view = {"resultType": "REFERRAL_FAILURE", "message": cons.REFERRAL_MESSAGES["REFERRAL_FAILURE"][lang],
                "remedies": [], "medicines": [], "dangerNotice": cons.danger_notice(state),
                "disclaimer": cons.DISCLAIMER[lang], "dataStatus": state.get("dataStatus")}
    profile_row = api.db.one("SELECT * FROM profiles WHERE id = ?", (row["profile_id"],))
    name = api.open_profile(profile_row)["fullName"] if profile_row else ""
    return {**view, "consultationId": consultation_id, "status": state["status"], "startedAt": row["started_at"],
            "completedAt": row["completed_at"], "profileName": name}


@router.post("/consultations/{consultation_id}/acknowledgement",
             responses={200: {"model": AcknowledgementOut}})
def acknowledgement(consultation_id: str, body: EmptyIn | None = None, user=PATIENT, api: Api = API):
    """API-20: the request is `{}` (or no body)."""
    for _attempt in range(3):
        row, state = load_consultation(api, user, consultation_id)
        cons.acknowledge(state)
        if commit(api, user, consultation_id, state, row["version"]):
            events_safely(step_event, api, "acknowledge", consultation_id, state, None, row["status"])
            return {"status": "COMPLETED"}
    raise ConsultationError("E-SYS-001", 500, "the consultation kept changing")


@router.get("/profiles/{profile_id}/consultations", responses={200: {"model": HistoryOut}})
def history(profile_id: str, page: int = Query(1, ge=1), user=PATIENT, api: Api = API):
    """API-21: 20 per page."""
    load_profile(api, user, profile_id)
    expire_old(api, user)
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
