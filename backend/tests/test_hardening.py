"""Points T1 – T6 of the review of 2026-12-26: two requests at once, password guessing, headers, weights."""
from __future__ import annotations

import hashlib
import re
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import clinical, profiles, security
from app.config import Settings
from app.engine import rules
from app.main import create_app
from tests.test_safety_engine import born

ACCOUNT = {"email": "deux@example.tn", "password": "correct-horse-1", "language": "fr", "isAdultConfirmed": True,
           "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
ADULT = {"relation": "SELF", "fullName": "Amel Test", "dateOfBirth": "1990-04-02", "sex": "M", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "allergies": [], "allergiesNone": True, "conditions": [],
         "conditionsNone": True, "medications": [], "medicationsNone": True}
SNAP = clinical.load_bundle()


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(Settings(f"sqlite:///{tmp_path}/t.db", False, "test-only-key", "demo_v2",
                                          user_requests_per_minute=10_000, auth_requests_per_minute=1_000)))


def together(call, times: int = 8) -> list:
    """The status codes of the same call sent by several threads at the same moment."""
    gate, codes = threading.Barrier(times), []

    def one():
        gate.wait()
        codes.append(call().status_code)
    threads = [threading.Thread(target=one) for _ in range(times)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return sorted(codes)


def signed_in(client) -> dict:
    return {"Authorization": "Bearer " + client.post("/api/v1/auth/register", json=ACCOUNT).json()["accessToken"]}


def test_t1_two_sign_ups_with_one_email_make_one_account_and_no_server_error(client):
    assert together(lambda: client.post("/api/v1/auth/register", json=ACCOUNT)) == [201] + [409] * 7
    assert client.app.state.api.db.one("SELECT COUNT(*) AS n FROM users")["n"] == 1


def test_t2_two_saves_at_once_make_one_own_profile(client):
    head = signed_in(client)
    codes = together(lambda: client.post("/api/v1/profiles", json=ADULT, headers=head))
    assert codes == [201] + [400] * 7
    child = {**ADULT, "relation": "CHILD", "dateOfBirth": born(8), "weightKg": 25}
    assert [client.post("/api/v1/profiles", json=child, headers=head).status_code for _ in range(2)] == [201, 201]


def test_t3_guessing_the_password_to_delete_the_account_is_locked_like_the_login(client):
    head = signed_in(client)

    def delete(password):
        return client.request("DELETE", "/api/v1/me", json={"password": password}, headers=head)
    assert [delete(f"wrong-{i}").status_code for i in range(5)] == [401] * 5
    locked = delete(ACCOUNT["password"])
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "E-SYS-002" and int(locked.headers["Retry-After"]) > 0
    assert client.get("/api/v1/me", headers=head).status_code == 200   # still signed in, account still there


def test_t4_every_reply_has_the_browser_protections_and_health_data_is_never_stored(client):
    head = signed_in(client)
    for reply in (client.get("/api/v1/profiles", headers=head), client.get("/api/v1/profiles"), client.get("/"),
                  client.get("/static/app.js")):
        assert reply.headers["X-Content-Type-Options"] == "nosniff" and reply.headers["X-Frame-Options"] == "DENY"
        assert reply.headers["Referrer-Policy"] == "no-referrer"
        is_api = "/api/" in str(reply.url)
        assert (reply.headers.get("Cache-Control") == "no-store") == is_api


def test_t4_the_page_may_only_run_its_own_scripts(client):
    page = client.get("/")
    policy = dict(part.strip().split(" ", 1) for part in page.headers["Content-Security-Policy"].split(";"))
    assert policy["default-src"] == "'self'" and policy["frame-ancestors"] == policy["object-src"] == "'none'"
    assert "'unsafe-inline'" not in policy["script-src"] and "'unsafe-eval'" not in policy["script-src"]
    inline = re.findall(r"<script>|\son\w+=", page.text)
    assert len(inline) == policy["script-src"].count("sha256-")   # each inline script is allowed by its own hash
    assert "http" not in policy["script-src"]


def test_t5_the_library_that_encrypts_health_data_is_not_an_old_one():
    pinned = re.search(r"^cryptography==(\d+)", (Path(__file__).parents[2] / "requirements.txt").read_text(), re.M)
    assert int(pinned[1]) >= 51


@pytest.mark.parametrize("typed, kept", [(14.95, 14.9), (14.99, 14.9), (15, 15.0), (39.96, 39.9), (12.3, 12.3), (8.1, 8.1)])
def test_t6_a_weight_is_kept_to_100_grams_and_never_rounded_up(typed, kept):
    assert profiles.check_weight(typed, adult=False) == kept


@pytest.mark.parametrize("uncertain", [False, True])
def test_t6_no_weight_falls_between_two_dose_bands(uncertain):
    """Every weight a child's profile can hold, in steps of 100 g: the syrup has a band from 10 to 39.9 kg."""
    margin = SNAP.setting("uncertainWeightMarginKg") if uncertain else 0
    for tenths in range(80, 1501):
        profile = {"weightKg": tenths / 10, "weightUncertain": uncertain, "sex": "M", "items": []}
        weight, _ = rules._dose_weight(SNAP, profile, 60)
        bands = [r for r in SNAP.dose_rules if r.medicine == "MED_PARA_SYRUP" and r.matches(60, weight)]
        assert len(bands) == (10 <= round(tenths / 10 - margin, 1) <= 39.9), tenths / 10


# ------------------------------------------------------------------ many people log in at once (2026-12-27)
def test_passwords_are_hashed_a_few_at_a_time_and_only_with_a_slot(client, monkeypatch):
    """One hash takes 128 MB: 100 people who logged in at the same moment took 5 GB, and made everybody else wait
    (scripts/perf/load_test.py --logins 100). Every endpoint that hashes a password must wait for a slot first."""
    real, running, highest, without, lock = hashlib.scrypt, 0, 0, 0, threading.Lock()
    slots = security._SLOTS._value

    def slow(*args, **kwargs):
        nonlocal running, highest, without
        with lock:
            running, without = running + 1, without + (security._SLOTS._value == slots)
            highest = max(highest, running)
        time.sleep(0.02)
        with lock:
            running -= 1
        return real(*args, **kwargs)
    monkeypatch.setattr(security.hashlib, "scrypt", slow)

    head, who = signed_in(client), {"email": ACCOUNT["email"], "password": ACCOUNT["password"]}
    assert together(lambda: client.post("/api/v1/auth/login", json=who), times=12) == [200] * 12
    assert 1 < highest <= slots <= 4 or highest == slots == 1
    client.post("/api/v1/auth/login", json={**who, "email": "nobody@example.tn"})
    client.post("/api/v1/auth/password-resets", json={"email": who["email"], "code": "12345678", "newPassword": "another-horse-9"})
    assert client.request("DELETE", "/api/v1/me", json={"password": "wrong"}, headers=head).status_code == 401
    assert client.request("DELETE", "/api/v1/me", json={"password": who["password"]}, headers=head).status_code == 204
    assert without == 0, "a password was hashed without waiting for a slot"
    assert security._SLOTS._value == slots   # all given back, also after an error
