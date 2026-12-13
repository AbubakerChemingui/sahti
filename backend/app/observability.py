"""Structured events for the logs and the metrics (SRS §15.1, §15.2, NFR-OBS-01, NFR-OBS-02; ADR 0010).

One event per request and per consultation step. The metrics of §15.2 are counted from these events
(`summarize`, and `scripts/metrics_report.py` on a log file), so they need no store or endpoint of their own and
are kept as long as the logs.

An event carries only the fields in FIELDS: codes, counts, hashes and versions. Never a user id or its hash, so
results cannot be grouped per person (EV1 F-05), and never an email, a name, an answer value or free text (NFR-09).

TODO(abubaker): NFR-OBS-02 keeps the metrics viewable for 30 days. Where the logs are kept, and how an alert reaches
someone, depends on the host (OQ-08).
"""
from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter, defaultdict
from contextvars import ContextVar
from datetime import datetime, timezone

events_log = logging.getLogger("sahti.events")
current_trace: ContextVar[str | None] = ContextVar("sahti_trace", default=None)   # set per request (§15.3)
TEXT_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"

FIELDS = frozenset({
    # §15.1
    "traceId", "endpoint", "status", "latencyMs", "consultationHash", "dataVersion", "modelVersion", "resultType",
    "errorCode",
    # what the §15.2 metrics need
    "step", "pendingStep", "newSigns", "dangerLevel", "questions", "stopReason", "screeningComplete", "language",
    "illness", "confidence", "prescription", "noSafeMedicine", "excluded", "uncodedItems", "converted", "fallback",
    "dangerWords", "confirmed", "rejected", "dangerConfirmation", "prescriptionIllnesses", "exclusionReasons",
})


def fields_of(event: str, **fields) -> dict:
    """The `extra` of a log record that carries an event. Fields outside FIELDS are dropped and reported, so a
    mistake can never write a value that must not reach the logs."""
    unknown = sorted(set(fields) - FIELDS)
    if unknown:
        events_log.warning("event field dropped: %s on %s", ",".join(unknown), event)
    return {"event": event, "fields": {k: v for k, v in fields.items() if k in FIELDS and v is not None}}


def emit(event: str, **fields) -> None:
    """Log one event, with the request's traceId. The text line reads `event key=value …`; the JSON formatter
    writes the fields as they are."""
    fields.setdefault("traceId", current_trace.get())
    extra = fields_of(event, **fields)
    events_log.info("%s %s", event, " ".join(f"{k}={_text(v)}" for k, v in sorted(extra["fields"].items())),
                    extra=extra)


def _text(value) -> str:
    return ",".join(map(str, value)) if isinstance(value, (list, tuple)) else str(value)


class JsonFormatter(logging.Formatter):
    """§15.1: one JSON object per line. An event's fields become keys; any other line keeps its message. A
    traceback is never written: its last line is the exception's message, which can hold a value (NFR-09)."""

    def format(self, record: logging.LogRecord) -> str:
        out = {"timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
               "level": record.levelname, "logger": record.name}
        if hasattr(record, "event"):
            out["event"] = record.event
            out.update(record.fields)
        else:
            out["message"] = record.getMessage()
        return json.dumps(out, ensure_ascii=False, default=str)


def configure_logging(log_format: str) -> None:
    """`json` (§15.1, the default in a public deployment) or `text`, the readable lines of the local demo."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if log_format == "json" else logging.Formatter(TEXT_FORMAT))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


# ----------------------------------------------------------------------------- §15.2 metrics from the events
_ID = re.compile(r"#[0-9a-f]{12}")


def read_events(lines) -> list:
    """The events of a JSON log, one object per line. Lines that are not JSON events are skipped."""
    events = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            events.append(item)
    return events


def _percentile(values: list, share: float):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def summarize(events: list) -> dict:
    """The §15.2 metrics, and the §15.8 alerts that fire on any single occurrence."""
    requests, latency, starts, completed, steps, failures = Counter(), defaultdict(list), [], [], [], 0
    logins_failed = 0
    for e in events:
        kind = e.get("event")
        if kind == "request":
            endpoint = _ID.sub("{id}", e.get("endpoint", ""))
            requests[(endpoint, e.get("status"))] += 1
            latency[endpoint].append(e.get("latencyMs", 0))
        elif kind == "consultation.started":
            starts.append(e)
        elif kind == "consultation.completed":
            completed.append(e)
        elif kind == "consultation.step":
            steps.append(e)
        elif kind == "consultation.result_failed":
            failures += 1
        elif e.get("logger") == "sahti.security" and str(e.get("message", "")).startswith("login.failure"):
            logins_failed += 1
    by_consultation = defaultdict(list)
    for s in steps:
        by_consultation[s.get("consultationHash")].append(s)
    shown = [c for c in completed if c.get("resultType") in ("ILLNESS", "UNCERTAIN")]
    questions = [c.get("questions", 0) for c in completed]
    undo = [sum(1 for s in group if s.get("step") == "undo") for group in by_consultation.values()]
    own_words = [s for s in steps if s.get("step") == "own_words"]
    confirms = [s for s in steps if s.get("step") == "confirm"]
    danger_words = Counter(s["dangerConfirmation"] for s in steps if s.get("dangerConfirmation"))
    screening_incomplete = sum(1 for c in shown if c.get("screeningComplete") is False)
    statuses = Counter(status for (_, status), n in requests.items() for _ in range(n))
    total = sum(statuses.values())
    metrics = {
        "requests": {f"{endpoint} {status}": n for (endpoint, status), n in sorted(requests.items(), key=str)},
        "latencyMs": {endpoint: {"p50": _percentile(v, 0.5), "p95": _percentile(v, 0.95)}
                      for endpoint, v in sorted(latency.items())},
        "consultations": {"started": len(starts), "completed": len(completed),
                          "abandoned": sum(1 for e in events if e.get("event") == "consultation.abandoned")},
        "resultTypes": dict(Counter(c.get("resultType") for c in completed)),
        "resultsUnderDangerNotice": dict(Counter(c["dangerLevel"] for c in completed
                                                 if c.get("dangerLevel") in ("URGENT", "EMERGENCY"))),
        "undo": {"total": sum(undo), "consultationsWithUndo": sum(1 for n in undo if n)},
        "questionsPerConsultation": {"p50": _percentile(questions, 0.5), "p95": _percentile(questions, 0.95),
                                     "max": max(questions, default=None)},
        "stopReasons": dict(Counter(c["stopReason"] for c in completed if c.get("stopReason"))),
        "resultsWithScreeningIncomplete": screening_incomplete,
        "profilesWithUncodedItemsAtStart": sum(1 for s in starts if s.get("uncodedItems")),
        "ownWords": {"used": len(own_words), "fallback": sum(1 for s in own_words if s.get("fallback")),
                     "convertedConfirmed": sum(s.get("confirmed", 0) for s in confirms),
                     "convertedRejected": sum(s.get("rejected", 0) for s in confirms)},
        "dangerWords": {"confirmed": danger_words["confirmed"], "denied": danger_words["denied"]},
        "prescriptionMessagesPerIllness": dict(Counter(ill for c in shown if c.get("prescription")
                                                       for ill in (c.get("prescriptionIllnesses")
                                                                   or [c.get("illness")]))),
        "dangerSignHits": dict(Counter(code for s in steps for code in s.get("newSigns", []))),
        "exclusions": sum(c.get("excluded", 0) for c in shown),
        "exclusionsPerReason": dict(Counter(code for c in shown for code in c.get("exclusionReasons", []))),
        "noSafeMedicineRate": (round(sum(1 for c in shown if c.get("noSafeMedicine")) / len(shown), 3)
                               if shown else None),
        "languages": dict(Counter(s.get("language") for s in starts)),
        "loginFailures": logins_failed,
        "tooManyRequests": statuses.get(429, 0),
        "serverErrorRate": round(sum(n for s, n in statuses.items() if isinstance(s, int) and s >= 500) / total, 3)
        if total else None,
    }
    alerts = []
    if screening_incomplete:   # §15.8 screening gate: any occurrence
        alerts.append(f"{screening_incomplete} result(s) with the screening set incomplete (FR-47)")
    if failures:   # §15.8 result display: any E-SYS-003
        alerts.append(f"{failures} result(s) shown as the failure guidance (E-SYS-003)")
    metrics["alerts"] = alerts
    return metrics
