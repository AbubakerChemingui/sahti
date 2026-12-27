"""The administrator's command-line tool (I5-Q7) drives API-22 – API-25 end to end."""
import io

from app import admin_cli, clinical
from tests.test_admin_api import client, demo_files, make_admin  # noqa: F401  (fixture)
from tests.test_api import new_profile, register


class TestRemote(admin_cli.Remote):
    """Sends the tool's real requests (hand-built multipart included) to the app in memory."""
    __test__ = False

    def __init__(self, client, token):
        super().__init__("http://testserver", token)
        self.client = client

    def send(self, method, url, body, headers):
        response = self.client.request(method, url, content=body, headers=headers)
        return response.status_code, response.content


def run(fn, *args, **kwargs):
    out = io.StringIO()
    code = fn(*args, out=out, **kwargs)
    return code, out.getvalue()


def test_promote_gives_the_admin_role_only_to_an_account_without_health_data(client, tmp_path):
    settings = client.app.state.api.settings
    _, body = register(client)
    assert run(admin_cli.promote, body["email"], settings)[0] == 0
    login = client.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]})
    headers = {"Authorization": "Bearer " + login.json()["accessToken"]}
    assert client.get("/api/v1/admin/audit-log", headers=headers).status_code == 200
    assert run(admin_cli.promote, body["email"], settings) == (0, "This account is already an administrator.\n")

    patient, patient_body = register(client)
    new_profile(client, patient)
    code, text = run(admin_cli.promote, patient_body["email"], settings)
    assert code == 1 and "separate account" in text
    assert run(admin_cli.promote, "nobody@example.tn", settings)[0] == 1
    events = client.get("/api/v1/admin/audit-log", headers=headers, params={"action": "ADMIN_ROLE_GRANTED"}).json()
    assert events["total"] == 1 and events["items"][0]["actorType"] == "SYSTEM"


def test_login_prints_a_token_to_export(client):
    _, body = register(client)
    code, text = run(admin_cli.login, TestRemote(client, None), body["email"], body["password"])
    assert code == 0 and text.startswith("export SAHTI_ADMIN_TOKEN=") and "valid for 15 minutes" in text
    assert run(admin_cli.login, TestRemote(client, None), body["email"], "wrong-password")[0] == 1


def test_import_then_activate_from_the_command_line(client, tmp_path):
    admin = make_admin(client)
    remote = TestRemote(client, admin["Authorization"][7:])
    folder = tmp_path / "bundle"
    folder.mkdir()
    for name, data in demo_files().items():
        (folder / name).write_bytes(data)
    code, text = run(admin_cli.import_bundle, remote, folder)
    assert code == 0, text
    assert ": VALID" in text and "No change compared with the active version." in text
    import_id = text.split()[1]
    code, text = run(admin_cli.activate, remote, import_id)
    assert code == 0 and "Active version is now v1" in text
    code, text = run(admin_cli.audit, remote, action="CLINICAL_DATA_ACTIVATE")
    assert code == 0 and "CLINICAL_DATA_ACTIVATE ClinicalDataVersion v1" in text and "page 1 of 1" in text


def test_an_invalid_bundle_prints_every_error_with_its_row_and_the_activation_is_refused(client, tmp_path):
    admin = make_admin(client)
    remote = TestRemote(client, admin["Authorization"][7:])
    folder = tmp_path / "bundle"
    folder.mkdir()
    files = demo_files(**{"dose_rules.csv": lambda t: t + "MED_PARA_500,abc,1440,40,200,1,TABLET,3,MORNING,AFTER_MEAL,6,3,test\n"})
    for name, data in files.items():
        (folder / name).write_bytes(data)
    code, text = run(admin_cli.import_bundle, remote, folder)
    rows = files["dose_rules.csv"].decode().strip().count("\n") + 1
    assert code == 1 and ": INVALID" in text
    assert f"dose_rules.csv row {rows} column minAgeMonths: minAgeMonths must be a whole number" in text
    code, text = run(admin_cli.activate, remote, text.split()[1])
    assert code == 1 and "E-DATA-003: VALIDATION" in text and "minAgeMonths" in text


def test_a_refused_activation_lists_the_failed_safety_cases(client, monkeypatch):
    from app.engine import rules
    admin = make_admin(client)
    remote = TestRemote(client, admin["Authorization"][7:])
    body = client.post("/api/v1/admin/clinical-data/imports", headers=admin, files=[
        ("files", (n, d, "text/csv")) for n, d in clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v1").items()])
    monkeypatch.setattr(rules, "_rule_blocks", lambda *a: False)
    code, text = run(admin_cli.activate, remote, body.json()["importId"])
    assert code == 1 and "SAFETY_SUITE" in text and "[CONTRA]" in text


def test_the_tool_needs_a_token(monkeypatch):
    monkeypatch.delenv("SAHTI_ADMIN_TOKEN", raising=False)
    assert admin_cli.main(["--server", "http://127.0.0.1:9", "report", "x"]) == 2
