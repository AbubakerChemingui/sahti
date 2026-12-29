"""What the patient reads on a result: dose, moments, spacing, duration, follow-up, reasons, history.

On 2026-12-27 these texts were broken on purpose, one at a time, and no test noticed. Each test here fails when the
sentence it protects is wrong (FR-21, FR-25, FR-28, FR-29, FR-30, FR-36, FR-37).
"""
from dataclasses import replace
from datetime import date, timedelta

import pytest

from app import clinical, clock
from app.engine import classifier, danger, rules
from app.engine import consultation as cons
from tests.test_api import answer_all, client, new_profile, register  # noqa: F401 (client is a fixture)
from tests.test_safety_engine import profile

SNAP = clinical.load_bundle()
FEVER_AND_THROAT = {"Q_AREA_NOSE_THROAT", "Q_SORE_THROAT", "Q_PAIN_SWALLOWING", "Q_FEVER"}


def advice(language="fr", illness="SORE_THROAT", snap=SNAP, **changes):
    prof = profile(**changes)
    return rules.recommend(snap, [illness], prof, cons.age_in_months(prof["dateOfBirth"]), {}, language)


def medicine(code, **changes):
    return next(m for m in advice(**changes)["medicines"] if m["code"] == code)


# ------------------------------------------------------------------ dose and schedule (FR-28, FR-29)
@pytest.mark.parametrize("code, language, dose, schedule, limits", [
    ("MED_PARA_500", "fr", "2 comprimés", "3 fois par jour : matin, midi, soir — après le repas",
     "au moins 6 h entre deux prises · 3 jours maximum"),
    ("MED_PARA_500", "ar", "قرصان (2)", "3 مرات في اليوم: صباحًا، ظهرًا، مساءً — بعد الأكل",
     "6 ساعات على الأقل بين جرعتين · 3 أيام كحد أقصى"),
    ("MED_IBU_200", "fr", "1 comprimé", "3 fois par jour : matin, midi, soir — après le repas",
     "au moins 6 h entre deux prises · 3 jours maximum"),
    ("MED_IBU_200", "ar", "1 قرص", "3 مرات في اليوم: صباحًا، ظهرًا، مساءً — بعد الأكل",
     "6 ساعات على الأقل بين جرعتين · 3 أيام كحد أقصى")])
def test_fr28_fr29_the_whole_dose_label_is_the_one_of_the_data(code, language, dose, schedule, limits):
    shown = medicine(code, language=language)
    assert (shown["dose"], shown["schedule"], shown["limits"]) == (dose, schedule, limits)


def test_fr29_a_medicine_without_a_meal_says_nothing_about_meals():
    shown = medicine("MED_PARA_SYRUP", illness="COLD", years=5, weight=17)
    assert shown["schedule"] == "3 fois par jour : matin, midi, soir"


@pytest.mark.parametrize("quantity, unit, text", [
    (1, "TABLET", "1 comprimé"), (1.5, "TABLET", "1,5 comprimé"), (2, "TABLET", "2 comprimés"), (3, "TABLET", "3 comprimés"),
    (7.5, "ML", "7,5 ml"), (1, "SACHET", "1 sachet"), (2, "SACHET", "2 sachets")])
def test_fr28_the_french_dose_is_singular_below_two(quantity, unit, text):
    band = replace(SNAP.dose_rules[0], quantity=quantity, unit=unit)
    assert rules.render_dose(band, "fr")["dose"] == text


def test_fr28_a_decimal_dose_has_a_comma_in_both_languages():
    """« 7.5 ml » is English: French leaflets, and Arabic ones in Tunisia, write a comma."""
    band = replace(SNAP.dose_rules[0], quantity=7.5, unit="ML")
    assert [rules.render_dose(band, language)["dose"] for language in ("fr", "ar")] == ["7,5 ml", "7,5 مل"]


@pytest.mark.parametrize("language, unit", [("fr", "jours"), ("ar", "يوم")])
def test_nfr14_the_unit_of_a_number_is_in_the_language_of_the_question(language, unit):
    """« jours » stood next to the field of the Arabic question."""
    state = {"language": language, "pendingStep": "QUESTION"}
    assert cons._question_view(SNAP, state, "Q_DURATION_DAYS")["unit"] == unit


@pytest.mark.parametrize("band", SNAP.dose_rules, ids=lambda b: f"{b.medicine}-{b.min_age_months}-{b.min_weight:g}")
def test_fr29_a_schedule_can_be_followed(band):
    """One moment per intake, and the spacing fits between the first and the last moment of the day.

    Morning to evening is counted as 12 hours and morning to bedtime as 15. Ibuprofen asked for "morning, midday, evening"
    with 8 hours between two doses, which nobody can do (I11-Q12)."""
    hour = {"MORNING": 7, "MIDDAY": 13, "EVENING": 19, "NIGHT": 22}
    at = sorted(hour[m] for m in band.moments)
    assert len(at) == band.times_per_day == len(set(at))
    assert at[-1] - at[0] >= band.min_hours_between * (band.times_per_day - 1)


MOMENTS = {"fr": {"MORNING": "matin", "MIDDAY": "midi", "EVENING": "soir", "NIGHT": "nuit"},
           "ar": {"MORNING": "صباحًا", "MIDDAY": "ظهرًا", "EVENING": "مساءً", "NIGHT": "ليلًا"}}
MEALS = {"fr": {"BEFORE_MEAL": "avant le repas", "AFTER_MEAL": "après le repas", "WITH_MEAL": "pendant le repas", "ANY": ""},
         "ar": {"BEFORE_MEAL": "قبل الأكل", "AFTER_MEAL": "بعد الأكل", "WITH_MEAL": "مع الأكل", "ANY": ""}}


@pytest.mark.parametrize("language", ["fr", "ar"])
@pytest.mark.parametrize("meal", ["BEFORE_MEAL", "AFTER_MEAL", "WITH_MEAL", "ANY"])
@pytest.mark.parametrize("moment", ["MORNING", "MIDDAY", "EVENING", "NIGHT"])
def test_fr29_each_moment_and_each_meal_has_its_words(moment, meal, language):
    """SRS §16.1: every moment with every relation to a meal, in both languages, with the digits 0–9 only (NFR-14)."""
    shown = rules.render_dose(replace(SNAP.dose_rules[0], moments=(moment,), meal=meal), language)
    after_colon = shown["schedule"].split(":")[1].strip()
    expected = MOMENTS[language][moment] + (f" — {MEALS[language][meal]}" if MEALS[language][meal] else "")
    assert after_colon == expected
    assert not any("\u0660" <= c <= "\u0669" for c in "".join(shown.values()))


@pytest.mark.parametrize("language", ["fr", "ar"])
def test_fr29_every_band_shows_its_own_numbers(language):
    for band in SNAP.dose_rules:
        shown = rules.render_dose(band, language)
        assert str(band.times_per_day) in shown["schedule"] and str(band.min_hours_between) in shown["limits"]
        assert shown["schedule"].count("،" if language == "ar" else ",") == band.times_per_day - 1


# ------------------------------------------------------------------ follow-up (FR-30)
def with_days(code, days):
    """The bundle with another maximum duration for one medicine."""
    return replace(SNAP, dose_rules=type(SNAP.dose_rules)(
        replace(b, max_days=days) if b.medicine == code else b for b in SNAP.dose_rules))


def test_fr30_the_follow_up_is_the_shortest_course_offered():
    snap = with_days("MED_IBU_200", 2)
    out = advice(snap=snap)
    assert {m["maxDays"] for m in out["medicines"]} == {2, 3}
    assert out["followUp"] == "Si cela ne va pas mieux après 2 jours, ou si cela s'aggrave, consultez un médecin."
    assert "بعد يومين" in advice("ar", snap=snap)["followUp"] and "استشر طبيبًا" in advice("ar", snap=snap)["followUp"]


def test_fr30_without_a_medicine_the_follow_up_is_the_one_of_the_illness():
    nothing = {"items": [{"kind": "CONDITION", "freeText": "maladie inconnue"}]}
    days = SNAP.illnesses["ACNE"].follow_up_days
    out = advice(illness="ACNE", **nothing)
    assert out["medicines"] == [] and f"après {days} jours" in out["followUp"]


def test_fr30_one_day_is_singular():
    assert "après 1 jour," in advice(snap=with_days("MED_IBU_200", 1))["followUp"]


@pytest.mark.parametrize("illness", sorted(SNAP.illnesses))
def test_fr30_every_illness_says_when_to_see_a_doctor(illness):
    for language, words in (("fr", "consultez un médecin"), ("ar", "استشر طبيبًا")):
        assert words in advice(language, illness, sex="F" if SNAP.illnesses[illness].sex == "F" else "M")["followUp"]


# ------------------------------------------------------------------ over the counter only (FR-25)
def test_fr25_a_prescription_medicine_never_reaches_the_result():
    """The import refuses such a link; this is the second lock, for data that got in another way."""
    medicines = {c: replace(m, otc=False) if c == "MED_IBU_200" else m for c, m in SNAP.medicines.items()}
    out = advice(snap=replace(SNAP, medicines=medicines))
    assert [m["code"] for m in out["medicines"]] == ["MED_PARA_500"]


def test_fr26_a_rule_about_one_medicine_leaves_the_others():
    """The syrup can hold a fruit flavour; the tablet does not."""
    strawberry = {"items": [{"kind": "ALLERGY", "termCode": "ALG_STRAWBERRY"}]}
    assert [m["code"] for m in advice(**strawberry)["medicines"]] == ["MED_IBU_200", "MED_PARA_500"]
    child = advice(illness="COLD", years=5, weight=17, **strawberry)
    assert [m["code"] for m in child["medicines"]] == ["MED_SALINE"]
    assert "MED_PARA_SYRUP" in [e["code"] for e in child["exclusions"]]


# ------------------------------------------------------------------ reasons (FR-21)
def test_fr21_the_reasons_are_the_strongest_answers_first_and_at_most_four():
    answers = dict.fromkeys(["Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH", "Q_SORE_THROAT", "Q_AREA_NOSE_THROAT"], "YES")
    answers |= {"Q_FEVER": "NO", "Q_ITCHY_EYES": "NO"}
    top = classifier.classify(SNAP, answers)["illness"]
    base = classifier.probabilities(SNAP, answers)[top]

    def loss(question):
        return base - classifier.probabilities(SNAP, {q: v for q, v in answers.items() if q != question})[top]
    helpful = sorted((q for q in answers if loss(q) > 0), key=loss, reverse=True)
    assert len(helpful) > 4 and classifier.reasons(SNAP, answers, top) == helpful[:4]


# ------------------------------------------------------------------ limits that are easy to miss by one
def test_the_age_grows_on_the_birthday_itself():
    assert [cons.age_in_months("2020-03-15", date(2026, 3, d)) for d in (14, 15, 16)] == [71, 72, 72]


def test_fr46_the_first_and_the_last_month_of_an_illness_are_inside():
    ill = replace(SNAP.illnesses["ACNE"], min_age_months=144, max_age_months=600)
    snap = replace(SNAP, illnesses={**SNAP.illnesses, "ACNE": ill})
    assert [rules.outside_limits(snap, "ACNE", m, "M") for m in (143, 144, 600, 601)] == [True, False, False, True]


def test_fr17_the_danger_level_is_the_highest_of_the_signs_and_never_goes_down():
    by_level = {level: next(d.code for d in SNAP.danger_signs if d.level == level) for level in ("URGENT", "EMERGENCY")}
    both = list(by_level.values())
    assert danger.highest_level(SNAP, both) == danger.highest_level(SNAP, both[::-1]) == "EMERGENCY"
    assert danger.highest_level(SNAP, [by_level["URGENT"]], "EMERGENCY") == "EMERGENCY"
    assert danger.highest_level(SNAP, [by_level["URGENT"]]) == "URGENT" and danger.highest_level(SNAP, []) == "NONE"


# ------------------------------------------------------------------ history (FR-35, FR-36, FR-37)
def consult(client, headers, profile_id, yes):  # noqa: F811
    start = client.post("/api/v1/consultations", json={"profileId": profile_id, "pregnancyReconfirmed": "NO"},
                        headers=headers).json()
    answer_all(client, headers, start["consultationId"], start["step"], yes)
    return start["consultationId"]


def test_fr36_the_history_shows_the_newest_consultation_first(client, monkeypatch):  # noqa: F811
    real, later = clock.now, []   # one minute more for each consultation made: dates are stored to the second
    monkeypatch.setattr(clock, "now", lambda: real() + timedelta(minutes=len(later)))
    headers, _ = register(client)
    pid = new_profile(client, headers)
    made = later
    for yes in ({"Q_HEADACHE", "Q_HEAD_BAND"}, {"Q_RUNNY_NOSE", "Q_SNEEZING"}, set()):
        made.append(consult(client, headers, pid, yes))
    items = client.get(f"/api/v1/profiles/{pid}/consultations", headers=headers).json()["items"]
    assert [i["consultationId"] for i in items] == made[::-1]
    assert [i["startedAt"] for i in items] == sorted((i["startedAt"] for i in items), reverse=True)


def test_fr35_fr37_a_past_result_stays_as_it_was_shown(client):  # noqa: F811
    headers, _ = register(client)
    pid = new_profile(client, headers)
    cid = consult(client, headers, pid, {"Q_HEADACHE", "Q_HEAD_BAND"})
    url = f"/api/v1/consultations/{cid}/result"
    before = client.get(url, headers=headers).json()
    assert before["medicines"] and before["followUp"] and before["dataVersion"] and before["reasons"]
    saved = client.get(f"/api/v1/profiles/{pid}", headers=headers).json()
    changed = {k: saved[k] for k in ("relation", "fullName", "dateOfBirth", "sex", "smokingStatus", "alcoholUse",
                                     "pregnancyStatus", "breastfeedingStatus", "allergies", "allergiesNone",
                                     "medications", "medicationsNone")}
    changed |= {"weightKg": 45, "conditions": [{"freeText": "maladie inconnue"}], "conditionsNone": False,
                "version": saved["version"]}
    assert client.put(f"/api/v1/profiles/{pid}", json=changed, headers=headers).status_code == 200
    assert client.get(url, headers=headers).json() == before


def test_a_question_asked_because_of_a_danger_word_is_marked_important():
    state = cons.start(SNAP, profile(), "fr")
    cons.describe(SNAP, state, "j'ai la diarrhée et un mal de ventre insupportable", [])
    question = cons.step_view(SNAP, state)["question"]
    assert question["code"] == "Q_SEVERE_BELLY_PAIN" and question["important"] is True
