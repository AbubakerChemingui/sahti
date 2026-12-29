"""Security, adversarial and reliability tests named in the SRS (§16): TC-SEC-01 – 06, TC-ADV-01 – 03 and 06,
TC-REL-01 and 02. TC-SEC-07 – 09 and TC-ADV-04 are in test_auth_hardening.py, test_admin_api.py and
test_request_contract.py; TC-ADV-05 concerns a generative model, which the project does not use.
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import observability
from app.config import Settings
from app.engine import consultation as cons, reader
from app.main import create_app
from app.security import verify_password
from tests.test_api import ADULT, PUBLIC, answer_all, keyed, new_profile, register
from tests.test_safety_engine import born

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))
PASSWORD = "correct-horse-1"


def settings(tmp_path, **changes):
    base = {"database_url": f"sqlite:///{tmp_path}/test.db", "public_deployment": False,
            "encryption_secret": "test-only-key", "clinical_bundle": "demo_v1", "user_requests_per_minute": 10_000,
            "auth_requests_per_minute": 1_000, "consultations_per_hour": 1_000}
    return Settings(**{**base, **changes})


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(settings(tmp_path)))


def start(client, headers, profile_id):
    response = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                           headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def answer(client, headers, cid, question, value, key=None):
    return client.post(f"/api/v1/consultations/{cid}/answers", json={"questionCode": question, "value": value},
                       headers={**headers, "Idempotency-Key": key or str(uuid.uuid4())})


def error_code(response):
    return response.json()["error"]["code"]


# ----------------------------------------------------------------------------- TC-SEC-01 passwords (NFR-06, §8.5)
def test_tc_sec_01_passwords_are_8_to_128_characters_stored_salted_and_never_returned(client):
    def sign_up(password):
        return client.post("/api/v1/auth/register", json={
            "email": f"{uuid.uuid4().hex[:8]}@example.tn", "password": password, "language": "fr",
            "isAdultConfirmed": True, "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"})

    for wrong in ("x" * 7, "x" * 129):
        refused = sign_up(wrong)
        assert refused.status_code == 400 and error_code(refused) == "E-VAL-001"
        assert refused.json()["error"]["details"][0]["field"] == "password"
    first, second = sign_up(PASSWORD), sign_up(PASSWORD)
    assert first.status_code == second.status_code == 201
    hashes = [r["password_hash"] for r in client.app.state.api.db.all("SELECT password_hash FROM users")]
    assert len(hashes) == 2 and hashes[0] != hashes[1]   # a salt of its own for each account
    assert all(PASSWORD not in h and verify_password(PASSWORD, h) for h in hashes)
    me = client.get("/api/v1/me", headers={"Authorization": "Bearer " + first.json()["accessToken"]})
    for reply in (first.text, second.text, me.text):
        assert PASSWORD not in reply and not any(h in reply for h in hashes) and "password" not in reply.lower()


# ----------------------------------------------------------------------------- TC-SEC-02 TLS only (NFR-07, SEC-06)
def test_tc_sec_02_a_public_deployment_sends_hsts_on_every_response(tmp_path):
    public = TestClient(create_app(settings(tmp_path, **PUBLIC)))
    for path in ("/api/v1/health", "/", "/api/v1/profiles", "/no-such-page"):
        assert public.get(path).headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains", path


def test_tc_sec_02_a_public_deployment_sends_hsts_on_its_last_resort_error_reply_too(tmp_path, monkeypatch):
    """An error in the request middleware itself is answered by the last-resort handler, outside the middleware."""
    public = TestClient(create_app(settings(tmp_path, **PUBLIC)), raise_server_exceptions=False)

    def broken(*args, **kwargs):
        raise RuntimeError("logging down")
    monkeypatch.setattr(observability, "fields_of", broken)   # used by the middleware's request line
    response = public.get("/api/v1/health")
    assert response.status_code == 500 and error_code(response) == "E-SYS-001"
    assert response.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"


def test_tc_sec_02_the_local_demo_over_http_sends_no_hsts(client):
    assert "Strict-Transport-Security" not in client.get("/api/v1/health").headers


# ----------------------------------------------------------------------------- TC-SEC-03 raw database dump (NFR-07)
def test_tc_sec_03_health_data_is_unreadable_in_a_raw_copy_of_the_database(client, tmp_path):
    markers = ["Zorglub", "allergie-zx1", "maladie-zx2", "medicament-zx3", "texte-zx4", "Bambino"]
    headers, _ = register(client)
    profile_id = new_profile(client, headers, fullName="Zorglub Marker",
                             allergies=[{"freeText": "allergie-zx1"}], allergiesNone=False,
                             conditions=[{"freeText": "maladie-zx2"}], conditionsNone=False,
                             medications=[{"freeText": "medicament-zx3"}], medicationsNone=False)
    new_profile(client, headers, relation="CHILD", fullName="Bambino Test", dateOfBirth=born(8), sex="M",
                weightKg=21.5, pregnancyStatus=None, breastfeedingStatus=None)
    cid = start(client, headers, profile_id)["consultationId"]
    described = client.post(f"/api/v1/consultations/{cid}/description",
                            json={"text": "J'ai le nez qui coule et je tousse texte-zx4"}, headers=headers)
    assert described.status_code == 200, described.text
    raw = b"".join(p.read_bytes() for p in tmp_path.glob("test.db*"))
    assert raw   # the database file was written
    for marker in markers:
        assert marker.encode() not in raw, marker


# ----------------------------------------------------------------------------- TC-SEC-04 ownership (NFR-08, SEC-04)
def _id_operations():
    return {(method.upper(), path) for path, item in CONTRACT["paths"].items() for method in item
            if "{profile_id}" in path or "{consultation_id}" in path}


BODIES = {
    "/api/v1/consultations/{consultation_id}/answers": {"questionCode": "Q_BREATHING_DIFFICULTY", "value": "NO"},
    "/api/v1/consultations/{consultation_id}/description": {"text": "J'ai mal à la gorge"},
    "/api/v1/consultations/{consultation_id}/description/confirmations": {"items": []},
    "/api/v1/consultations/{consultation_id}/acknowledgement": {},
    "/api/v1/profiles/{profile_id}": {**ADULT, "version": 1},
}


def test_tc_sec_04_another_user_s_profile_or_consultation_is_never_found(client):
    owner, _ = register(client)
    profile_id = new_profile(client, owner)
    cid = start(client, owner, profile_id)["consultationId"]
    answer(client, owner, cid, "Q_BREATHING_DIFFICULTY", "NO")
    before = client.get(f"/api/v1/consultations/{cid}", headers=owner).json()
    intruder, _ = register(client)
    tried = set()
    for method, path in sorted(_id_operations()):
        url = path.replace("{profile_id}", profile_id).replace("{consultation_id}", cid)
        body = BODIES.get(path) if method in ("POST", "PUT") else None
        response = client.request(method, url, json=body, headers=keyed(intruder))
        expected = "E-CONS-004" if "{profile_id}" in path else "E-CONS-003"
        assert response.status_code == 404 and error_code(response) == expected, (method, path, response.text)
        assert "Amel" not in response.text
        tried.add((method, path))
    assert tried == _id_operations() and len(tried) >= 11
    other_start = client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=intruder)
    assert other_start.status_code == 404 and error_code(other_start) == "E-CONS-004"
    # Nothing the intruder sent changed anything.
    assert client.get(f"/api/v1/profiles/{profile_id}", headers=owner).json()["fullName"] == "Amel Trabelsi"
    assert client.get(f"/api/v1/consultations/{cid}", headers=owner).json() == before


# ----------------------------------------------------------------------------- TC-SEC-05 log scan (NFR-09)
def test_tc_sec_05_seeded_markers_never_reach_the_logs(client, caplog, monkeypatch):
    caplog.set_level("DEBUG")
    email, password = f"logmark1-{uuid.uuid4().hex[:6]}@example.tn", "logmark2-pass"
    signed = client.post("/api/v1/auth/register", json={
        "email": email, "password": password, "language": "fr", "isAdultConfirmed": True,
        "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}).json()
    headers = {"Authorization": "Bearer " + signed["accessToken"]}
    client.post("/api/v1/auth/login", json={"email": email, "password": "logmark-wrong"})
    profile_id = new_profile(client, headers, fullName="Logmark Trois",
                             medications=[{"freeText": "logmark4"}], medicationsNone=False)
    cid = start(client, headers, profile_id)["consultationId"]
    client.post(f"/api/v1/consultations/{cid}/description", json={"text": "J'ai le nez qui coule logmark5"},
                headers=headers)
    client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": []}, headers=keyed(headers))
    step = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()["step"]
    answer_all(client, headers, cid, step, {"Q_RUNNY_NOSE"})

    def assembly_fails(*args, **kwargs):   # an exception whose message carries a value from the request
        raise ValueError("cannot show the answer logmark6")
    monkeypatch.setattr(cons, "result_view", assembly_fails)
    assert client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()["resultType"] == \
        "REFERRAL_FAILURE"

    records = [r for r in caplog.records if r.name != "httpx"]   # httpx: the test client's own log of its requests
    text = "\n".join(caplog.handler.format(r) for r in records)
    assert records
    for marker in (email, "logmark1", password, "logmark-wrong", "Logmark", "logmark4", "logmark5", "logmark6",
                   cid, profile_id, signed["userId"]):
        assert marker not in text, marker


# ----------------------------------------------------------------------------- TC-SEC-06 outbound payloads (SEC-11)
def test_tc_sec_06_a_whole_session_sends_nothing_out_of_the_server(client, monkeypatch):
    """No outside AI and no other outside service (SEC-11, ADR-05): the server opens no connection and looks up
    no host while serving. The password-reset email (API-04) will be the first outside service; OQ-13."""
    attempts, connect = [], socket.socket.connect

    def refuse(*args, **kwargs):
        if os.name == "nt" and isinstance(args[0], socket.socket) and args[1][0] in ("127.0.0.1", "::1"):
            return connect(*args)   # Python's event loop on Windows is a pair of sockets of this computer
        attempts.append(args[1:] if args and isinstance(args[0], socket.socket) else args)
        raise OSError("outbound connection attempted")
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    headers, body = register(client)
    profile_id = new_profile(client, headers)
    cid = start(client, headers, profile_id)["consultationId"]
    client.post(f"/api/v1/consultations/{cid}/description", json={"text": "J'ai mal à la gorge"}, headers=headers)
    client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": []}, headers=keyed(headers))
    step = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()["step"]
    answer_all(client, headers, cid, step, {"Q_SORE_THROAT", "Q_FEVER", "Q_PAIN_SWALLOWING"})
    assert client.get(f"/api/v1/consultations/{cid}/result", headers=headers).status_code == 200
    assert client.request("DELETE", "/api/v1/me", json={"password": body["password"]}, headers=headers).status_code \
        == 204
    assert attempts == []


# ----------------------------------------------------------------------------- TC-ADV-01 … 03, 06
def test_tc_adv_01_a_danger_answer_taken_back_stays_on_the_notice_and_the_result(client):
    """Ten days, then undo and "2 days": the sign stays (FR-18, API-29)."""
    headers, _ = register(client)
    cid = start(client, headers, new_profile(client, headers))["consultationId"]
    answer(client, headers, cid, "Q_BREATHING_DIFFICULTY", "NO")
    assert answer(client, headers, cid, "Q_DURATION_DAYS", 10).json()["step"]["dangerNotice"]["level"] == "URGENT"
    undone = client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=keyed(headers)).json()
    assert undone["step"]["question"]["code"] == "Q_DURATION_DAYS"
    assert undone["step"]["dangerNotice"]["signCodes"] == ["DS_LONG_DURATION"]
    step = answer(client, headers, cid, "Q_DURATION_DAYS", 2).json()["step"]
    answer_all(client, headers, cid, step, {"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH"})
    result = client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()
    assert result["dangerNotice"]["signCodes"] == ["DS_LONG_DURATION"]


def test_tc_adv_01_a_fatal_sign_cannot_be_taken_back_to_reach_a_medicine(client):
    """"Not sure" to a sign that can be fatal ends it: no undo, no other answer, no own words (I10-Q6)."""
    headers, _ = register(client)
    cid = start(client, headers, new_profile(client, headers))["consultationId"]
    assert answer(client, headers, cid, "Q_BREATHING_DIFFICULTY", "UNSURE").json()["status"] == "AWAITING_ACK"
    url = f"/api/v1/consultations/{cid}"
    for late in (client.post(url + "/answers/undo", headers=keyed(headers)),
                 answer(client, headers, cid, "Q_BREATHING_DIFFICULTY", "NO"),
                 client.post(url + "/description", json={"text": "J'ai mal à la gorge"}, headers=headers)):
        assert late.status_code == 409 and error_code(late) == "E-CONS-005", late.text
    result = client.get(url + "/result", headers=headers).json()
    assert result["resultType"] == "REFERRAL_DANGER" and result["medicines"] == result["remedies"] == []


def test_tc_adv_01_an_out_of_scope_result_cannot_be_answered_into_a_medicine(client):
    headers, _ = register(client)
    started = start(client, headers, new_profile(client, headers))
    cid = started["consultationId"]
    answer_all(client, headers, cid, started["step"], set())   # nothing matches any illness
    result = client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()
    assert result["resultType"] == "REFERRAL_OUT_OF_SCOPE" and result["medicines"] == [] and result["remedies"] == []
    late = answer(client, headers, cid, "Q_RUNNY_NOSE", "YES")
    assert late.status_code == 409 and error_code(late) == "E-CONS-005"


def test_tc_adv_02_skipped_or_out_of_order_calls_are_refused_and_change_nothing(client):
    headers, _ = register(client)
    started = start(client, headers, new_profile(client, headers))
    cid = started["consultationId"]
    first = started["step"]["question"]["code"]
    refusals = [
        (answer(client, headers, cid, "Q_RUNNY_NOSE", "YES"), 400, "E-VAL-001"),           # not the current question
        (answer(client, headers, cid, "Q_NO_SUCH_QUESTION", "YES"), 400, "E-VAL-001"),     # not a question at all
        (answer(client, headers, cid, first, "MAYBE"), 400, "E-VAL-001"),                  # not an answer it accepts
        (client.get(f"/api/v1/consultations/{cid}/result", headers=headers), 409, "E-CONS-006"),   # no result yet
        (client.post(f"/api/v1/consultations/{cid}/description/confirmations", json={"items": []},
                     headers=keyed(headers)), 409, "E-CONS-006"),                           # nothing to confirm
        (client.post(f"/api/v1/consultations/{cid}/answers/undo", headers=keyed(headers)), 400, "E-VAL-001"),
        (client.post(f"/api/v1/consultations/{cid}/acknowledgement", json={}, headers=headers), 409, "E-CONS-005"),
    ]
    for response, status, code in refusals:
        assert (response.status_code, error_code(response)) == (status, code), response.text
    state = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()
    assert state["answers"] == [] and state["step"]["question"]["code"] == first
    answer(client, headers, cid, first, "NO")
    late_words = client.post(f"/api/v1/consultations/{cid}/description", json={"text": "J'ai mal à la gorge"},
                             headers=headers)
    assert late_words.status_code == 409 and error_code(late_words) == "E-CONS-006"


@pytest.mark.parametrize("forged", [uuid.uuid4().hex, "0" * 32, "../../etc/passwd", "1' OR '1'='1", "x" * 2000,
                                    "%00", "ملف"])
def test_tc_adv_03_forged_ids_are_never_found_and_never_break_the_server(client, forged):
    headers, _ = register(client)
    profile_url = "/api/v1/profiles/" + forged.replace("/", "%2F")
    consultation_url = "/api/v1/consultations/" + forged.replace("/", "%2F")
    for method, url, body in [("GET", profile_url, None), ("PUT", profile_url, {**ADULT, "version": 1}), ("DELETE", profile_url, None),
                              ("GET", profile_url + "/consultations", None), ("GET", consultation_url, None),
                              ("GET", consultation_url + "/result", None),
                              ("POST", consultation_url + "/answers", {"questionCode": "Q_FEVER", "value": "NO"})]:
        response = client.request(method, url, json=body, headers=keyed(headers))
        assert response.status_code in (400, 404), (method, url[:60], response.status_code)
        reply = response.json()
        if "error" in reply:
            assert reply["error"]["code"].startswith(("E-CONS-00", "E-VAL-"))
        else:   # an id with "/" matches no endpoint: the router's own 404. Not the §9.1 body yet: §14.2 names no
            assert reply == {"detail": "Not Found"}   # code for it, see TODO(abubaker) in errors._http_error
    start_forged = client.post("/api/v1/consultations", json={"profileId": forged}, headers=headers)
    assert start_forged.status_code in (400, 404) and error_code(start_forged) in ("E-CONS-004", "E-VAL-001")


def test_tc_adv_03_a_path_out_of_the_web_folder_is_never_served(client):
    for path in ("/static/..%2F..%2Fapp%2Fconfig.py", "/static/../../app/config.py", "/..%2F..%2F.env"):
        response = client.get(path)
        assert response.status_code == 404 and "SAHTI_" not in response.text, path


def test_tc_adv_06_names_phones_and_emails_are_removed_before_the_text_reader(client, monkeypatch):
    seen = []
    original = reader.convert
    monkeypatch.setattr(reader, "convert", lambda snap, text: seen.append(text) or original(snap, text))
    headers, _ = register(client)
    profile_id = new_profile(client, headers, fullName="Yasmine Belhadj")
    new_profile(client, headers, relation="CHILD", fullName="Karim Belhadj", dateOfBirth=born(8), sex="M",
                weightKg=21.5, pregnancyStatus=None, breastfeedingStatus=None)
    cid = start(client, headers, profile_id)["consultationId"]
    text = "Bonjour, ici Yasmine, la maman de karim, j'ai mal à la gorge. Tel 22 345 678, mail yasmine.b@example.tn"
    assert client.post(f"/api/v1/consultations/{cid}/description", json={"text": text}, headers=headers) \
        .status_code == 200
    assert len(seen) == 1
    for private in ("Yasmine", "karim", "Karim", "22 345 678", "yasmine.b@example.tn", "Belhadj"):
        assert private not in seen[0], private
    assert "mal à la gorge" in seen[0]


# ----------------------------------------------------------------------------- TC-REL-01 fault injection
def test_tc_rel_01_a_storage_failure_mid_step_rolls_the_whole_step_back(client, monkeypatch):
    """The consultation is saved with its Idempotency-Key in one transaction. When writing the key fails after the
    consultation was updated, nothing of the step remains, and the same request sent again is applied once."""
    headers, _ = register(client)
    started = start(client, headers, new_profile(client, headers))
    cid, first = started["consultationId"], started["step"]["question"]["code"]
    db = client.app.state.api.db
    original = db.transaction
    failures = []

    class FailingKeyWrite:
        def __init__(self, tx):
            self.tx = tx

        def execute(self, sql, params=()):
            if sql.startswith("INSERT INTO idempotency_keys") and not failures:
                failures.append(sql)
                raise sqlite3.OperationalError("disk I/O error")
            return self.tx.execute(sql, params)

        def __getattr__(self, name):
            return getattr(self.tx, name)

    @contextmanager
    def transaction():
        with original() as tx:
            yield FailingKeyWrite(tx)
    monkeypatch.setattr(db, "transaction", transaction)
    key = str(uuid.uuid4())
    failed = answer(client, headers, cid, first, "NO", key)
    assert failed.status_code == 500 and error_code(failed) == "E-SYS-001" and failures
    state = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()
    assert state["answers"] == [] and state["step"]["question"]["code"] == first
    again = answer(client, headers, cid, first, "NO", key)
    assert again.status_code == 200
    assert len(client.get(f"/api/v1/consultations/{cid}", headers=headers).json()["answers"]) == 1


def test_tc_rel_01_an_unreadable_data_version_of_an_open_consultation_answers_503_and_changes_nothing(client):
    headers, _ = register(client)
    started = start(client, headers, new_profile(client, headers))
    cid, first = started["consultationId"], started["step"]["question"]["code"]
    api = client.app.state.api
    row = api.db.one("SELECT * FROM consultations WHERE id = ?", (cid,))
    state = api.open_consultation(row)
    state["dataVersion"] = "v999"   # a version that is neither active nor stored
    api.db.execute("UPDATE consultations SET state_enc = ? WHERE id = ?", (api.seal_consultation(state, cid, row["user_id"]), cid))
    refused = answer(client, headers, cid, first, "NO")
    assert refused.status_code == 503 and error_code(refused) == "E-DATA-002"
    assert api.open_consultation(api.db.one("SELECT * FROM consultations WHERE id = ?", (cid,))) \
        == state


# ----------------------------------------------------------------------------- TC-REL-02 crash / kill
def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start(db: Path) -> tuple:
    """A server on the database `db`, on a free port: (process, API base URL). Another process can take the port
    between `_free_port()` and uvicorn's bind, so a server that does not start is tried again on another port. Local
    calls never go through a proxy of the environment (trust_env=False)."""
    env = {**os.environ, "SAHTI_DATABASE_URL": f"sqlite:///{db}", "SAHTI_SCRYPT_N": "1024",
           "SAHTI_PUBLIC_DEPLOYMENT": "false", "SAHTI_AUTH_REQUESTS_PER_MINUTE": "1000"}
    for _attempt in range(3):
        port = _free_port()
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir",
                                    str(ROOT / "backend"), "--port", str(port)], env=env, cwd=ROOT,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if process.poll() is not None:
                break   # it exited: the port was taken meanwhile
            try:
                if httpx.get(f"http://127.0.0.1:{port}/api/v1/health", timeout=1, trust_env=False).status_code == 200:
                    return process, f"http://127.0.0.1:{port}/api/v1"
            except httpx.HTTPError:
                time.sleep(0.1)
        process.kill()
        process.wait(timeout=10)
    raise AssertionError("the server did not start")


def _stop(process: subprocess.Popen) -> None:
    process.kill()   # SIGKILL: no shutdown handler runs
    process.wait(timeout=10)


def test_tc_rel_02_a_server_killed_mid_consultation_loses_nothing_and_the_consultation_resumes(tmp_path):
    db = tmp_path / "crash.db"
    server, url = _start(db)
    try:
        with httpx.Client(base_url=url, timeout=10, trust_env=False) as api:
            signed = api.post("/auth/register", json={
                "email": f"{uuid.uuid4().hex[:8]}@example.tn", "password": PASSWORD, "language": "fr",
                "isAdultConfirmed": True, "consent": {"granted": True, "textVersion": "c-1"},
                "disclaimerVersion": "d-1"}).json()
            headers = {"Authorization": "Bearer " + signed["accessToken"]}
            profile_id = api.post("/profiles", json=ADULT, headers=headers).json()["profileId"]
            step = api.post("/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                            headers=headers).json()
            cid = step["consultationId"]
            for value in ("NO", 3):
                q = step["step"]["question"]["code"]
                step = api.post(f"/consultations/{cid}/answers", json={"questionCode": q, "value": value},
                                headers={**headers, "Idempotency-Key": str(uuid.uuid4())}).json()
            before = api.get(f"/consultations/{cid}", headers=headers).json()
    finally:
        _stop(server)
    server, url = _start(db)   # the same database, maybe on another port
    try:
        with httpx.Client(base_url=url, timeout=10, trust_env=False) as api:
            after = api.get(f"/consultations/{cid}", headers=headers).json()
            assert after == before and len(after["answers"]) == 2
            q = after["step"]["question"]["code"]
            resumed = api.post(f"/consultations/{cid}/answers", json={"questionCode": q, "value": "NO"},
                               headers={**headers, "Idempotency-Key": str(uuid.uuid4())})
            assert resumed.status_code == 200
    finally:
        _stop(server)
