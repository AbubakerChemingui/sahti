"""Four safety gaps found in the review of 2026-12-22, each as the user meets it. Written before the fixes (NFR-16)."""
import pytest

from app import clinical
from app.clinical import NO, YES
from app.engine import classifier, danger, rules
from app.engine import consultation as cons
from test_safety_engine import SNAP, profile

SORE_THROAT_WORDS = "J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas"   # the README's example
NSAID = "MED_IBU_200"


def recommend(prof, illness="SORE_THROAT", language="fr"):
    return rules.recommend(SNAP, [illness], prof, 360, {}, language)


def own_words(text):
    state = cons.start(SNAP, profile(), "fr")
    reply = cons.describe(SNAP, state, text, [])
    if state["pendingStep"] == "CONVERTED_CONFIRMATION":
        cons.confirm_converted(SNAP, state, [i["questionCode"] for i in reply["converted"]])
    return state


# 1 ------------------------------------------------------------------ US-07, FR-26: contraindications
@pytest.mark.parametrize("prof, rule", [
    (profile(items=[{"kind": "CONDITION", "termCode": "CND_HYPERTENSION"}]), "CR10"),
    (profile(breastfeeding="YES"), "CR11"),
    (profile(breastfeeding="NOT_SURE"), "CR11"),
], ids=["high blood pressure", "breastfeeding", "breastfeeding not sure"])
def test_us07_ibuprofen_is_withheld_and_paracetamol_stays(prof, rule):
    rec = recommend(prof)
    assert [e["reasonCode"] for e in rec["exclusions"] if e["code"] == NSAID] == [rule]
    assert "MED_PARA_500" in [m["code"] for m in rec["medicines"]]


# 2 ------------------------------------------------------------------ US-12, FR-43: "a prescription may be needed"
def finish(state, yes):
    asked = []
    step = cons.step_view(SNAP, state)
    while step["type"] == "QUESTION":
        code = step["question"]["code"]
        asked.append(code)
        step = cons.answer(SNAP, state, code, 2 if code == "Q_DURATION_DAYS" else (YES if code in yes else NO))
    return asked, cons.result_view(SNAP, state)


def test_fr43_the_readme_example_reaches_the_prescription_message():
    asked, view = finish(own_words(SORE_THROAT_WORDS), {"Q_PAIN_SWALLOWING"})
    assert "Q_PAIN_SWALLOWING" in asked
    assert view["illness"]["code"] == "SORE_THROAT" and view["prescriptionMessage"]


def test_fr43_buttons_only_reach_the_prescription_message():
    asked, view = finish(cons.start(SNAP, profile(), "fr"), {"Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"})
    assert {"Q_FEVER", "Q_PAIN_SWALLOWING", "Q_COUGH"} <= set(asked) and len(asked) == len(set(asked))
    assert view["prescriptionMessage"]


def test_fr43_a_pattern_that_can_no_longer_match_asks_nothing_more():
    answers = {"Q_SORE_THROAT": YES, "Q_PAIN_SWALLOWING": YES, "Q_FEVER": NO}
    assert classifier.missing_pattern_questions(SNAP, answers, classifier.probabilities(SNAP, answers)) == []


def test_fr43_only_the_patterns_of_the_illnesses_in_the_result_count():
    cold = {"Q_RUNNY_NOSE": YES, "Q_SNEEZING": YES, "Q_SORE_THROAT": NO}
    assert classifier.missing_pattern_questions(SNAP, cold, classifier.probabilities(SNAP, cold)) == []


def test_fr43_an_answer_taken_back_is_asked_again():
    state = own_words(SORE_THROAT_WORDS)
    while state["currentQuestion"] != "Q_PAIN_SWALLOWING":
        cons.answer(SNAP, state, state["currentQuestion"], NO)
    cons.undo(SNAP, state)
    asked, view = finish(state, {"Q_PAIN_SWALLOWING"})
    assert "Q_PAIN_SWALLOWING" in asked and view["prescriptionMessage"]


# 3 ------------------------------------------------------------------ FR-42: danger words
@pytest.mark.parametrize("text", [
    "J'ai une douleur à la poitrine quand je marche", "j'ai des douleurs a la poitrine", "douleur thoracique",
    "ma poitrine me fait mal", "j'ai la poitrine serrée", "ça serre dans la poitrine", "عندي وجع في الصدر",
    "صدري يؤلمني"])
def test_fr42_chest_pain_is_confirmed_before_anything_else(text):
    state = own_words(text)
    assert state["pendingStep"] == "DANGER_CONFIRMATION" and "DS_CHEST_PAIN" in danger.scan_text(SNAP, text)


@pytest.mark.parametrize("text", ["je respire mal", "j'ai une gêne pour respirer", "أتنفس بصعوبة"])
def test_fr42_breathing_words(text):
    assert "DS_BREATHING" in danger.scan_text(SNAP, text)


@pytest.mark.parametrize("text", [SORE_THROAT_WORDS, "J'ai le nez qui coule", "j'ai mal au ventre", "عندي حمى"])
def test_fr42_ordinary_words_raise_no_danger_question(text):
    assert danger.scan_text(SNAP, text) == []


# 4 ------------------------------------------------------------------ I8-Q1: a chronic illness typed by hand
@pytest.mark.parametrize("language", ["fr", "ar"])
def test_i8q1_an_unknown_illness_withholds_every_medicine_and_keeps_remedies(language):
    rec = recommend(profile(items=[{"kind": "CONDITION", "freeText": "insuffisance cardiaque"}]), language=language)
    assert rec["medicines"] == [] and rec["noSafeMedicine"] is True and rec["remedies"]
    assert {e["reasonCode"] for e in rec["exclusions"]} == {"UNCODED_ITEM"}
    assert rec["uncheckedProfileItems"] == ["insuffisance cardiaque"]


def test_a_coded_illness_without_a_rule_still_gets_its_medicines():
    prof = profile(items=[{"kind": "CONDITION", "termCode": "CND_ASTHMA"}])
    assert "MED_PARA_500" in [m["code"] for m in recommend(prof)["medicines"]]


def test_the_demo_bundle_stays_draft():
    assert clinical.load_bundle("demo_v1").review_status == "DRAFT"
