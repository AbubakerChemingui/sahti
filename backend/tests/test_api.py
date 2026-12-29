"""End-to-end API tests: sign-up → profile → consultation → result → history (SRS §9)."""
import logging
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.engine import consultation as cons
from app.config import Settings
from app.main import create_app


# What a public deployment must bring (SEC-07): keys of its own, and a mailbox for the reset codes.
PUBLIC = {"public_deployment": True, "encryption_secret": "a-random-key-of-forty-characters-or-more",
          "jwt_secret": "another-random-key-of-forty-characters-too", "smtp_host": "smtp.example.tn",
          "mail_from": "Sahti <sahti@example.tn>"}


@pytest.fixture()
def client(tmp_path):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                        encryption_secret="test-only-key", clinical_bundle="demo_v1")
    return TestClient(create_app(settings))


def register(client, language="fr", consent=True):
    body = {"email": f"{uuid.uuid4().hex[:8]}@example.tn", "password": "correct-horse-1", "language": language,
            "isAdultConfirmed": True, "consent": {"granted": consent, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["accessToken"]}, body


ADULT = {"relation": "SELF", "fullName": "Amel Trabelsi", "dateOfBirth": "1990-04-02", "sex": "F", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "pregnancyStatus": "NO", "breastfeedingStatus": "NO",
         "allergies": [], "allergiesNone": True, "conditions": [], "conditionsNone": True,
         "medications": [], "medicationsNone": True}


def new_profile(client, headers, **changes):
    response = client.post("/api/v1/profiles", json={**ADULT, **changes}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["profileId"]


def test_register_validation_and_login(client):
    bad = client.post("/api/v1/auth/register", json={"email": "x@y.tn", "password": "short-but-ok", "language": "fr",
                                                     "isAdultConfirmed": False, "disclaimerVersion": "d-1",
                                                     "consent": {"granted": True, "textVersion": "c-1"}})
    assert bad.status_code == 403 and bad.json()["error"]["code"] == "E-AUTH-005"
    assert set(bad.json()["error"]) >= {"code", "message", "traceId"}
    _, body = register(client)
    again = client.post("/api/v1/auth/register", json=body)
    assert again.json()["error"]["code"] == "E-AUTH-004"
    wrong = client.post("/api/v1/auth/login", json={"email": body["email"], "password": "nope-nope"})
    unknown = client.post("/api/v1/auth/login", json={"email": "who@example.tn", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    ok = client.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]})
    assert ok.status_code == 200 and ok.json()["accessToken"]


def test_requests_without_a_token_are_refused(client):
    response = client.get("/api/v1/profiles")
    assert response.status_code == 401 and response.json()["error"]["code"] == "E-AUTH-001"


def test_profile_needs_consent(client):
    headers, _ = register(client, consent=False)
    response = client.post("/api/v1/profiles", json=ADULT, headers=headers)
    assert response.json()["error"]["code"] == "E-CONS-001"


def test_profile_validation(client):
    headers, _ = register(client)
    missing_pregnancy = {**ADULT}
    del missing_pregnancy["pregnancyStatus"]
    assert client.post("/api/v1/profiles", json=missing_pregnancy, headers=headers).status_code == 400
    child_as_self = client.post("/api/v1/profiles", json={**ADULT, "dateOfBirth": (date.today() - timedelta(days=11 * 365)).isoformat()}, headers=headers)
    assert child_as_self.json()["error"]["code"] == "E-VAL-002"
    bad_term = client.post("/api/v1/profiles", json={**ADULT, "allergiesNone": False,
                                                     "allergies": [{"termCode": "NOPE"}]}, headers=headers)
    assert bad_term.status_code == 400
    new_profile(client, headers)
    second_self = client.post("/api/v1/profiles", json=ADULT, headers=headers)
    assert second_self.status_code == 400


def test_profiles_are_private_to_their_owner(client):
    headers, _ = register(client)
    profile_id = new_profile(client, headers)
    other, _ = register(client)
    assert client.get(f"/api/v1/profiles/{profile_id}", headers=other).status_code == 404
    assert client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=other).status_code == 404


def test_health_data_is_encrypted_at_rest(client):
    headers, _ = register(client)
    new_profile(client, headers)
    row = client.app.state.api.db.one("SELECT data_enc FROM profiles")
    assert "Amel" not in row["data_enc"]


def keyed(headers):
    """API-18 needs an Idempotency-Key: a new UUID for each answer."""
    return {**headers, "Idempotency-Key": str(uuid.uuid4())}


def answer_all(client, headers, cid, step, yes, duration=2):
    while step["type"] == "QUESTION":
        q = step["question"]["code"]
        value = duration if q == "Q_DURATION_DAYS" else ("YES" if q in yes else "NO")
        response = client.post(f"/api/v1/consultations/{cid}/answers", json={"questionCode": q, "value": value},
                               headers=keyed(headers))
        assert response.status_code == 200, response.text
        step = response.json()["step"]
    return step


def test_full_consultation_with_own_words_and_history(client):
    headers, _ = register(client)
    profile_id = new_profile(client, headers)
    start = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                        headers=headers)
    assert start.status_code == 201
    cid = start.json()["consultationId"]
    assert start.json()["dataStatus"] == "DRAFT"

    described = client.post(f"/api/v1/consultations/{cid}/description",
                            json={"text": "J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours"}, headers=headers)
    assert described.json()["pendingStep"] == "CONVERTED_CONFIRMATION"
    blocked = client.post(f"/api/v1/consultations/{cid}/answers",
                          json={"questionCode": "Q_BREATHING_DIFFICULTY", "value": "NO"}, headers=keyed(headers))
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "E-CONS-006"
    items = [{"questionCode": i["questionCode"], "confirmed": True} for i in described.json()["converted"]]
    step = client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": items},
                       headers=headers).json()["step"]
    step = answer_all(client, headers, cid, step, {"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH", "Q_SORE_THROAT"})
    assert step["type"] == "RESULT"

    result = client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()
    assert result["resultType"] == "ILLNESS" and result["illness"]["code"] == "COLD"
    assert result["dataStatus"] == "DRAFT" and result["disclaimer"]
    assert result["remedies"] and result["medicines"]

    history = client.get(f"/api/v1/profiles/{profile_id}/consultations", headers=headers).json()
    assert history["total"] == 1 and history["items"][0]["resultType"] == "ILLNESS"
    finished = client.post(f"/api/v1/consultations/{cid}/answers",
                           json={"questionCode": "Q_FEVER", "value": "NO"}, headers=keyed(headers))
    assert finished.json()["error"]["code"] == "E-CONS-005"


def test_a_fatal_sign_ends_the_consultation_in_arabic_too(client):
    headers, _ = register(client, language="ar")
    profile_id = new_profile(client, headers)
    cid = client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=headers).json()["consultationId"]
    step = client.post(f"/api/v1/consultations/{cid}/answers",
                       json={"questionCode": "Q_BREATHING_DIFFICULTY", "value": "YES"},
                       headers=keyed(headers)).json()["step"]
    assert step["type"] == "RESULT" and step["dangerNotice"]["emergencyNumbers"] == [190, 198]
    undo = client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=headers)
    assert undo.status_code == 409 and undo.json()["error"]["code"] == "E-CONS-005"
    result = client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()
    assert result["resultType"] == "REFERRAL_DANGER" and result["medicines"] == result["remedies"] == []
    assert "190" in result["dangerNotice"]["message"] and "190" in result["message"]


def test_an_urgent_notice_is_carried_by_every_step_and_the_result(client):
    headers, _ = register(client)
    profile_id = new_profile(client, headers)
    url = "/api/v1/consultations"
    cid = client.post(url, json={"profileId": profile_id}, headers=headers).json()["consultationId"]
    for code, value in (("Q_BREATHING_DIFFICULTY", "NO"), ("Q_DURATION_DAYS", 10)):
        step = client.post(f"{url}/{cid}/answers", json={"questionCode": code, "value": value},
                           headers=keyed(headers)).json()["step"]
    assert step["type"] == "QUESTION" and step["dangerNotice"]["level"] == "URGENT"
    step = client.post(f"{url}/{cid}/answers/undo", headers=headers).json()["step"]
    assert step["dangerNotice"]["level"] == "URGENT"
    answer_all(client, headers, cid, step, {"Q_HEADACHE", "Q_HEAD_BAND"})
    result = client.get(f"{url}/{cid}/result", headers=headers).json()
    assert result["resultType"] == "ILLNESS" and result["dangerNotice"]["level"] == "URGENT"


def test_baby_profile_is_referred_and_acknowledged(client):
    headers, _ = register(client)
    new_profile(client, headers)
    baby = new_profile(client, headers, relation="CHILD", fullName="Baby Test", dateOfBirth=(date.today() - timedelta(days=300)).isoformat(),
                       sex="M", weightKg=8.5, pregnancyStatus=None, breastfeedingStatus=None)
    start = client.post("/api/v1/consultations", json={"profileId": baby}, headers=headers).json()
    assert start["status"] == "AWAITING_ACK" and start["step"]["type"] == "RESULT"
    result = client.get(f"/api/v1/consultations/{start['consultationId']}/result", headers=headers).json()
    assert result["resultType"] == "REFERRAL_AGE" and result["medicines"] == []
    ack = client.post(f"/api/v1/consultations/{start['consultationId']}/acknowledgement", headers=headers)
    assert ack.json()["status"] == "COMPLETED"


def test_expired_consultation_is_reported_once(client):
    headers, _ = register(client)
    profile_id = new_profile(client, headers)
    cid = client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=headers).json()["consultationId"]
    client.app.state.api.db.execute("UPDATE consultations SET started_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
                                    (cid,))
    first = client.get("/api/v1/profiles", headers=headers).json()["items"][0]
    assert [e["consultationId"] for e in first["expiredConsultations"]] == [cid]
    second = client.get("/api/v1/profiles", headers=headers).json()["items"][0]
    assert second["expiredConsultations"] == []


def test_draft_data_is_refused_in_a_public_deployment(tmp_path):
    client = TestClient(create_app(Settings(database_url=f"sqlite:///{tmp_path}/p.db", clinical_bundle="demo_v1", **PUBLIC)))
    assert client.get("/api/v1/health").json()["activeDataVersion"] is None
    headers, _ = register(client)
    response = client.get("/api/v1/profiles", headers=headers)
    assert response.status_code == 503 and response.json()["error"]["code"] == "E-DATA-002"


def test_logs_do_not_contain_personal_data(client, caplog):
    caplog.set_level("INFO")
    headers, body = register(client)
    new_profile(client, headers)
    text = caplog.text
    assert body["email"] not in text and "Amel" not in text and body["password"] not in text


def test_an_unexpected_error_is_logged_once_with_ids_hashed_and_without_its_message(client, caplog, monkeypatch):
    """NFR-09 / §14.4: an unexpected error answers 500 E-SYS-001 and is logged once, with the trace id, the code,
    the path with its ids hashed and where it was raised. Never the raw id, nor the exception's message, which can
    hold a value from the request. It is handled inside the app (this client would re-raise it otherwise), so
    uvicorn does not log it again with its message. The request line with status 500 and latency follows."""
    headers, _ = register(client)
    profile_id = new_profile(client, headers)
    cid = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                      headers=headers).json()["consultationId"]

    def broken(*args, **kwargs):
        raise ValueError("could not read the answer '38,5 SECRETMARK'")
    monkeypatch.setattr(cons, "step_view", broken)
    caplog.set_level("INFO")
    response = client.get(f"/api/v1/consultations/{cid}", headers=headers)

    trace = response.headers["X-Trace-Id"]
    assert response.status_code == 500 and response.json()["error"] == {
        "code": "E-SYS-001", "message": "Erreur technique. Réessayez.", "traceId": trace}
    records = [r for r in caplog.records if r.name != "httpx"]   # httpx: the test client's own log of its requests
    text = "\n".join(caplog.handler.format(r) for r in records)   # with any traceback a record carries
    assert cid not in text and "SECRETMARK" not in text and "38,5" not in text
    hashed = "#" + client.app.state.api.vault.log_hash(cid)
    errors = [r.getMessage() for r in records if r.levelname == "ERROR"]
    assert len(errors) == 1, errors
    assert all(part in errors[0] for part in ("E-SYS-001", f"GET /api/v1/consultations/{hashed}", "ValueError",
                                              "app/routes/consultations.py:", "consultation_reply", f"trace={trace}")), errors[0]
    assert any(r.getMessage().startswith(f"GET /api/v1/consultations/{hashed} 500 ") and f"trace={trace}" in
               r.getMessage() for r in records if r.levelname == "INFO")


def test_uvicorn_access_log_is_off_because_it_prints_the_ip_and_raw_ids(tmp_path):
    """NFR-09 / §14.4: uvicorn's access log prints the client's IP address and the raw ids in the path. uvicorn
    sets up its loggers, which turns that one on, before it loads the app, so creating the app turns it off again.
    The app's own request log, with ids hashed, replaces it."""
    access = logging.getLogger("uvicorn.access")
    level = access.level
    access.setLevel(logging.INFO)              # as uvicorn's logging setup leaves it
    access.disabled = False
    try:
        assert access.isEnabledFor(logging.INFO)
        create_app(Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                            encryption_secret="test-only-key", clinical_bundle="demo_v1"))
        assert not access.isEnabledFor(logging.INFO)
    finally:
        access.setLevel(level)


def test_web_client_is_served(client):
    response = client.get("/")
    assert response.status_code == 200 and "Sahti" in response.text


def test_every_response_carries_an_x_trace_id_that_matches_the_error_body(client):
    """SRS §9.1 / NFR-OBS-01: one traceId per request, in the header and in the error body."""
    ok = client.get("/api/v1/health")
    again = client.get("/api/v1/health")
    assert len(ok.headers["X-Trace-Id"]) == 16 and ok.headers["X-Trace-Id"] != again.headers["X-Trace-Id"]
    refused = client.get("/api/v1/profiles")
    assert refused.headers["X-Trace-Id"] == refused.json()["error"]["traceId"]
    invalid = client.post("/api/v1/auth/login", json=["not", "an", "object"])
    assert invalid.headers["X-Trace-Id"] == invalid.json()["error"]["traceId"]


def test_api09_delete_me_erases_every_trace_of_the_user(client):
    """SRS API-09 / FR-04 / AC-03: DELETE /me with the password → 204 and nothing of the user is left."""
    headers, body = register(client)
    profile_id = new_profile(client, headers)
    client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"}, headers=headers)

    wrong = client.request("DELETE", "/api/v1/me", json={"password": "not-my-password"}, headers=headers)
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "E-AUTH-003"
    assert client.get("/api/v1/profiles", headers=headers).status_code == 200  # nothing deleted yet

    gone = client.request("DELETE", "/api/v1/me", json={"password": body["password"]}, headers=headers)
    assert gone.status_code == 204
    db = client.app.state.api.db
    for table in ("users", "profiles", "consultations", "refresh_tokens"):
        assert db.one(f"SELECT COUNT(*) AS n FROM {table}")["n"] == 0, table
    assert client.get("/api/v1/me", headers=headers).json()["error"]["code"] == "E-AUTH-001"
    login = client.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]})
    assert login.status_code == 401


def test_account_deletion_is_only_reachable_as_delete(client):
    """The MVP's POST /me/delete stand-in is gone; the API matches SRS §9.2."""
    headers, body = register(client)
    response = client.post("/api/v1/me/delete", json={"password": body["password"]}, headers=headers)
    assert response.status_code in (404, 405)
