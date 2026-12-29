"""A forgotten password: a code sent by email, then a new password (FR-01, API-04, API-31, I11-Q13, ADR 0014)."""
import re
import smtplib
from datetime import timedelta
from email.message import EmailMessage

import pytest
from fastapi.testclient import TestClient

from app import clock, mailer, security
from app.config import Settings
from app.main import create_app
from tests.test_api import PUBLIC, new_profile, register

NEW = "un-nouveau-mot-de-passe"
ASK, RESET = "/api/v1/auth/password-reset-requests", "/api/v1/auth/password-resets"


def app_on(tmp_path, **changes):
    values = {"database_url": f"sqlite:///{tmp_path}/test.db", "public_deployment": False, "clinical_bundle": "demo_v2",
              "encryption_secret": "a-long-random-key-for-this-test-only", "auth_requests_per_minute": 1000}
    return TestClient(create_app(Settings(**{**values, **changes})))


@pytest.fixture()
def client(tmp_path):
    return app_on(tmp_path)


def messages(tmp_path):
    return [p.read_text(encoding="utf-8") for p in sorted((tmp_path / "outbox").glob("*.txt"),
                                                          key=lambda p: p.stat().st_mtime_ns)]


def ask(client, email, status=202):
    reply = client.post(ASK, json={"email": email})
    assert reply.status_code == status, reply.text
    return reply


def code_in(text):
    return re.search(r"(\d{4}) (\d{4})", text).group(0)


def reset(client, email, code, password=NEW):
    return client.post(RESET, json={"email": email, "code": code, "newPassword": password})


def login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def later(monkeypatch, **delta):
    moment = clock.now() + timedelta(**delta)
    monkeypatch.setattr(clock, "now", lambda: moment)


# ------------------------------------------------------------------ the whole way
def test_a_forgotten_password_is_replaced_with_the_code_of_the_message(client, tmp_path):
    headers, account = register(client)
    profile = new_profile(client, headers, fullName="Amel Test")
    reply = ask(client, account["email"])
    assert reply.json() == {"codeValidMinutes": 15, "delivery": "OUTBOX"}
    [message] = messages(tmp_path)
    assert account["email"] in message and "15 minutes" in message
    assert reset(client, account["email"], code_in(message)).status_code == 204
    assert login(client, account["email"], account["password"]).json()["error"]["code"] == "E-AUTH-003"
    tokens = login(client, account["email"], NEW).json()
    signed_in = {"Authorization": "Bearer " + tokens["accessToken"]}
    assert client.get(f"/api/v1/profiles/{profile}", headers=signed_in).json()["fullName"] == "Amel Test"   # nothing lost
    assert "mot de passe a été changé" in messages(tmp_path)[-1]   # the owner is told


def test_every_device_is_signed_out(client, tmp_path):
    headers, account = register(client)
    tokens = login(client, account["email"], account["password"]).json()
    ask(client, account["email"])
    assert reset(client, account["email"], code_in(messages(tmp_path)[0])).status_code == 204
    assert client.get("/api/v1/me", headers=headers).status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer " + tokens["accessToken"]}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refreshToken": tokens["refreshToken"]}).status_code == 401


@pytest.mark.parametrize("typed", ["{0}{1}", "{0} {1}", " {0}-{1} ", "\u200e{0} {1}", "arabic"])
def test_the_code_is_accepted_the_way_people_type_or_paste_it(client, tmp_path, typed):
    _, account = register(client)
    ask(client, account["email"].upper())
    first, second = code_in(messages(tmp_path)[0]).split()
    code = "".join("٠١٢٣٤٥٦٧٨٩"[int(d)] for d in first + second) if typed == "arabic" else typed.format(first, second)
    assert reset(client, f" {account['email'].title()}", code).status_code == 204


# ------------------------------------------------------------------ nobody learns who has an account
def test_an_email_without_an_account_gets_the_same_answers_and_no_message(client, tmp_path):
    _, account = register(client)
    known, unknown = ask(client, account["email"]), ask(client, "nobody@example.tn")
    assert known.json() == unknown.json() and known.headers.keys() == unknown.headers.keys()
    assert len(messages(tmp_path)) == 1 and "nobody" not in messages(tmp_path)[0]
    right = code_in(messages(tmp_path)[0]).replace(" ", "")
    wrong = f"{(int(right) + 1) % 10 ** 8:08d}"
    answers = [reset(client, email, wrong) for email in (account["email"], "nobody@example.tn", "never-asked@example.tn")]
    bodies = [{k: v for k, v in a.json()["error"].items() if k != "traceId"} for a in answers]
    assert {a.status_code for a in answers} == {401} and bodies[0] == bodies[1] == bodies[2]
    assert bodies[0]["code"] == "E-AUTH-006"
    rows = client.app.state.api.db.all("SELECT * FROM password_resets")
    assert len(rows) == 2 and {r["tries"] for r in rows} == {1}   # the same work for both, so the same time


def test_the_limit_is_the_same_with_and_without_an_account(client, tmp_path):
    _, account = register(client)
    for email in (account["email"], "nobody@example.tn"):
        for _ in range(3):
            ask(client, email)
        refused = ask(client, email, 429)
        assert refused.json()["error"]["code"] == "E-SYS-002" and 0 < int(refused.headers["Retry-After"]) <= 3600
    assert len(messages(tmp_path)) == 3


# ------------------------------------------------------------------ the code cannot be found by trying
def test_after_five_wrong_tries_even_the_right_code_is_refused(client, tmp_path):
    _, account = register(client)
    ask(client, account["email"])
    code = code_in(messages(tmp_path)[0]).replace(" ", "")
    for n in range(1, 6):
        assert reset(client, account["email"], f"{(int(code) + n) % 10 ** 8:08d}").status_code == 401
    assert reset(client, account["email"], code).json()["error"]["code"] == "E-AUTH-006"
    assert login(client, account["email"], account["password"]).status_code == 200   # the old password still works


def test_a_code_serves_once_and_a_new_one_replaces_it(client, tmp_path):
    _, account = register(client)
    ask(client, account["email"])
    ask(client, account["email"])
    first, second = (code_in(m) for m in messages(tmp_path))
    assert reset(client, account["email"], first).status_code == 401
    assert reset(client, account["email"], second).status_code == 204
    assert reset(client, account["email"], second, "encore-un-autre-1").status_code == 401


def test_a_code_is_too_old_after_fifteen_minutes(client, tmp_path, monkeypatch):
    _, account = register(client)
    ask(client, account["email"])
    code = code_in(messages(tmp_path)[0])
    later(monkeypatch, minutes=15, seconds=1)
    assert reset(client, account["email"], code).json()["error"]["code"] == "E-AUTH-006"


def test_the_code_of_one_account_does_not_open_another(client, tmp_path):
    _, mine = register(client)
    _, theirs = register(client)
    ask(client, mine["email"])
    ask(client, theirs["email"])
    mine_code = next(code_in(m) for m in messages(tmp_path) if mine["email"] in m)
    assert reset(client, theirs["email"], mine_code).status_code == 401


def test_a_mistyped_form_does_not_use_up_a_try(client, tmp_path):
    _, account = register(client)
    ask(client, account["email"])
    code = code_in(messages(tmp_path)[0])
    for _ in range(6):
        short = reset(client, account["email"], "1234")
        assert short.status_code == 400 and short.json()["error"]["details"][0]["field"] == "code"
        weak = reset(client, account["email"], code, "motdepasse1")
        assert weak.json()["error"]["code"] == "E-VAL-004" and weak.json()["error"]["details"][0]["field"] == "newPassword"
        assert reset(client, account["email"], code, "court").json()["error"]["code"] == "E-VAL-001"
    assert reset(client, account["email"], code).status_code == 204


def test_the_reset_opens_a_locked_account(client, tmp_path):
    _, account = register(client)
    for _ in range(5):
        login(client, account["email"], "wrong-password-1")
    assert login(client, account["email"], account["password"]).status_code == 429
    ask(client, account["email"])
    assert reset(client, account["email"], code_in(messages(tmp_path)[0])).status_code == 204
    assert login(client, account["email"], NEW).status_code == 200


# ------------------------------------------------------------------ what is kept, and what is logged
def test_neither_the_code_nor_the_email_is_in_the_database_or_the_log(client, tmp_path, caplog):
    caplog.set_level("DEBUG")
    _, account = register(client)
    ask(client, account["email"])
    code = code_in(messages(tmp_path)[0])
    data = (tmp_path / "test.db").read_bytes()
    reset(client, account["email"], "0000 0000")
    reset(client, account["email"], code)
    log = "\n".join(r.getMessage() + str(r.__dict__) for r in caplog.records)
    for secret in (account["email"], account["email"].split("@")[0], code, code.replace(" ", ""), NEW):
        assert secret.encode() not in data and secret not in log, secret
    for event in ("password.reset_requested account=", "password.reset_failed account=", "password.changed account="):
        assert event in log


def test_the_change_is_audited_and_the_reset_goes_with_the_account(client, tmp_path):
    headers, account = register(client)
    ask(client, account["email"])
    assert reset(client, account["email"], code_in(messages(tmp_path)[0])).status_code == 204
    db = client.app.state.api.db
    [event] = db.all("SELECT * FROM audit_events WHERE action = 'PASSWORD_CHANGED'")
    assert event["actor_type"] == "USER" and len(event["actor_hash"]) == 64 and event["summary"] is None
    ask(client, account["email"])
    headers = {"Authorization": "Bearer " + login(client, account["email"], NEW).json()["accessToken"]}
    assert client.request("DELETE", "/api/v1/me", json={"password": NEW}, headers=headers).status_code == 204
    assert db.all("SELECT * FROM password_resets") == []


# ------------------------------------------------------------------ the message
def test_the_message_is_in_the_language_of_the_account_and_says_nothing_about_health(client, tmp_path):
    body = {"email": "sami@example.tn", "password": "correct-horse-1", "language": "ar", "isAdultConfirmed": True,
            "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    ask(client, "sami@example.tn")
    [message] = messages(tmp_path)
    assert "رمز" in message and "Bonjour" not in message and "\u200e" + code_in(message) in message
    for language, kinds in mailer.TEXTS.items():
        for subject, text in kinds.values():
            for word in ("maladie", "symptôme", "consultation", "médicament", "مرض", "أعراض", "استشارة", "دواء"):
                assert word not in (subject + text).lower(), (language, word)
            assert "{code}" not in subject   # a subject shows on a locked phone


def test_the_messages_written_on_the_computer_do_not_stay(client, tmp_path):
    import os
    import time
    _, account = register(client)
    ask(client, account["email"])
    [file] = (tmp_path / "outbox").glob("*.txt")
    if os.name == "posix":
        assert file.stat().st_mode & 0o077 == 0 and (tmp_path / "outbox").stat().st_mode & 0o077 == 0
    assert "@" not in file.name
    os.utime(file, (time.time() - 16 * 60,) * 2)
    ask(client, account["email"])
    assert file not in list((tmp_path / "outbox").glob("*.txt")) and len(messages(tmp_path)) == 1


class FakeServer:
    """What smtplib does with the real one, in the order it was asked."""
    log, tls, fails = [], True, None

    def __init__(self, host, port, timeout=None, context=None):
        self.log.append(("connect", host, port, "tls" if context else "plain"))
        if self.fails:
            raise self.fails

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.log.append(("quit",))

    def starttls(self, context=None):
        if not self.tls:
            raise smtplib.SMTPNotSupportedError("STARTTLS extension not supported by server.")
        self.log.append(("starttls", context.check_hostname and context.verify_mode.name))

    def login(self, user, password):
        self.log.append(("login", user, password))

    def send_message(self, message, to_addrs=None):
        self.log.append(("send", message, to_addrs))


@pytest.fixture()
def server(monkeypatch):
    fake = type("Fake", (FakeServer,), {"log": []})
    monkeypatch.setattr(smtplib, "SMTP", fake)
    monkeypatch.setattr(smtplib, "SMTP_SSL", fake)
    return fake


MAILBOX = {"smtp_host": "smtp.example.tn", "smtp_user": "sahti@example.tn", "smtp_password": "app-password",
           "mail_from": "Sahti <sahti@example.tn>"}


@pytest.mark.parametrize("port, start", [(587, "plain"), (465, "tls")])
def test_with_a_mailbox_the_code_goes_out_over_tls(tmp_path, server, port, start):
    client = app_on(tmp_path, smtp_port=port, **MAILBOX)
    _, account = register(client)
    assert ask(client, account["email"]).json()["delivery"] == "EMAIL"
    steps = [entry[0] for entry in server.log]
    assert server.log[0] == ("connect", "smtp.example.tn", port, start)
    assert steps == ["connect", *(["starttls"] if port == 587 else []), "login", "send", "quit"]
    if port == 587:
        assert server.log[1] == ("starttls", "CERT_REQUIRED")
    _, message, to = server.log[-2]
    assert isinstance(message, EmailMessage) and to == [account["email"]] and message["To"] == account["email"]
    assert message["From"] == "Sahti <sahti@example.tn>" and not (tmp_path / "outbox").exists()
    assert reset(client, account["email"], code_in(message.get_content())).status_code == 204


def test_without_tls_nothing_is_sent_and_the_answer_does_not_change(tmp_path, server, caplog):
    server.tls = False
    client = app_on(tmp_path, **MAILBOX)
    _, account = register(client)
    assert ask(client, account["email"]).status_code == 202
    assert not [entry for entry in server.log if entry[0] in ("login", "send")]
    assert "could not be sent: SMTPNotSupportedError" in caplog.text and account["email"] not in caplog.text


def test_a_mail_server_that_is_down_is_logged_without_the_address(tmp_path, server, caplog):
    client = app_on(tmp_path, **MAILBOX)
    _, account = register(client)
    server.fails = smtplib.SMTPRecipientsRefused({account["email"]: (550, b"no such user")})
    assert ask(client, account["email"]).status_code == 202
    assert "could not be sent: SMTPRecipientsRefused" in caplog.text and account["email"] not in caplog.text


def test_an_address_that_reads_as_two_reaches_nobody_else(tmp_path, server):
    client = app_on(tmp_path, **MAILBOX)
    body = {"email": "x,victim@example.tn", "password": "correct-horse-1", "language": "fr", "isAdultConfirmed": True,
            "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"}
    if client.post("/api/v1/auth/register", json=body).status_code == 201:
        client.post(ASK, json={"email": body["email"]})
    assert not [entry for entry in server.log if entry[0] == "send" and entry[2] != [body["email"]]]


# ------------------------------------------------------------------ a public server
def test_a_public_deployment_needs_a_mailbox():
    values = {**PUBLIC, "database_url": "sqlite:///:memory:", "clinical_bundle": "demo_v2"}
    Settings(**values).check()
    for missing in ("smtp_host", "mail_from"):
        with pytest.raises(RuntimeError, match="SAHTI_SMTP_HOST"):
            Settings(**{**values, missing: ""}).check()


def test_the_settings_never_show_their_secrets():
    shown = repr(Settings(**{**PUBLIC, "database_url": "sqlite:///:memory:", "clinical_bundle": "demo_v2",
                             "smtp_password": "app-password", "former_secrets": ("the-former-key",)}))
    for secret in (PUBLIC["encryption_secret"], PUBLIC["jwt_secret"], "app-password", "the-former-key"):
        assert secret not in shown


def test_the_codes_are_spread_over_all_values():
    codes = {security.new_reset_code() for _ in range(2000)}
    assert len(codes) > 1990 and all(re.fullmatch(r"\d{8}", c) for c in codes)
    assert len({c[0] for c in codes}) == 10   # the ones that begin with 0 too
