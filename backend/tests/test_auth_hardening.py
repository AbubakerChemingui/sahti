"""Authentication hardening (SRS SEC-01, SEC-02, SEC-09, SEC-12, SEC-13, §9.1, API-02, API-03; TC-SEC-07, TC-SEC-09).

Written before the code. Time is moved by replacing `app.main._now`, so no test sleeps.
"""
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.config import Settings
from app.main import create_app

PASSWORD = "correct-horse-1"


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture()
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(main, "_now", c)
    return c


def make_client(tmp_path, **overrides):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                        encryption_secret="test-only-key", clinical_bundle="demo_v1", **overrides)
    return TestClient(create_app(settings))


@pytest.fixture()
def client(tmp_path, clock):
    return make_client(tmp_path)


def register(client, consent=True):
    body = {"email": f"{uuid.uuid4().hex[:8]}@example.tn", "password": PASSWORD, "language": "fr",
            "isAdultConfirmed": True, "consent": {"granted": consent, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201, response.text
    return response.json(), body


def bearer(token):
    return {"Authorization": "Bearer " + token}


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def b64(part: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(part).encode()).rstrip(b"=").decode()


# ------------------------------------------------------------------ SEC-01 / API-02 / API-03: token pair
def test_login_returns_a_15_minute_jwt_and_an_opaque_refresh_token(client):
    out, body = register(client)
    assert out["refreshToken"] and out["accessToken"].count(".") == 2   # API-01 also returns the pair
    response = login(client, body["email"])
    assert response.status_code == 200
    pair = response.json()
    assert pair["expiresIn"] == 900
    header, claims, _ = pair["accessToken"].split(".")
    assert json.loads(base64.urlsafe_b64decode(header + "==")) == {"alg": "HS256", "typ": "JWT"}
    claims = json.loads(base64.urlsafe_b64decode(claims + "=="))
    assert claims["exp"] - claims["iat"] == 900
    assert "email" not in claims and body["email"] not in pair["accessToken"]   # no personal data in the token
    assert pair["refreshToken"].count(".") == 0 and len(pair["refreshToken"]) >= 40
    assert client.get("/api/v1/me", headers=bearer(pair["accessToken"])).status_code == 200


def test_access_token_expires_after_15_minutes(client, clock):
    out, _ = register(client)
    clock.advance(minutes=14, seconds=59)
    assert client.get("/api/v1/me", headers=bearer(out["accessToken"])).status_code == 200
    clock.advance(seconds=1)
    expired = client.get("/api/v1/me", headers=bearer(out["accessToken"]))
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "E-AUTH-001"


@pytest.mark.parametrize("forge", ["signature", "alg_none", "alg_hs512", "other_secret", "garbage"])
def test_forged_access_tokens_are_refused(client, tmp_path, forge):
    out, _ = register(client)
    header, claims, signature = out["accessToken"].split(".")
    if forge == "signature":
        token = f"{header}.{claims}.{signature[:-2]}AA"
    elif forge == "alg_none":
        token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{claims}."
    elif forge == "alg_hs512":
        token = f"{b64({'alg': 'HS512', 'typ': 'JWT'})}.{claims}.{signature}"
    elif forge == "other_secret":
        other = make_client(tmp_path / "other", jwt_secret="someone-else")
        token = register(other)[0]["accessToken"]
        claims_other = token.split(".")[1]
        token = f"{header}.{claims_other}.{token.split('.')[2]}"   # valid elsewhere, not here
    else:
        token = "not-a-token"
    refused = client.get("/api/v1/me", headers=bearer(token))
    assert refused.status_code == 401 and refused.json()["error"]["code"] == "E-AUTH-001"


def test_refresh_rotates_the_pair_and_revokes_the_old_refresh_token(client):
    out, _ = register(client)
    response = client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]})
    assert response.status_code == 200, response.text
    pair = response.json()
    assert pair["expiresIn"] == 900 and pair["refreshToken"] != out["refreshToken"]
    assert client.get("/api/v1/me", headers=bearer(pair["accessToken"])).status_code == 200
    again = client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]})
    assert again.status_code == 401 and again.json()["error"]["code"] == "E-AUTH-001"


def test_reusing_a_rotated_refresh_token_revokes_the_whole_session(client):
    """A replayed refresh token means it was copied: every token of that sign-in stops working (OWASP)."""
    out, _ = register(client)
    pair = client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]}).json()
    client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]})   # the replay
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": pair["refreshToken"]}).status_code == 401
    assert client.get("/api/v1/me", headers=bearer(pair["accessToken"])).status_code == 401


def test_other_sign_ins_survive_a_revoked_session(client):
    _, body = register(client)
    first, second = login(client, body["email"]).json(), login(client, body["email"]).json()
    client.post("/api/v1/auth/logout", headers=bearer(first["accessToken"]))
    assert client.get("/api/v1/me", headers=bearer(second["accessToken"])).status_code == 200


def test_refresh_token_expires_after_30_days(client, clock):
    out, _ = register(client)
    clock.advance(days=30)
    expired = client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]})
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "E-AUTH-001"


@pytest.mark.parametrize("body", [{"refreshToken": "made-up"}, {"refreshToken": ""}])
def test_bad_refresh_tokens_are_refused(client, body):
    response = client.post("/api/v1/auth/refresh", json=body)
    assert response.status_code == 401 and response.json()["error"]["code"] == "E-AUTH-001"


@pytest.mark.parametrize("body", [{}, {"refreshToken": 7}, {"refreshToken": None}])
def test_refresh_bodies_without_a_token_string_are_refused_by_the_schema(client, body):
    """SEC-08: a missing field or a wrong JSON type is a validation error, before any token is looked up."""
    response = client.post("/api/v1/auth/refresh", json=body)
    assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-001"
    assert [d["field"] for d in response.json()["error"]["details"]] == ["refreshToken"]


def test_refresh_tokens_are_stored_hashed(client):
    out, _ = register(client)
    rows = client.app.state.api.db.all("SELECT * FROM refresh_tokens")
    assert rows and all(out["refreshToken"] not in str(tuple(row)) for row in rows)


def test_logout_revokes_the_access_and_the_refresh_token_at_once(client):
    out, _ = register(client)
    assert client.post("/api/v1/auth/logout", headers=bearer(out["accessToken"])).status_code == 204
    assert client.get("/api/v1/me", headers=bearer(out["accessToken"])).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]}).status_code == 401


def test_logout_with_only_the_refresh_token_revokes_the_session(client, clock):
    """The access token may already have expired when the user signs out."""
    out, _ = register(client)
    clock.advance(minutes=20)
    assert client.post("/api/v1/auth/logout", json={"refreshToken": out["refreshToken"]}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]}).status_code == 401


def test_account_deletion_revokes_every_token(client):
    out, body = register(client)
    other = login(client, body["email"]).json()
    gone = client.request("DELETE", "/api/v1/me", json={"password": PASSWORD}, headers=bearer(out["accessToken"]))
    assert gone.status_code == 204
    assert client.app.state.api.db.one("SELECT COUNT(*) AS n FROM refresh_tokens")["n"] == 0
    assert client.get("/api/v1/me", headers=bearer(other["accessToken"])).status_code == 401


def test_a_public_deployment_refuses_the_demo_secrets(tmp_path):
    """SEC-07: a real deployment must set its own token secret and encryption key."""
    with pytest.raises(RuntimeError, match="SAHTI_JWT_SECRET"):
        Settings(database_url="sqlite:///:memory:", public_deployment=True, encryption_secret="a-real-key-1",
                 clinical_bundle="demo_v1").check()
    with pytest.raises(RuntimeError, match="SAHTI_FIELD_ENCRYPTION_KEY"):
        Settings(database_url="sqlite:///:memory:", public_deployment=True, encryption_secret="local-demo-key-change-me",
                 clinical_bundle="demo_v1", jwt_secret="a-real-secret-1").check()
    Settings(database_url="sqlite:///:memory:", public_deployment=True, encryption_secret="a-real-key-1",
             clinical_bundle="demo_v1", jwt_secret="a-real-secret-1").check()


# ------------------------------------------------------------------ SEC-02 / TC-SEC-07: brute-force lockout
def test_five_failed_logins_lock_the_email_for_15_minutes(client, clock):
    _, body = register(client)
    for _ in range(5):
        assert login(client, body["email"], "wrong-password").status_code == 401
    locked = login(client, body["email"])   # even the right password waits
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "E-SYS-002"
    assert int(locked.headers["Retry-After"]) == 900
    clock.advance(minutes=14)
    still = login(client, body["email"])
    assert still.status_code == 429 and int(still.headers["Retry-After"]) == 60
    clock.advance(minutes=1)
    assert login(client, body["email"]).status_code == 200


def test_unknown_emails_are_locked_the_same_way(client):
    """The lockout must not reveal which emails have an account (SEC-01)."""
    for _ in range(5):
        login(client, "nobody@example.tn", "wrong-password")
    locked = login(client, "nobody@example.tn", "wrong-password")
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "E-SYS-002"


def test_failures_outside_the_15_minute_window_do_not_count(client, clock):
    _, body = register(client)
    for _ in range(4):
        login(client, body["email"], "wrong-password")
    clock.advance(minutes=16)
    for _ in range(4):
        assert login(client, body["email"], "wrong-password").status_code == 401
    assert login(client, body["email"]).status_code == 200


def test_a_successful_login_clears_the_failures(client):
    _, body = register(client)
    for _ in range(4):
        login(client, body["email"], "wrong-password")
    assert login(client, body["email"]).status_code == 200
    for _ in range(4):
        assert login(client, body["email"], "wrong-password").status_code == 401


def test_lockout_is_per_email(client):
    _, locked = register(client)
    _, other = register(client)
    for _ in range(5):
        login(client, locked["email"], "wrong-password")
    assert login(client, other["email"]).status_code == 200


# ------------------------------------------------------------------ §9.1 rate limits (TC-SEC-07)
def test_auth_endpoints_allow_10_requests_per_minute_per_ip(client, clock):
    for _ in range(10):
        assert client.post("/api/v1/auth/refresh", json={"refreshToken": "x"}).status_code == 401
    limited = login(client, "someone@example.tn")
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "E-SYS-002"
    assert 1 <= int(limited.headers["Retry-After"]) <= 60
    clock.advance(minutes=1)
    assert login(client, "someone@example.tn").status_code == 401


def test_each_user_may_make_60_requests_per_minute(client, clock):
    out, _ = register(client)
    for _ in range(60):
        assert client.get("/api/v1/me", headers=bearer(out["accessToken"])).status_code == 200
    limited = client.get("/api/v1/me", headers=bearer(out["accessToken"]))
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "E-SYS-002"
    assert 1 <= int(limited.headers["Retry-After"]) <= 60
    other, _ = register(client)
    assert client.get("/api/v1/me", headers=bearer(other["accessToken"])).status_code == 200
    clock.advance(minutes=1)
    assert client.get("/api/v1/me", headers=bearer(out["accessToken"])).status_code == 200


ADULT = {"relation": "SELF", "fullName": "Amel Trabelsi", "dateOfBirth": "1990-04-02", "sex": "F", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "pregnancyStatus": "NO", "breastfeedingStatus": "NO",
         "allergies": [], "allergiesNone": True, "conditions": [], "conditionsNone": True,
         "medications": [], "medicationsNone": True}


def test_each_user_may_start_10_consultations_per_hour(client, clock):
    """SEC-12: model abuse. Counted from the stored consultations, so every server process agrees."""
    out, _ = register(client)
    headers = bearer(out["accessToken"])
    profile = client.post("/api/v1/profiles", json=ADULT, headers=headers).json()["profileId"]
    start = {"profileId": profile, "pregnancyReconfirmed": "NO"}
    for i in range(10):
        assert client.post("/api/v1/consultations", json=start, headers=headers).status_code == 201, i
        client.app.state.api.db.execute("UPDATE consultations SET status = 'COMPLETED'")   # else it resumes (FR-13)
        clock.advance(minutes=1)
    limited = client.post("/api/v1/consultations", json=start, headers=headers)
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "E-SYS-002"
    assert int(limited.headers["Retry-After"]) == 50 * 60 + 1   # the first start leaves the window in 50 min
    clock.advance(minutes=50, seconds=1)
    headers = bearer(client.post("/api/v1/auth/refresh", json={"refreshToken": out["refreshToken"]}).json()["accessToken"])
    assert client.post("/api/v1/consultations", json=start, headers=headers).status_code == 201


def test_limits_come_from_the_settings(tmp_path, clock):
    client = make_client(tmp_path, auth_requests_per_minute=2)
    for _ in range(2):
        client.post("/api/v1/auth/refresh", json={"refreshToken": "x"})
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": "x"}).status_code == 429


# ------------------------------------------------------------------ SEC-09 / TC-SEC-09: body size and CORS
def test_bodies_over_1_mb_are_refused(client):
    big = json.dumps({"email": "a@b.tn", "password": "x" * (1024 * 1024)})
    response = client.post("/api/v1/auth/login", content=big, headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-001"
    assert "1 MB" in response.json()["error"]["detail"]


def test_chunked_bodies_over_1_mb_are_refused(client):
    def chunks():
        yield b'{"email": "a@b.tn", "password": "'
        for _ in range(17):
            yield b"x" * 65536
        yield b'"}'
    response = client.post("/api/v1/auth/login", content=chunks(), headers={"Content-Type": "application/json"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-001"


def test_a_body_just_under_the_limit_is_read(client):
    body = json.dumps({"email": "a@b.tn", "password": "x" * (1024 * 1024 - 100)})
    assert len(body) < 1024 * 1024
    response = client.post("/api/v1/auth/login", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 401   # read and checked, just a wrong password


def test_no_cross_origin_access_is_granted(client):
    """SEC-09: CORS disabled. The app and the admin tool are not browser origins, so no CORS header is sent."""
    pre = client.options("/api/v1/auth/login", headers={"Origin": "https://evil.example",
                                                        "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in pre.headers
    get = client.get("/api/v1/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in get.headers


# ------------------------------------------------------------------ SEC-13: security events in the log
def test_security_events_are_logged_with_hashed_ids_only(client, caplog):
    caplog.set_level("INFO")
    out, body = register(client)
    login(client, body["email"], "wrong-password")
    pair = login(client, body["email"]).json()
    client.post("/api/v1/auth/refresh", json={"refreshToken": pair["refreshToken"]})
    client.post("/api/v1/auth/refresh", json={"refreshToken": pair["refreshToken"]})   # replay
    client.get("/api/v1/profiles")                                                    # 401
    for _ in range(5):
        login(client, body["email"], "wrong-password")
    security = [r.getMessage() for r in caplog.records if r.name == "sahti.security"]
    text = "\n".join(security)
    for event in ("login.failure", "login.success", "token.refresh", "token.reuse", "login.locked", "denied 401"):
        assert event in text, event
    everything = caplog.text
    assert body["email"] not in everything and PASSWORD not in everything
    assert out["refreshToken"] not in everything and pair["refreshToken"] not in everything
    assert out["userId"] not in everything
