"""Logs and metrics (SRS §15.1, §15.2, §15.8; NFR-OBS-01, NFR-OBS-02; TC-OBS-01, TC-OBS-02; ADR 0010)."""
import json
import logging
import os
import subprocess
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import observability
from app.engine import danger
from app.main import create_app
from app.config import Settings
from tests.test_api import PUBLIC, keyed, new_profile, register

ROOT = Path(__file__).resolve().parents[2]
FIFTEEN_ONE = {"traceId", "consultationHash", "dataVersion", "modelVersion"}


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(Settings(
        database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False, encryption_secret="test-only-key",
        clinical_bundle="demo_v1", user_requests_per_minute=10_000, auth_requests_per_minute=1_000,
        consultations_per_hour=1_000)))


def events(caplog, name=None):
    return [r for r in caplog.records if hasattr(r, "event") and (name is None or r.event == name)]


def answer(client, headers, cid, question, value, key=None):
    response = client.post(f"/api/v1/consultations/{cid}/answers", json={"questionCode": question, "value": value},
                           headers={**headers, "Idempotency-Key": key or str(uuid.uuid4())})
    assert response.status_code == 200, response.text
    return response


def calm(question):
    return 3 if question == "Q_DURATION_DAYS" else "NO"


def finish(client, headers, cid, step, yes=(), duration=3):
    while step["type"] == "QUESTION":
        q = step["question"]["code"]
        step = answer(client, headers, cid, q, duration if q == "Q_DURATION_DAYS" else
                      ("YES" if q in yes else "NO")).json()["step"]
    return step


# ----------------------------------------------------------------------------- TC-OBS-01
def test_tc_obs_01_every_consultation_step_writes_one_event_with_its_trace_and_no_personal_data(client, caplog):
    caplog.set_level("INFO")
    headers, body = register(client)
    profile_id = new_profile(client, headers, fullName="Nour Marker", medications=[{"freeText": "sirop maison"}],
                             medicationsNone=False)
    started = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                          headers=headers)
    cid = started.json()["consultationId"]
    words = "J'ai du mal à respirer et le nez qui coule"
    replies = [client.post(f"/api/v1/consultations/{cid}/description", json={"text": words}, headers=headers)]
    pending = replies[0].json()
    assert pending["pendingStep"] == "DANGER_CONFIRMATION"
    replies.append(answer(client, headers, cid, pending["dangerConfirmations"][0]["question"]["code"], "NO"))
    converted = replies[-1].json()
    items = [{"questionCode": c["questionCode"], "confirmed": True} for c in converted["step"]["converted"]]
    replies.append(client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": items},
                               headers=keyed(headers)))
    step = replies[-1].json()["step"]
    key, question = str(uuid.uuid4()), step["question"]["code"]
    replies.append(answer(client, headers, cid, question, calm(question), key))
    answer(client, headers, cid, question, calm(question), key)   # the same request again: replayed
    replies.append(client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=keyed(headers)))
    step = replies[-1].json()["step"]
    before = len(events(caplog, "consultation.step"))
    finish(client, headers, cid, step, yes={"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH"})
    answered = len(events(caplog, "consultation.step")) - before

    started_events = events(caplog, "consultation.started")
    assert len(started_events) == 1 and set(started_events[0].fields) >= FIFTEEN_ONE
    assert started_events[0].fields["uncodedItems"] == 1 and started_events[0].fields["language"] == "fr"
    assert started_events[0].fields["traceId"] == started.headers["X-Trace-Id"]
    steps = events(caplog, "consultation.step")
    assert [s.fields["step"] for s in steps[:5]] == ["own_words", "answer", "confirm", "answer", "undo"]
    assert len(steps) == 5 + answered   # one per step; the replayed answer wrote none
    for s, reply in zip(steps, replies, strict=False):
        assert set(s.fields) >= FIFTEEN_ONE and s.fields["traceId"] == reply.headers["X-Trace-Id"]
    assert steps[0].fields["dangerWords"] == 1 and steps[1].fields["dangerConfirmation"] == "denied"
    assert steps[2].fields["confirmed"] == len(items) and steps[2].fields["rejected"] == 0
    [completed] = events(caplog, "consultation.completed")
    assert completed.fields["resultType"] == "ILLNESS" and completed.fields["screeningComplete"] is True
    assert completed.fields["illness"] == "COLD" and completed.fields["stopReason"]
    shown = client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()["reasons"]
    assert completed.fields["reasons"] == len(shown) >= 2   # FR-21: fewer than two would be seen in the logs
    requests = events(caplog, "request")
    assert requests and all({"endpoint", "status", "latencyMs", "traceId"} <= set(r.fields) for r in requests)

    me = client.get("/api/v1/me", headers=headers).json()
    private = [me["userId"], body["email"], "Nour", "Marker", "sirop maison", words, "mal à respirer", cid,
               profile_id]
    for record in events(caplog):
        assert set(record.fields) <= observability.FIELDS
        text = json.dumps(record.fields, ensure_ascii=False)
        assert not any(p in text for p in private), (record.event, text)


def test_tc_obs_01_an_error_reply_s_event_carries_its_error_code(client, caplog):
    caplog.set_level("INFO")
    client.get("/api/v1/profiles")   # no token
    [request] = [r for r in events(caplog, "request") if r.fields["endpoint"] == "GET /api/v1/profiles"]
    assert request.fields["status"] == 401 and request.fields["errorCode"] == "E-AUTH-001"


def test_the_json_format_writes_one_object_per_line_and_never_a_traceback(caplog):
    formatter = observability.JsonFormatter()
    caplog.set_level("INFO")
    observability.emit("consultation.step", step="answer", consultationHash="abc", newSigns=["DS_X"])
    line = json.loads(formatter.format(events(caplog)[-1]))
    assert line["event"] == "consultation.step" and line["newSigns"] == ["DS_X"] and line["level"] == "INFO"
    assert line["timestamp"].endswith("+00:00")
    try:
        raise ValueError("a value from the request")
    except ValueError:
        record = logging.LogRecord("sahti", logging.ERROR, __file__, 1, "failed", None, sys.exc_info())
    assert json.loads(formatter.format(record)) == {**json.loads(formatter.format(record)), "message": "failed"}
    assert "a value from the request" not in formatter.format(record)


def test_a_field_outside_the_list_is_never_written(caplog):
    caplog.set_level("INFO")
    observability.emit("consultation.step", step="answer", email="someone@example.tn")
    record = [r for r in caplog.records if getattr(r, "event", None) == "consultation.step"][-1]
    assert "email" not in record.fields and "someone@example.tn" not in record.getMessage()
    assert any("event field dropped: email" in r.getMessage() for r in caplog.records)


# ----------------------------------------------------------------------------- TC-OBS-02
def scenario(client):
    """Six consultations: EMERGENCY and URGENT results, a baby, an out-of-scope one, one undo, one abandoned."""
    headers, _ = register(client)
    adult = new_profile(client, headers)
    baby = new_profile(client, headers, relation="CHILD", fullName="Bebe Test", dateOfBirth=(date.today() - timedelta(days=300)).isoformat(),
                       sex="M", weightKg=9, pregnancyStatus=None, breastfeedingStatus=None)

    def start(profile_id):
        return client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                           headers=headers).json()
    emergency = start(adult)
    finish(client, headers, emergency["consultationId"], emergency["step"], yes={"Q_BREATHING_DIFFICULTY",
                                                                                 "Q_RUNNY_NOSE", "Q_SNEEZING"})
    urgent = start(adult)
    finish(client, headers, urgent["consultationId"], urgent["step"], yes={"Q_RUNNY_NOSE", "Q_SNEEZING"}, duration=10)
    start(baby)
    nothing = start(adult)
    finish(client, headers, nothing["consultationId"], nothing["step"])
    undone = start(adult)
    cid = undone["consultationId"]
    answer(client, headers, cid, undone["step"]["question"]["code"], "NO")
    step = client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=keyed(headers)).json()["step"]
    finish(client, headers, cid, step, yes={"Q_RUNNY_NOSE", "Q_SNEEZING"})
    old = start(adult)["consultationId"]
    client.app.state.api.db.execute("UPDATE consultations SET started_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
                                    (old,))
    client.get("/api/v1/profiles", headers=headers)   # the expiry runs here (FR-23)
    return headers


def json_lines(caplog):
    formatter = observability.JsonFormatter()
    return [formatter.format(r) for r in caplog.records]


def test_tc_obs_02_the_15_2_metrics_are_counted_from_the_events(client, caplog):
    caplog.set_level("INFO")
    scenario(client)
    metrics = observability.summarize(observability.read_events(json_lines(caplog)))
    assert metrics["consultations"] == {"started": 6, "completed": 5, "abandoned": 1}
    assert metrics["resultTypes"] == {"ILLNESS": 2, "REFERRAL_AGE": 1, "REFERRAL_DANGER": 1,
                                       "REFERRAL_OUT_OF_SCOPE": 1}
    assert metrics["resultsUnderDangerNotice"] == {"EMERGENCY": 1, "URGENT": 1}   # R-17
    assert metrics["dangerSignHits"] == {"DS_BREATHING": 1, "DS_LONG_DURATION": 1}
    assert metrics["undo"] == {"total": 1, "consultationsWithUndo": 1}
    assert metrics["resultsWithScreeningIncomplete"] == 0 and metrics["alerts"] == []
    assert metrics["languages"] == {"fr": 6} and metrics["tooManyRequests"] == 0
    assert metrics["questionsPerConsultation"]["max"] >= 4 and metrics["stopReasons"]
    assert "POST /api/v1/consultations/{id}/answers 200" in metrics["requests"]
    assert metrics["latencyMs"]["POST /api/v1/consultations/{id}/answers"]["p95"] is not None


def test_tc_obs_02_any_screening_gap_or_failure_guidance_raises_an_alert():
    metrics = observability.summarize([
        {"event": "consultation.completed", "resultType": "ILLNESS", "screeningComplete": False},
        {"event": "consultation.result_failed", "errorCode": "E-SYS-003"}])
    assert metrics["resultsWithScreeningIncomplete"] == 1 and len(metrics["alerts"]) == 2


def test_the_metrics_report_reads_a_json_log_and_exits_1_on_an_alert(client, caplog, tmp_path):
    caplog.set_level("INFO")
    scenario(client)
    log = tmp_path / "sahti.log"
    log.write_text("\n".join(json_lines(caplog) + ["not a JSON line"]), encoding="utf-8")
    report = subprocess.run([sys.executable, str(ROOT / "scripts" / "metrics_report.py"), str(log)],
                            capture_output=True, text=True, timeout=60)
    assert report.returncode == 0, report.stderr
    assert json.loads(report.stdout)["consultations"]["started"] == 6
    log.write_text(json.dumps({"event": "consultation.result_failed", "errorCode": "E-SYS-003"}), encoding="utf-8")
    alerted = subprocess.run([sys.executable, str(ROOT / "scripts" / "metrics_report.py"), str(log)],
                             capture_output=True, text=True, timeout=60)
    assert alerted.returncode == 1 and "ALERT" in alerted.stderr


def test_the_server_writes_json_lines_in_a_public_deployment(tmp_path):
    """§15.1 by default where it matters: SAHTI_PUBLIC_DEPLOYMENT=true and no SAHTI_LOG_FORMAT → JSON. The settings
    go in the environment, never into the code: a Windows path such as C:\\Users\\… would be read as escapes there."""
    env = {k: v for k, v in os.environ.items() if k != "SAHTI_LOG_FORMAT"}
    env.update(SAHTI_PUBLIC_DEPLOYMENT="true", SAHTI_FIELD_ENCRYPTION_KEY=PUBLIC["encryption_secret"],
               SAHTI_JWT_SECRET=PUBLIC["jwt_secret"], SAHTI_SMTP_HOST=PUBLIC["smtp_host"],
               SAHTI_MAIL_FROM=PUBLIC["mail_from"], SAHTI_DATABASE_URL=f"sqlite:///{tmp_path / 'p.db'}")
    code = ("import logging, sys; sys.path.insert(0, 'backend'); import app.main; "
            "print(type(logging.getLogger().handlers[0].formatter).__name__)")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "JsonFormatter", out.stderr[-500:]


# ----------------------------------------------------------------------------- events never fail a step
def test_a_failing_event_never_fails_a_step_that_is_saved(client, caplog, monkeypatch):
    """An error while writing an event is logged (type and place only) and the reply goes out: the step is saved,
    and a step without an Idempotency-Key could not be sent again."""
    caplog.set_level("INFO")

    def down(*args, **kwargs):
        raise RuntimeError("event sink down with a value")
    monkeypatch.setattr(observability, "emit", down)
    headers, _ = register(client)
    started = client.post("/api/v1/consultations", json={"profileId": new_profile(client, headers),
                                                         "pregnancyReconfirmed": "NO"}, headers=headers)
    assert started.status_code == 201
    cid = started.json()["consultationId"]
    described = client.post(f"/api/v1/consultations/{cid}/description",
                            json={"text": "J'ai le nez qui coule et j'éternue"}, headers=headers)
    assert described.status_code == 200 and described.json()["pendingStep"] == "CONVERTED_CONFIRMATION"
    items = [{"questionCode": c["questionCode"], "confirmed": True} for c in described.json()["converted"]]
    confirmed = client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": items},
                            headers=keyed(headers))
    assert confirmed.status_code == 200
    step = finish(client, headers, cid, confirmed.json()["step"], yes={"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH"})
    assert step["type"] == "RESULT"
    assert client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()["resultType"] == "ILLNESS"
    errors = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
    assert errors and all(m.startswith("event not written: RuntimeError at ") for m in errors), errors
    assert "with a value" not in caplog.text


def test_a_failed_danger_check_is_not_counted_as_a_denied_danger_word(client, caplog, monkeypatch):
    caplog.set_level("INFO")
    headers, _ = register(client)
    cid = client.post("/api/v1/consultations", json={"profileId": new_profile(client, headers),
                                                     "pregnancyReconfirmed": "NO"},
                      headers=headers).json()["consultationId"]
    pending = client.post(f"/api/v1/consultations/{cid}/description", json={"text": "J'ai du mal à respirer"},
                          headers=headers).json()
    monkeypatch.setattr(danger, "check_answers", lambda *a: (_ for _ in ()).throw(RuntimeError("down")))
    reply = answer(client, headers, cid, pending["dangerConfirmations"][0]["question"]["code"], "YES")
    assert reply.json()["status"] == "AWAITING_ACK"
    last = events(caplog, "consultation.step")[-1]
    assert last.fields["step"] == "answer" and "dangerConfirmation" not in last.fields


def test_a_prescription_message_is_counted_for_the_illness_whose_pattern_matched(client, caplog):
    caplog.set_level("INFO")
    headers, _ = register(client)
    started = client.post("/api/v1/consultations", json={"profileId": new_profile(client, headers),
                                                         "pregnancyReconfirmed": "NO"}, headers=headers)
    cid = started.json()["consultationId"]
    words = "J'ai mal à la gorge, de la fièvre, j'ai mal en avalant et je ne tousse pas depuis 2 jours"
    converted = client.post(f"/api/v1/consultations/{cid}/description", json={"text": words}, headers=headers).json()
    items = [{"questionCode": c["questionCode"], "confirmed": True} for c in converted["converted"]]
    step = client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": items},
                       headers=keyed(headers)).json()["step"]
    finish(client, headers, cid, step, yes={"Q_SORE_THROAT", "Q_FEVER", "Q_PAIN_SWALLOWING"})
    [completed] = events(caplog, "consultation.completed")
    assert completed.fields["prescription"] is True   # RX_STREP_THROAT: fever, pain swallowing, no cough
    assert completed.fields["illness"] == "SORE_THROAT" and completed.fields["prescriptionIllnesses"] == ["SORE_THROAT"]
    metrics = observability.summarize([
        {"event": "consultation.completed", "resultType": "UNCERTAIN", "illness": "COLD", "prescription": True,
         "prescriptionIllnesses": ["SORE_THROAT"]}])
    assert metrics["prescriptionMessagesPerIllness"] == {"SORE_THROAT": 1}


def test_exclusions_are_counted_per_reason_code(client, caplog):
    """§15.2 "exclusions per reason code": the codes only (a rule code, SAME_INGREDIENT, UNCODED_ITEM), never the
    reason text."""
    caplog.set_level("INFO")
    headers, _ = register(client)
    profile_id = new_profile(client, headers, allergies=[{"termCode": "ALG_NSAID"}], allergiesNone=False)
    started = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                          headers=headers).json()
    finish(client, headers, started["consultationId"], started["step"],
           yes={"Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"})
    [completed] = events(caplog, "consultation.completed")
    assert completed.fields["illness"] == "SORE_THROAT" and completed.fields["exclusionReasons"] == ["CR1"]
    metrics = observability.summarize([
        {"event": "consultation.completed", "resultType": "ILLNESS", "exclusionReasons": ["CR1", "SAME_INGREDIENT"]},
        {"event": "consultation.completed", "resultType": "UNCERTAIN", "exclusionReasons": ["CR1"]}])
    assert metrics["exclusionsPerReason"] == {"CR1": 2, "SAME_INGREDIENT": 1}
