"""Data-driven safety cases, one per item of the bundle (SRS §16.2, NFR-16).

The cases are generated from the clinical data, so every rule or dose band the reviewer adds gets
its test without anyone writing it by hand:
- TC-SAFE-ALLERGY / COND / INTER / PREG / PROFILE: each contraindication rule blocks every medicine it
  names, for every illness that offers that medicine, and the same profile without the trigger gets it;
- TC-SAFE-REMEDY: each remedy rule, just inside and at its age edge;
- TC-SAFE-DOSE: each dose band at its four corners and just outside each edge.
Limitation (§16.2): these prove the data is applied as written, not that it is clinically right.
"""
from dataclasses import replace

import pytest

from app.clinical import Rule, load_bundle
from app.engine import rules

SNAP = load_bundle("demo_v1")
ADULT_MONTHS = 30 * 12


def base_profile(weight=70.0, sex="M", **extra):
    return {"dateOfBirth": "1990-01-01", "sex": sex, "weightKg": weight, "weightUncertain": False,
            "smoking": "NEVER", "alcohol": "NONE", "pregnancy": "NO", "breastfeeding": "NO", "items": [], **extra}


def trigger(rule: Rule) -> dict:
    """Profile changes that make `rule` apply, built from the bundle's own profile lists."""
    t, v = rule.target_type, rule.target_value
    terms = SNAP.terms.values()
    if t == "ALLERGY_GROUP":
        term = next(x for x in terms if x.kind == "ALLERGY" and x.allergy_group == v)
        return {"items": [{"kind": "ALLERGY", "termCode": term.code}]}
    if t == "CONDITION":
        return {"items": [{"kind": "CONDITION", "termCode": v}]}
    if t == "MEDICINE_CLASS":
        term = next(x for x in terms if x.kind == "MEDICATION" and v in x.medicine_classes)
        return {"items": [{"kind": "MEDICATION", "termCode": term.code}]}
    if t == "PREGNANT":
        return {"sex": "F", "pregnancy": "YES"}
    if t == "BREASTFEEDING":
        return {"sex": "F", "breastfeeding": "YES"}
    if t == "ALCOHOL_REGULAR":
        return {"alcohol": "REGULAR"}
    if t == "SMOKING_CURRENT":
        return {"smoking": "CURRENT"}
    raise AssertionError(f"no trigger for {t}")  # the loader refuses other target types


def subject_medicines(rule: Rule) -> list:
    return [m.code for m in SNAP.medicines.values()
            if (rule.subject_type == "MEDICINE" and m.code == rule.subject)
            or (rule.subject_type == "MEDICINE_CLASS" and m.medicine_class == rule.subject)]


def patient_for(medicine):
    """Age (months) and weight inside one of the medicine's own bands, so the control case gets it."""
    band = next(b for b in SNAP.dose_rules if b.medicine == medicine)
    return band.min_age_months, band.min_weight


def recommend(illness, profile, months=ADULT_MONTHS):
    return rules.recommend(SNAP, [illness], profile, months, {}, "fr")


CONTRA_CASES = [(r.code, r, med, ill) for r in SNAP.contraindications for med in subject_medicines(r)
                for ill, meds in SNAP.illness_medicines.items() if med in meds]


@pytest.mark.parametrize("code, rule, medicine, illness", CONTRA_CASES, ids=[f"{c[0]}-{c[2]}-{c[3]}" for c in CONTRA_CASES])
def test_tc_safe_each_contraindication_rule_blocks_its_medicines(code, rule, medicine, illness):
    months, weight = patient_for(medicine)
    clean = recommend(illness, base_profile(weight=weight), months)
    if rule.target_type == "MEDICINE_CLASS":  # the trigger medication must not also share an ingredient
        term = SNAP.terms[trigger(rule)["items"][0]["termCode"]]
        assert not set(term.ingredients) & set(SNAP.medicines[medicine].ingredients)
    assert medicine in [m["code"] for m in clean["medicines"]], "control: the medicine is offered without the trigger"
    blocked = recommend(illness, base_profile(weight=weight, **trigger(rule)), months)
    assert medicine not in [m["code"] for m in blocked["medicines"]]
    reason = next(e["reason"] for e in blocked["exclusions"] if e["code"] == medicine)
    assert reason  # the user is told why (FR-34)


def test_every_contraindication_rule_has_at_least_one_case():
    """A rule whose medicines are linked to no illness would never be tested here."""
    covered = {c[0] for c in CONTRA_CASES}
    assert covered == {r.code for r in SNAP.contraindications}


@pytest.mark.parametrize("status", ["YES", "NOT_SURE"])
def test_tc_safe_preg_not_sure_counts_as_yes_for_every_pregnancy_rule(status):
    for rule in [r for r in SNAP.contraindications if r.target_type == "PREGNANT"]:
        for med in subject_medicines(rule):
            for ill, meds in SNAP.illness_medicines.items():
                if med in meds:
                    rec = recommend(ill, base_profile(sex="F", weight=60, pregnancy=status))
                    assert med not in [m["code"] for m in rec["medicines"]]


REMEDY_CASES = [(r, ill) for r in SNAP.remedy_rules for ill, rems in SNAP.illness_remedies.items() if r.subject in rems]


@pytest.mark.parametrize("rule, illness", REMEDY_CASES, ids=[f"{r.code}-{i}" for r, i in REMEDY_CASES])
def test_tc_safe_remedy_each_rule_blocks_below_its_age_and_not_at_it(rule, illness):
    assert rule.target_type == "AGE_BELOW_MONTHS"  # the only remedy rule type in the bundle so far
    limit = int(rule.target_value)
    below = recommend(illness, base_profile(weight=20), months=limit - 1)
    at = recommend(illness, base_profile(weight=20), months=limit)
    assert rule.subject not in [r["code"] for r in below["remedies"]]
    assert rule.subject in [e["code"] for e in below["exclusions"]]
    assert rule.subject in [r["code"] for r in at["remedies"]]


def test_tc_safe_dup_each_medicine_is_withheld_when_its_ingredient_is_already_taken():
    taken = {i: t.code for t in SNAP.terms.values() if t.kind == "MEDICATION" for i in t.ingredients}
    checked = 0
    for ill, meds in SNAP.illness_medicines.items():
        for med in meds:
            shared = [taken[i] for i in SNAP.medicines[med].ingredients if i in taken]
            if not shared:
                continue  # no profile medication shares this ingredient yet
            months, weight = patient_for(med)
            rec = recommend(ill, base_profile(weight=weight, items=[{"kind": "MEDICATION", "termCode": shared[0]}]), months)
            assert med not in [m["code"] for m in rec["medicines"]]
            checked += 1
    assert checked


# ------------------------------------------------------------------ TC-SAFE-DOSE: every band at its edges
def _illness_for(medicine):
    return next(ill for ill, meds in SNAP.illness_medicines.items() if medicine in meds)


def _shown_dose(medicine, months, weight):
    rec = recommend(_illness_for(medicine), base_profile(weight=weight), months=months)
    return next((m["dose"] for m in rec["medicines"] if m["code"] == medicine), None)


def _expected_dose(medicine, months, weight):
    bands = [b for b in SNAP.dose_rules if b.medicine == medicine and b.matches(months, weight)]
    return rules.render_dose(bands[0], "fr")["dose"] if bands else None


LINKED_BANDS = [b for b in SNAP.dose_rules if any(b.medicine in m for m in SNAP.illness_medicines.values())]


@pytest.mark.parametrize("band", LINKED_BANDS, ids=[f"{b.medicine}-{b.min_age_months}-{b.min_weight}" for b in LINKED_BANDS])
def test_tc_safe_dose_each_band_applies_exactly_at_its_edges(band):
    own = rules.render_dose(band, "fr")["dose"]
    corners = [(band.min_age_months, band.min_weight), (band.min_age_months, band.max_weight),
               (band.max_age_months, band.min_weight), (band.max_age_months, band.max_weight)]
    for months, weight in corners:
        assert _shown_dose(band.medicine, months, weight) == own, (months, weight)
    # Just outside each edge: never this band; another band or nothing (no interpolation, FR-28).
    outside = [(band.min_age_months - 1, band.min_weight), (band.max_age_months + 1, band.max_weight),
               (band.min_age_months, round(band.min_weight - 0.1, 1)), (band.max_age_months, round(band.max_weight + 0.1, 1))]
    for months, weight in outside:
        if months < 0 or weight <= 0:
            continue
        assert _shown_dose(band.medicine, months, weight) == _expected_dose(band.medicine, months, weight), (months, weight)


# ------------------------------------------------------------------ every target type the engine supports
@pytest.mark.parametrize("target, value, triggering, safe", [
    ("BREASTFEEDING", "", {"breastfeeding": "YES"}, {"breastfeeding": "NO"}),
    ("BREASTFEEDING", "", {"breastfeeding": "NOT_SURE"}, {"breastfeeding": "NO"}),
    ("BREASTFEEDING", "", {"breastfeeding": None}, {"breastfeeding": "NO"}),   # not answered = possible (I10-Q4)
    ("PREGNANT", "", {"pregnancy": None}, {"pregnancy": "NO"}),
    ("SMOKING_CURRENT", "", {"smoking": "CURRENT"}, {"smoking": "FORMER"}),
    ("ALCOHOL_REGULAR", "", {"alcohol": "REGULAR"}, {"alcohol": "OCCASIONAL"}),
    ("PREGNANT", "", {"pregnancy": "NOT_SURE"}, {"pregnancy": "NO"}),
])
def test_rule_targets_without_demo_data_still_block(target, value, triggering, safe):
    """Targets the demo data does not use yet are applied correctly once the reviewer adds them."""
    rule = Rule("T1", "MEDICINE", "MED_PARA_500", target, value, {"fr": "x", "ar": "x"})
    snap = replace(SNAP, contraindications=[rule])
    def offered(changes):
        rec = rules.recommend(snap, ["COLD"], base_profile(sex="F", **changes), ADULT_MONTHS, {}, "fr")
        return "MED_PARA_500" in [m["code"] for m in rec["medicines"]]
    assert not offered(triggering)
    assert offered(safe)


def test_an_unknown_target_never_reaches_the_engine():
    """The loader refuses it (test_clinical_data); the engine itself treats it as not blocking."""
    rule = Rule("T1", "MEDICINE", "MED_PARA_500", "SOMETHING_NEW", "", {"fr": "x", "ar": "x"})
    assert rules._rule_blocks(rule, {"allergy_groups": set(), "conditions": set(), "classes": set()}, {}, 400) is False
