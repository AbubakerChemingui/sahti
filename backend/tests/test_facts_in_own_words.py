"""I11-Q10: illnesses, allergies and medicines written in the description of the symptoms count for the result."""
import pytest

from app import clinical, terms
from app.engine import consultation as cons
from app.engine.safety_suite import _profile

SNAP = clinical.load_bundle()


def named(text):
    symptoms = {terms.normalise(k) for _q, _l, k in SNAP.keywords}
    return [code for _kind, code in terms.mentioned(SNAP.names, text, symptoms)]


@pytest.mark.parametrize("text, codes", [
    ("je suis diabétique et j'ai mal à la gorge", ["CND_DIABETES"]), ("عندي السكري وألم في الحلق", ["CND_DIABETES"]),
    ("je suis allergique à l'amoxicilline", ["ALG_PENICILLIN"]), ("allergique aux œufs", ["ALG_EGG"]),
    ("j'ai pris du doliprane ce matin", ["MDT_PARACETAMOL"]),
    ("je prends de la metformine pour mon diabète", ["MDT_METFORMINE", "CND_DIABETES"])])
def test_a_name_inside_a_sentence_is_recognised(text, codes):
    assert named(text) == codes


@pytest.mark.parametrize("text", [
    "je ne suis pas diabétique", "pas d'allergie, pas de diabète", "j'ai mangé du poisson hier", "أنا لست مريضا",
    "عندي قرحة صغيرة في الفم", "ألم في القلب", "ضغط على صدري", "عندي إمساك منذ أربعة أيام", "J'ai mal à la gorge depuis 2 jours",
    "je tousse et j'ai le nez bouché", "عندي وجيعة في القرجومة وسخانة من البارح"])
def test_nothing_is_read_from_a_no_a_meal_a_symptom_or_an_everyday_word(text):
    assert named(text) == []


def result(text, items=()):
    state = cons.start(SNAP, _profile(items=list(items)), "fr")
    reply = cons.describe(SNAP, state, text, [])
    if state["pendingStep"] == "CONVERTED_CONFIRMATION":
        cons.confirm_converted(SNAP, state, [i["questionCode"] for i in reply["converted"]])
    while state["status"] == "IN_PROGRESS":
        code = state["currentQuestion"]
        cons.answer(SNAP, state, code, 2 if code == "Q_DURATION_DAYS" else "NO")
    return state, cons.result_view(SNAP, state)


THROAT = "j'ai mal à la gorge quand j'avale"


def test_what_is_written_withholds_the_medicines_that_the_profile_would_withhold():
    _state, plain = result(THROAT)
    assert "MED_IBU_200" in [m["code"] for m in plain["medicines"]] and plain["mentioned"] == []
    state, view = result(THROAT + ", je suis diabétique")
    _state, same = result(THROAT, [{"kind": "CONDITION", "termCode": "CND_DIABETES"}])
    assert view["mentioned"] == ["Diabète"] and same["mentioned"] == []
    assert view["medicines"] == same["medicines"] and view["exclusions"] == same["exclusions"] and view["remedies"] == same["remedies"]
    assert "MED_IBU_200" not in [m["code"] for m in view["medicines"]]
    assert state["profile"]["items"] == []   # the profile itself is never changed


def test_a_medicine_already_taken_is_not_offered_again():
    _state, view = result(THROAT + ", j'ai pris du doliprane ce matin")
    assert "MED_PARA_500" not in [m["code"] for m in view["medicines"]] and view["mentioned"] == ["Paracétamol"]


def test_what_the_profile_already_says_is_not_repeated():
    _state, view = result(THROAT + ", je suis diabétique", [{"kind": "CONDITION", "termCode": "CND_DIABETES"}])
    assert view["mentioned"] == []


def test_an_unchecked_allergy_in_the_text_withholds_every_medicine():
    _state, view = result(THROAT + ", je suis allergique aux arachides")
    assert view["medicines"] == [] and view["uncheckedProfileItems"]


@pytest.mark.parametrize("text, codes", [
    ("عندي السكري والربو", ["CND_DIABETES", "CND_ASTHMA"]), ("مصاب بالسكري والربو", ["CND_DIABETES", "CND_ASTHMA"]),
    ("عندي حساسية من البنسلين والفراولة", ["ALG_PENICILLIN", "ALG_STRAWBERRY"]), ("عندي حساسية للبنسلين", ["ALG_PENICILLIN"]),
    ("أتناول الميتفورمين والدوليبران", ["MDT_METFORMINE", "MDT_PARACETAMOL"])])
def test_an_arabic_name_joined_to_the_small_word_before_it_is_recognised(text, codes):
    assert named(text) == codes


@pytest.mark.parametrize("text, codes", [
    ("je suis allergique à la pénicilline et asthmatique", ["ALG_PENICILLIN", "CND_ASTHMA"]),
    ("عندي حساسية من البنسلين والربو", ["ALG_PENICILLIN", "CND_ASTHMA"]),
    ("allergique à la pénicilline et je prends de la metformine", ["ALG_PENICILLIN", "MDT_METFORMINE"]),
    ("عندي حساسية من البنسلين وآخذ الميتفورمين", ["ALG_PENICILLIN", "MDT_METFORMINE"]),
    ("je fais une allergie quand je prends de l'amoxicilline", ["ALG_PENICILLIN"]),
    ("allergique aux fraises, à la pénicilline et au lait", ["ALG_STRAWBERRY", "ALG_PENICILLIN", "ALG_MILK"]),
    ("Allergies : pénicilline, fraises. Traitement : metformine", ["ALG_PENICILLIN", "ALG_STRAWBERRY", "MDT_METFORMINE"]),
    ("allergique aux fraises. J'ai mangé du poisson", ["ALG_STRAWBERRY"])])
def test_what_follows_an_allergy_is_not_lost(text, codes):
    assert named(text) == codes


@pytest.mark.parametrize("text, codes", [
    ("عندي السكري وليس الربو", ["CND_DIABETES"]), ("لا أعاني من الربو", []), ("لا آخذ الميتفورمين", []),
    ("ليس عندي السكري والربو", []), ("ما عندي لا سكري ولا ربو", []), ("لا أستطيع النوم عندي الربو", ["CND_ASTHMA"])])
def test_an_arabic_no_leaves_the_name_out(text, codes):
    assert named(text) == codes


def test_asthma_written_after_an_allergy_withholds_ibuprofen():
    _state, view = result(THROAT + ", je suis allergique à la pénicilline et asthmatique")
    assert "MED_IBU_200" not in [m["code"] for m in view["medicines"]]


@pytest.mark.parametrize("text, codes", [
    ("je prends 2 dolipranes par jour", ["MDT_PARACETAMOL"]), ("j'ai un ulcère à l'estomac", ["CND_GASTRIC_ULCER"]),
    ("عندي قرحة في المعدة", ["CND_GASTRIC_ULCER"]), ("je suis malade du cœur", ["CND_CARDIOMYOPATHY"]), ("مريض بالقلب", ["CND_CARDIOMYOPATHY"]),
    ("je prends des anti-inflammatoires", ["MDT_ANTI_INFLAMMATORY"]), ("je suis sous antidépresseurs", ["MDT_ANTIDEPRESSANT"]),
    ("je prends un diurétique", ["MDT_DIURETIC"]), ("je prends un médicament pour la tension", ["MDT_BLOOD_PRESSURE"]),
    ("آخذ دواء للضغط", ["MDT_BLOOD_PRESSURE"]), ("je prends des antibiotiques", ["MDT_ANTIBIOTIC"])])
def test_the_everyday_name_of_an_illness_or_of_a_group_of_medicines_is_recognised(text, codes):
    assert named(text) == codes


@pytest.mark.parametrize("text, codes", [
    ("aucune allergie sauf la pénicilline", ["ALG_PENICILLIN"]), ("aucune allergie sauf pénicilline", ["ALG_PENICILLIN"]),
    ("ما عندي حساسية إلا البنسلين", ["ALG_PENICILLIN"]), ("pas d'allergie, pas de diabète", []),
    ("je ne suis pas allergique à la pénicilline mais aux œufs", ["ALG_EGG"]), ("pas allergique à la pénicilline", []),
    ("je ne suis pas allergique, je suis asthmatique", ["CND_ASTHMA"])])
def test_an_exception_to_a_no_counts(text, codes):
    assert named(text) == codes


def test_a_patient_on_anti_inflammatories_is_not_offered_ibuprofen():
    _state, view = result(THROAT + ", je prends des anti-inflammatoires")
    assert "MED_IBU_200" not in [m["code"] for m in view["medicines"]]
