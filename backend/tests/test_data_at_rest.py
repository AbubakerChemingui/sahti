"""A stolen copy of the database, a lost key, a deleted account (NFR-07, FR-04, SEC-06, SEC-07, ADR 0014).

On 2026-12-27 a copy of the file gave the emails, the type of each result and, by trying every question with every answer
against an unkeyed hash, 10 of 10 medical answers. Each test here is one way of reading somebody else's data.
"""
import base64
import hashlib
import json
import os
import sqlite3
from datetime import timedelta

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient

from app import clock, config, security
from app.config import Settings
from app.main import create_app
from tests.test_api import ADULT, answer_all, new_profile, register

KEY, JWT = "a-long-random-key-for-this-test-only", "a-long-random-jwt-secret-for-this-test"
BELLY = {"Q_AREA_BELLY", "Q_LOOSE_STOOLS", "Q_STOMACH_CRAMPS"}


def app_on(path, key=KEY, **changes):
    return create_app(Settings(database_url=f"sqlite:///{path}", public_deployment=False, encryption_secret=key,
                               clinical_bundle="demo_v2", jwt_secret=JWT, **changes))


@pytest.fixture()
def client(tmp_path):
    return TestClient(app_on(tmp_path / "test.db"))


def raw(tmp_path) -> bytes:
    data = b"".join(p.read_bytes() for p in tmp_path.glob("test.db*"))
    assert data
    return data


def rows(tmp_path, sql):
    con = sqlite3.connect(tmp_path / "test.db")
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql)]
    finally:
        con.close()


def days_ago(days):
    return clock.iso(clock.now() - timedelta(days=days))


def consult(client, headers, profile_id, yes):
    start = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                        headers=headers).json()
    answer_all(client, headers, start["consultationId"], start["step"], yes)
    return start["consultationId"]


# ------------------------------------------------------------------ a stolen copy of the file
def test_a_stolen_copy_shows_no_email_no_name_no_answer_and_no_result(client, tmp_path):
    headers, account = register(client)
    profile = new_profile(client, headers, fullName="Zorglub Marker", allergies=[{"freeText": "allergie-zx1"}],
                          allergiesNone=False)
    consult(client, headers, profile, BELLY)
    consult(client, headers, profile, {"Q_BREATHING_DIFFICULTY"})
    data = raw(tmp_path)
    for secret in (account["email"], account["email"].split("@")[0], account["password"], "Zorglub", "allergie-zx1"):
        assert secret.encode() not in data, secret
    stored = json.dumps(rows(tmp_path, "SELECT * FROM consultations"))
    for word in ("ILLNESS", "REFERRAL", "DIARRHOEA", "COMPLETED", "AWAITING_ACK", "EMERGENCY"):
        assert word not in stored, word


def test_the_answers_cannot_be_guessed_from_the_records_kept_for_retries(client, tmp_path):
    headers, _ = register(client)
    consult(client, headers, new_profile(client, headers), BELLY)
    kept = {r["request_hash"] for r in rows(tmp_path, "SELECT request_hash FROM idempotency_keys")}
    assert len(kept) > 5
    questions = client.app.state.api.snap.questions
    for question in questions:
        for value in ("YES", "NO", "UNSURE", *range(60)):
            for request in (["answers", {"questionCode": question, "value": value}], {"questionCode": question, "value": value}):
                text = json.dumps(request, sort_keys=True, separators=(",", ":"))
                assert hashlib.sha256(text.encode()).hexdigest() not in kept, (question, value)


def test_the_email_is_found_again_whatever_its_capitals_and_shown_only_to_its_owner(client):
    headers, account = register(client)
    assert client.get("/api/v1/me", headers=headers).json()["email"] == account["email"]
    again = client.post("/api/v1/auth/login", json={"email": f"  {account['email'].upper()} ", "password": account["password"]})
    assert again.status_code == 200
    twice = {"email": account["email"].title(), "password": "correct-horse-2", "language": "fr", "isAdultConfirmed": True,
             "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    assert client.post("/api/v1/auth/register", json=twice).json()["error"]["code"] == "E-AUTH-004"


def test_the_log_line_of_a_consultation_cannot_be_linked_to_its_row(client, caplog):
    """The log names the illness for the statistics. With an unkeyed hash of the id, log and database together told who."""
    caplog.set_level("INFO")
    headers, _ = register(client)
    cid = consult(client, headers, new_profile(client, headers), BELLY)
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("sahti"))
    assert "illness=DIARRHOEA" in text and hashlib.sha256(cid.encode()).hexdigest()[:12] not in text and cid not in text


@pytest.mark.skipif(os.name != "posix", reason="file modes are a POSIX notion")
def test_only_the_owner_of_the_computer_account_can_open_the_file(client, tmp_path):
    register(client)
    assert (tmp_path / "test.db").stat().st_mode & 0o077 == 0


# ------------------------------------------------------------------ someone who can write in the database
def test_a_record_copied_to_another_account_does_not_open(client):
    victim, _ = register(client)
    theirs = new_profile(client, victim, fullName="Victime Test")
    consultation = consult(client, victim, theirs, BELLY)
    thief, _ = register(client)
    mine = new_profile(client, thief, fullName="Voleur Test")
    own = consult(client, thief, mine, {"Q_HEADACHE", "Q_HEAD_BAND"})
    db = client.app.state.api.db
    db.execute("UPDATE profiles SET data_enc = (SELECT data_enc FROM profiles WHERE id = ?) WHERE id = ?", (theirs, mine))
    db.execute("UPDATE consultations SET state_enc = (SELECT state_enc FROM consultations WHERE id = ?) WHERE id = ?",
               (consultation, own))
    for path in (f"/profiles/{mine}", "/profiles", f"/consultations/{own}/result", f"/profiles/{mine}/consultations"):
        reply = client.get("/api/v1" + path, headers=thief)
        assert reply.status_code == 500 and "Victime" not in reply.text and "Diarrh" not in reply.text, path


def test_a_record_of_an_older_copy_does_not_open_in_todays_database(client):
    """The first format does not know its place: it is read once, when the database is converted, and never again."""
    headers, _ = register(client)
    profile = new_profile(client, headers)
    client.app.state.api.db.execute("UPDATE profiles SET data_enc = ? WHERE id = ?",
                                    (old_seal({**ADULT, "fullName": "Venue D'ailleurs"}, KEY), profile))
    reply = client.get(f"/api/v1/profiles/{profile}", headers=headers)
    assert reply.status_code == 500 and "ailleurs" not in reply.text


# ------------------------------------------------------------------ deleted means gone (FR-04)
def test_a_deleted_account_is_gone_from_the_file_too(client, tmp_path):
    headers, account = register(client)
    profile = new_profile(client, headers)
    consult(client, headers, profile, BELLY)
    before = {**rows(tmp_path, "SELECT email_key, email_enc, password_hash FROM users")[0],
              **rows(tmp_path, "SELECT data_enc FROM profiles")[0], **rows(tmp_path, "SELECT state_enc FROM consultations")[0]}
    assert all(value.encode()[:40] in raw(tmp_path) for value in before.values())
    assert client.request("DELETE", "/api/v1/me", json={"password": account["password"]}, headers=headers).status_code == 204
    for column, value in before.items():
        assert value.encode()[:40] not in raw(tmp_path), column


# ------------------------------------------------------------------ what nobody finished (SRS §8.6)
@pytest.mark.parametrize("when", ["at the next sign-in, of anybody", "at the next start of the server"])
def test_an_unfinished_consultation_is_deleted_30_days_after_it_expired(client, tmp_path, when):
    """Its owner may never come back, so this does not wait for him. A finished consultation stays until he deletes it."""
    headers, _ = register(client)
    profile = new_profile(client, headers)
    ids = {"finished": consult(client, headers, profile, BELLY)}
    for name, days in (("old", 32), ("recent", 30)):   # it expires after 1 day, and is kept 30 more
        started = client.post("/api/v1/consultations", json={"profileId": profile, "pregnancyReconfirmed": "NO"}, headers=headers)
        ids[name] = started.json()["consultationId"]
        client.app.state.api.db.execute("UPDATE consultations SET started_at = ? WHERE id = ?", (days_ago(days), ids[name]))
        assert client.get("/api/v1/profiles", headers=headers).json()["items"][0]["expiredConsultations"]
    client.app.state.api.db.execute("UPDATE consultations SET started_at = ? WHERE id = ?", (days_ago(900), ids["finished"]))
    old = rows(tmp_path, f"SELECT state_enc FROM consultations WHERE id = '{ids['old']}'")[0]["state_enc"].encode()[:40]
    if when.startswith("at the next sign-in"):
        _, somebody = register(client)
        assert {r["id"] for r in rows(tmp_path, "SELECT id FROM consultations")} == set(ids.values())
        assert client.post("/api/v1/auth/login", json={k: somebody[k] for k in ("email", "password")}).status_code == 200
    else:
        app_on(tmp_path / "test.db")
    assert {r["id"] for r in rows(tmp_path, "SELECT id FROM consultations")} == {ids["finished"], ids["recent"]}
    assert old not in raw(tmp_path)


# ------------------------------------------------------------------ the key
def test_the_server_refuses_to_start_with_another_key(client, tmp_path):
    register(client)
    with pytest.raises(RuntimeError, match="does not open this database"):
        app_on(tmp_path / "test.db", key="another-long-random-key-for-this-test")
    app_on(tmp_path / "test.db")   # the right one still does


def test_the_key_can_be_changed_and_every_record_follows(client, tmp_path):
    """SEC-06: the former key in SAHTI_FIELD_ENCRYPTION_KEY_OLD for one start, then it is not needed any more."""
    headers, account = register(client)
    profile = new_profile(client, headers, fullName="Amel Test")
    done = consult(client, headers, profile, BELLY)
    before = rows(tmp_path, "SELECT email_key, email_enc FROM users")[0]
    new_key = "another-long-random-key-for-this-test"
    app_on(tmp_path / "test.db", key=new_key, former_secrets=(KEY,))
    now = TestClient(app_on(tmp_path / "test.db", key=new_key))
    assert now.get("/api/v1/me", headers=headers).json()["email"] == account["email"]
    assert now.get(f"/api/v1/consultations/{done}/result", headers=headers).json()["profileName"] == "Amel Test"
    login = now.post("/api/v1/auth/login", json={"email": account["email"], "password": account["password"]})
    assert login.status_code == 200
    data = raw(tmp_path)
    assert before["email_key"].encode() not in data and before["email_enc"].encode() not in data
    with pytest.raises(RuntimeError, match="does not open this database"):
        app_on(tmp_path / "test.db")


def test_the_first_start_makes_its_own_keys_and_the_next_ones_use_them(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda: None)
    for name in ("SAHTI_FIELD_ENCRYPTION_KEY", "SAHTI_JWT_SECRET"):
        monkeypatch.setenv(name, "change-me")   # a copied .env.example counts as no key
    monkeypatch.setenv("SAHTI_DATABASE_URL", f"sqlite:///{tmp_path}/sahti.db")
    first = Settings.from_env()
    assert len(first.encryption_secret) >= 40 and len(first.jwt_secret) >= 40 and first.encryption_secret != first.jwt_secret
    assert "change-me" not in first.encryption_secret + first.jwt_secret
    assert first.former_secrets == ("change-me",)   # it may have sealed the database until now
    file = tmp_path / "sahti.key"
    assert first.encryption_secret in file.read_text(encoding="utf-8")
    if os.name == "posix":
        assert file.stat().st_mode & 0o077 == 0
    second = Settings.from_env()
    assert (second.encryption_secret, second.jwt_secret) == (first.encryption_secret, first.jwt_secret)
    monkeypatch.setenv("SAHTI_PUBLIC_DEPLOYMENT", "true")   # a public server brings its own: nothing is made up for it
    assert "change-me" in Settings.from_env().encryption_secret
    with pytest.raises(RuntimeError, match="SAHTI_JWT_SECRET"):
        create_app(Settings.from_env())


def test_a_key_of_the_environment_is_used_and_no_file_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_load_dotenv", lambda: None)
    monkeypatch.setenv("SAHTI_FIELD_ENCRYPTION_KEY", KEY)
    monkeypatch.setenv("SAHTI_JWT_SECRET", JWT)
    monkeypatch.setenv("SAHTI_DATABASE_URL", f"sqlite:///{tmp_path}/sahti.db")
    assert (Settings.from_env().encryption_secret, Settings.from_env().jwt_secret) == (KEY, JWT)
    assert not (tmp_path / "sahti.key").exists()


# ------------------------------------------------------------------ a database made before (the demo key, readable emails)
OLD_SCHEMA = """
CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, language TEXT NOT NULL,
    consent_at TEXT, disclaimer_at TEXT, audit_key TEXT NOT NULL, created_at TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'USER',
    disclaimer_version TEXT);
CREATE TABLE profiles (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, relation TEXT NOT NULL, data_enc TEXT NOT NULL,
    version INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE consultations (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, profile_id TEXT NOT NULL, status TEXT NOT NULL,
    result_type TEXT, started_at TEXT NOT NULL, completed_at TEXT, state_enc TEXT NOT NULL, version INTEGER NOT NULL,
    expiry_notified INTEGER NOT NULL DEFAULT 0);
CREATE TABLE idempotency_keys (consultation_id TEXT NOT NULL, idem_key TEXT NOT NULL, request_hash TEXT NOT NULL,
    response_enc TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY (consultation_id, idem_key));
"""


def old_seal(value, secret=config.DEMO_ENCRYPTION_KEY) -> str:
    nonce = os.urandom(12)
    sealed = AESGCM(hashlib.sha256(secret.encode()).digest()).encrypt(nonce, json.dumps(value).encode(), None)
    return base64.b64encode(nonce + sealed).decode()


def make_old_database(tmp_path, client, secret=config.DEMO_ENCRYPTION_KEY):
    """The rows of a working account, written the way the app wrote them until 2026-12-26."""
    headers, account = register(client)
    profile = new_profile(client, headers, fullName="Ancienne Fiche")
    done = consult(client, headers, profile, BELLY)
    api = client.app.state.api
    user = dict(api.db.one("SELECT * FROM users"))
    profile_row, done_row = dict(api.db.one("SELECT * FROM profiles")), dict(api.db.one("SELECT * FROM consultations"))
    con = sqlite3.connect(tmp_path / "old.db")
    con.executescript(OLD_SCHEMA)
    con.execute("INSERT INTO users VALUES (?, ?, ?, 'fr', ?, ?, ?, ?, 'USER', 'd-1')",
                (user["id"], account["email"], user["password_hash"], user["consent_at"], user["disclaimer_at"],
                 user["audit_key"], user["created_at"]))
    con.execute("INSERT INTO profiles VALUES (?, ?, 'SELF', ?, 1, ?, ?)",
                (profile, user["id"], old_seal(api.open_profile(profile_row), secret), user["created_at"], user["created_at"]))
    con.execute("INSERT INTO consultations VALUES (?, ?, ?, 'COMPLETED', 'ILLNESS', ?, ?, ?, 9, 0)",
                (done, user["id"], profile, done_row["started_at"], done_row["completed_at"],
                 old_seal(api.open_consultation(done_row), secret)))
    con.execute("INSERT INTO idempotency_keys VALUES (?, 'k', 'h', ?, ?)", (done, old_seal({"a": 1}, secret), user["created_at"]))
    con.commit()
    con.execute("PRAGMA secure_delete = OFF")   # an account deleted in those days: its email stayed in the file
    con.execute("INSERT INTO users VALUES ('gone', 'deleted-long-ago@example.tn', 'h', 'fr', NULL, NULL, 'k', 'x', 'USER', 'd-1')")
    con.commit()
    con.execute("DELETE FROM users WHERE id = 'gone'")
    con.commit()
    con.close()
    return account, profile, done


def test_an_older_database_is_sealed_at_the_next_start_and_nothing_is_lost(client, tmp_path):
    account, profile, done = make_old_database(tmp_path, client)
    before = (tmp_path / "old.db").read_bytes()
    assert account["email"].encode() in before and b"deleted-long-ago" in before
    for _start in range(2):   # the second start finds nothing left to do
        now = TestClient(app_on(tmp_path / "old.db"))
        tokens = now.post("/api/v1/auth/login", json={"email": account["email"], "password": account["password"]}).json()
        headers = {"Authorization": "Bearer " + tokens["accessToken"]}
        assert now.get("/api/v1/me", headers=headers).json()["email"] == account["email"]
        assert now.get(f"/api/v1/profiles/{profile}", headers=headers).json()["fullName"] == "Ancienne Fiche"
        past = now.get(f"/api/v1/profiles/{profile}/consultations", headers=headers).json()["items"]
        assert [(i["consultationId"], i["status"], i["resultType"]) for i in past] == [(done, "COMPLETED", "ILLNESS")]
        assert now.get(f"/api/v1/consultations/{done}/result", headers=headers).json()["illness"]["code"] == "DIARRHOEA"
        db = now.app.state.api.db
        assert [r["status"] for r in db.all("SELECT status FROM consultations")] == ["DONE"]   # not how it ended
        assert db.all("SELECT * FROM idempotency_keys") == []   # their hashes gave the answers away
    data = b"".join(p.read_bytes() for p in tmp_path.glob("old.db*"))
    for text in (account["email"].encode(), b"ILLNESS", b"deleted-long-ago"):   # not even in the free pages
        assert text not in data, text


def test_an_older_database_with_an_unknown_key_is_refused_and_left_as_it_was(client, tmp_path):
    make_old_database(tmp_path, client, secret="a key nobody has any more")

    def content():
        con = sqlite3.connect(tmp_path / "old.db")
        try:
            return [con.execute(f"SELECT * FROM {table}").fetchall()
                    for table in ("users", "profiles", "consultations", "idempotency_keys")]
        finally:
            con.close()
    before = content()
    with pytest.raises(RuntimeError, match="does not open this database"):
        app_on(tmp_path / "old.db")
    assert content() == before


# ------------------------------------------------------------------ passwords
@pytest.mark.parametrize("password", ["12345678", "87654321", "azertyuiop", "qwertyuiop", "aaaaaaaa", "12121212", "Password1!",
                                      "motdepasse", "MotDePasse2026", "bonjour123", "tunisie1", "abcdefgh", "Amel.Trabelsi"])
def test_a_password_that_everyone_tries_first_is_refused(client, password):
    body = {"email": "amel.trabelsi@example.tn", "password": password, "language": "fr", "isAdultConfirmed": True,
            "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    reply = client.post("/api/v1/auth/register", json=body)
    assert reply.status_code == 400 and reply.json()["error"]["code"] == "E-VAL-004", password
    assert reply.json()["error"]["details"][0]["field"] == "password" and password not in reply.text


@pytest.mark.parametrize("password", ["correct-horse-1", "Le chat dort au soleil", "Kx7!pq2Lm", "سيارة زرقاء 12", "demo-pass-123"])
def test_an_ordinary_password_is_accepted(password):
    assert not security.easy_to_guess(password, "amel@example.tn")


def test_an_older_password_hash_is_made_stronger_at_the_next_login(client, monkeypatch):
    headers, account = register(client)
    monkeypatch.setattr(security, "_SCRYPT_N", 2048)
    login = {"email": account["email"], "password": account["password"]}
    assert client.post("/api/v1/auth/login", json=login).status_code == 200
    stored = client.app.state.api.db.one("SELECT password_hash FROM users")["password_hash"]
    assert stored.startswith("scrypt$2048$") and client.post("/api/v1/auth/login", json=login).status_code == 200


# ------------------------------------------------------------------ the language before anyone is signed in
@pytest.mark.parametrize("language, message", [("fr", "Email ou mot de passe incorrect."),
                                               ("ar", "البريد الإلكتروني أو كلمة المرور غير صحيحة.")])
def test_an_error_before_the_sign_in_is_in_the_language_of_the_screen(client, language, message):
    reply = client.post("/api/v1/auth/login", json={"email": "nobody@example.tn", "password": "correct-horse-1"},
                        headers={"Accept-Language": language})
    assert reply.json()["error"]["message"] == message
