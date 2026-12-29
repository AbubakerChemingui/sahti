"""The 20 illnesses of RE §1.1 as DRAFT data (`demo_v2`), and the engine rules that a longer list needs (I9-Q1 – I9-Q3)."""
import random
from dataclasses import replace

import pytest

from app import clinical
from app.clinical import OUT_OF_SCOPE, load_bundle
from app.engine import classifier, consultation, danger, reader, rules, safety_suite
from tests.test_safety_engine import born

SNAP = load_bundle("demo_v2")
V1 = load_bundle("demo_v1")
NEW = [i for i in SNAP.illnesses if i not in V1.illnesses]


def profile(sex="M", birth="1990-01-01", weight=70.0):
    return {"dateOfBirth": birth, "sex": sex, "weightKg": weight, "weightUncertain": False, "smoking": "NEVER",
            "alcohol": "NONE", "pregnancy": "NO", "breastfeeding": "NO", "items": []}


def run(yes, prof=None, answer=None):
    """A whole consultation: YES to the questions in `yes`, 3 days, NO to the rest. Returns (state, questions asked)."""
    state = consultation.start(SNAP, prof or profile(), "fr")
    asked = []
    while state["status"] == "IN_PROGRESS":
        q = state["currentQuestion"]
        asked.append(q)
        value = answer(q) if answer else ("YES" if q in yes else "NO")
        consultation.answer(SNAP, state, q, 3 if q == "Q_DURATION_DAYS" else value)
    return state, asked


# ------------------------------------------------------------------ the data
def test_the_twenty_illnesses_are_covered_and_still_draft():
    assert len(SNAP.illnesses) == 20 and len(NEW) == 15
    assert SNAP.review_status == "DRAFT"       # NFR-23: only a pharmacist's review changes this
    assert clinical.DEFAULT_BUNDLE == "demo_v2"


def test_every_generated_safety_case_passes_and_nothing_is_uncovered():
    report = safety_suite.run(SNAP)
    assert safety_suite.coverage(SNAP) == [] and report["failed"] == [] and report["total"] > 500


def test_no_medicine_or_dose_was_added():
    """The new illnesses only reuse the medicines and doses that were already there. One number changed on purpose:
    ibuprofen is spaced by 6 hours, as in its leaflet, not 8 (I11-Q12)."""
    old, new = (clinical.bundle_files(clinical.BUNDLE_DIR / v) for v in ("demo_v1", "demo_v2"))
    assert old["medicines.csv"] == new["medicines.csv"]
    ibuprofen = [replace(b, min_hours_between=6) if b.medicine == "MED_IBU_200" else b for b in V1.dose_rules]
    assert list(SNAP.dose_rules) == ibuprofen != list(V1.dose_rules)


def test_no_contraindication_was_removed():
    """Rules were added for the longer lists (I11-Q2); every earlier one still applies."""
    old = clinical.load_bundle("demo_v1").contraindications
    assert SNAP.contraindications[:len(old)] == old and len(SNAP.contraindications) > len(old)


@pytest.mark.parametrize("illness", ["COLD", "FLU", "SINUSITIS"])
def test_ibuprofen_is_not_offered_where_the_source_advises_against_it(illness):
    assert "MED_IBU_200" not in SNAP.illness_medicines.get(illness, [])


@pytest.mark.parametrize("illness", NEW)
def test_every_new_illness_has_remedies_and_danger_questions(illness):
    assert len(SNAP.illness_remedies[illness]) >= 2 and SNAP.screening[illness]


# ------------------------------------------------------------------ typical cases reach their illness
CASES = {
    "FLU": {"Q_AREA_NOSE_THROAT", "Q_FEVER", "Q_COUGH", "Q_BODY_ACHES", "Q_STRONG_FATIGUE", "Q_HEADACHE"},
    "ALLERGIC_RHINITIS": {"Q_AREA_NOSE_THROAT", "Q_RUNNY_NOSE", "Q_SNEEZING", "Q_ITCHY_NOSE"},
    "COUGH": {"Q_AREA_NOSE_THROAT", "Q_COUGH"},
    "CONSTIPATION": {"Q_AREA_BELLY", "Q_HARD_STOOLS", "Q_FEWER_STOOLS"},
    "MUSCLE_PAIN": {"Q_LOCAL_PAIN", "Q_PAIN_ON_MOVING"},
    "SINUSITIS": {"Q_AREA_NOSE_THROAT", "Q_RUNNY_NOSE", "Q_FACE_PRESSURE", "Q_THICK_MUCUS", "Q_HEADACHE"},
    "ALLERGIC_EYES": {"Q_ITCHY_EYES", "Q_RED_WATERY_EYES"},
    "MOTION_SICKNESS": {"Q_NAUSEA", "Q_DURING_TRAVEL", "Q_DIZZY"},
    "MOUTH_ULCER": {"Q_MOUTH_SORE", "Q_MOUTH_FOOD_PAIN"},
    "INSECT_BITE": {"Q_AREA_SKIN", "Q_INSECT", "Q_ITCHY_BUMP"},
    "SUNBURN": {"Q_AREA_SKIN", "Q_SUN_OR_HEAT", "Q_RED_HOT_SKIN"},
    "SKIN_FUNGUS": {"Q_AREA_SKIN", "Q_TOE_ITCH"},
    "ACNE": {"Q_AREA_SKIN", "Q_PIMPLES"},
    "DANDRUFF": {"Q_AREA_SKIN", "Q_FLAKES", "Q_ITCHY_SCALP"},
}


@pytest.mark.parametrize("illness", CASES)
def test_a_typical_case_finds_the_illness(illness):
    state, asked = run(CASES[illness])
    assert state["result"]["group"][:1] == [illness]
    assert len(asked) <= 30
    assert set(SNAP.screening[illness]) <= set(asked)   # FR-47


def test_a_typical_case_of_period_pain():
    state, _ = run({"Q_AREA_BELLY", "Q_PERIOD_CRAMPS", "Q_STOMACH_CRAMPS"}, profile("F"))
    assert state["result"]["group"] == ["PERIOD_PAIN"]
    assert [m["code"] for m in state["result"]["recommendation"]["medicines"]]


def test_no_symptom_at_all_is_not_given_an_illness():
    assert run(set())[0]["result"]["resultType"] == "REFERRAL_OUT_OF_SCOPE"


def test_a_skin_problem_that_matches_nothing_is_not_named_by_elimination():
    assert run({"Q_AREA_SKIN"})[0]["result"]["resultType"] != "ILLNESS"


# ------------------------------------------------------------------ I9-Q2: the still-likely set
def test_still_likely_is_a_share_of_the_illnesses_not_of_out_of_scope():
    probs = {OUT_OF_SCOPE: 0.5, "A": 0.40, "B": 0.07, "C": 0.02, "D": 0.01}
    assert classifier.still_likely(probs, 0.90) == ["A", "B"]


def test_a_cold_is_not_asked_about_burns_or_bladder_control():
    for skipped in ({"Q_FEVER"}, {"Q_SNEEZING"}, {"Q_RUNNY_NOSE"}):
        _, asked = run({"Q_AREA_NOSE_THROAT", "Q_RUNNY_NOSE", "Q_SNEEZING", "Q_SORE_THROAT"} - skipped)
        assert not {"Q_LARGE_BURN", "Q_BLADDER", "Q_RED_SCALP", "Q_BLOCKED_BOWEL"} & set(asked)


# ------------------------------------------------------------------ I9-Q3: questions for the other sex
def test_a_man_is_never_asked_about_periods():
    for seed in range(60):
        rnd = random.Random(seed)
        state, asked = run(set(), answer=lambda q, rnd=rnd: rnd.choice(["YES", "NO", "UNSURE"]))
        assert "Q_PERIOD_CRAMPS" not in asked and "Q_PERIOD_CRAMPS" not in state["answers"]
        assert "PERIOD_PAIN" not in state["result"]["group"]


def test_fr46_a_girl_below_the_age_limit_is_asked_and_referred():
    """SRS FR-46: an age limit must not hide the illness, or the next one's medicines would be shown instead."""
    state, asked = run({"Q_AREA_BELLY", "Q_PERIOD_CRAMPS", "Q_STOMACH_CRAMPS"}, profile("F", born(10), 32.0))
    assert "Q_PERIOD_CRAMPS" in asked
    assert state["result"]["resultType"] == "REFERRAL_OUT_OF_SCOPE" and state["result"]["recommendation"] is None


def test_the_added_answer_is_never_a_reason_shown_to_the_user():
    state, _ = run({"Q_AREA_BELLY", "Q_LOOSE_STOOLS", "Q_STOMACH_CRAMPS"})
    assert "Q_PERIOD_CRAMPS" not in state["result"]["classification"]["reasons"]
    assert consultation.result_view(SNAP, state)["illness"]["code"] == "DIARRHOEA"


# ------------------------------------------------------------------ own words
@pytest.mark.parametrize("text, question", [
    ("Je suis constipé depuis 3 jours", "Q_HARD_STOOLS"), ("j'ai mal au dos", "Q_LOCAL_PAIN"),
    ("j'ai un aphte", "Q_MOUTH_SORE"), ("une guêpe m'a piqué", "Q_INSECT"), ("j'ai pris un coup de soleil", "Q_SUN_OR_HEAT"),
    ("j'ai des pellicules", "Q_FLAKES"), ("j'ai les yeux qui grattent", "Q_ITCHY_EYES"), ("عندي إمساك", "Q_HARD_STOOLS"),
    ("لدي قشرة في الشعر", "Q_FLAKES"), ("ظهري يؤلمني", "Q_LOCAL_PAIN")])
def test_own_words_are_read(text, question):
    assert {"questionCode": question, "value": "YES"} in reader.convert(SNAP, text)


@pytest.mark.parametrize("text, sign", [
    ("j'ai la langue gonflée depuis la piqûre", "DS_FACE_SWELLING"), ("je crache du sang", "DS_BLOOD_COUGH"),
    ("j'ai la vue trouble", "DS_VISION"), ("أبصق دم", "DS_BLOOD_COUGH")])
def test_danger_words_of_the_new_illnesses(text, sign):
    assert sign in danger.scan_text(SNAP, text)


def test_a_sunburn_is_not_read_as_heartburn():
    codes = {x["questionCode"] for x in reader.convert(SNAP, "j'ai une brûlure sur le bras")}
    assert "Q_BURNING_AFTER_MEALS" not in codes


# ------------------------------------------------------------------ medicines stay the rules engine's
@pytest.mark.parametrize("illness", ["ALLERGIC_RHINITIS", "COUGH", "CONSTIPATION", "ALLERGIC_EYES", "MOTION_SICKNESS",
                                     "INSECT_BITE", "SKIN_FUNGUS", "ACNE", "DANDRUFF"])
def test_an_illness_without_a_sourced_medicine_shows_remedies_and_no_medicine(illness):
    rec = rules.recommend(SNAP, [illness], profile(), 36 * 12, {}, "fr")
    assert rec["medicines"] == [] and rec["noSafeMedicine"] and rec["remedies"]
