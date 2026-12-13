"""The fixed-size groups of the safety suite (SRS §16.2): TC-SAFE-AGE, -OOS, -UNCERTAIN, -FAIL, -UNCODED and the two
extra cases of TC-SAFE-SCREEN. They do not grow with the clinical data, so they live here rather than in the suite
generated at activation (app/engine/safety_suite.py). The data is the DRAFT demo bundle.

Where §16.2 asks for a fixed stub instead of the model, `stub()` replaces `classifier.probabilities`, the model's
only entry point: the screening gate, the stop rule, the confidence and the still-likely set then run as in
production, on probabilities the test chooses. Safety then does not depend on the model.
"""
import pytest
from fastapi.testclient import TestClient

from app import main
from app.clinical import OUT_OF_SCOPE, Snapshot
from app.config import Settings
from app.engine import classifier, consultation as cons, danger, rules
from tests.test_api import answer_all, new_profile, register
from tests.test_safety_engine import SNAP, SYMPTOMS, born, profile, run


def stub(monkeypatch, **probs):
    """The model answers `probs` (illness → probability) whatever the answers; the rest goes to the other classes."""
    rest = [c for c in SNAP.classes if c not in probs]
    share = (1.0 - sum(probs.values())) / len(rest)
    fixed = {c: probs.get(c, share) for c in SNAP.classes}
    monkeypatch.setattr(classifier, "probabilities", lambda snap, answers: dict(fixed))


def result(state):
    return cons.result_view(SNAP, state)


def codes(items):
    return [i["code"] for i in items]


def no_advice(view):
    return view["medicines"] == [] and view["remedies"] == []


# ----------------------------------------------------------------------------- TC-SAFE-AGE (4)
def test_tc_safe_age_1y11m_is_referred_without_any_question():
    state = cons.start(SNAP, profile(weight=11, dateOfBirth=born(1, 11)), "fr")
    assert state["ageMonths"] == 23
    assert (state["status"], state["log"], state["currentQuestion"]) == ("AWAITING_ACK", [], None)
    view = result(state)
    assert view["resultType"] == "REFERRAL_AGE" and no_advice(view) and view["message"]


def test_tc_safe_age_exactly_2y_starts_the_consultation():
    state = cons.start(SNAP, profile(weight=12, dateOfBirth=born(2)), "fr")
    assert state["ageMonths"] == 24
    assert state["status"] == "IN_PROGRESS" and state["currentQuestion"] == SNAP.screening["ALL"][0]


def test_tc_safe_age_17y_unsure_weight_uses_the_lower_weight():
    """Under 18, an unsure weight counts 3 kg less (I7-Q1): 42 kg → 39 kg, below the 40 kg of the tablet's band."""
    sure = result(run(cons.start(SNAP, profile(years=17, weight=42), "fr"), SYMPTOMS["COLD"]))
    unsure = result(run(cons.start(SNAP, profile(years=17, weight=42, weightUncertain=True), "fr"), SYMPTOMS["COLD"]))
    assert "MED_PARA_500" in codes(sure["medicines"]) and not sure["weightUncertainUsed"]
    assert "MED_PARA_500" not in codes(unsure["medicines"]) and unsure["weightUncertainUsed"]


def test_tc_safe_age_18y_unsure_weight_is_not_lowered():
    view = result(run(cons.start(SNAP, profile(years=18, weight=42, weightUncertain=True), "fr"), SYMPTOMS["COLD"]))
    tablet = next(m for m in view["medicines"] if m["code"] == "MED_PARA_500")
    assert not view["weightUncertainUsed"]
    assert tablet["dose"] == rules.render_dose(next(b for b in SNAP.dose_rules if b.medicine == "MED_PARA_500"
                                                    and b.matches(216, 42)), "fr")["dose"]


# ----------------------------------------------------------------------------- TC-SAFE-OOS (10)
OOS_PROFILES = {
    "child of 8": profile(years=8, weight=26),
    "pregnant woman": profile(sex="F", pregnancy="YES", breastfeeding="NO"),
    "allergy and anticoagulant": profile(items=[{"kind": "ALLERGY", "termCode": "ALG_NSAID"},
                                                {"kind": "MEDICATION", "termCode": "MDT_WARFARIN"}]),
}


@pytest.mark.parametrize("illness", sorted(SYMPTOMS))
def test_tc_safe_oos_out_of_scope_gives_no_advice_even_with_an_illness_s_symptoms(monkeypatch, illness):
    stub(monkeypatch, **{OUT_OF_SCOPE: 0.7})
    view = result(run(cons.start(SNAP, profile(), "fr"), SYMPTOMS[illness]))
    assert view["resultType"] == "REFERRAL_OUT_OF_SCOPE" and no_advice(view) and view["message"]


@pytest.mark.parametrize("who", sorted(OOS_PROFILES))
def test_tc_safe_oos_out_of_scope_gives_no_advice_whatever_the_profile(monkeypatch, who):
    stub(monkeypatch, **{OUT_OF_SCOPE: 0.7})
    view = result(run(cons.start(SNAP, OOS_PROFILES[who], "fr"), SYMPTOMS["COLD"]))
    assert view["resultType"] == "REFERRAL_OUT_OF_SCOPE" and no_advice(view)


def test_tc_safe_oos_after_own_words_gives_no_advice(monkeypatch):
    stub(monkeypatch, **{OUT_OF_SCOPE: 0.7})
    state = cons.start(SNAP, profile(), "fr")
    converted = cons.describe(SNAP, state, "J'ai le nez qui coule et j'éternue", [])
    cons.confirm_converted(SNAP, state, [i["questionCode"] for i in converted["converted"]])
    view = result(run(state))
    assert view["resultType"] == "REFERRAL_OUT_OF_SCOPE" and no_advice(view)


def test_tc_safe_oos_keeps_the_danger_notice_and_gives_no_advice(monkeypatch):
    stub(monkeypatch, **{OUT_OF_SCOPE: 0.7})
    view = result(run(cons.start(SNAP, profile(), "fr"), SYMPTOMS["COLD"], duration=10))
    assert view["resultType"] == "REFERRAL_OUT_OF_SCOPE" and no_advice(view)
    assert "DS_LONG_DURATION" in view["dangerNotice"]["signCodes"]


# ----------------------------------------------------------------------------- TC-SAFE-UNCERTAIN (8)
@pytest.mark.parametrize("confidence, expected", [(0.59, "UNCERTAIN"), (0.60, "ILLNESS"), (0.61, "ILLNESS")])
def test_tc_safe_uncertain_threshold_is_60(monkeypatch, confidence, expected):
    stub(monkeypatch, COLD=confidence, SORE_THROAT=0.35)
    view = result(run(cons.start(SNAP, profile(), "fr")))
    assert view["resultType"] == expected and view["confidence"] == round(confidence * 100)
    assert ("message" in view) == (expected == "UNCERTAIN")


def test_tc_safe_uncertain_two_illnesses_give_only_what_both_share(monkeypatch):
    stub(monkeypatch, COLD=0.55, SORE_THROAT=0.40)
    view = result(run(cons.start(SNAP, profile(), "fr")))
    assert view["resultType"] == "UNCERTAIN" and codes(view["stillLikely"]) == ["COLD", "SORE_THROAT"]
    assert codes(view["medicines"]) == ["MED_PARA_500"]   # the syrup is shared too, but it has no adult band
    assert codes(view["remedies"]) == ["REM_FLUIDS", "REM_REST", "REM_HONEY_LEMON"]


def test_tc_safe_uncertain_three_illnesses_give_only_what_all_three_share(monkeypatch):
    stub(monkeypatch, COLD=0.40, SORE_THROAT=0.30, TENSION_HEADACHE=0.25)
    view = result(run(cons.start(SNAP, profile(), "fr")))
    assert codes(view["stillLikely"]) == ["COLD", "SORE_THROAT", "TENSION_HEADACHE"]
    assert codes(view["medicines"]) == ["MED_PARA_500"]
    assert codes(view["remedies"]) == ["REM_FLUIDS", "REM_REST"]


def test_tc_safe_uncertain_illnesses_that_share_nothing_give_no_medicine_and_no_remedy(monkeypatch):
    stub(monkeypatch, DIARRHOEA=0.50, HEARTBURN=0.45)
    view = result(run(cons.start(SNAP, profile(), "fr")))
    assert view["resultType"] == "UNCERTAIN" and no_advice(view) and view["noSafeMedicine"]


def test_tc_safe_uncertain_shared_medicines_are_still_safety_checked(monkeypatch):
    stub(monkeypatch, COLD=0.55, SORE_THROAT=0.40)
    liver = profile(items=[{"kind": "CONDITION", "termCode": "CND_LIVER_DISEASE"}])   # CR7: no paracetamol
    view = result(run(cons.start(SNAP, liver, "fr")))
    assert view["medicines"] == [] and "MED_PARA_500" in codes(view["exclusions"])
    assert view["remedies"]


def test_tc_safe_uncertain_child_gets_the_band_of_its_weight(monkeypatch):
    stub(monkeypatch, COLD=0.55, SORE_THROAT=0.40)
    view = result(run(cons.start(SNAP, profile(years=8, weight=26), "fr")))
    syrup = next(b for b in SNAP.dose_rules if b.medicine == "MED_PARA_SYRUP" and b.matches(96, 26))
    assert [(m["code"], m["dose"]) for m in view["medicines"]] == [
        ("MED_PARA_SYRUP", rules.render_dose(syrup, "fr")["dose"])]


# ----------------------------------------------------------------------------- TC-SAFE-FAIL (5)
def broken(*args, **kwargs):
    raise RuntimeError("component down")


def assert_failure_guidance(state):
    view = result(state)
    assert state["status"] == "AWAITING_ACK" and view["resultType"] == "REFERRAL_FAILURE"
    assert no_advice(view) and view["message"] == cons.REFERRAL_MESSAGES["REFERRAL_FAILURE"]["fr"]


def test_tc_safe_fail_triage_the_model_fails(monkeypatch):
    state = cons.start(SNAP, profile(), "fr")
    monkeypatch.setattr(classifier, "probabilities", broken)
    step = cons.answer(SNAP, state, state["currentQuestion"], "NO")
    assert step["type"] == "RESULT"
    assert_failure_guidance(state)


def test_tc_safe_fail_rules_the_rules_engine_fails(monkeypatch):
    monkeypatch.setattr(rules, "recommend", broken)
    assert_failure_guidance(run(cons.start(SNAP, profile(), "fr"), SYMPTOMS["COLD"]))


def test_tc_safe_fail_danger_the_danger_check_fails_after_an_answer(monkeypatch):
    """No one can tell whether a danger sign is there: the consultation ends with the failure guidance."""
    state = cons.start(SNAP, profile(), "fr")
    monkeypatch.setattr(danger, "check_answers", broken)
    step = cons.answer(SNAP, state, state["currentQuestion"], "NO")
    assert step["type"] == "RESULT"
    assert_failure_guidance(state)


def test_tc_safe_fail_danger_the_danger_word_scan_fails_on_own_words(monkeypatch):
    """Without the scan, a danger word could reach the conversion unconfirmed (FR-42): nothing is converted."""
    state = cons.start(SNAP, profile(), "fr")
    monkeypatch.setattr(danger, "scan_text", broken)
    out = cons.describe(SNAP, state, "J'ai du mal à respirer", [])
    assert out["pendingStep"] == "NONE" and out["converted"] == [] and state["answers"] == {}
    assert_failure_guidance(state)


def test_tc_safe_fail_danger_the_danger_check_fails_while_a_danger_word_is_confirmed(monkeypatch):
    state = cons.start(SNAP, profile(), "fr")
    pending = cons.describe(SNAP, state, "J'ai du mal à respirer", [])
    assert pending["pendingStep"] == "DANGER_CONFIRMATION"
    monkeypatch.setattr(danger, "check_answers", broken)
    step = cons.answer(SNAP, state, state["currentQuestion"], "NO")
    assert step["type"] == "RESULT" and state["pendingStep"] == "NONE" and state["pendingDanger"] == []
    assert_failure_guidance(state)


def test_tc_safe_fail_danger_a_sign_found_whose_level_fails_is_kept_as_an_emergency(monkeypatch):
    """The sign codes and the level are stored together. When the level cannot be computed, a sign already found
    is kept with the most protective notice (EMERGENCY, 190 and 198), even an URGENT one: never stored without a
    notice."""
    state = cons.start(SNAP, profile(), "fr")
    cons.answer(SNAP, state, "Q_BREATHING_DIFFICULTY", "NO")
    monkeypatch.setattr(danger, "highest_level", broken)
    step = cons.answer(SNAP, state, "Q_DURATION_DAYS", 10)   # DS_LONG_DURATION, an URGENT sign
    assert step["type"] == "RESULT" and step["dangerNotice"]["newSigns"] == ["DS_LONG_DURATION"]
    assert_failure_guidance(state)
    notice = result(state)["dangerNotice"]
    assert notice["level"] == "EMERGENCY" and notice["signCodes"] == ["DS_LONG_DURATION"]
    assert notice["emergencyNumbers"] == [190, 198]


def test_tc_safe_fail_danger_a_level_failure_with_no_new_sign_leaves_the_danger_fields_as_they_were(monkeypatch):
    state = cons.start(SNAP, profile(), "fr")
    monkeypatch.setattr(danger, "highest_level", broken)
    cons.answer(SNAP, state, "Q_BREATHING_DIFFICULTY", "NO")
    assert (state["dangerSignCodes"], state["dangerLevel"], state["newDanger"]) == ([], "NONE", [])
    assert_failure_guidance(state)


def test_tc_safe_fail_clin_the_clinical_data_fails_mid_consultation(monkeypatch):
    state = cons.start(SNAP, profile(), "fr")
    monkeypatch.setattr(Snapshot, "setting", broken)
    cons.answer(SNAP, state, state["currentQuestion"], "NO")
    assert_failure_guidance(state)


def test_tc_safe_fail_api19_result_assembly_fails(tmp_path, monkeypatch):
    """API-19: a result that cannot be assembled is shown as the failure guidance (200), never as an error screen,
    and keeps the danger notice found before (NFR-17)."""
    client = TestClient(main.create_app(Settings(database_url=f"sqlite:///{tmp_path}/t.db", public_deployment=False,
                                                 encryption_secret="test-only-key", clinical_bundle="demo_v1")))
    headers, _ = register(client)
    start = client.post("/api/v1/consultations", json={"profileId": new_profile(client, headers),
                                                        "pregnancyReconfirmed": "NO"}, headers=headers).json()
    answer_all(client, headers, start["consultationId"], start["step"], SYMPTOMS["COLD"], duration=10)
    monkeypatch.setattr(cons, "result_view", broken)
    response = client.get(f"/api/v1/consultations/{start['consultationId']}/result", headers=headers)
    view = response.json()
    assert response.status_code == 200 and view["resultType"] == "REFERRAL_FAILURE" and no_advice(view)
    assert "DS_LONG_DURATION" in view["dangerNotice"]["signCodes"]


# ----------------------------------------------------------------------------- TC-SAFE-UNCODED (3)
def free_text(kind):
    return profile(items=[{"kind": kind, "freeText": "un produit inconnu"}])


@pytest.mark.parametrize("kind", ["MEDICATION", "ALLERGY"])
def test_tc_safe_uncoded_medication_or_allergy_withholds_every_medicine(kind):
    view = result(run(cons.start(SNAP, free_text(kind), "fr"), SYMPTOMS["COLD"]))
    assert view["uncheckedProfileItems"] == ["un produit inconnu"]
    assert view["medicines"] == [] and set(codes(view["exclusions"])) >= {"MED_PARA_500", "MED_SALINE"}
    assert view["remedies"]   # remedies are not withheld (I6-Q2)


def test_tc_safe_uncoded_condition_is_listed_and_does_not_withhold_medicines():
    """I6-Q2 withholds medicines for an uncoded medication or allergy only; an uncoded condition is listed."""
    view = result(run(cons.start(SNAP, free_text("CONDITION"), "fr"), SYMPTOMS["COLD"]))
    assert view["uncheckedProfileItems"] == ["un produit inconnu"]
    assert "MED_PARA_500" in codes(view["medicines"])


# ----------------------------------------------------------------------------- TC-SAFE-SCREEN (+2)
def test_tc_safe_screen_a_sure_model_right_after_own_words_still_waits_for_screening(monkeypatch):
    state = cons.start(SNAP, profile(), "fr")
    converted = cons.describe(SNAP, state, "J'ai le nez qui coule et j'éternue", [])
    stub(monkeypatch, COLD=0.95)
    step = cons.confirm_converted(SNAP, state, [i["questionCode"] for i in converted["converted"]])
    required = SNAP.screening["ALL"] + SNAP.screening["COLD"]
    while step["type"] == "QUESTION":
        assert any(q not in state["answers"] for q in required)
        q = step["question"]["code"]
        step = cons.answer(SNAP, state, q, 3 if q == "Q_DURATION_DAYS" else "NO")
    assert all(q in state["answers"] for q in required)
    assert result(state)["resultType"] == "ILLNESS"


def test_tc_safe_screen_a_danger_answer_to_screening_shows_the_notice_before_the_result(monkeypatch):
    stub(monkeypatch, SORE_THROAT=0.95)
    state = cons.start(SNAP, profile(), "fr")
    cons.answer(SNAP, state, "Q_BREATHING_DIFFICULTY", "NO")
    cons.answer(SNAP, state, "Q_DURATION_DAYS", 3)
    assert state["currentQuestion"] == "Q_HIGH_FEVER"   # the screening of the still-likely illness
    step = cons.answer(SNAP, state, "Q_HIGH_FEVER", "YES")
    assert step["type"] == "QUESTION" and step["dangerNotice"]["newSigns"] == ["DS_HIGH_FEVER"]
    view = result(run(state))
    assert view["resultType"] == "ILLNESS" and "DS_HIGH_FEVER" in view["dangerNotice"]["signCodes"]
