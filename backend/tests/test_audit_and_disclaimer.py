"""Audit events (SRS SEC-14, §8.1 AuditEvent, FR-04) and the disclaimer acknowledgement (API-08, FR-05, AC-04).

Written before the code. An account's events carry actorHash = HMAC-SHA256 of the account id, keyed with the
account's own audit key: the key goes with the account, so its events can then no longer be linked to anyone.
A danger notice is written by the system with its sign codes only: nothing in it points to a person or a
consultation. Each event is written in the same transaction as the change it records.
"""
import hashlib
import hmac
import json
import re
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import audit
from app.config import Settings
from app.db import Database
from app.main import create_app
from tests.test_api import answer_all, keyed, new_profile, register

HEX32 = re.compile(r"[0-9a-f]{32}")
BREATHLESS = {"questionCode": "Q_BREATHING_DIFFICULTY", "value": "YES"}   # an EMERGENCY danger sign


def make_client(tmp_path, **kwargs):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                        encryption_secret="test-only-key", clinical_bundle="demo_v1")
    return TestClient(create_app(settings), **kwargs)


@pytest.fixture()
def client(tmp_path):
    return make_client(tmp_path)


def events(client, action):
    rows = client.app.state.api.db.all("SELECT * FROM audit_events WHERE action = ? ORDER BY id", (action,))
    return [{**dict(r), "summary": json.loads(r["summary"]) if r["summary"] else None} for r in rows]


def actor_hash_of(client, headers):
    """§8.1: HMAC-SHA256 of the account id with the account's own audit key."""
    user_id = client.get("/api/v1/me", headers=headers).json()["userId"]
    key = client.app.state.api.db.one("SELECT audit_key FROM users WHERE id = ?", (user_id,))["audit_key"]
    return hmac.new(key.encode(), user_id.encode(), hashlib.sha256).hexdigest()


def delete_account(client, headers, password):
    return client.request("DELETE", "/api/v1/me", json={"password": password}, headers=headers)


def start(client, headers):
    profile_id = new_profile(client, headers)
    response = client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=headers)
    assert response.status_code == 201, response.text
    return profile_id, response.json()["consultationId"]


# ------------------------------------------------------------------ consent and disclaimer (SEC-14, FR-03, FR-05)
def test_register_records_the_consent_and_the_disclaimer_acknowledgement(client):
    headers, _ = register(client, language="ar")
    actor = actor_hash_of(client, headers)
    consent, = events(client, "CONSENT_GRANTED")
    assert consent["actor_type"] == "USER" and consent["actor_hash"] == actor
    assert consent["entity_type"] == "Consent" and HEX32.fullmatch(consent["entity_ref"])
    assert consent["summary"] == {"textVersion": "c-1", "language": "ar"}
    ack, = events(client, "DISCLAIMER_ACK")
    assert ack["actor_type"] == "USER" and ack["actor_hash"] == actor
    assert ack["entity_type"] == "DisclaimerAck" and HEX32.fullmatch(ack["entity_ref"])
    assert ack["summary"] == {"version": "d-1"}
    assert len(events(client, "REGISTER")) == 1


def test_register_without_consent_records_no_consent(client):
    register(client, consent=False)
    assert events(client, "CONSENT_GRANTED") == []
    assert len(events(client, "DISCLAIMER_ACK")) == 1


def test_consent_given_later_is_recorded_under_the_consent_id_returned(client):
    """API-07 / FR-03: the consent's language is the account's."""
    headers, _ = register(client, language="ar", consent=False)
    response = client.post("/api/v1/me/consent", json={"textVersion": "c-1", "granted": True}, headers=headers)
    assert response.status_code == 201, response.text
    consent, = events(client, "CONSENT_GRANTED")
    assert consent["entity_ref"] == response.json()["consentId"]
    assert consent["actor_hash"] == actor_hash_of(client, headers)
    assert consent["summary"] == {"textVersion": "c-1", "language": "ar"}


def test_a_consent_text_version_that_is_not_the_current_one_is_logged_as_unknown(client):
    """Only a known version reaches the audit log, so no text a caller made up is stored there. Such a consent is
    accepted for now: the SRS does not say whether it should be refused (TODO(abubaker) in app/audit.py)."""
    headers, _ = register(client, consent=False)
    response = client.post("/api/v1/me/consent", json={"textVersion": "made-up <b>", "granted": True}, headers=headers)
    assert response.status_code == 201, response.text
    assert events(client, "CONSENT_GRANTED")[0]["summary"]["textVersion"] == "UNKNOWN"


# ------------------------------------------------------------------ account deletion (FR-04, SEC-14)
def test_deleting_the_account_records_the_withdrawal_and_the_deletion(client):
    headers, body = register(client)
    actor = actor_hash_of(client, headers)
    user_id = client.get("/api/v1/me", headers=headers).json()["userId"]
    assert delete_account(client, headers, body["password"]).status_code == 204
    withdrawn, = events(client, "CONSENT_WITHDRAWN")
    deleted, = events(client, "DELETE_ACCOUNT")
    assert withdrawn["actor_type"] == deleted["actor_type"] == "USER"
    assert withdrawn["actor_hash"] == deleted["actor_hash"] == actor
    assert withdrawn["entity_type"] == "Consent"
    # The audit key went with the account: the hash can no longer be traced back to anyone.
    assert client.app.state.api.db.one("SELECT COUNT(*) AS n FROM users WHERE id = ?", (user_id,))["n"] == 0


def test_deleting_an_account_without_consent_records_no_withdrawal(client):
    headers, body = register(client, consent=False)
    assert delete_account(client, headers, body["password"]).status_code == 204
    assert events(client, "CONSENT_WITHDRAWN") == []
    assert len(events(client, "DELETE_ACCOUNT")) == 1


def test_if_an_event_cannot_be_written_the_deletion_is_rolled_back(tmp_path, monkeypatch):
    """FR-04: a failure mid-way rolls everything back (500 E-SYS-001); the events are part of the transaction."""
    client = make_client(tmp_path, raise_server_exceptions=False)
    headers, body = register(client)
    original = audit.write_audit

    def failing(tx, actor_type, actor_hash, action, *args, **kwargs):
        if action == "DELETE_ACCOUNT":
            raise sqlite3.OperationalError("disk full")
        return original(tx, actor_type, actor_hash, action, *args, **kwargs)
    monkeypatch.setattr(audit, "write_audit", failing)
    response = delete_account(client, headers, body["password"])
    assert response.status_code == 500 and response.json()["error"]["code"] == "E-SYS-001"
    assert client.get("/api/v1/me", headers=headers).status_code == 200
    assert events(client, "CONSENT_WITHDRAWN") == []


# ------------------------------------------------------------------ danger notices (FR-17, SEC-14)
def test_a_danger_notice_records_its_sign_codes_and_nothing_that_points_to_a_person(client):
    headers, body = register(client)
    profile_id, cid = start(client, headers)
    assert events(client, "DANGER_NOTICE") == []
    response = client.post(f"/api/v1/consultations/{cid}/answers", json=BREATHLESS, headers=keyed(headers))
    assert response.status_code == 200, response.text
    notice = response.json()["step"]["dangerNotice"]
    event, = events(client, "DANGER_NOTICE")
    assert event["actor_type"] == "SYSTEM" and event["actor_hash"] is None
    assert event["entity_type"] == "Consultation" and event["entity_ref"] is None
    assert event["summary"] == {"signCodes": notice["signCodes"], "dangerLevel": "EMERGENCY", "dataVersion": "demo_v1"}
    raw = json.dumps(event)
    user_id = client.get("/api/v1/me", headers=headers).json()["userId"]
    for personal in (cid, profile_id, user_id, body["email"], "Amel"):
        assert personal not in raw


def test_a_danger_notice_is_recorded_once_even_when_the_answer_is_sent_again(client):
    """A reply replayed through its Idempotency-Key, and the later steps that carry the notice, add no event."""
    headers, _ = register(client)
    _, cid = start(client, headers)
    key = keyed(headers)
    client.post(f"/api/v1/consultations/{cid}/answers", json={**BREATHLESS, "value": "NO"}, headers=keyed(headers))
    long = {"questionCode": "Q_DURATION_DAYS", "value": 10}   # URGENT: the consultation continues
    first = client.post(f"/api/v1/consultations/{cid}/answers", json=long, headers=key)
    again = client.post(f"/api/v1/consultations/{cid}/answers", json=long, headers=key)
    assert first.status_code == again.status_code == 200 and again.json() == first.json()
    step = client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=headers).json()["step"]
    step = answer_all(client, headers, cid, step, {"Q_HEADACHE", "Q_HEAD_BAND"})
    assert step["type"] == "RESULT" and step["dangerNotice"]["level"] == "URGENT"
    assert len(events(client, "DANGER_NOTICE")) == 1


def test_a_sign_that_ends_the_consultation_is_recorded_once_too(client):
    headers, _ = register(client)
    _, cid = start(client, headers)
    key = keyed(headers)
    first = client.post(f"/api/v1/consultations/{cid}/answers", json=BREATHLESS, headers=key).json()
    again = client.post(f"/api/v1/consultations/{cid}/answers", json=BREATHLESS, headers=key).json()
    assert first == again and first["status"] == "AWAITING_ACK"
    assert len(events(client, "DANGER_NOTICE")) == 1


def test_a_consultation_without_danger_signs_records_no_notice(client):
    headers, _ = register(client)
    _, cid = start(client, headers)
    step = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()["step"]
    assert answer_all(client, headers, cid, step, {"Q_HEADACHE", "Q_HEAD_BAND"})["type"] == "RESULT"
    assert events(client, "DANGER_NOTICE") == []


# ------------------------------------------------------------------ API-08 (FR-05, AC-04)
def test_api_08_acknowledges_the_current_version_only(client):
    headers, _ = register(client)
    wrong = client.post("/api/v1/me/disclaimer-ack", json={"version": "d-0"}, headers=headers)
    assert wrong.status_code == 400 and wrong.json()["error"]["code"] == "E-VAL-002"
    assert [d["field"] for d in wrong.json()["error"]["details"]] == ["version"]
    for bad in ({}, {"version": 1}, {"version": "d" * 21}, {"version": "d-1", "zzz": 1}):
        response = client.post("/api/v1/me/disclaimer-ack", json=bad, headers=headers)
        assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-001", bad
    assert len(events(client, "DISCLAIMER_ACK")) == 1   # the one written at registration

    ok = client.post("/api/v1/me/disclaimer-ack", json={"version": "d-1"}, headers=headers)
    assert ok.status_code == 201 and HEX32.fullmatch(ok.json()["ackId"]), ok.text
    ack = events(client, "DISCLAIMER_ACK")[-1]
    assert ack["entity_ref"] == ok.json()["ackId"] and ack["actor_hash"] == actor_hash_of(client, headers)
    assert ack["summary"] == {"version": "d-1"}
    unsigned = client.post("/api/v1/me/disclaimer-ack", json={"version": "d-1"})
    assert unsigned.status_code == 401 and unsigned.json()["error"]["code"] == "E-AUTH-001"


def test_a_new_disclaimer_version_blocks_until_it_is_acknowledged(client, monkeypatch):
    """AC-04: blocked with E-CONS-002 before the acknowledgement, allowed after it; a new version blocks again.
    GET /me and API-08 stay open, so the app can show the new text and send the acknowledgement."""
    headers, _ = register(client)
    assert client.get("/api/v1/profiles", headers=headers).status_code == 200
    monkeypatch.setattr(audit, "DISCLAIMER_VERSION", "d-2")
    blocked = client.get("/api/v1/profiles", headers=headers)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "E-CONS-002"
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["disclaimerVersionAcknowledged"] == "d-1" and me.json()["currentDisclaimerVersion"] == "d-2"
    old = client.post("/api/v1/me/disclaimer-ack", json={"version": "d-1"}, headers=headers)
    assert old.status_code == 400 and old.json()["error"]["code"] == "E-VAL-002"
    assert client.post("/api/v1/me/disclaimer-ack", json={"version": "d-2"}, headers=headers).status_code == 201
    assert client.get("/api/v1/profiles", headers=headers).status_code == 200
    assert client.get("/api/v1/me", headers=headers).json()["disclaimerVersionAcknowledged"] == "d-2"


def test_an_existing_database_records_d1_where_the_disclaimer_was_acknowledged(tmp_path):
    """Before API-08 only a timestamp was stored, and d-1 was the only version. The backfill runs once, when the
    column is added, so it never overwrites a later acknowledgement."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            language TEXT NOT NULL, consent_at TEXT, disclaimer_at TEXT, audit_key TEXT NOT NULL,
            created_at TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'USER');
        INSERT INTO users VALUES ('u1', 'a@example.tn', 'h', 'fr', NULL, '2026-01-01T09:00:00+00:00', 'k1',
                                  '2026-01-01T09:00:00+00:00', 'USER');
        INSERT INTO users VALUES ('u2', 'b@example.tn', 'h', 'fr', NULL, NULL, 'k2', '2026-01-01T09:00:00+00:00',
                                  'USER');""")
    conn.commit()
    conn.close()
    db = Database(f"sqlite:///{path}")
    versions = {r["id"]: r["disclaimer_version"] for r in db.all("SELECT id, disclaimer_version FROM users")}
    assert versions == {"u1": "d-1", "u2": None}
    db.execute("UPDATE users SET disclaimer_version = 'd-2' WHERE id = 'u1'")
    again = Database(f"sqlite:///{path}")
    assert again.one("SELECT disclaimer_version FROM users WHERE id = 'u1'")["disclaimer_version"] == "d-2"


# ------------------------------------------------------------------ the whole lifecycle (P1, §8.8)
def test_audit_events_hold_no_personal_data_across_an_account_lifecycle(client):
    headers, body = register(client, consent=False)
    user_id = client.get("/api/v1/me", headers=headers).json()["userId"]
    assert client.post("/api/v1/me/consent", json={"textVersion": "c-1", "granted": True},
                       headers=headers).status_code == 201
    assert client.post("/api/v1/me/disclaimer-ack", json={"version": "d-1"}, headers=headers).status_code == 201
    profile_id, cid = start(client, headers)
    assert client.post(f"/api/v1/consultations/{cid}/answers", json=BREATHLESS,
                       headers=keyed(headers)).status_code == 200
    assert delete_account(client, headers, body["password"]).status_code == 204
    rows = [dict(r) for r in client.app.state.api.db.all("SELECT * FROM audit_events")]
    assert {r["action"] for r in rows} == {"REGISTER", "CONSENT_GRANTED", "DISCLAIMER_ACK", "DANGER_NOTICE",
                                           "CONSENT_WITHDRAWN", "DELETE_ACCOUNT"}
    raw = json.dumps(rows, ensure_ascii=False)
    for personal in (body["email"], body["password"], user_id, profile_id, cid, "Amel", "Trabelsi"):
        assert personal not in raw
