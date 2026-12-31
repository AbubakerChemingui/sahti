"""The OpenAPI contract, docs/api/openapi.json (NFR-19a, ADR 0008): generated from the code, true to the replies.

- The committed file must match the code; `python scripts/export_openapi.py` refreshes it. CI runs this check with
  the other tests.
- One scenario reaches every endpoint and every kind of reply. Each reply is checked against the model the contract
  names for its status (app/responses.py), in strict JSON mode, so an extra field or a wrong type fails; an error is
  checked against the `default` reply, the §9.1 error body. The scenario must reach every documented success reply,
  give every field of every reply model a value at least once, and produce every value of the main enums, so no part
  of the contract goes unchecked.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import typing
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from app import responses
from app.config import Settings
from app.engine import classifier
from app.engine import consultation as cons
from app.main import create_app
from tests.test_admin_api import IMPORTS, demo_files, import_ok, make_admin, validated
from tests.test_api import ADULT, answer_all, keyed, new_profile, register

ROOT = Path(__file__).resolve().parents[2]
SORE_THROAT_WORDS = "J'ai mal à la gorge, de la fièvre, j'ai mal en avalant et je ne tousse pas depuis 2 jours"
COLD = {"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH", "Q_SORE_THROAT"}


# ------------------------------------------------------------------ checking replies against the contract
def reply_models(contract: dict) -> dict:
    """{(METHOD, path, status): reply model, or None for a reply without a body} for every documented reply."""
    models = {}
    for path, operations in contract["paths"].items():
        for method, operation in operations.items():
            for status, reply in operation["responses"].items():
                schema = reply.get("content", {}).get("application/json", {}).get("schema")
                models[(method.upper(), path, status)] = (
                    getattr(responses, schema["$ref"].rsplit("/", 1)[1]) if schema else None)
    return models


def models_in(annotation) -> set:
    """Every model an annotation names, the nested ones included."""
    found = set()
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        found.add(annotation)
        for field in annotation.model_fields.values():
            found |= models_in(field.annotation)
    for arg in typing.get_args(annotation):
        found |= models_in(arg)
    return found


class ContractClient(TestClient):
    """A TestClient that checks every API reply against the contract and records what it checked."""

    def __init__(self, app):
        super().__init__(app)
        self.contract = app.openapi()
        self.models = reply_models(self.contract)
        self.paths = [(re.compile("^" + re.sub(r"\{[^/]+\}", "[^/]+", path) + "$"), path)
                      for path in self.contract["paths"]]
        self.checked = set()             # (METHOD, path, status) of the replies checked
        self.seen = set()                # (model, field) given a value in a reply
        self.values = defaultdict(set)   # (model, field) -> the plain values seen

    def request(self, method, url, *args, **kwargs):
        response = super().request(method, url, *args, **kwargs)
        self.check(method.upper(), urlsplit(str(url)).path, response)
        return response

    def check(self, method: str, path: str, response) -> None:
        template = next((t for pattern, t in self.paths if pattern.match(path)), None)
        if template is None or (method, template, "default") not in self.models:
            return   # not an API operation: the web client, an unknown path or method
        status = str(response.status_code)
        if (method, template, status) not in self.models:
            assert response.status_code >= 400, f"{method} {template} answered {status}, which the contract omits"
            status = "default"
        model = self.models[(method, template, status)]
        where = f"{method} {template} → {response.status_code}"
        if model is None:
            assert response.content == b"", f"{where}: the contract says this reply has no body"
        else:
            try:
                self.saw(model.model_validate_json(response.content, strict=True))
            except ValidationError as exc:
                raise AssertionError(f"{where} does not match {model.__name__}:\n{exc}\n{response.text[:2000]}") \
                    from None
        self.checked.add((method, template, status))

    def saw(self, value) -> None:
        """Record every field given a value (neither null nor empty), in the nested models too."""
        if isinstance(value, BaseModel):
            for name in type(value).model_fields:
                item = getattr(value, name)
                if item is not None and item != [] and item != {}:
                    self.seen.add((type(value).__name__, name))
                if isinstance(item, (str, int, float, bool)):
                    self.values[(type(value).__name__, name)].add(item)
                self.saw(item)
        elif isinstance(value, list):
            for item in value:
                self.saw(item)
        elif isinstance(value, dict):
            for item in value.values():
                self.saw(item)

    def unchecked(self) -> tuple[set, set]:
        """The documented success replies never reached, and the reply-model fields never given a value."""
        replies = {key for key in self.models if key[2].startswith("2")} - self.checked
        fields = {(nested.__name__, name) for model in self.models.values() if model
                  for nested in models_in(model) for name in nested.model_fields} - self.seen
        return replies, fields


@pytest.fixture()
def client(tmp_path):
    """The rate limits are raised: the scenario sends far more requests than a person would in a minute."""
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                        encryption_secret="test-only-key", clinical_bundle="demo_v1",
                        jwt_secret="test-only-jwt-secret", user_requests_per_minute=10_000,
                        auth_requests_per_minute=1_000, consultations_per_hour=1_000)
    return ContractClient(create_app(settings))


# ------------------------------------------------------------------ the document itself
def test_the_committed_contract_matches_the_code():
    """A change to an endpoint, a request or a reply must come with the refreshed docs/api/openapi.json."""
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "export_openapi.py"), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_api_page_lists_every_request_with_its_srs_id():
    """docs/api/README.md: every request of the contract, once, under the ID that SRS §9.2 gives it."""
    def plain(path: str) -> str:
        return re.sub(r"\{\w+\}", "{id}", path.split("?")[0])
    paths = json.loads((ROOT / "docs" / "api" / "openapi.json").read_text(encoding="utf-8"))["paths"]
    page = re.findall(r"^\| `([A-Z]+) (/\S+)` \| .+ \| (.+) \|$", (ROOT / "docs" / "api" / "README.md").read_text(encoding="utf-8"), flags=re.M)
    assert sorted((m, p) for m, p, _ in page) == sorted((m.upper(), plain(p).removeprefix("/api/v1")) for p, item in paths.items() for m in item)
    srs = {(m, plain(p)): i for i, m, p in re.findall(
        r"^\| (API-\d+) \| ([A-Z]+) (/\S+) \|", (ROOT / "docs" / "reference" / "SRS.md").read_text(encoding="utf-8"), flags=re.M)}
    assert len(srs) == 31
    assert {(m, p): i for m, p, i in page if i.startswith("API-")} == srs


def test_every_endpoint_lists_its_success_status_and_the_error_body(client):
    """§9.1: an invalid request is a 400 with the error body, so the contract has no FastAPI 422 reply; each
    endpoint lists the status it really answers with, the model of that reply, and its errors as `default`."""
    error = {"$ref": "#/components/schemas/ErrorOut"}
    operations = 0
    for route in iter_route_contexts(client.app.routes):   # also the ones of the included routers
        if not isinstance(route.original_route, APIRoute) or not route.include_in_schema:
            continue
        for method in route.methods:
            where = f"{method} {route.path}"
            replies = client.contract["paths"][route.path][method.lower()]["responses"]
            success = str(route.status_code or 200)
            assert [s for s in replies if s.startswith("2")] == [success], where
            if success == "204":
                assert "content" not in replies[success], where
            else:
                ref = replies[success]["content"]["application/json"]["schema"].get("$ref", "")
                assert hasattr(responses, ref.rsplit("/", 1)[-1]), f"{where}: name its reply model in responses="
            assert replies["default"]["content"]["application/json"]["schema"] == error, where
            operations += 1
    assert operations == sum(len(item) for item in client.contract["paths"].values())
    text = json.dumps(client.contract)
    assert '"422"' not in text and "HTTPValidationError" not in text


def test_the_contract_lists_the_idempotency_key_and_the_bundle_upload(client):
    """§14.3 and API-22 are read from the request by the code, so the contract states them itself."""
    paths = client.contract["paths"]

    def key_header(path):
        return [(p["required"], p["schema"]["format"]) for p in paths[path]["post"]["parameters"]
                if p["name"] == "Idempotency-Key" and p["in"] == "header"]
    assert key_header("/api/v1/consultations/{consultation_id}/answers") == [(True, "uuid")]
    assert key_header("/api/v1/consultations/{consultation_id}/answers/undo") == [(False, "uuid")]
    assert key_header("/api/v1/consultations/{consultation_id}/description/confirmations") == [(False, "uuid")]
    upload = paths[IMPORTS]["post"]["requestBody"]
    assert upload["required"] is True and list(upload["content"]) == ["multipart/form-data"]


# ------------------------------------------------------------------ one scenario through every endpoint
def years_ago(years: int) -> str:
    """The first day of this month, `years` years ago: an age of exactly that many years."""
    today = date.today()
    return date(today.year - years, today.month, 1).isoformat()


def start(client, headers, profile_id, **extra):
    response = client.post("/api/v1/consultations", json={"profileId": profile_id, **extra}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def result_of(client, headers, consultation_id):
    response = client.get(f"/api/v1/consultations/{consultation_id}/result", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def confirm_all(client, headers, consultation_id, converted):
    items = [{"questionCode": item["questionCode"], "confirmed": True} for item in converted]
    response = client.post(f"/api/v1/consultations/{consultation_id}/description/confirmations",
                           json={"items": items}, headers=keyed(headers))
    assert response.status_code == 200, response.text
    return response.json()["step"]


def account_replies(client):
    """API-01 – API-08, API-26, the sign-in replies and two errors (one with a details list)."""
    assert client.get("/api/v1/health").json()["dataStatus"] == "DRAFT"
    headers, body = register(client)
    login = client.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]})
    assert login.status_code == 200, login.text
    renewed = client.post("/api/v1/auth/refresh", json={"refreshToken": login.json()["refreshToken"]})
    assert renewed.status_code == 200, renewed.text
    logout = client.post("/api/v1/auth/logout", json={"refreshToken": renewed.json()["refreshToken"]},
                         headers={"Authorization": "Bearer " + renewed.json()["accessToken"]})
    assert logout.status_code == 204
    assert client.patch("/api/v1/me", json={"language": "ar"}, headers=headers).json() == {"language": "ar"}
    assert client.patch("/api/v1/me", json={"language": "fr"}, headers=headers).status_code == 200
    me = client.get("/api/v1/me", headers=headers).json()
    assert me["disclaimerVersionAcknowledged"] == me["currentDisclaimerVersion"] == "d-1"
    consent = client.post("/api/v1/me/consent", json={"textVersion": "c-1", "granted": True}, headers=headers)
    assert consent.status_code == 201
    assert client.post("/api/v1/me/disclaimer-ack", json={"version": "d-1"}, headers=headers).status_code == 201
    old = client.post("/api/v1/me/disclaimer-ack", json={"version": "d-0"}, headers=headers)
    assert old.status_code == 400 and old.json()["error"]["details"][0]["field"] == "version"
    assert client.get("/api/v1/me").status_code == 401
    return headers, body


def password_replies(client, body):
    """API-04 and API-31, with the code of the message that the server wrote to its folder."""
    asked = client.post("/api/v1/auth/password-reset-requests", json={"email": body["email"]})
    assert asked.status_code == 202
    [message] = client.app.state.api.mailer.outbox.glob("*code*.txt")
    code = re.search(r"\d{4} \d{4}", message.read_text(encoding="utf-8")).group()
    change = {"email": body["email"], "code": code, "newPassword": body["password"]}
    wrong = client.post("/api/v1/auth/password-resets", json={**change, "code": "1"})
    assert wrong.status_code == 400
    assert client.post("/api/v1/auth/password-resets", json=change).status_code == 204
    login = client.post("/api/v1/auth/login", json={"email": body["email"], "password": body["password"]})
    return {"Authorization": "Bearer " + login.json()["accessToken"]}


def profile_replies(client, headers):
    """API-10 – API-14, with coded items and a typed medication, so both kinds of list item are checked. The asthma
    and the NSAID allergy both block ibuprofen only (CR1, CR4), so paracetamol stays."""
    terms = client.get("/api/v1/reference/terms", params={"kind": "ALLERGY"}, headers=headers).json()
    assert "ALG_NSAID" in [term["code"] for term in terms["items"]]
    typed = [client.post("/api/v1/reference/terms/search", json={"kind": "MEDICATION", "q": q}, headers=headers).json()
             for q in ("Doliprane 500 mg", "dolipranne", "dolip")]
    assert typed[0]["recognised"] and typed[1]["close"] and typed[2]["items"][0]["match"] == "doliprane"
    adult_body = {**ADULT, "heightCm": 165, "substanceUse": ["NONE"], "allergies": [{"termCode": "ALG_NSAID"}],
                  "allergiesNone": False, "conditions": [{"termCode": "CND_ASTHMA"}], "conditionsNone": False}
    created = client.post("/api/v1/profiles", json=adult_body, headers=headers)
    assert created.status_code == 201 and created.json()["version"] == 1
    adult = created.json()["profileId"]
    child = new_profile(client, headers, relation="CHILD", fullName="Sami Test", dateOfBirth=years_ago(8), sex="M",
                        weightKg=26, weightUncertain=True, pregnancyStatus=None, breastfeedingStatus=None,
                        medications=[{"freeText": "un sirop"}], medicationsNone=False)
    baby = new_profile(client, headers, relation="CHILD", fullName="Bebe Test", dateOfBirth=years_ago(1), sex="M",
                       weightKg=9, pregnancyStatus=None, breastfeedingStatus=None)
    stored = client.get(f"/api/v1/profiles/{adult}", headers=headers).json()
    assert [a["termCode"] for a in stored["allergies"]] == ["ALG_NSAID"] and stored["pregnancyStatus"] == "NO"
    assert client.get(f"/api/v1/profiles/{child}", headers=headers).json()["medications"] == [{"freeText": "un sirop"}]
    updated = client.put(f"/api/v1/profiles/{adult}", json={**adult_body, "weightKg": 63, "version": 1},
                         headers=headers)
    assert updated.json() == {"version": 2}
    listed = client.get("/api/v1/profiles", headers=headers).json()["items"]
    assert [profile["relation"] for profile in listed] == ["SELF", "CHILD", "CHILD"]
    return adult, child, baby


def consultation_replies(client, headers, adult, child, baby, monkeypatch):
    """API-15 – API-21, API-27 – API-29: every kind of step, description and result."""
    url = "/api/v1/consultations"

    # Own words read into answers (API-27, API-28), then a result with a prescription warning and an exclusion.
    first = start(client, headers, adult, pregnancyReconfirmed="NO")
    own_words = first["consultationId"]
    assert first["step"]["canDescribe"] is True
    described = client.post(f"{url}/{own_words}/description", json={"text": SORE_THROAT_WORDS + " J'ai aussi la diarrhée. J'ai de l'hypertension."},
                            headers=headers).json()
    read = {item["questionCode"]: item["value"] for item in described["converted"]}
    assert described["step"]["type"] == "CONFIRM_CONVERTED" and read["Q_COUGH"] == "NO"
    assert read["Q_DURATION_DAYS"] == 2   # a number, read from "depuis 2 jours"
    pending = client.get(f"{url}/{own_words}", headers=headers).json()
    assert pending["pendingStep"] == "CONVERTED_CONFIRMATION"
    step = confirm_all(client, headers, own_words, described["converted"])
    answered = client.get(f"{url}/{own_words}", headers=headers).json()["answers"]
    assert [answer["questionCode"] for answer in answered] == list(read)
    answer_all(client, headers, own_words, step, {"Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"})
    result = result_of(client, headers, own_words)
    assert result["illness"]["code"] == "SORE_THROAT" and result["prescriptionMessage"]
    assert result["remedies"] and result["medicines"] and result["exclusions"]   # ibuprofen: the NSAID allergy

    # Danger words are confirmed first (FR-42). This sign can be fatal: the consultation ends there (FR-18, I10-Q6).
    danger = start(client, headers, adult, pregnancyReconfirmed="NO")["consultationId"]
    described = client.post(f"{url}/{danger}/description", json={"text": "J'ai du mal à respirer et le nez qui coule"},
                            headers=headers).json()
    assert [d["dangerSignCode"] for d in described["dangerConfirmations"]] == ["DS_BREATHING"]
    reply = client.post(f"{url}/{danger}/answers", json={"questionCode": "Q_BREATHING_DIFFICULTY", "value": "YES"},
                        headers=keyed(headers)).json()
    notice = reply["step"]["dangerNotice"]
    assert notice["level"] == "EMERGENCY" and notice["newSigns"] == ["DS_BREATHING"]
    assert notice["emergencyNumbers"] == [190, 198]
    assert reply["status"] == "AWAITING_ACK" and reply["step"]["type"] == "RESULT"
    result = result_of(client, headers, danger)
    assert result["resultType"] == "REFERRAL_DANGER" and result["dangerNotice"]["level"] == "EMERGENCY"
    assert result["medicines"] == result["remedies"] == []

    # An URGENT sign, an undo sent twice with one key (undone once), then an UNCERTAIN result.
    uncertain = start(client, headers, adult, pregnancyReconfirmed="NO")["consultationId"]
    client.post(f"{url}/{uncertain}/answers", json={"questionCode": "Q_BREATHING_DIFFICULTY", "value": "NO"},
                headers=keyed(headers))
    urgent = client.post(f"{url}/{uncertain}/answers", json={"questionCode": "Q_DURATION_DAYS", "value": 10},
                         headers=keyed(headers)).json()["step"]["dangerNotice"]
    assert urgent["level"] == "URGENT" and "emergencyNumbers" not in urgent
    once = {**headers, "Idempotency-Key": str(uuid.uuid4())}
    undone = client.post(f"{url}/{uncertain}/answers/undo", headers=once).json()
    assert client.post(f"{url}/{uncertain}/answers/undo", headers=once).json() == undone
    assert undone["step"]["question"]["code"] == "Q_DURATION_DAYS" and undone["step"]["canUndo"] is True
    answer_all(client, headers, uncertain, undone["step"], {"Q_STOMACH_CRAMPS"}, duration=3)
    result = result_of(client, headers, uncertain)
    assert result["resultType"] == "UNCERTAIN" and result["message"] and result["dangerNotice"]["level"] == "URGENT"

    # A child: heartburn is outside the illness's age limits (FR-46), then a cold with an uncertain weight and a
    # typed medication, which cannot be checked (no medicine, FR-28).
    referred = start(client, headers, child, weightKg=26, weightUncertain=True)
    answer_all(client, headers, referred["consultationId"], referred["step"], {"Q_BURNING_AFTER_MEALS", "Q_SOUR_TASTE"})
    result = result_of(client, headers, referred["consultationId"])
    assert result["resultType"] == "REFERRAL_OUT_OF_SCOPE" and result["outsideLimits"] is True
    acknowledged = client.post(f"{url}/{referred['consultationId']}/acknowledgement", json={}, headers=headers)
    assert acknowledged.json() == {"status": "COMPLETED"}
    cold = start(client, headers, child, weightKg=26, weightUncertain=True)
    answer_all(client, headers, cold["consultationId"], cold["step"], COLD)
    result = result_of(client, headers, cold["consultationId"])
    assert result["weightUncertainUsed"] is True and result["noSafeMedicine"] is True and result["exclusions"]
    assert result["uncheckedProfileItems"] == ["un sirop"]

    # A baby is referred at once (FR-14) and the referral is acknowledged (API-20, no body).
    referral = start(client, headers, baby)
    assert referral["status"] == "AWAITING_ACK" and referral["step"]["type"] == "RESULT"
    baby_id = referral["consultationId"]
    assert client.get(f"{url}/{baby_id}", headers=headers).json()["status"] == "AWAITING_ACK"
    assert result_of(client, headers, baby_id)["resultType"] == "REFERRAL_AGE"
    assert client.post(f"{url}/{baby_id}/acknowledgement", headers=headers).status_code == 200
    assert client.get(f"{url}/{baby_id}", headers=headers).json()["status"] == "COMPLETED"

    # A failing engine refers (NFR-17); a result that cannot be assembled is a referral too, never a bare error.
    def broken(*args, **kwargs):
        raise RuntimeError("simulated failure")
    with monkeypatch.context() as patch:
        patch.setattr(classifier, "next_step", broken)
        failed = start(client, headers, adult, pregnancyReconfirmed="NO")
    assert result_of(client, headers, failed["consultationId"])["resultType"] == "REFERRAL_FAILURE"
    with monkeypatch.context() as patch:
        patch.setattr(cons, "result_view", broken)
        view = result_of(client, headers, own_words)
    assert view["resultType"] == "REFERRAL_FAILURE" and "dataVersion" not in view

    # Words with nothing to read: back to the questions. Left unfinished, it expires below (FR-23).
    unfinished = start(client, headers, adult, pregnancyReconfirmed="NO")["consultationId"]
    fallback = client.post(f"{url}/{unfinished}/description", json={"text": "Bonjour"}, headers=headers).json()
    assert fallback["fallback"] is True and fallback["step"]["type"] == "QUESTION"
    early = client.get(f"{url}/{unfinished}/result", headers=headers)
    assert early.status_code == 409 and early.json()["error"]["code"] == "E-CONS-006"
    keyless = client.post(f"{url}/{unfinished}/answers", json={"questionCode": "Q_BREATHING_DIFFICULTY",
                                                                "value": "NO"}, headers=headers)
    assert keyless.status_code == 400 and keyless.json()["error"]["details"][0]["field"] == "Idempotency-Key"

    # FR-23: the unfinished consultation expires, is reported once on the profile list, and reads as ABANDONED.
    client.app.state.api.db.execute("UPDATE consultations SET started_at = '2020-01-01T00:00:00+00:00' WHERE id = ?",
                                    (unfinished,))
    api = client.app.state.api   # a profile saved before a blank list was refused (I10-Q2)
    row = api.db.one("SELECT * FROM profiles WHERE id = ?", (adult,))
    api.db.execute("UPDATE profiles SET data_enc = ? WHERE id = ?",
                   (api.seal_profile({**api.open_profile(row), "medicationsNone": False}, adult, row["user_id"]), adult))
    listed = client.get("/api/v1/profiles", headers=headers).json()["items"]
    assert listed[0]["missingAnswers"] == ["medications"]
    assert [expired["consultationId"] for expired in listed[0]["expiredConsultations"]] == [unfinished]
    assert client.get(f"{url}/{unfinished}", headers=headers).json() == {"consultationId": unfinished,
                                                                         "status": "ABANDONED"}
    history = client.get(f"/api/v1/profiles/{adult}/consultations", headers=headers).json()
    assert history["total"] == 5 and any(item["illness"] for item in history["items"])
    assert client.delete(f"/api/v1/profiles/{baby}", headers=headers).status_code == 204


def administration_replies(client):
    """API-22 – API-25: an invalid import refused at activation, two valid ones activated in turn, the audit log."""
    admin = make_admin(client)
    broken_bundle = demo_files(**{"medicines.csv": lambda text: text + "MED_X,X,س,x,ANALGESIC,TABLET,true,true,\n"})
    invalid = import_ok(client, admin, broken_bundle)
    report = client.get(f"{IMPORTS}/{invalid}", headers=admin).json()
    assert report["status"] == "INVALID" and report["errors"] and report["diffSummary"]["medicines.csv"]["added"] == 1
    refused = client.post(f"{IMPORTS}/{invalid}/activate", headers=admin)
    assert refused.status_code == 409 and refused.json()["error"]["details"]["failedCheck"] == "VALIDATION"
    first = import_ok(client, admin, demo_files(**{"manifest.csv": validated}))
    assert client.post(f"{IMPORTS}/{first}/activate", headers=admin).status_code == 200
    second = import_ok(client, admin, demo_files(**{"manifest.csv": validated}))
    assert client.get(f"{IMPORTS}/{second}", headers=admin).json()["versionStatus"] == "IMPORTED"
    activated = client.post(f"{IMPORTS}/{second}/activate", headers=admin).json()
    assert client.get(f"{IMPORTS}/{first}", headers=admin).json()["versionStatus"] == "RETIRED"
    report = client.get(f"{IMPORTS}/{second}", headers=admin).json()
    assert report["activatedAt"] == activated["activatedAt"] and report["reviewerName"]
    assert client.get("/api/v1/health").json()["dataStatus"] == "VALIDATED"
    events = client.get("/api/v1/admin/audit-log", headers=admin).json()
    assert events["total"] == len(events["items"])   # one page


def test_every_reply_matches_the_contract(client, monkeypatch):
    headers, body = account_replies(client)
    headers = password_replies(client, body)
    adult, child, baby = profile_replies(client, headers)
    consultation_replies(client, headers, adult, child, baby, monkeypatch)
    administration_replies(client)
    gone = client.request("DELETE", "/api/v1/me", json={"password": body["password"]}, headers=headers)
    assert gone.status_code == 204

    replies, fields = client.unchecked()
    assert not replies, f"documented replies the scenario never reached: {sorted(replies)}"
    assert not fields, f"reply fields never given a value, so never checked: {sorted(fields)}"
    values = client.values
    assert values[("ResultOut", "resultType")] == set(typing.get_args(responses.ResultType))
    assert values[("Step", "type")] == {"QUESTION", "CONFIRM_CONVERTED", "RESULT"}
    assert values[("Step", "pendingStep")] == set(typing.get_args(responses.PendingStep))
    assert values[("ConsultationStateOut", "status")] == set(typing.get_args(responses.Status))
    assert values[("DangerNotice", "level")] == {"URGENT", "EMERGENCY"}
    assert values[("HealthOut", "dataStatus")] == set(typing.get_args(responses.DataStatus))
    assert values[("ImportReportOut", "versionStatus")] == {"IMPORTED", "REJECTED", "ACTIVE", "RETIRED"}
    assert values[("AuditEventOut", "actorType")] == {"USER", "ADMIN", "SYSTEM"}
