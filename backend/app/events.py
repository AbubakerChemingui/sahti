"""The events of a consultation, for the logs and the metrics (SRS §15.1, §15.2, ADR 0010): codes and counts only."""
from __future__ import annotations

import logging

from app import observability
from app.clinical import Snapshot
from app.engine import consultation as cons, rules
from app.errors import where
from app.state import Api

log = logging.getLogger("sahti")


def events_safely(write, *args, **kwargs) -> None:
    """NFR-OBS-01 must never fail a step that is already saved: an error while writing its events is logged (the
    error's type and place only, NFR-09) and the reply goes out. A step without an Idempotency-Key could not be
    sent again. The arguments are passed explicitly, not captured by a lambda, so a call inside a retry loop
    always writes the values of its own attempt."""
    try:
        write(*args, **kwargs)
    except Exception as exc:
        log.error("event not written: %s at %s", type(exc).__name__, where(exc))


def started_events(api: Api, consultation_id: str, state: dict, snap: Snapshot) -> None:
    common = {"consultationHash": api.log_hash(consultation_id), "dataVersion": state["dataVersion"],
              "modelVersion": state["modelVersion"]}
    observability.emit("consultation.started", status=state["status"], language=state["language"],
                       uncodedItems=sum(1 for i in state["profile"]["items"] if not i.get("termCode")), **common)
    if state["status"] != "IN_PROGRESS":   # a baby is referred at once (FR-14)
        completed_event(state, snap, common)


def step_event(api: Api, step: str, consultation_id: str, state: dict, snap: Snapshot, before_status: str,
               raised=(), **facts) -> None:
    """NFR-OBS-01 / §15.1: one event per consultation step, and the result's event when the step ends it."""
    common = {"consultationHash": api.log_hash(consultation_id), "dataVersion": state["dataVersion"],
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
        reasons=len(cls["reasons"]) if "reasons" in cls else None,
        prescription=rec.get("prescriptionMayBeNeeded"), noSafeMedicine=rec.get("noSafeMedicine"),
        prescriptionIllnesses=(rules.prescription_illnesses(snap, result["group"], state["answers"])
                               if rec.get("prescriptionMayBeNeeded") else None),
        excluded=len(rec["exclusions"]) if rec else None,
        exclusionReasons=[e["reasonCode"] for e in rec["exclusions"] if e.get("reasonCode")] if rec else None,
        **common)
