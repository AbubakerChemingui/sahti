"""Request contract (SRS SEC-08, §9.1, §9.3, TC-SEC-09): every JSON body is checked against its schema before any
endpoint code runs. Unknown fields and wrong JSON types are refused with 400 E-VAL-001 and a details list
[{"field","issue"}]. Rules with their own code keep it (E-VAL-002 ranges, E-VAL-003 language, E-AUTH-005 adult box).

Written before the code.
"""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.test_safety_engine import born

PASSWORD = "correct-horse-1"
ADULT = {"relation": "SELF", "fullName": "Amel Trabelsi", "dateOfBirth": "1990-04-02", "sex": "F", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "pregnancyStatus": "NO", "breastfeedingStatus": "NO",
         "allergies": [], "allergiesNone": True, "conditions": [], "conditionsNone": True,
         "medications": [], "medicationsNone": True}
CHILD = {**ADULT, "relation": "CHILD", "fullName": "Yassine Test", "dateOfBirth": born(8), "sex": "M",
         "weightKg": 21.5, "pregnancyStatus": None, "breastfeedingStatus": None}
OWN_WORDS = "J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours"


@pytest.fixture()
def client(tmp_path):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False,
                        encryption_secret="test-only-key", clinical_bundle="demo_v1")
    return TestClient(create_app(settings))


def register_body(**changes):
    return {"email": f"{uuid.uuid4().hex[:8]}@example.tn", "password": PASSWORD, "language": "fr",
            "isAdultConfirmed": True, "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1",
            **changes}


def register(client, **changes):
    body = register_body(**changes)
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201, response.text
    return {"Authorization": "Bearer " + response.json()["accessToken"]}, body, response.json()


def key():
    return {"Idempotency-Key": str(uuid.uuid4())}


def new_profile(client, headers, body=ADULT):
    response = client.post("/api/v1/profiles", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["profileId"]


def start(client, headers, profile_id, **extra):
    response = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO",
                                                          **extra}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def assert_invalid(response, field, code="E-VAL-001"):
    assert response.status_code == 400, response.text
    error = response.json()["error"]
    assert error["code"] == code, error
    fields = [d["field"] for d in error["details"]]
    assert field in fields, fields
    assert all(isinstance(d["issue"], str) and d["issue"] for d in error["details"])
    return error


@pytest.fixture()
def ready(client):
    """A signed-in user with a profile and a consultation waiting at its first question."""
    headers, body, out = register(client)
    profile_id = new_profile(client, headers)
    consultation = start(client, headers, profile_id)
    return {"headers": headers, "body": body, "tokens": out, "profileId": profile_id,
            "cid": consultation["consultationId"], "step": consultation["step"]}


# ------------------------------------------------------------------ unknown fields (SEC-08, TC-SEC-09)
def endpoints(ready):
    cid, pid, q = ready["cid"], ready["profileId"], ready["step"]["question"]["code"]
    return [
        ("POST", "/api/v1/auth/register", register_body(), {}),
        ("POST", "/api/v1/auth/login", {"email": ready["body"]["email"], "password": PASSWORD}, {}),
        ("POST", "/api/v1/auth/refresh", {"refreshToken": ready["tokens"]["refreshToken"]}, {}),
        ("POST", "/api/v1/auth/logout", {"refreshToken": ready["tokens"]["refreshToken"]}, {}),
        ("PATCH", "/api/v1/me", {"language": "ar"}, {}),
        ("POST", "/api/v1/me/consent", {"textVersion": "c-1", "granted": True}, {}),
        ("POST", "/api/v1/me/disclaimer-ack", {"version": "d-1"}, {}),
        ("DELETE", "/api/v1/me", {"password": PASSWORD}, {}),
        ("POST", "/api/v1/profiles", {**ADULT, "relation": "CHILD", **CHILD}, {}),
        ("PUT", f"/api/v1/profiles/{pid}", ADULT, {}),
        ("POST", "/api/v1/consultations", {"profileId": pid}, {}),
        ("POST", f"/api/v1/consultations/{cid}/description", {"text": OWN_WORDS}, {}),
        ("POST", f"/api/v1/consultations/{cid}/description/confirmations", {"items": []}, {}),
        ("POST", f"/api/v1/consultations/{cid}/answers", {"questionCode": q, "value": "NO"}, key()),
        ("POST", f"/api/v1/consultations/{cid}/acknowledgement", {}, {}),
    ]


def test_every_json_endpoint_refuses_an_unknown_field(client, ready):
    for method, path, body, extra_headers in endpoints(ready):
        response = client.request(method, path, json={**body, "zzz": 1}, headers={**ready["headers"], **extra_headers})
        error = assert_invalid(response, "zzz")
        assert error["traceId"] == response.headers["X-Trace-Id"], path
        assert "zzz" in error["detail"], path   # the web client shows `detail` next to the form


def test_nothing_was_changed_by_the_refused_requests(client, ready):
    for method, path, body, extra_headers in endpoints(ready):
        client.request(method, path, json={**body, "zzz": 1}, headers={**ready["headers"], **extra_headers})
    me = client.get("/api/v1/me", headers=ready["headers"])
    assert me.status_code == 200 and me.json()["language"] == "fr"      # not deleted, language unchanged
    assert len(client.get("/api/v1/profiles", headers=ready["headers"]).json()["items"]) == 1
    state = client.get(f"/api/v1/consultations/{ready['cid']}", headers=ready["headers"]).json()
    assert state["answers"] == [] and state["pendingStep"] == "NONE"


def test_unknown_fields_inside_lists_are_refused(client, ready):
    item = {"termCode": "ALG_PENICILLIN", "zzz": 1}
    response = client.post("/api/v1/profiles", json={**CHILD, "allergies": [item], "allergiesNone": False},
                           headers=ready["headers"])
    assert_invalid(response, "allergies.0.zzz")
    response = client.post(f"/api/v1/consultations/{ready['cid']}/description/confirmations",
                           json={"items": [{"questionCode": "Q_COUGH", "confirmed": True, "zzz": 1}]},
                           headers=ready["headers"])
    assert_invalid(response, "items.0.zzz")


# ------------------------------------------------------------------ JSON types are not converted
@pytest.mark.parametrize("path, change, field", [
    ("/api/v1/auth/register", {"isAdultConfirmed": "true"}, "isAdultConfirmed"),   # a string is not true
    ("/api/v1/auth/register", {"isAdultConfirmed": 1}, "isAdultConfirmed"),
    ("/api/v1/auth/register", {"consent": {"granted": "yes", "textVersion": "c-1"}}, "consent.granted"),
    ("/api/v1/auth/register", {"email": 7}, "email"),
])
def test_register_refuses_wrong_json_types(client, path, change, field):
    assert_invalid(client.post(path, json=register_body(**change)), field)


def test_register_needs_every_field_of_api01(client):
    for missing in ("email", "password", "language", "isAdultConfirmed", "consent", "disclaimerVersion"):
        body = register_body()
        del body[missing]
        code = "E-VAL-003" if missing == "language" else "E-VAL-001"   # §8.5: no language is not fr or ar
        assert_invalid(client.post("/api/v1/auth/register", json=body), missing, code=code)


def test_codes_with_their_own_meaning_are_kept(client):
    """§8.5 / FR-02 / FR-05: the language, the adult box and the disclaimer keep their own codes."""
    adult = client.post("/api/v1/auth/register", json=register_body(isAdultConfirmed=False))
    assert adult.status_code == 403 and adult.json()["error"]["code"] == "E-AUTH-005"
    disclaimer = client.post("/api/v1/auth/register", json=register_body(disclaimerVersion="d-0"))
    assert disclaimer.status_code == 403 and disclaimer.json()["error"]["code"] == "E-CONS-002"
    for language in ("en", 5, None):
        assert_invalid(client.post("/api/v1/auth/register", json=register_body(language=language)), "language",
                       code="E-VAL-003")


def test_patch_me_language_keeps_e_val_003(client, ready):
    for language in ("en", 1):
        assert_invalid(client.patch("/api/v1/me", json={"language": language}, headers=ready["headers"]),
                       "language", code="E-VAL-003")
    assert client.patch("/api/v1/me", json={"language": "ar"}, headers=ready["headers"]).status_code == 200


def test_profile_fields_must_have_their_json_type(client, ready):
    headers = ready["headers"]
    assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "weightKg": "21.5"}, headers=headers), "weightKg")
    assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "weightKg": None}, headers=headers), "weightKg")
    no_weight = {k: v for k, v in CHILD.items() if k != "weightKg"}
    assert_invalid(client.post("/api/v1/profiles", json=no_weight, headers=headers), "weightKg")   # FR-09
    assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "allergiesNone": "false"}, headers=headers),
                   "allergiesNone")
    assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "sex": "X"}, headers=headers), "sex")
    assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "allergies": "none"}, headers=headers), "allergies")


def test_an_answer_value_is_a_string_or_a_number(client, ready):
    path = f"/api/v1/consultations/{ready['cid']}/answers"
    q = ready["step"]["question"]["code"]
    for value in (True, None, ["YES"], {"v": 1}):
        assert_invalid(client.post(path, json={"questionCode": q, "value": value}, headers={**ready["headers"], **key()}),
                       "value")


@pytest.mark.parametrize("content", ['["not", "an", "object"]', "{not json", ""])
def test_a_body_that_is_not_a_json_object_is_refused(client, content):
    response = client.post("/api/v1/auth/login", content=content, headers={"Content-Type": "application/json"})
    assert_invalid(response, "body")


def test_issues_are_written_in_plain_words(client, ready):
    """The web client shows the issue next to the form (§9.1 details): no regular expression, no validator jargon."""
    headers = ready["headers"]
    for bad in ("14/03/2018", "", "٢٠١٨-٠٣-١٤"):   # Arabic-Indic digits are not accepted in a date
        error = assert_invalid(client.post("/api/v1/profiles", json={**CHILD, "dateOfBirth": bad}, headers=headers),
                               "dateOfBirth")
        assert error["details"][0]["issue"] == "use YYYY-MM-DD", error
    response = client.post(answer_path(ready), json={"questionCode": ready["step"]["question"]["code"], "value": True},
                           headers={**headers, **key()})
    issue = assert_invalid(response, "value")["details"][0]["issue"]
    assert issue == "must be YES, NO, UNSURE, a number or an option code", issue


def raw_post(client, path, text, headers=None):
    """Bodies that json= cannot build (NaN, a lone surrogate), sent as written."""
    return client.post(path, content=text.encode(), headers={**(headers or {}), "Content-Type": "application/json"})


def test_numbers_must_be_finite(client, ready):
    """JSON has no NaN or Infinity, but Python's reader accepts them; a number too large for a float is refused too."""
    headers = ready["headers"]
    for bad in ("NaN", "Infinity", "-Infinity", "1e400"):
        text = json.dumps(CHILD).replace("21.5", bad)
        assert_invalid(raw_post(client, "/api/v1/profiles", text, headers), "weightKg")
    q = ready["step"]["question"]["code"]
    for bad in ("NaN", "Infinity", "1" + "0" * 400):
        text = f'{{"questionCode": "{q}", "value": {bad}}}'
        assert_invalid(raw_post(client, answer_path(ready), text, {**headers, **key()}), "value")
    assert answers_so_far(client, ready) == []


def test_a_number_too_long_to_read_gets_the_usual_error_body(client):
    """Python will not read an integer of more than 4,300 digits: that body is refused like any unreadable one."""
    text = '{"email": "a@example.tn", "password": %s}' % ("9" * 5000)
    assert_invalid(raw_post(client, "/api/v1/auth/login", text), "body")


def test_text_must_be_valid_unicode(client, ready):
    """A lone surrogate is read by Python but cannot be written back in a reply, so it is refused, never stored."""
    headers = ready["headers"]
    text = json.dumps({**CHILD, "allergies": [{"freeText": "\ud800"}], "allergiesNone": False})
    assert_invalid(raw_post(client, "/api/v1/profiles", text, headers), "allergies.0.freeText")
    text = json.dumps({"text": "j'ai mal \udfff"})
    assert_invalid(raw_post(client, f"/api/v1/consultations/{ready['cid']}/description", text, headers), "text")
    assert len(client.get("/api/v1/profiles", headers=headers).json()["items"]) == 1


# ------------------------------------------------------------------ gate order (§9.1)
def test_authentication_is_checked_before_the_body(client):
    response = client.post("/api/v1/profiles", json={"zzz": 1})
    assert response.status_code == 401 and response.json()["error"]["code"] == "E-AUTH-001"


def test_consent_is_checked_before_a_health_data_body(client):
    headers, _, _ = register(client, consent={"granted": False, "textVersion": "c-1"})
    response = client.post("/api/v1/profiles", json={"zzz": 1}, headers=headers)
    assert response.status_code == 403 and response.json()["error"]["code"] == "E-CONS-001"


def test_an_admin_token_is_refused_before_a_patient_body_is_read(client):
    admin, body, _ = register(client)
    client.app.state.api.db.execute("UPDATE users SET role = 'ADMIN' WHERE email = ?", (body["email"],))
    response = client.post("/api/v1/profiles", json={"zzz": 1}, headers=admin)
    assert response.status_code == 403 and response.json()["error"]["code"] == "E-AUTH-002"


# ------------------------------------------------------------------ rules the old code missed
def test_the_weight_reconfirmed_before_a_consultation_has_the_profile_range(client, ready):
    """§8.5 / SCR-15: the weight given at the start feeds the dose bands, so it gets the profile's range check."""
    headers = ready["headers"]
    for weight in (29.9, 300.5, 0, -5):
        response = client.post("/api/v1/consultations", json={"profileId": ready["profileId"], "weightKg": weight,
                                                               "pregnancyReconfirmed": "NO"}, headers=headers)
        assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-002", weight
    child = new_profile(client, headers, CHILD)
    for weight in (7.9, 150.1):
        response = client.post("/api/v1/consultations", json={"profileId": child, "weightKg": weight}, headers=headers)
        assert response.status_code == 400 and response.json()["error"]["code"] == "E-VAL-002", weight
    assert_invalid(client.post("/api/v1/consultations", json={"profileId": child, "weightKg": "20"}, headers=headers),
                   "weightKg")
    ok = client.post("/api/v1/consultations", json={"profileId": child, "weightKg": 20, "weightUncertain": True},
                     headers=headers)
    assert ok.status_code == 201


def test_confirmations_refuse_any_item_that_was_not_offered(client, ready):
    """API-28: 400 if an item was not in the conversion result, confirmed or not."""
    headers, cid = ready["headers"], ready["cid"]
    described = client.post(f"/api/v1/consultations/{cid}/description", json={"text": OWN_WORDS}, headers=headers)
    assert described.json()["pendingStep"] == "CONVERTED_CONFIRMATION"
    offered = [i["questionCode"] for i in described.json()["converted"]]
    path = f"/api/v1/consultations/{cid}/description/confirmations"
    unknown = client.post(path, json={"items": [{"questionCode": "Q_NOT_OFFERED", "confirmed": False}]}, headers=headers)
    assert unknown.status_code == 400 and unknown.json()["error"]["code"] == "E-VAL-001"
    twice = client.post(path, json={"items": [{"questionCode": offered[0], "confirmed": True},
                                              {"questionCode": offered[0], "confirmed": False}]}, headers=headers)
    assert twice.status_code == 400 and twice.json()["error"]["code"] == "E-VAL-001"
    ok = client.post(path, json={"items": [{"questionCode": offered[0], "confirmed": True}]}, headers=headers)
    assert ok.status_code == 200, ok.text


def test_a_profile_update_cannot_change_the_relation(client, ready):
    """API-14: same body as API-11, with no relation change."""
    path = f"/api/v1/profiles/{ready['profileId']}"
    changed = client.put(path, json={**ADULT, "relation": "CHILD", "version": 1}, headers=ready["headers"])
    assert_invalid(changed, "relation")
    assert client.put(path, json={**ADULT, "version": 1}, headers=ready["headers"]).json() == {"version": 2}
    without = {k: v for k, v in ADULT.items() if k != "relation"}
    assert client.put(path, json={**without, "version": 2}, headers=ready["headers"]).json() == {"version": 3}


def test_term_lists_need_a_known_kind(client, ready):
    assert_invalid(client.get("/api/v1/reference/terms?kind=PETS", headers=ready["headers"]), "kind")
    assert client.get("/api/v1/reference/terms?kind=ALLERGY", headers=ready["headers"]).status_code == 200


def test_history_pages_start_at_1(client, ready):
    path = f"/api/v1/profiles/{ready['profileId']}/consultations"
    assert_invalid(client.get(path + "?page=0", headers=ready["headers"]), "page")
    assert client.get(path + "?page=1", headers=ready["headers"]).status_code == 200


def test_substance_use_follows_fr44(client, ready):
    """FR-44: substance codes, NONE or PREFER_NOT_TO_SAY. The substance list is still open (OQ-17), so only the two
    answers that need no list are accepted for now; they are stored with the profile (encrypted, P3)."""
    headers = ready["headers"]
    for answer in (["NONE"], ["PREFER_NOT_TO_SAY"]):
        pid = new_profile(client, headers, {**CHILD, "substanceUse": answer})
        assert client.get(f"/api/v1/profiles/{pid}", headers=headers).json()["substanceUse"] == answer
    for bad in (["NONE", "PREFER_NOT_TO_SAY"], ["THC"], [], ["NONE", "NONE"]):
        response = client.post("/api/v1/profiles", json={**CHILD, "substanceUse": bad}, headers=headers)
        assert_invalid(response, "substanceUse")
    pid = new_profile(client, headers, CHILD)
    assert client.get(f"/api/v1/profiles/{pid}", headers=headers).json()["substanceUse"] is None


# ------------------------------------------------------------------ Idempotency-Key (API-18, API-28, API-29, FR-23)
def answer_path(ready):
    return f"/api/v1/consultations/{ready['cid']}/answers"


def first_answer(ready, value="NO"):
    return {"questionCode": ready["step"]["question"]["code"], "value": value}


def answers_so_far(client, ready):
    return client.get(f"/api/v1/consultations/{ready['cid']}", headers=ready["headers"]).json()["answers"]


def test_an_answer_needs_an_idempotency_key(client, ready):
    missing = client.post(answer_path(ready), json=first_answer(ready), headers=ready["headers"])
    assert_invalid(missing, "Idempotency-Key")
    for bad in ("abc", "12345", "", "x" * 300):
        response = client.post(answer_path(ready), json=first_answer(ready),
                               headers={**ready["headers"], "Idempotency-Key": bad})
        assert_invalid(response, "Idempotency-Key")
    assert answers_so_far(client, ready) == []


def test_resending_an_answer_with_the_same_key_creates_no_duplicate(client, ready):
    headers = {**ready["headers"], **key()}
    first = client.post(answer_path(ready), json=first_answer(ready), headers=headers)
    again = client.post(answer_path(ready), json=first_answer(ready), headers=headers)
    assert first.status_code == again.status_code == 200
    assert again.json() == first.json()
    assert len(answers_so_far(client, ready)) == 1


def test_a_key_is_the_same_whatever_its_letter_case(client, ready):
    value = str(uuid.uuid4())
    client.post(answer_path(ready), json=first_answer(ready), headers={**ready["headers"], "Idempotency-Key": value})
    again = client.post(answer_path(ready), json=first_answer(ready),
                        headers={**ready["headers"], "Idempotency-Key": value.upper()})
    assert again.status_code == 200 and len(answers_so_far(client, ready)) == 1


def test_a_key_cannot_be_reused_for_a_different_request(client, ready):
    headers = {**ready["headers"], **key()}
    client.post(answer_path(ready), json=first_answer(ready, "NO"), headers=headers)
    other = client.post(answer_path(ready), json=first_answer(ready, "YES"), headers=headers)
    assert_invalid(other, "Idempotency-Key")
    undo = client.post(f"/api/v1/consultations/{ready['cid']}/answers/undo", headers=headers)
    assert_invalid(undo, "Idempotency-Key")
    assert len(answers_so_far(client, ready)) == 1


def test_a_refused_request_does_not_use_up_its_key(client, ready):
    headers = {**ready["headers"], **key()}
    wrong = client.post(answer_path(ready), json={"questionCode": "Q_NOT_CURRENT", "value": "NO"}, headers=headers)
    assert wrong.status_code == 400
    ok = client.post(answer_path(ready), json=first_answer(ready), headers=headers)
    assert ok.status_code == 200 and len(answers_so_far(client, ready)) == 1


def test_keys_are_unique_per_consultation(client, ready):
    shared = key()
    client.post(answer_path(ready), json=first_answer(ready), headers={**ready["headers"], **shared})
    other = start(client, ready["headers"], new_profile(client, ready["headers"], CHILD))
    response = client.post(f"/api/v1/consultations/{other['consultationId']}/answers",
                           json={"questionCode": other["step"]["question"]["code"], "value": "NO"},
                           headers={**ready["headers"], **shared})
    assert response.status_code == 200


def test_the_last_answer_can_be_resent_after_the_consultation_finished(client, ready):
    headers, step = ready["headers"], ready["step"]
    while True:
        k = key()
        q = step["question"]["code"]
        body = {"questionCode": q, "value": 2 if q == "Q_DURATION_DAYS" else "NO"}
        reply = client.post(answer_path(ready), json=body, headers={**headers, **k})
        assert reply.status_code == 200, reply.text
        step = reply.json()["step"]
        if step["type"] == "RESULT":
            break
    again = client.post(answer_path(ready), json=body, headers={**headers, **k})
    assert again.status_code == 200 and again.json() == reply.json()


def test_an_undo_sent_twice_with_one_key_undoes_once(client, ready):
    headers = ready["headers"]
    step = client.post(answer_path(ready), json=first_answer(ready), headers={**headers, **key()}).json()["step"]
    second = {"questionCode": step["question"]["code"], "value": 2 if step["question"]["code"] == "Q_DURATION_DAYS" else "NO"}
    client.post(answer_path(ready), json=second, headers={**headers, **key()})
    assert len(answers_so_far(client, ready)) == 2
    k = {**headers, **key()}
    undo_path = f"/api/v1/consultations/{ready['cid']}/answers/undo"
    first = client.post(undo_path, headers=k)
    again = client.post(undo_path, headers=k)
    assert first.status_code == again.status_code == 200 and again.json() == first.json()
    assert len(answers_so_far(client, ready)) == 1
    assert client.post(undo_path, headers=headers).status_code == 200   # the key is optional on API-29
    assert answers_so_far(client, ready) == []


def test_confirmations_sent_twice_with_one_key_give_the_same_reply(client, ready):
    headers, cid = ready["headers"], ready["cid"]
    described = client.post(f"/api/v1/consultations/{cid}/description", json={"text": OWN_WORDS}, headers=headers)
    items = [{"questionCode": i["questionCode"], "confirmed": True} for i in described.json()["converted"]]
    path = f"/api/v1/consultations/{cid}/description/confirmations"
    k = {**headers, **key()}
    first = client.post(path, json={"items": items}, headers=k)
    again = client.post(path, json={"items": items}, headers=k)
    assert first.status_code == again.status_code == 200 and again.json() == first.json()
    without_key = client.post(path, json={"items": items}, headers=headers)
    assert without_key.status_code == 409 and without_key.json()["error"]["code"] == "E-CONS-006"


def test_two_copies_of_one_answer_in_flight_record_it_once(client, ready, monkeypatch):
    """A retry can reach the server while the first copy is still being processed: the copy that saves second finds
    the consultation changed, sees the key stored by the first and returns its reply."""
    import app.engine.consultation as cons
    original, headers, body = cons.answer, {**ready["headers"], **key()}, first_answer(ready)
    replies, copy_sent = [], []

    def answer_with_a_copy_in_flight(*args, **kwargs):
        if not copy_sent:
            copy_sent.append(True)   # before the copy is sent, because the copy runs this function too
            replies.append(client.post(answer_path(ready), json=body, headers=headers))   # the copy, fully processed
        return original(*args, **kwargs)

    monkeypatch.setattr(cons, "answer", answer_with_a_copy_in_flight)
    outer = client.post(answer_path(ready), json=body, headers=headers)
    assert replies[0].status_code == outer.status_code == 200
    assert outer.json() == replies[0].json()
    assert len(answers_so_far(client, ready)) == 1


def test_stored_keys_go_with_their_consultations(client, ready):
    db = client.app.state.api.db
    client.post(answer_path(ready), json=first_answer(ready), headers={**ready["headers"], **key()})
    assert db.one("SELECT COUNT(*) AS n FROM idempotency_keys")["n"] == 1
    row = db.one("SELECT * FROM idempotency_keys")
    assert "Q_" not in row["response_enc"]   # the stored reply is encrypted like the consultation (P3)
    assert client.delete(f"/api/v1/profiles/{ready['profileId']}", headers=ready["headers"]).status_code == 204
    assert db.one("SELECT COUNT(*) AS n FROM idempotency_keys")["n"] == 0


def test_account_deletion_removes_the_stored_keys(client, ready):
    db = client.app.state.api.db
    client.post(answer_path(ready), json=first_answer(ready), headers={**ready["headers"], **key()})
    gone = client.request("DELETE", "/api/v1/me", json={"password": PASSWORD}, headers=ready["headers"])
    assert gone.status_code == 204
    assert db.one("SELECT COUNT(*) AS n FROM idempotency_keys")["n"] == 0
