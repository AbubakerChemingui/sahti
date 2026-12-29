"""Safety gaps and bugs found in the full review of 2026-12-26, each as the user meets it (I10-Q1 – I10-Q6).

The safety part was written before the fixes (NFR-16)."""
import threading
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import clinical, profiles
from app.clinical import load_bundle
from app.config import Settings
from app.engine import danger, reader, rules, safety_suite
from app.engine import consultation as cons
from app.main import create_app

SNAP = load_bundle("demo_v2")
NSAID, PARACETAMOL = "MED_IBU_200", "MED_PARA_500"
SORE_THROAT = ("Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER")
THIS_YEAR = date.today().year


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(Settings(
        database_url=f"sqlite:///{tmp_path}/test.db", public_deployment=False, encryption_secret="test-only-key",
        clinical_bundle="demo_v2", user_requests_per_minute=10_000, auth_requests_per_minute=1_000)))


ADULT = {"relation": "SELF", "fullName": "Amel Trabelsi", "dateOfBirth": "1990-04-02", "sex": "F", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "pregnancyStatus": "NO", "breastfeedingStatus": "NO",
         "allergies": [], "allergiesNone": True, "conditions": [], "conditionsNone": True,
         "medications": [], "medicationsNone": True}
CHILD = {**{k: v for k, v in ADULT.items() if k not in ("pregnancyStatus", "breastfeedingStatus")},
         "relation": "CHILD", "fullName": "Lina Trabelsi", "dateOfBirth": f"{THIS_YEAR - 11}-01-01", "weightKg": 45}


def sign_up(client, language="fr"):
    reply = client.post("/api/v1/auth/register", json={
        "email": f"{uuid.uuid4().hex}@example.tn", "password": "correct-horse-1", "language": language,
        "isAdultConfirmed": True, "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"})
    return {"Authorization": "Bearer " + reply.json()["accessToken"]}


def add_profile(client, headers, body=ADULT, **changes):
    reply = client.post("/api/v1/profiles", json={**body, **changes}, headers=headers)
    assert reply.status_code == 201, reply.text
    return reply.json()["profileId"]


def stored(client, profile_id):
    api = client.app.state.api
    return api.open_profile(api.db.one("SELECT * FROM profiles WHERE id = ?", (profile_id,)))


def rewrite(client, profile_id, **changes):
    """Change the stored profile directly: time that passes, or a profile saved before a fix."""
    api = client.app.state.api
    owner = api.db.one("SELECT user_id FROM profiles WHERE id = ?", (profile_id,))["user_id"]
    api.db.execute("UPDATE profiles SET data_enc = ? WHERE id = ?",
                   (api.seal_profile({**stored(client, profile_id), **changes}, profile_id, owner), profile_id))


def start(client, headers, profile_id, **extra):
    return client.post("/api/v1/consultations", json={"profileId": profile_id, **extra}, headers=headers)


def answer(client, headers, cid, code, value):
    return client.post(f"/api/v1/consultations/{cid}/answers", json={"questionCode": code, "value": value},
                       headers={**headers, "Idempotency-Key": str(uuid.uuid4())})


def finish(client, headers, started, yes=SORE_THROAT):
    cid, step = started["consultationId"], started["step"]
    while step["type"] == "QUESTION":
        code = step["question"]["code"]
        value = 2 if code == "Q_DURATION_DAYS" else ("YES" if code in yes else "NO")
        step = answer(client, headers, cid, code, value).json()["step"]
    return client.get(f"/api/v1/consultations/{cid}/result", headers=headers).json()


def codes(result):
    return [m["code"] for m in result["medicines"]]


# ------------------------------------------------------------------ S1, I10-Q1: danger signs in free text (FR-42)
@pytest.mark.parametrize("text, sign", [
    ("j'ai mal à la gorge et je vomis du sang", "DS_BLOOD_VOMIT"), ("j'ai vomi du sang", "DS_BLOOD_VOMIT"),
    ("il y a du sang dans mon vomi", "DS_BLOOD_VOMIT"), ("أتقيأ دمًا", "DS_BLOOD_VOMIT"), ("تقيأت دم", "DS_BLOOD_VOMIT"),
    ("j'ai mal à la gorge et mes lèvres ont gonflé", "DS_FACE_SWELLING"), ("ma langue gonfle", "DS_FACE_SWELLING"),
    ("mon visage a gonflé", "DS_FACE_SWELLING"),
    ("j'ai mal à la gorge et je me suis évanoui", "DS_SEVERE_ALLERGY"), ("elle s'est évanouie", "DS_SEVERE_ALLERGY"),
    ("j'ai perdu connaissance", "DS_SEVERE_ALLERGY"), ("أغمي علي", "DS_SEVERE_ALLERGY"),
    ("j'ai du sang dans mes selles", "DS_BLOOD_STOOL"), ("il y a du sang dans ses selles", "DS_BLOOD_STOOL"),
    ("je n'arrive plus à respirer", "DS_BREATHING"), ("j'arrive pas à respirer", "DS_BREATHING"),
    ("je ne peux plus respirer", "DS_BREATHING"), ("عندي ضيق تنفس", "DS_BREATHING"), ("ضيقة في النفس", "DS_BREATHING"),
    ("عندي ألم بصدري", "DS_CHEST_PAIN"), ("صدري يوجعني", "DS_CHEST_PAIN"),
    ("J'ai mal à la gorge et de la fièvre depuis 2 jours, et je suis confus", "DS_CONFUSION"),
    ("mon père a de la fièvre et il ne sait plus où il est", "DS_CONFUSION"), ("il est très somnolent", "DS_CONFUSION"),
    ("عندي حمى وأنا مشوش", "DS_CONFUSION"), ("أمي تهذي", "DS_CONFUSION"),
    ("J'ai un mal de tête soudain et très fort", "DS_SUDDEN_HEADACHE"), ("un mal de tête brutal", "DS_SUDDEN_HEADACHE"),
    ("j'ai eu mal à la tête d'un coup", "DS_SUDDEN_HEADACHE"), ("عندي صداع مفاجئ وقوي", "DS_SUDDEN_HEADACHE"),
    ("j'ai de la fièvre et la nuque est raide", "DS_STIFF_NECK"), ("une raideur de la nuque", "DS_STIFF_NECK"),
    ("je ne peux pas baisser la tête", "DS_STIFF_NECK"), ("رقبتي متصلبة", "DS_STIFF_NECK"),
    ("mal au dos et je ne peux plus retenir mes urines", "DS_BLADDER"), ("لا أتحكم في البول", "DS_BLADDER")])
def test_fr42_a_danger_sign_in_free_text_is_confirmed_first(text, sign):
    state = cons.start(SNAP, profiles.for_engine(ADULT, SNAP), "fr")
    reply = cons.describe(SNAP, state, text, [])
    assert state["pendingStep"] == "DANGER_CONFIRMATION"
    assert sign in [d["dangerSignCode"] for d in reply["dangerConfirmations"]]


@pytest.mark.parametrize("text", [
    "J'ai mal à la gorge et de la fièvre depuis 2 jours", "j'ai vomi deux fois", "j'ai les selles dures",
    "j'ai le ventre gonflé", "عندي وجيعة في القرجومة وسخانة من البارح", "je saigne un peu du nez"])
def test_fr42_ordinary_words_still_raise_no_danger_question(text):
    assert danger.scan_text(SNAP, text) == []


# ------------------------------------------------------------------ I10-Q6: a sign that can be fatal ends the consultation
FATAL = {"DS_BREATHING", "DS_CHEST_PAIN", "DS_STIFF_NECK", "DS_SUDDEN_HEADACHE", "DS_CONFUSION", "DS_FACE_SWELLING",
         "DS_SEVERE_ALLERGY", "DS_BLOOD_COUGH", "DS_BLOOD_VOMIT"}   # the owner's list
FATAL |= {"DS_STROKE", "DS_SEIZURE", "DS_POISONING", "DS_SELF_HARM"}   # added with the wider own-words scan (I11-Q6)


def test_i10q6_the_signs_that_stop_are_the_owners_list_and_the_four_of_i11q6():
    assert {d.code for d in SNAP.danger_signs if d.stops} == FATAL
    assert all(d.level == "EMERGENCY" for d in SNAP.danger_signs if d.stops)


def sign(code):
    return next(d for d in SNAP.danger_signs if d.code == code)


@pytest.mark.parametrize("language", ["fr", "ar"])
@pytest.mark.parametrize("value", ["YES", "UNSURE"])
@pytest.mark.parametrize("code", sorted(FATAL))
def test_i10q6_a_fatal_sign_ends_it_with_no_illness_no_medicine_no_remedy(code, value, language):
    state = cons.start(SNAP, profiles.for_engine(ADULT, SNAP), language)
    state["answers"] = {"Q_SORE_THROAT": "YES", "Q_FEVER": "YES", "Q_PAIN_SWALLOWING": "YES"}
    state["currentQuestion"] = sign(code).question
    step = cons.answer(SNAP, state, sign(code).question, value)
    assert step["type"] == "RESULT" and state["status"] == "AWAITING_ACK"
    view = cons.result_view(SNAP, state)
    assert view["resultType"] == "REFERRAL_DANGER" and view["message"]
    assert view["medicines"] == view["remedies"] == [] and "illness" not in view
    assert view["dangerNotice"]["emergencyNumbers"] == [190, 198] and view["dangerNotice"]["signCodes"] == [code]
    with pytest.raises(cons.ConsultationError):   # going back cannot reopen it
        cons.undo(SNAP, state)


def test_i11q4_every_sign_that_ends_the_consultation_is_recognised_in_free_text_in_both_languages():
    """A sign that can be fatal must not wait for its question: someone may only write it (FR-42)."""
    listed = {(code, language) for code, language, _ in SNAP.danger_terms}
    fatal = [s.code for s in SNAP.danger_signs if s.stops]
    assert len(fatal) == 13 and [c for c in fatal if not {(c, "fr"), (c, "ar")} <= listed] == []


@pytest.mark.parametrize("code", sorted({d.code for d in SNAP.danger_signs} - FATAL))
def test_i10q6_every_other_sign_keeps_the_notice_and_continues(code):
    state = cons.start(SNAP, profiles.for_engine(ADULT, SNAP), "fr")
    state["currentQuestion"] = sign(code).question
    step = cons.answer(SNAP, state, sign(code).question, 30 if sign(code).operator == "GT" else "YES")
    assert step["type"] == "QUESTION" and step["dangerNotice"]["signCodes"] == [code]


def test_i10q6_a_no_continues():
    state = cons.start(SNAP, profiles.for_engine(ADULT, SNAP), "fr")
    assert cons.answer(SNAP, state, "Q_BREATHING_DIFFICULTY", "NO")["type"] == "QUESTION"


def test_i10q6_the_first_fatal_word_confirmed_ends_it_before_the_other_questions(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    cid = start(client, headers, profile_id).json()["consultationId"]
    url = f"/api/v1/consultations/{cid}"
    text = "j'ai mal à la gorge, je vomis du sang et j'ai du sang dans mes selles"
    words = client.post(url + "/description", json={"text": text}, headers=headers).json()
    assert len(words["dangerConfirmations"]) == 2
    step = client.get(url, headers=headers).json()["step"]
    if step["question"]["code"] == "Q_BLOOD_IN_STOOL":   # not fatal: the next danger word is asked
        step = answer(client, headers, cid, "Q_BLOOD_IN_STOOL", "YES").json()["step"]
    assert step["question"]["code"] == "Q_BLOOD_VOMIT"
    ended = answer(client, headers, cid, "Q_BLOOD_VOMIT", "YES").json()
    assert ended["status"] == "AWAITING_ACK" and ended["step"]["type"] == "RESULT"
    result = client.get(url + "/result", headers=headers).json()
    assert result["resultType"] == "REFERRAL_DANGER" and result["medicines"] == [] and result["remedies"] == []
    assert client.post(url + "/acknowledgement", headers=headers).json() == {"status": "COMPLETED"}
    item = client.get(f"/api/v1/profiles/{profile_id}/consultations", headers=headers).json()["items"][0]
    assert (item["resultType"], item["illness"], item["dangerLevel"]) == ("REFERRAL_DANGER", None, "EMERGENCY")


@pytest.mark.parametrize("change, issue", [
    (lambda row: row.removesuffix("true") + "maybe", "stopsConsultation"),
    (lambda row: row.replace("EMERGENCY", "URGENT"), "EMERGENCY"),
])
def test_i10q6_the_import_refuses_a_stop_it_cannot_trust(change, issue):
    files = clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v2")
    text = files["danger_signs.csv"].decode()
    row = next(line for line in text.splitlines() if line.startswith("DS_BLOOD_VOMIT"))
    with pytest.raises(clinical.BundleError, match=issue):
        clinical.load_files({**files, "danger_signs.csv": text.replace(row, change(row)).encode()}, version="x")


def test_i10q6_the_safety_suite_checks_the_stop_of_every_sign(monkeypatch):
    names = {(c.item, c.name) for c in safety_suite.build(SNAP)[0] if c.group == "DANGER"}
    assert {i for i, n in names if n == "ends the consultation with nothing to take"} == FATAL
    monkeypatch.setattr(cons, "_stops", lambda snap, state: False)
    assert {f["item"] for f in safety_suite.run(SNAP)["failed"]} == FATAL


# ------------------------------------------------------------------ S2, I10-Q2: lists left blank (§6.2 FR-08)
@pytest.mark.parametrize("field", ["allergies", "conditions", "medications"])
def test_fr08_an_empty_list_needs_an_explicit_none(client, field):
    headers = sign_up(client)
    reply = client.post("/api/v1/profiles", json={**ADULT, field + "None": False}, headers=headers)
    assert reply.status_code == 400 and reply.json()["error"]["code"] == "E-VAL-001"
    assert [d["field"] for d in reply.json()["error"]["details"]] == [field]


@pytest.mark.parametrize("field", ["allergies", "conditions", "medications"])
def test_a_profile_saved_before_with_a_blank_list_gets_no_medicine(client, field):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    rewrite(client, profile_id, **{field + "None": False})
    card = client.get("/api/v1/profiles", headers=headers).json()["items"][0]
    assert card["missingAnswers"] == [field]
    result = finish(client, headers, start(client, headers, profile_id).json())
    assert result["medicines"] == [] and result["noSafeMedicine"] and result["remedies"]
    assert result["exclusions"] and all(e["reason"] for e in result["exclusions"])


def test_a_complete_profile_misses_nothing_and_gets_its_medicines(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    assert client.get("/api/v1/profiles", headers=headers).json()["items"][0]["missingAnswers"] == []
    assert codes(finish(client, headers, start(client, headers, profile_id).json())) == [NSAID, PARACETAMOL]


# ------------------------------------------------------------------ S3, I10-Q3: a stale save (§8.1 version)
def test_i10q3_an_outdated_form_cannot_erase_an_allergy(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    url = f"/api/v1/profiles/{profile_id}"
    assert client.get(url, headers=headers).json()["version"] == 1
    phone = {**ADULT, "allergies": [{"termCode": "ALG_NSAID"}], "allergiesNone": False, "version": 1}
    assert client.put(url, json=phone, headers=headers).json() == {"version": 2}
    laptop = client.put(url, json={**ADULT, "weightKg": 63, "version": 1}, headers=headers)
    assert laptop.status_code == 409 and laptop.json()["error"]["code"] == "E-CONS-007"
    now = client.get(url, headers=headers).json()
    assert [a["termCode"] for a in now["allergies"]] == ["ALG_NSAID"] and now["weightKg"] == 62 and now["version"] == 2


def test_i10q3_an_update_must_say_which_version_it_read(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    reply = client.put(f"/api/v1/profiles/{profile_id}", json=ADULT, headers=headers)
    assert reply.status_code == 400 and [d["field"] for d in reply.json()["error"]["details"]] == ["version"]


def test_i10q3_two_saves_at_the_same_moment_keep_only_one(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    api, gate = client.app.state.api, threading.Barrier(2, timeout=5)
    seal, statuses = api.seal_profile, []

    def together(*args):
        gate.wait()
        return seal(*args)
    api.seal_profile = together
    save = lambda w: statuses.append(client.put(f"/api/v1/profiles/{profile_id}", headers=headers,   # noqa: E731
                                                json={**ADULT, "weightKg": w, "version": 1}).status_code)
    threads = [threading.Thread(target=save, args=(w,)) for w in (63, 64)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(statuses) == [200, 409]


# ------------------------------------------------------------------ S4, I10-Q4: a girl who turns 12 (FR-12)
@pytest.mark.parametrize("years", [12, 18, 55])
def test_fr12_a_missing_pregnancy_answer_counts_as_not_sure(years):
    prof = {**profiles.for_engine({**ADULT, "weightKg": 60}, SNAP), "pregnancy": None, "breastfeeding": None}
    alone = [r for r in SNAP.contraindications if r.target_type in ("PREGNANT", "BREASTFEEDING")]
    facts = rules._profile_facts(prof, SNAP)
    assert alone and all(rules._rule_blocks(r, facts, prof, years * 12) for r in alone)


@pytest.mark.parametrize("sex, months", [("M", 360), ("F", 143), ("F", 56 * 12)])
def test_fr12_the_rule_does_not_touch_the_profiles_that_are_never_asked(sex, months):
    prof = {**profiles.for_engine(ADULT, SNAP), "sex": sex, "pregnancy": None, "breastfeeding": None}
    facts = rules._profile_facts(prof, SNAP)
    assert not any(rules._rule_blocks(r, facts, prof, months) for r in SNAP.contraindications)


def test_fr12_a_girl_who_turns_12_is_asked_and_gets_no_ibuprofen_before_that(client):
    headers = sign_up(client)
    girl = add_profile(client, headers, CHILD)
    card = client.get("/api/v1/profiles", headers=headers).json()["items"][0]
    assert card["missingAnswers"] == [] and card["needsPregnancyCheck"] is False
    rewrite(client, girl, dateOfBirth=f"{THIS_YEAR - 18}-01-01")   # seven years later
    card = client.get("/api/v1/profiles", headers=headers).json()["items"][0]
    assert card["missingAnswers"] == ["pregnancyStatus", "breastfeedingStatus"] and card["needsPregnancyCheck"] is True
    assert codes(finish(client, headers, start(client, headers, girl).json())) == [PARACETAMOL]


# ------------------------------------------------------------------ B7, I10-Q5: a child who turns 18
def test_a_child_who_turned_18_can_still_be_edited(client):
    headers = sign_up(client)
    girl = add_profile(client, headers, CHILD)
    born = f"{THIS_YEAR - 18}-01-01"
    rewrite(client, girl, dateOfBirth=born)
    url, body = f"/api/v1/profiles/{girl}", {**CHILD, "dateOfBirth": born, "version": 1}
    asked = client.put(url, json=body, headers=headers)   # she is now asked, like every woman of 12 to 55
    assert [d["field"] for d in asked.json()["error"]["details"]] == ["pregnancyStatus"]
    body.update(pregnancyStatus="NO", breastfeedingStatus="NO", weightKg=160)   # adult range (§8.5)
    assert client.put(url, json=body, headers=headers).json() == {"version": 2}
    assert client.put(url, json={**body, "weightKg": 20, "version": 2}, headers=headers).status_code == 400
    assert codes(finish(client, headers, start(client, headers, girl).json())) == [NSAID, PARACETAMOL]


def test_a_child_profile_still_cannot_be_created_for_or_moved_to_an_adult(client):
    headers = sign_up(client)
    adult_birth = f"{THIS_YEAR - 30}-01-01"
    body = {**CHILD, "sex": "M", "dateOfBirth": adult_birth}
    assert client.post("/api/v1/profiles", json=body, headers=headers).json()["error"]["code"] == "E-VAL-002"
    boy = add_profile(client, headers, CHILD, sex="M")
    moved = client.put(f"/api/v1/profiles/{boy}", json={**body, "version": 1}, headers=headers)
    assert moved.json()["error"]["code"] == "E-VAL-002"


# ------------------------------------------------------------------ B1: one unfinished consultation (FR-13, FR-23)
def test_fr13_starting_again_returns_the_unfinished_consultation(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    first = start(client, headers, profile_id)
    cid = first.json()["consultationId"]
    after = answer(client, headers, cid, first.json()["step"]["question"]["code"], "NO").json()["step"]
    again = start(client, headers, profile_id)
    assert (first.status_code, again.status_code) == (201, 201)
    assert again.json()["consultationId"] == cid and again.json()["step"]["question"] == after["question"]
    assert client.get(f"/api/v1/profiles/{profile_id}/consultations", headers=headers).json()["total"] == 1


def test_fr13_a_finished_one_or_another_profile_starts_a_new_consultation(client):
    headers = sign_up(client)
    mine, child = add_profile(client, headers), add_profile(client, headers, CHILD)
    first = start(client, headers, mine).json()
    assert start(client, headers, child).json()["consultationId"] != first["consultationId"]
    finish(client, headers, first)
    assert start(client, headers, mine).json()["consultationId"] != first["consultationId"]


def test_fr13_a_resumed_consultation_uses_the_profile_as_it_is_now(client):
    """An allergy added in between must count: the consultation kept the profile of its start."""
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    start(client, headers, profile_id)
    client.put(f"/api/v1/profiles/{profile_id}", headers=headers,
               json={**ADULT, "allergies": [{"termCode": "ALG_NSAID"}], "allergiesNone": False, "version": 1})
    assert codes(finish(client, headers, start(client, headers, profile_id).json())) == [PARACETAMOL]


def test_fr13_a_resumed_consultation_keeps_its_answers_and_its_danger_notice(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    first = start(client, headers, profile_id).json()
    answer(client, headers, first["consultationId"], "Q_BREATHING_DIFFICULTY", "NO")
    answer(client, headers, first["consultationId"], "Q_DURATION_DAYS", 10)
    again = start(client, headers, profile_id, pregnancyReconfirmed="YES").json()
    assert again["consultationId"] == first["consultationId"] and again["step"]["dangerNotice"]["level"] == "URGENT"
    result = finish(client, headers, again)
    assert result["dangerNotice"]["signCodes"] == ["DS_LONG_DURATION"] and codes(result) == [PARACETAMOL]


def test_fr13_two_starts_at_the_same_moment_give_one_consultation(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    gate, begin, ids = threading.Barrier(2, timeout=5), cons.start, []

    def together(*args, **kwargs):
        gate.wait()
        return begin(*args, **kwargs)
    cons.start = together
    try:
        threads = [threading.Thread(target=lambda: ids.append(start(client, headers, profile_id).json())) for _ in "ab"]
        [t.start() for t in threads]
        [t.join() for t in threads]
    finally:
        cons.start = begin
    assert len({i["consultationId"] for i in ids}) == 1


# ------------------------------------------------------------------ B6: expired after 24 hours (FR-23)
@pytest.mark.parametrize("action", ["read", "answer", "describe", "undo", "start"])
def test_fr23_an_expired_consultation_is_closed_whatever_opens_it(client, action):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    first = start(client, headers, profile_id).json()
    cid, url = first["consultationId"], f"/api/v1/consultations/{first['consultationId']}"
    old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(timespec="seconds")
    client.app.state.api.db.execute("UPDATE consultations SET started_at = ? WHERE id = ?", (old, cid))
    if action == "read":
        assert client.get(url, headers=headers).json() == {"consultationId": cid, "status": "ABANDONED"}
    elif action == "start":
        assert start(client, headers, profile_id).json()["consultationId"] != cid
    else:
        reply = {"answer": lambda: answer(client, headers, cid, first["step"]["question"]["code"], "NO"),
                 "describe": lambda: client.post(url + "/description", json={"text": "toux"}, headers=headers),
                 "undo": lambda: client.post(url + "/answers/undo", headers=headers)}[action]()
        assert reply.status_code == 409 and reply.json()["error"]["code"] == "E-CONS-005"
    expired = client.get("/api/v1/profiles", headers=headers).json()["items"][0]["expiredConsultations"]
    assert [e["consultationId"] for e in expired] == [cid]   # Home still says it once (RV-32)


# ------------------------------------------------------------------ B2: Home knows what can be resumed
def test_home_says_which_profile_has_an_unfinished_consultation(client):
    headers = sign_up(client)
    profile_id = add_profile(client, headers)
    unfinished = lambda: client.get("/api/v1/profiles", headers=headers).json()["items"][0]["unfinishedConsultation"]  # noqa: E731
    assert unfinished() is False
    started = start(client, headers, profile_id).json()
    assert unfinished() is True
    finish(client, headers, started)
    assert unfinished() is False


# ------------------------------------------------------------------ B11: language changed on the way (FR-38)
def test_fr38_the_next_question_is_in_the_new_language(client):
    headers = sign_up(client)
    first = start(client, headers, add_profile(client, headers)).json()
    cid, code = first["consultationId"], first["step"]["question"]["code"]
    client.patch("/api/v1/me", json={"language": "ar"}, headers=headers)
    shown = client.get(f"/api/v1/consultations/{cid}", headers=headers).json()["step"]["question"]
    assert shown["code"] == code and shown["text"] == SNAP.questions[code].text["ar"]
    after = answer(client, headers, cid, code, "NO").json()["step"]["question"]
    assert after["text"] == SNAP.questions[after["code"]].text["ar"]


# ------------------------------------------------------------------ B8, B9: own words (FR-41)
def test_fr41_the_arabic_example_of_the_app_is_read_in_full():
    read = {i["questionCode"]: i["value"] for i in reader.convert(SNAP, "عندي وجيعة في القرجومة وسخانة من البارح")}
    assert read == {"Q_SORE_THROAT": "YES", "Q_FEVER": "YES", "Q_DURATION_DAYS": 1}


@pytest.mark.parametrize("text, days", [
    ("fièvre depuis 2 semaines", 14), ("mal de tête depuis un mois", 30), ("je tousse depuis trois jours", 3),
    ("depuis une semaine je tousse", 7), ("ça fait deux semaines que je tousse", 14), ("depuis quinze jours", 15),
    ("depuis environ 3 semaines", 21), ("depuis avant-hier", 2), ("depuis hier soir", 1), ("depuis un jour", 1), ("depuis 5 jours", 5),
    ("منذ أسبوع", 7), ("منذ أسبوعين", 14), ("منذ يومين", 2), ("منذ شهر", 30), ("منذ ٣ أيام", 3), ("منذ الأمس", 1),
    ("منذ ثلاثة أيام", 3), ("منذ 3 أسابيع", 21)])
def test_fr41_durations_in_weeks_months_and_words(text, days):
    assert reader.read_numbers(text) == {"Q_DURATION_DAYS": days}


@pytest.mark.parametrize("text", ["mon fils de 18 mois a de la fièvre", "ma fille a trois mois", "je tousse",
                                  "j'ai pris un médicament", "un jour sur deux", "عمره 18 شهرا"])
def test_fr41_an_age_is_not_a_duration(text):
    assert reader.read_numbers(text) == {}


# ------------------------------------------------------------------ numbers in Arabic (NFR-12)
@pytest.mark.parametrize("quantity, unit, text", [
    (0.5, "TABLET", "0.5 قرص"), (1, "TABLET", "1 قرص"), (2, "TABLET", "قرصان (2)"), (3, "TABLET", "3 أقراص"),
    (2, "ML", "2 مل"), (7.5, "ML", "7.5 مل"), (15, "ML", "15 مل"), (2, "SPRAY", "بختان (2) في كل فتحة أنف"),
    (11, "SACHET", "11 كيسًا")])
def test_an_arabic_dose_is_well_written_and_always_shows_its_digit(quantity, unit, text):
    band = replace(SNAP.dose_rules[0], quantity=quantity, unit=unit)
    assert rules.render_dose(band, "ar")["dose"] == text


@pytest.mark.parametrize("times, hours, days, schedule, limits", [
    (1, 24, 1, "مرة واحدة في اليوم", "24 ساعة على الأقل بين جرعتين · يوم واحد كحد أقصى"),
    (2, 12, 2, "مرتين في اليوم", "12 ساعة على الأقل بين جرعتين · يومان كحد أقصى"),
    (3, 6, 14, "3 مرات في اليوم", "6 ساعات على الأقل بين جرعتين · 14 يومًا كحد أقصى")])
def test_the_arabic_schedule_follows_the_number(times, hours, days, schedule, limits):
    out = rules.render_dose(replace(SNAP.dose_rules[0], times_per_day=times, min_hours_between=hours, max_days=days), "ar")
    assert out["schedule"].startswith(schedule + ": ") and out["limits"] == limits


def test_one_day_is_singular_in_french():
    assert rules.render_dose(replace(SNAP.dose_rules[0], max_days=1), "fr")["limits"].endswith("1 jour maximum")


# ------------------------------------------------------------------ own words of ordinary patients (FR-41, I11-Q5)
@pytest.mark.parametrize("text, code, value", [
    ("je suis enrhumé", "Q_RUNNY_NOSE", "YES"), ("أنا مزكوم", "Q_RUNNY_NOSE", "YES"), ("j'ai des selles très liquides", "Q_LOOSE_STOOLS", "YES"),
    ("كرشي جارية", "Q_LOOSE_STOOLS", "YES"),
    ("mes yeux pleurent et piquent", "Q_RED_WATERY_EYES", "YES"), ("je n'arrive pas à aller à la selle", "Q_FEWER_STOOLS", "YES"),
    ("je me suis tordu la cheville", "Q_LOCAL_PAIN", "YES"), ("ظهري يوجع فيا", "Q_LOCAL_PAIN", "YES"),
    ("نحب نرد في الكرهبة", "Q_NAUSEA", "YES"), ("عندي قرحة صغيرة في الفم", "Q_MOUTH_SORE", "YES"),
    ("une abeille m'a piqué", "Q_INSECT", "YES"), ("une mycose au pied", "Q_TOE_ITCH", "YES"),
    ("des peaux blanches dans les cheveux", "Q_FLAKES", "YES"),
    ("عندي حبوب في وجهي", "Q_PIMPLES", "YES"),   # « و » is the first letter of « وجهي », not "and"
    ("je ne suis pas enrhumé", "Q_RUNNY_NOSE", "NO"),
    ("عندي سعال وحمى", "Q_FEVER", "YES"), ("عندي سعال وليس عندي حمى", "Q_FEVER", "NO")])
def test_i11q5_common_ways_of_saying_a_symptom_are_read(text, code, value):
    assert {i["questionCode"]: i["value"] for i in reader.convert(SNAP, text)}.get(code) == value


def test_i11q5_mal_au_coeur_is_checked_first():
    """In French it means nausea, but someone can write it for the heart: the chest question comes first (FR-42)."""
    assert danger.scan_text(SNAP, "j'ai mal au cœur en voiture") == ["DS_CHEST_PAIN"]
    assert danger.scan_text(SNAP, "j'ai mal au coeur") == ["DS_CHEST_PAIN"]


@pytest.mark.parametrize("text", [
    "je crois que j'ai la grippe",                       # an illness name is not a symptom: nothing is guessed from it
    "mes crachats sont très liquides", "je suis vacciné contre la fièvre jaune", "j'avais de la fièvre hier mais plus maintenant",
    "il a eu de la fièvre le mois dernier", "j'ai eu de la fièvre il y a trois mois", "كان عندي حمى الشهر الماضي", "أخذت لقاح الحمى"])
def test_i11q5_nothing_is_proposed_from_the_past_a_vaccine_or_an_illness_name(text):
    assert [i for i in reader.convert(SNAP, text) if i["questionCode"] != "Q_DURATION_DAYS"] == []


# ------------------------------------------------------------------ numbers in the own words (FR-41 step 3b)
@pytest.mark.parametrize("text, days", [
    ("je tousse depuis plus d'une semaine", 8), ("depuis plus de 7 jours", 8), ("depuis plus de deux semaines", 15), ("منذ أكثر من أسبوع", 8),
    ("depuis 24h", 1), ("depuis 48 heures", 2), ("depuis 6 heures", 0), ("depuis ce matin", 0), ("منذ 48 ساعة", 2), ("منذ الصباح", 0),
    ("من نهارين", 2), ("ليا جمعة", 7), ("هاذي جمعتين", 14), ("depuis douze jours", 12)])
def test_fr41_more_than_hours_and_tunisian_durations(text, days):
    assert reader.read_numbers(text) == {"Q_DURATION_DAYS": days}


@pytest.mark.parametrize("text, fever, high", [
    ("j'ai 40 de fièvre", "YES", "YES"), ("39,5 de fièvre", "YES", "YES"), ("température à 38.7", "YES", "NO"), ("39° ce matin", "YES", "NO"),
    ("fièvre hier 40, aujourd'hui 38", "YES", "YES"), ("حرارتي ٤٠", "YES", "YES"), ("حرارة 38٫5", "YES", "NO"), ("عندي 39 سخانة", "YES", "NO"),
    ("37,2 de température", None, None), ("fièvre, j'ai 40 ans", "YES", None), ("fièvre depuis 36 heures", "YES", None),
    ("j'ai de la fièvre et je pèse 41 kg", "YES", None)])
def test_fr41_a_temperature_is_read_with_the_limits_of_the_data(text, fever, high):
    read = {i["questionCode"]: i["value"] for i in reader.convert(SNAP, text)}
    assert (read.get("Q_FEVER"), read.get("Q_HIGH_FEVER")) == (fever, high)


def test_fr41_a_version_without_the_two_limits_reads_no_temperature():
    old = clinical.load_bundle("demo_v1")
    assert reader.read_temperature(old, "40 de fièvre") == {} and reader.convert(old, "40 de fièvre")


@pytest.mark.parametrize("answer, blocked", [("NO", False), ("YES", True), ("NOT_SURE", True), ("UNSURE", True), ("", True)])
def test_fr12_only_a_plain_no_opens_a_medicine_that_pregnancy_forbids(answer, blocked):
    assert rules._maybe({"sex": "F", "pregnancy": answer}, "pregnancy", 30 * 12) is blocked

