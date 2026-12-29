"""How many questions, and which result, for ordinary patients (FR-16, FR-43, FR-47, I11-Q7). The probabilities are DRAFT
estimates: these tests fix what they must give for simple cases, not that they are medically validated."""
import pytest

from app import clinical
from app.engine import consultation as cons
from app.engine.safety_suite import _profile

SNAP = clinical.load_bundle()
NOSE, BELLY, SKIN = "Q_AREA_NOSE_THROAT", "Q_AREA_BELLY", "Q_AREA_SKIN"


def visit(*yes, sex="M", days=2):
    """A patient who says yes to these questions and no to all others: (state, questions asked)."""
    state, asked = cons.start(SNAP, _profile(sex=sex), "fr"), []
    while state["status"] == "IN_PROGRESS":
        code = state["currentQuestion"]
        asked.append(code)
        number = SNAP.questions[code].answer_type == "NUMBER"
        cons.answer(SNAP, state, code, days if number else ("YES" if code in yes else "NO"))
    return state, asked


@pytest.mark.parametrize("illness, yes", [
    ("COLD", [NOSE, "Q_RUNNY_NOSE"]), ("SORE_THROAT", [NOSE, "Q_SORE_THROAT"]), ("COUGH", [NOSE, "Q_COUGH"]),
    ("SINUSITIS", [NOSE, "Q_FACE_PRESSURE"]), ("TENSION_HEADACHE", ["Q_HEADACHE"]), ("DIARRHOEA", [BELLY, "Q_LOOSE_STOOLS"]),
    ("HEARTBURN", [BELLY, "Q_BURNING_AFTER_MEALS"]), ("CONSTIPATION", [BELLY, "Q_HARD_STOOLS"]), ("MUSCLE_PAIN", ["Q_LOCAL_PAIN"]),
    ("ALLERGIC_EYES", ["Q_ITCHY_EYES", "Q_RED_WATERY_EYES"]), ("MOTION_SICKNESS", ["Q_NAUSEA", "Q_DURING_TRAVEL"]), ("MOUTH_ULCER", ["Q_MOUTH_SORE"]),
    ("INSECT_BITE", [SKIN, "Q_INSECT"]), ("SUNBURN", [SKIN, "Q_SUN_OR_HEAT", "Q_RED_HOT_SKIN"]), ("SKIN_FUNGUS", [SKIN, "Q_TOE_ITCH"]),
    ("ACNE", [SKIN, "Q_PIMPLES"]), ("DANDRUFF", [SKIN, "Q_FLAKES"])])
def test_i11q7_the_main_symptom_alone_is_enough(illness, yes):
    """Before, a runny nose or a sore throat with nothing else took over 20 questions, to end with "see a doctor".
    An eye allergy needs both of its usual signs: eyes that itch without being red are sent to a doctor (I11-Q14)."""
    state, asked = visit(*yes)
    assert state["result"]["resultType"] in ("ILLNESS", "UNCERTAIN") and illness in state["result"]["group"]
    assert len(asked) <= 26


@pytest.mark.parametrize("yes", [[], ["Q_FEVER"], ["Q_STRONG_FATIGUE"], ["Q_DIZZY"], ["Q_NAUSEA"], ["Q_BODY_ACHES", "Q_STRONG_FATIGUE"],
                                 [SKIN], [BELLY], [NOSE], [SKIN, "Q_RED_HOT_SKIN"]])
def test_i11q7_someone_outside_the_list_is_told_so_sooner(yes):
    """Before: 47 to 53 questions."""
    state, asked = visit(*yes)
    assert state["result"]["resultType"] == "REFERRAL_OUT_OF_SCOPE" and len(asked) <= 30
    assert {"Q_BREATHING_DIFFICULTY", "Q_CHEST_PAIN_EFFORT", "Q_CONFUSED", "Q_HIVES_FAINT", "Q_SEVERE_BELLY_PAIN"} <= set(asked)


def test_i11q7_chest_pain_outside_the_list_is_an_emergency_not_only_a_referral():
    state, _asked = visit("Q_CHEST_PAIN_EFFORT")
    assert state["result"]["resultType"] == "REFERRAL_DANGER"


@pytest.mark.parametrize("wrong, yes", [
    ("MOTION_SICKNESS", ["Q_NAUSEA", "Q_DIZZY"]), ("MOTION_SICKNESS", ["Q_HEADACHE", "Q_NAUSEA", "Q_DIZZY"]),
    ("TENSION_HEADACHE", ["Q_FEVER", "Q_HEADACHE"]), ("TENSION_HEADACHE", ["Q_HEADACHE", "Q_NAUSEA", "Q_DIZZY"]),
    ("MUSCLE_PAIN", ["Q_FEVER", "Q_LOCAL_PAIN"])])
def test_i11q7_an_illness_is_not_named_when_a_sign_contradicts_it(wrong, yes):
    """No motion sickness without a journey, no tension headache with a fever."""
    state, _asked = visit(*yes)
    assert wrong not in state["result"]["group"]


@pytest.mark.parametrize("illness, yes, sex", [
    ("CONSTIPATION", [BELLY, "Q_HARD_STOOLS", "Q_FEWER_STOOLS"], "M"), ("MUSCLE_PAIN", ["Q_LOCAL_PAIN", "Q_PAIN_ON_MOVING"], "M"),
    ("PERIOD_PAIN", [BELLY, "Q_PERIOD_CRAMPS", "Q_STOMACH_CRAMPS"], "F"), ("MOUTH_ULCER", ["Q_MOUTH_SORE", "Q_MOUTH_FOOD_PAIN"], "M"),
    ("INSECT_BITE", [SKIN, "Q_INSECT", "Q_ITCHY_BUMP"], "M")])
def test_fr43_a_fever_with_these_illnesses_sends_to_the_doctor(illness, yes, sex):
    """The fever was not even asked: constipation, cramps and a fever ended as an ordinary constipation."""
    calm, asked = visit(*yes, sex=sex)
    assert calm["result"]["group"] == [illness] and "Q_FEVER" in asked
    assert "prescriptionMessage" not in cons.result_view(SNAP, calm)
    hot, _asked = visit(*yes, "Q_FEVER", sex=sex)
    view = cons.result_view(SNAP, hot)
    assert view["resultType"] == "REFERRAL_OUT_OF_SCOPE" or view["prescriptionMessage"]


def test_i11q7_a_version_without_the_new_rows_behaves_as_before():
    old = clinical.load_bundle("demo_v1")
    assert "outOfScopeStop" not in old.settings and clinical.OUT_OF_SCOPE not in old.screening


def test_fr47_screening_for_an_unknown_illness_is_still_refused():
    files = clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v2")
    files["screening_questions.csv"] += b"NOPE,Q_CONFUSED,1\n"
    with pytest.raises(clinical.BundleError):
        clinical.load_files(files, "t")


# ------------------------------------------------------------------ I11-Q8: two problems at once
@pytest.mark.parametrize("yes", [[NOSE, "Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"], [NOSE, "Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH"]])
def test_i11q8_nothing_is_added_when_the_result_explains_everything(yes):
    state, _asked = visit(*yes)
    assert cons.result_view(SNAP, state)["unexplained"] == []


def test_i11q8_a_second_problem_written_in_the_text_is_named():
    state = cons.start(SNAP, _profile(), "fr")
    reply = cons.describe(SNAP, state, "j'ai mal à la gorge quand j'avale et de la diarrhée", [])
    cons.confirm_converted(SNAP, state, [i["questionCode"] for i in reply["converted"]])
    while state["status"] == "IN_PROGRESS":
        code = state["currentQuestion"]
        cons.answer(SNAP, state, code, 2 if code == "Q_DURATION_DAYS" else ("YES" if code == NOSE else "NO"))
    view = cons.result_view(SNAP, state)
    assert state["result"]["group"] == ["SORE_THROAT"] and view["unexplained"] == ["Selles liquides"]


# ------------------------------------------------------------------ I11-Q9: an answer settles what follows from it
def test_i11q9_the_place_is_not_asked_after_a_symptom_that_says_it():
    state = cons.start(SNAP, _profile(), "fr")
    reply = cons.describe(SNAP, state, "j'ai mal à la gorge", [])
    cons.confirm_converted(SNAP, state, [i["questionCode"] for i in reply["converted"]])
    asked = []
    while state["status"] == "IN_PROGRESS":
        asked.append(state["currentQuestion"])
        cons.answer(SNAP, state, asked[-1], 2 if asked[-1] == "Q_DURATION_DAYS" else "NO")
    assert NOSE not in asked and state["result"]["group"] == ["SORE_THROAT"]
    assert NOSE not in state["answers"]   # the history shows only what the user said


@pytest.mark.parametrize("yes", [["Q_HEADACHE"], [NOSE, "Q_SORE_THROAT"], ["Q_MOUTH_SORE"], [SKIN, "Q_INSECT"], []])
def test_i11q9_no_question_about_something_the_user_does_not_have(yes):
    """« Votre fièvre dépasse-t-elle 39 °C ? » was asked right after « Avez-vous de la fièvre ? Non »."""
    state, asked = visit(*yes)
    for question in SNAP.questions.values():
        if question.only_if in asked and question.only_if not in yes:
            assert question.code not in asked[asked.index(question.only_if):], question.code


def test_i11q9_a_high_fever_counts_as_a_fever_for_the_doctor_message():
    state = cons.start(SNAP, _profile(), "fr")
    state["answers"] = {"Q_HIGH_FEVER": "YES", "Q_MOUTH_SORE": "YES"}
    assert cons._known_answers(SNAP, state)["Q_FEVER"] == "YES"
    state["answers"]["Q_FEVER"] = "NO"   # what the user said always wins
    assert cons._known_answers(SNAP, state)["Q_FEVER"] == "NO"


def test_i11q9_a_danger_question_that_can_be_fatal_is_never_skipped():
    fatal = {d.question for d in SNAP.danger_signs if d.stops}
    assert [q.code for q in SNAP.questions.values() if q.only_if and q.code in fatal] == []


@pytest.mark.parametrize("cell", ["Q_NOPE", "Q_DURATION_DAYS"])
def test_i11q9_a_link_to_something_else_than_a_yes_no_question_is_refused(cell):
    files = clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v2")
    table = files["questions.csv"].replace(b"\r\n", b"\n")   # a copy made by Git for Windows
    files["questions.csv"] = table.replace(b"Q_AREA_NOSE_THROAT,\n", cell.encode() + b",\n", 1)
    assert files["questions.csv"] != table
    with pytest.raises(clinical.BundleError):
        clinical.load_files(files, "t")

