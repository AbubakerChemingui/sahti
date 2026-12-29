"""Clinical data import and activation, and the audit log (SRS API-22 – API-25, FR-39, FR-40, SEC-03, AC-18).

TC-FR-39: a bundle is imported, validated (every error per row) and activated only through the FR-39
gate; TC-FR-40: every import and activation writes an audit event, written with the action or not
at all; TC-SEC-08: admin endpoints refuse USER tokens; §16.3: in-progress consultations keep their
data version.
"""
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import clinical, clinical_service
from app.config import Settings
from app.engine import model_registry, rules
from app.main import create_app
from tests.test_api import PUBLIC, keyed, new_profile, register
from tests.test_safety_engine import born

IMPORTS = "/api/v1/admin/clinical-data/imports"


def make_client(tmp_path, public=False, **kwargs):
    keys = PUBLIC if public else {"public_deployment": False, "encryption_secret": "test-only-key",
                                  "jwt_secret": "test-only-jwt-secret"}   # the same for two processes of one server
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", clinical_bundle="demo_v1", **keys)
    return TestClient(create_app(settings), **kwargs)


@pytest.fixture()
def client(tmp_path):
    return make_client(tmp_path)


def make_admin(client):
    """Direct provisioning (SEC-03): the CLI's `promote` does the same in the database."""
    headers, _ = register(client)
    user_id = client.get("/api/v1/me", headers=headers).json()["userId"]
    client.app.state.api.db.execute("UPDATE users SET role = 'ADMIN' WHERE id = ?", (user_id,))
    return headers


def demo_files(**changes):
    files = clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v1")
    for name, edit in changes.items():
        files[name] = edit(files[name].decode("utf-8")).encode("utf-8")
    return files


def validated(text):
    return text.replace("DRAFT,,", "VALIDATED,Test Reviewer (test only),", 1)


def upload(client, headers, files):
    return client.post(IMPORTS, headers=headers,
                       files=[("files", (name, data, "text/csv")) for name, data in files.items()])


def import_ok(client, headers, files):
    response = upload(client, headers, files)
    assert response.status_code == 202, response.text
    return response.json()["importId"]


def audit_events(client, headers, **query):
    response = client.get("/api/v1/admin/audit-log", headers=headers, params=query)
    assert response.status_code == 200, response.text
    return response.json()["items"]


# ------------------------------------------------------------------ roles (SEC-03, TC-SEC-08)
def test_tc_sec_08_admin_endpoints_refuse_user_tokens_and_anonymous_calls(client):
    user, _ = register(client)
    calls = [("post", IMPORTS), ("get", f"{IMPORTS}/x"), ("post", f"{IMPORTS}/x/activate"),
             ("get", "/api/v1/admin/audit-log")]
    for method, url in calls:
        assert getattr(client, method)(url).status_code == 401
        refused = getattr(client, method)(url, headers=user)
        assert refused.status_code == 403 and refused.json()["error"]["code"] == "E-AUTH-002", url
        assert refused.json()["error"]["message"] == "Accès refusé."


def test_an_admin_account_cannot_read_patient_data(client):
    user, _ = register(client)
    profile_id = new_profile(client, user)
    admin = make_admin(client)
    for method, url in [("get", "/api/v1/profiles"), ("get", f"/api/v1/profiles/{profile_id}"),
                        ("post", "/api/v1/consultations")]:
        kwargs = {"json": {"profileId": profile_id}} if method == "post" else {}
        refused = getattr(client, method)(url, headers=admin, **kwargs)
        assert refused.status_code == 403 and refused.json()["error"]["code"] == "E-AUTH-002", url
    assert client.get("/api/v1/me", headers=admin).status_code == 200  # own account only


# ------------------------------------------------------------------ AC-18: the whole path
def test_ac_18_a_valid_bundle_is_imported_validated_and_activated_with_no_code_change(client):
    admin = make_admin(client)
    files = demo_files(**{"natural_remedies.csv": lambda t: t.replace("Inhalation de vapeur", "Inhalation de vapeur d'eau", 1)})
    import_id = import_ok(client, admin, files)

    report = client.get(f"{IMPORTS}/{import_id}", headers=admin).json()
    assert report["status"] == "VALID" and report["errors"] == []
    assert report["contentHash"] == clinical.content_hash(files)
    assert report["diffSummary"]["natural_remedies.csv"] == {"added": 0, "changed": 1, "removed": 0}
    assert all(c == {"added": 0, "changed": 0, "removed": 0}
               for name, c in report["diffSummary"].items() if name != "natural_remedies.csv")
    assert client.get("/api/v1/health").json()["activeDataVersion"] == "demo_v1"  # importing changes nothing

    activated = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin)
    assert activated.status_code == 200, activated.text
    assert activated.json()["dataVersion"] == report["dataVersion"] and activated.json()["activatedAt"]
    assert client.get("/api/v1/health").json()["activeDataVersion"] == report["dataVersion"]

    events = audit_events(client, admin)
    actions = [e["action"] for e in events]
    assert "CLINICAL_DATA_IMPORT" in actions and "CLINICAL_DATA_ACTIVATE" in actions
    activation = next(e for e in events if e["action"] == "CLINICAL_DATA_ACTIVATE")
    assert activation["actorType"] == "ADMIN" and len(activation["actorHash"]) == 64
    assert activation["entityType"] == "ClinicalDataVersion" and activation["entityRef"] == report["dataVersion"]
    assert activation["summary"]["previousVersion"] == "demo_v1"
    assert activation["summary"]["diff"] == report["diffSummary"]
    assert activation["summary"]["safetySuite"]["total"] == activation["summary"]["safetySuite"]["passed"] > 100


def test_the_audit_log_holds_no_personal_data(client):
    admin = make_admin(client)
    me = client.get("/api/v1/me", headers=admin).json()
    import_ok(client, admin, demo_files())
    raw = json.dumps(audit_events(client, admin))
    assert me["email"] not in raw and me["userId"] not in raw


def test_an_invalid_bundle_lists_every_error_per_row_and_cannot_be_activated(client):
    admin = make_admin(client)
    files = demo_files(**{
        "medicines.csv": lambda t: t + "MED_X,X,س,x,ANALGESIC,TABLET,true,true,\n",
        "natural_remedies.csv": lambda t: t + 'REM_X,"=HYPERLINK(""http://x"")",ر,Fr.,ع.,test\n'})
    import_id = import_ok(client, admin, files)  # accepted for checking: the report says why it is invalid
    report = client.get(f"{IMPORTS}/{import_id}", headers=admin).json()
    assert report["status"] == "INVALID"
    files_with_errors = {(e["file"], e["column"]) for e in report["errors"]}
    assert ("medicines.csv", "source") in files_with_errors
    assert ("natural_remedies.csv", "labelFr") in files_with_errors  # TC-ADV-04: a formula is refused
    assert all(isinstance(e["row"], int) for e in report["errors"] if e["file"] != "screening_questions.csv")

    refused = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "E-DATA-003"
    assert refused.json()["error"]["details"]["failedCheck"] == "VALIDATION"
    assert client.get("/api/v1/health").json()["activeDataVersion"] == "demo_v1"


def test_an_unknown_import_id_is_refused(client):
    admin = make_admin(client)
    for response in (client.get(f"{IMPORTS}/nope", headers=admin), client.post(f"{IMPORTS}/nope/activate", headers=admin)):
        assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-001"


# ------------------------------------------------------------------ the FR-39 gate, in order
def refused_check(client, admin, import_id):
    response = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin)
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "E-DATA-003"
    return response.json()["error"]["details"]


def test_check_1_draft_data_is_refused_in_a_public_deployment(tmp_path):
    client = make_client(tmp_path, public=True)
    admin = make_admin(client)
    draft = import_ok(client, admin, demo_files())
    assert refused_check(client, admin, draft)["failedCheck"] == "DRAFT_IN_PUBLIC_DEPLOYMENT"
    assert client.get("/api/v1/health").json()["activeDataVersion"] is None
    reviewed = import_ok(client, admin, demo_files(**{"manifest.csv": validated}))
    assert client.post(f"{IMPORTS}/{reviewed}/activate", headers=admin).status_code == 200
    health = client.get("/api/v1/health").json()
    assert health["dataStatus"] == "VALIDATED" and health["activeDataVersion"].startswith("v")


def test_check_2_an_item_without_safety_cases_blocks_activation(client):
    admin = make_admin(client)
    files = demo_files(**{
        "medicines.csv": lambda t: t + "MED_ORPHAN,Orphelin,يتيم,orphanine,ANALGESIC,TABLET,true,true,test\n",
        "contraindication_rules.csv": lambda t: t + "CI_ORPHAN,MEDICINE,MED_ORPHAN,PREGNANT,,Grossesse.,الحمل.,test\n"})
    import_id = import_ok(client, admin, files)
    details = refused_check(client, admin, import_id)
    assert details["failedCheck"] == "SUITE_COVERAGE"
    assert any(p["item"] == "CI_ORPHAN" for p in details["problems"])


def test_check_3_a_question_bank_the_model_was_not_trained_on_blocks_activation(client, monkeypatch):
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files())
    monkeypatch.setattr(model_registry, "TRAINED_BANK_HASH", "0" * 64)
    assert refused_check(client, admin, import_id)["failedCheck"] == "MODEL_COMPATIBILITY"


def test_check_4_a_failing_safety_case_blocks_activation_and_changes_nothing(client, monkeypatch):
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files())
    monkeypatch.setattr(rules, "_rule_blocks", lambda *a: False)  # an engine that never blocks
    details = refused_check(client, admin, import_id)
    assert details["failedCheck"] == "SAFETY_SUITE" and details["problems"]
    assert client.get("/api/v1/health").json()["activeDataVersion"] == "demo_v1"
    assert client.get(f"{IMPORTS}/{import_id}", headers=admin).json()["versionStatus"] == "IMPORTED"
    actions = [e["action"] for e in audit_events(client, admin)]
    assert "CLINICAL_DATA_ACTIVATE_REFUSED" in actions and "CLINICAL_DATA_ACTIVATE" not in actions


def test_an_active_version_cannot_be_activated_twice(client):
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files())
    assert client.post(f"{IMPORTS}/{import_id}/activate", headers=admin).status_code == 200
    assert refused_check(client, admin, import_id)["failedCheck"] == "ALREADY_ACTIVE"


def test_tc_fr_40_if_the_audit_event_cannot_be_written_the_activation_is_rolled_back(tmp_path, monkeypatch):
    client = make_client(tmp_path, raise_server_exceptions=False)
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files())
    original = clinical_service.write_audit

    def failing(tx, actor_type, actor_hash, action, *args, **kwargs):
        if action == "CLINICAL_DATA_ACTIVATE":
            raise sqlite3.OperationalError("disk full")
        return original(tx, actor_type, actor_hash, action, *args, **kwargs)
    monkeypatch.setattr(clinical_service, "write_audit", failing)
    response = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin)
    assert response.status_code == 500 and response.json()["error"]["code"] == "E-SYS-001"
    assert client.get(f"{IMPORTS}/{import_id}", headers=admin).json()["versionStatus"] == "IMPORTED"
    assert client.get("/api/v1/health").json()["activeDataVersion"] == "demo_v1"
    rows = client.app.state.api.db.all("SELECT status FROM clinical_versions")
    assert [r["status"] for r in rows] == ["IMPORTED"]


def test_an_import_whose_audit_event_fails_is_not_stored(tmp_path, monkeypatch):
    client = make_client(tmp_path, raise_server_exceptions=False)
    admin = make_admin(client)
    monkeypatch.setattr(clinical_service, "write_audit", lambda *a, **k: 1 / 0)
    assert upload(client, admin, demo_files()).status_code == 500
    db = client.app.state.api.db
    assert db.one("SELECT COUNT(*) AS n FROM clinical_versions")["n"] == 0
    assert db.one("SELECT COUNT(*) AS n FROM clinical_files")["n"] == 0


# ------------------------------------------------------------------ §16.3: versions of consultations
def test_in_progress_consultations_keep_their_version_and_new_ones_use_the_new_one(client):
    user, _ = register(client)
    profile_id = new_profile(client, user)
    started = client.post("/api/v1/consultations", json={"profileId": profile_id}, headers=user).json()
    cid = started["consultationId"]

    admin = make_admin(client)
    marked = demo_files(**{"questions.csv": lambda t: "\n".join(
        line if i == 0 or not line else line.replace(",", ",[v2] ", 1) for i, line in enumerate(t.split("\n")))})
    import_id = import_ok(client, admin, marked)
    version = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin).json()["dataVersion"]

    step = started["step"]
    reply = client.post(f"/api/v1/consultations/{cid}/answers", headers=keyed(user),
                        json={"questionCode": step["question"]["code"], "value": "NO"})
    assert reply.status_code == 200, reply.text
    if reply.json()["step"]["type"] == "QUESTION":
        assert not reply.json()["step"]["question"]["text"].startswith("[v2]")  # still the old version

    child = new_profile(client, user, relation="CHILD", dateOfBirth=born(8), sex="M", weightKg=21.5,
                        pregnancyStatus=None, breastfeedingStatus=None)   # the first profile would resume (FR-13)
    fresh = client.post("/api/v1/consultations", json={"profileId": child}, headers=user).json()
    assert fresh["step"]["question"]["text"].startswith("[v2]")
    api = client.app.state.api
    states = {r["id"]: api.open_consultation(r)["dataVersion"] for r in api.db.all("SELECT * FROM consultations")}
    assert states == {cid: "demo_v1", fresh["consultationId"]: version}


def test_the_active_version_survives_a_restart(tmp_path):
    client = make_client(tmp_path)
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files())
    version = client.post(f"{IMPORTS}/{import_id}/activate", headers=admin).json()["dataVersion"]
    again = make_client(tmp_path)
    assert again.get("/api/v1/health").json()["activeDataVersion"] == version


# ------------------------------------------------------------------ upload format (E-DATA-001, TC-SEC-09)
def test_badly_formed_uploads_are_refused(client):
    admin = make_admin(client)
    files = demo_files()

    def code(response):
        return response.status_code, response.json()["error"]["code"]
    assert code(client.post(IMPORTS, headers=admin, json={"files": []})) == (400, "E-DATA-001")
    assert code(client.post(IMPORTS, headers=admin, data={"note": "x"},
                            files=[("files", ("manifest.csv", files["manifest.csv"], "text/csv"))])) == (400, "E-DATA-001")
    twice = [("files", ("manifest.csv", files["manifest.csv"], "text/csv"))] * 2
    assert code(client.post(IMPORTS, headers=admin, files=twice)) == (400, "E-DATA-001")
    big = [("files", ("terms.csv", b"a" * (2 * 1024 * 1024 + 1), "text/csv"))]
    assert code(client.post(IMPORTS, headers=admin, files=big)) == (400, "E-DATA-001")


def test_file_names_cannot_climb_out_of_the_bundle(client):
    admin = make_admin(client)
    files = demo_files()
    parts = [("files", ("../../" + name if name == "terms.csv" else name, data, "text/csv")) for name, data in files.items()]
    import_id = client.post(IMPORTS, headers=admin, files=parts).json()["importId"]
    assert client.get(f"{IMPORTS}/{import_id}", headers=admin).json()["status"] == "VALID"
    names = {r["name"] for r in client.app.state.api.db.all("SELECT name FROM clinical_files")}
    assert "terms.csv" in names and not any("/" in n for n in names)


def test_imports_are_limited_to_five_per_hour(client):
    admin = make_admin(client)
    small = {"manifest.csv": demo_files()["manifest.csv"]}
    for _ in range(5):
        assert upload(client, admin, small).status_code == 202
    limited = upload(client, admin, small)
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "E-SYS-002"


# ------------------------------------------------------------------ API-25
def test_the_audit_log_filters_by_action_and_date_and_pages(client):
    admin = make_admin(client)
    import_ok(client, admin, demo_files())
    imports = audit_events(client, admin, action="CLINICAL_DATA_IMPORT")
    assert [e["action"] for e in imports] == ["CLINICAL_DATA_IMPORT"]
    assert audit_events(client, admin, **{"from": "2000-01-01", "to": "2000-01-02"}) == []
    day = imports[0]["createdAt"][:10]
    assert audit_events(client, admin, **{"from": day, "to": day, "action": "CLINICAL_DATA_IMPORT"})
    page = client.get("/api/v1/admin/audit-log", headers=admin).json()
    assert page["page"] == 1 and page["pageSize"] == 50 and page["total"] >= 2  # REGISTER + import
    bad = client.get("/api/v1/admin/audit-log", headers=admin, params={"from": "yesterday"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "E-VAL-001"


# ------------------------------------------------------------------ database created before roles existed
def test_an_existing_database_gets_the_new_columns(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            language TEXT NOT NULL, consent_at TEXT, disclaimer_at TEXT, audit_key TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE audit_events (id INTEGER PRIMARY KEY AUTOINCREMENT, actor_hash TEXT, action TEXT NOT NULL,
            summary TEXT, created_at TEXT NOT NULL);
        INSERT INTO users VALUES ('u1', 'old@example.tn', 'h', 'fr', NULL, 'x', 'k', '2026-01-01');""")
    conn.commit()
    conn.close()
    from app.db import Database
    db = Database(f"sqlite:///{path}")
    assert db.one("SELECT role FROM users WHERE id = 'u1'")["role"] == "USER"
    assert {"actor_type", "entity_type", "entity_ref"} <= {r["name"] for r in db.all("PRAGMA table_info(audit_events)")}


# ------------------------------------------------------------------ review findings
def test_a_header_only_manifest_cannot_be_activated_in_a_public_deployment(tmp_path):
    client = make_client(tmp_path, public=True)
    admin = make_admin(client)
    import_id = import_ok(client, admin, demo_files(**{"manifest.csv": lambda t: t.split("\n")[0] + "\n"}))
    assert client.get(f"{IMPORTS}/{import_id}", headers=admin).json()["status"] == "INVALID"
    assert refused_check(client, admin, import_id)["failedCheck"] == "VALIDATION"
    assert client.get("/api/v1/health").json()["activeDataVersion"] is None


def test_the_activation_event_records_the_changes_against_the_version_it_replaces(client):
    admin = make_admin(client)
    a = import_ok(client, admin, demo_files(**{
        "natural_remedies.csv": lambda t: t.replace("Inhalation de vapeur", "Inhalation de vapeur chaude", 1)}))
    b = import_ok(client, admin, demo_files(**{"illnesses.csv": lambda t: t.replace("Rhume", "Rhume banal", 1)}))
    assert client.post(f"{IMPORTS}/{a}/activate", headers=admin).status_code == 200
    assert client.post(f"{IMPORTS}/{b}/activate", headers=admin).status_code == 200
    event = audit_events(client, admin, action="CLINICAL_DATA_ACTIVATE")[0]
    changed = {f for f, c in event["summary"]["diff"].items() if any(c.values())}
    assert changed == {"natural_remedies.csv", "illnesses.csv"}  # B compared with A, not with demo_v1


def test_every_server_process_follows_the_active_version_in_the_database(tmp_path):
    """Review finding: the switch only reached the process that handled the request (and raced with a second one)."""
    first, second = make_client(tmp_path), make_client(tmp_path)
    admin = make_admin(first)
    import_id = import_ok(first, admin, demo_files())
    version = first.post(f"{IMPORTS}/{import_id}/activate", headers=admin).json()["dataVersion"]
    assert second.get("/api/v1/health").json()["activeDataVersion"] == version
    user, _ = register(second)
    profile_id = new_profile(second, user)
    started = second.post("/api/v1/consultations", json={"profileId": profile_id}, headers=user).json()
    api = second.app.state.api
    row = api.db.one("SELECT * FROM consultations WHERE id = ?", (started["consultationId"],))
    assert api.open_consultation(row)["dataVersion"] == version


def test_the_import_limit_is_shared_by_every_process_and_says_when_to_retry(tmp_path):
    first, second = make_client(tmp_path), make_client(tmp_path)
    admin = make_admin(first)
    small = {"manifest.csv": demo_files()["manifest.csv"]}
    for client in (first, second, first, second, first):
        assert upload(client, admin, small).status_code == 202
    limited = upload(second, admin, small)
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "E-SYS-002"
    assert 1 <= int(limited.headers["Retry-After"]) <= 3600


def test_an_upload_without_a_declared_size_is_refused_before_it_is_read(client):
    from app.admin_cli import multipart
    admin = make_admin(client)
    body, content_type = multipart(demo_files())

    def chunks():
        yield body
    response = client.post(IMPORTS, headers={**admin, "content-type": content_type}, content=chunks())
    assert response.status_code == 400 and response.json()["error"]["code"] == "E-DATA-001"
    assert "Content-Length" in response.json()["error"]["detail"]
    assert client.app.state.api.db.one("SELECT COUNT(*) AS n FROM clinical_versions")["n"] == 0
