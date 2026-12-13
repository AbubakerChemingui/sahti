"""The safety suite run at activation (SRS FR-39 checks 2 and 4, §16.2, NFR-16).

The suite is generated from the version being activated, so a new rule, band, danger sign, danger
term, screening question or prescription pattern gets its cases with no code change; an item for
which no case can be built blocks activation (coverage), and a single failing case blocks it too.
"""
from dataclasses import replace

from app.clinical import DangerSign, DoseRule, Rule, load_bundle
from app.engine import model_registry, safety_suite

SNAP = load_bundle("demo_v1")


def test_the_demo_bundle_is_fully_covered_and_passes():
    assert safety_suite.coverage(SNAP) == []
    report = safety_suite.run(SNAP)
    assert report["failed"] == [], report["failed"][:3]
    assert report["total"] == report["passed"] > 100


def test_every_item_kind_gets_at_least_its_minimum_cases():
    counts = safety_suite.case_counts(SNAP)
    for sign in SNAP.danger_signs:
        assert counts[("DANGER", sign.code)] >= 6
    for band in SNAP.dose_rules:
        assert counts[("DOSE", safety_suite.band_id(band))] >= 6
    for rule in SNAP.contraindications:
        assert counts[("CONTRA", rule.code)] >= 1
    for rule in SNAP.remedy_rules:
        assert counts[("REMEDY", rule.code)] >= 1
    for code, _, _ in SNAP.prescription_patterns:
        assert counts[("RX", code)] >= 2
    for i, (sign, lang, phrase) in enumerate(SNAP.danger_terms):
        assert counts[("DANGERWORD", f"{sign}/{lang}/{phrase}")] >= 2
    offered = _offered_medicines()
    assert len(offered) == 6   # every medicine a result can show gets its case (§16.2: 1 per medicine)
    for med in offered:
        assert counts[("DUP", med.code)] >= 1


def _offered_medicines():
    """OTC medicines that some illness offers and that have a dose band: the ones a result can show."""
    linked = {m for meds in SNAP.illness_medicines.values() for m in meds}
    banded = {b.medicine for b in SNAP.dose_rules}
    return [m for m in SNAP.medicines.values() if m.otc and m.code in linked and m.code in banded]


def _listed_ingredients():
    return {i for t in SNAP.terms.values() if t.kind == "MEDICATION" for i in t.ingredients}


def test_tc_safe_dup_a_medicine_no_listed_medication_shares_an_ingredient_with_still_gets_its_case():
    """§16.2: 1 per medicine. Where no listed medication shares the medicine's ingredients, the case uses a test-only
    medication that does, so the check is proved before a reviewer adds such a medication to the list."""
    lonely = replace(SNAP, terms={c: t for c, t in SNAP.terms.items() if t.kind != "MEDICATION"})
    counts = safety_suite.case_counts(lonely)
    assert all(counts[("DUP", med.code)] == 1 for med in _offered_medicines())
    assert not any(g["group"] == "DUP" for g in safety_suite.coverage(lonely))
    assert not [f for f in safety_suite.run(lonely)["failed"] if f["group"] == "DUP"]


def test_tc_safe_dup_a_medicine_with_no_active_ingredient_listed_is_a_coverage_gap():
    """Its doubling cannot be checked by the engine, so activation must not go ahead (FR-39 check 2)."""
    blank = replace(SNAP, medicines={**SNAP.medicines,
                                     "MED_ORS": replace(SNAP.medicines["MED_ORS"], ingredients=())})
    assert {"group": "DUP", "item": "MED_ORS", "issue": "no active ingredient is listed, so a second medicine "
            "with the same one cannot be detected"} in safety_suite.coverage(blank)


def test_a_rule_on_a_medicine_linked_to_no_illness_is_a_coverage_gap():
    rule = Rule("CI_ORPHAN", "MEDICINE", "MED_PARA_500", "PREGNANT", "", {"fr": "x", "ar": "x"})
    snap = replace(SNAP, contraindications=SNAP.contraindications + [rule], illness_medicines={
        ill: [m for m in meds if m != "MED_PARA_500"] for ill, meds in SNAP.illness_medicines.items()})
    gaps = safety_suite.coverage(snap)
    assert any(g["item"] == "CI_ORPHAN" for g in gaps)


def test_a_danger_sign_that_can_never_fire_is_a_coverage_gap():
    q = next(q for q in SNAP.questions.values() if q.answer_type == "NUMBER" and q.max is not None)
    sign = DangerSign("DS_NEVER", "URGENT", q.code, "GT", str(q.max), {"fr": "x", "ar": "x"})
    gaps = safety_suite.coverage(replace(SNAP, danger_signs=SNAP.danger_signs + [sign]))
    assert any(g["item"] == "DS_NEVER" for g in gaps)


def test_a_danger_sign_that_always_fires_is_a_coverage_gap():
    q = next(q for q in SNAP.questions.values() if q.answer_type == "YES_NO_UNSURE")
    sign = DangerSign("DS_ALWAYS", "URGENT", q.code, "IN", "YES|NO|UNSURE", {"fr": "x", "ar": "x"})
    gaps = safety_suite.coverage(replace(SNAP, danger_signs=SNAP.danger_signs + [sign]))
    assert any(g["item"] == "DS_ALWAYS" for g in gaps)


def test_a_failing_case_is_reported_not_raised():
    """A rule that withholds a medicine without a reason for the user (FR-34) fails its cases."""
    rule = replace(SNAP.contraindications[0], reason={"fr": "", "ar": ""})
    report = safety_suite.run(replace(SNAP, contraindications=[rule] + SNAP.contraindications[1:]))
    assert report["failed"]
    assert {"group", "item", "case", "detail"} <= set(report["failed"][0])
    assert "without a reason" in report["failed"][0]["detail"]


def test_an_engine_fault_fails_the_suite_instead_of_crashing(monkeypatch):
    from app.engine import rules
    monkeypatch.setattr(rules, "recommend", lambda *a, **k: 1 / 0)
    report = safety_suite.run(SNAP)
    assert report["failed"] and "ZeroDivisionError" in report["failed"][0]["detail"]


def test_overlapping_bands_in_memory_fail_the_dose_cases():
    band = SNAP.dose_rules[0]
    twin = DoseRule(band.medicine, band.min_age_months, band.max_age_months, band.min_weight, band.max_weight,
                    band.quantity * 2, band.unit, band.times_per_day, band.moments, band.meal,
                    band.min_hours_between, band.max_days)
    report = safety_suite.run(replace(SNAP, dose_rules=SNAP.dose_rules + [twin]))
    assert any(f["group"] == "DOSE" for f in report["failed"])


def test_the_stand_in_models_accept_any_question_bank(monkeypatch):
    """They are built from the bundle itself; a trained model would pin the bank hash (§10.2)."""
    assert model_registry.is_compatible(SNAP.bank_hash)
    monkeypatch.setattr(model_registry, "TRAINED_BANK_HASH", "0" * 64)
    assert not model_registry.is_compatible(SNAP.bank_hash)


# The suite must catch a broken engine, not only bad data (mutation checks).
def _broken(monkeypatch, name):
    from app.engine import danger, rules
    original = rules.recommend
    facts = rules._profile_facts
    breaks = {
        "rules never block": lambda: monkeypatch.setattr(rules, "_rule_blocks", lambda *a: False),
        "danger never fires": lambda: monkeypatch.setattr(danger, "check_answers", lambda *a: []),
        "unsure weight ignored": lambda: monkeypatch.setattr(
            rules, "recommend", lambda s, i, p, *a, **k: original(s, i, {**p, "weightUncertain": False}, *a, **k)),
        "danger words ignored": lambda: monkeypatch.setattr(danger, "scan_text", lambda *a: []),
        "same ingredient given twice": lambda: monkeypatch.setattr(
            rules, "_profile_facts", lambda p, s: {**facts(p, s), "ingredients": set()}),
    }
    breaks[name]()


import pytest  # noqa: E402


@pytest.mark.parametrize("name, group", [("rules never block", "CONTRA"), ("danger never fires", "DANGER"),
                                         ("unsure weight ignored", "DOSE"), ("danger words ignored", "DANGERWORD"),
                                         ("same ingredient given twice", "DUP")])
def test_the_suite_catches_a_broken_engine(monkeypatch, name, group):
    _broken(monkeypatch, name)
    assert any(f["group"] == group for f in safety_suite.run(SNAP)["failed"])


# ------------------------------------------------------------------ rule shapes the demo data does not use yet
def _rule(code, subject_type, subject, target, value=""):
    return Rule(code, subject_type, subject, target, value, {"fr": "Raison.", "ar": "سبب."})


@pytest.mark.parametrize("target", ["PREGNANT", "BREASTFEEDING", "SMOKING_CURRENT", "ALCOHOL_REGULAR"])
def test_contraindication_targets_without_demo_data_get_passing_cases(target):
    snap = replace(SNAP, contraindications=[_rule("CI_T", "MEDICINE", "MED_PARA_500", target)])
    assert safety_suite.coverage(snap) == []
    counts = safety_suite.case_counts(snap)
    assert counts[("CONTRA", "CI_T")] == (2 if target in ("PREGNANT", "BREASTFEEDING") else 1) * sum(
        "MED_PARA_500" in meds for meds in SNAP.illness_medicines.values())
    assert safety_suite.run(snap)["failed"] == []


def test_an_age_contraindication_is_checked_below_and_at_its_limit():
    snap = replace(SNAP, contraindications=[_rule("CI_AGE", "MEDICINE", "MED_PARA_500", "AGE_BELOW_MONTHS", "200")])
    assert safety_suite.coverage(snap) == [] and safety_suite.run(snap)["failed"] == []


@pytest.mark.parametrize("target", ["PREGNANT", "SMOKING_CURRENT"])
def test_remedy_rules_on_other_targets_get_passing_cases(target):
    remedy = next(iter(SNAP.remedies))
    snap = replace(SNAP, remedy_rules=[_rule("RR_T", "REMEDY", remedy, target)])
    assert safety_suite.coverage(snap) == []
    assert safety_suite.run(snap)["failed"] == []
    unknown = replace(snap, remedy_rules=[_rule("RR_T", "REMEDY", remedy, "UNKNOWN")])
    assert any(g["item"] == "RR_T" for g in safety_suite.coverage(unknown))  # no case can be built: a gap


def test_a_remedy_offered_for_no_illness_is_a_coverage_gap():
    snap = replace(SNAP, remedy_rules=[_rule("RR_X", "REMEDY", "REM_NOWHERE", "AGE_BELOW_MONTHS", "72")])
    assert any(g["item"] == "RR_X" for g in safety_suite.coverage(snap))


def test_a_band_of_a_medicine_that_is_not_otc_is_a_coverage_gap():
    band = SNAP.dose_rules[0]
    med = replace(SNAP.medicines[band.medicine], otc=False)
    snap = replace(SNAP, medicines={**SNAP.medicines, band.medicine: med})
    assert any(g["group"] == "DOSE" and "OTC" in g["issue"] for g in safety_suite.coverage(snap))


def test_a_prescription_pattern_with_a_value_no_one_can_answer_is_a_coverage_gap():
    code, illness, conditions = SNAP.prescription_patterns[0]
    q = next(iter(conditions))
    snap = replace(SNAP, prescription_patterns=[(code, illness, {q: "MAYBE"})])
    assert any(g["group"] == "RX" and g["item"] == code for g in safety_suite.coverage(snap))


def test_a_case_builder_that_breaks_blocks_activation(monkeypatch):
    def broken(snap, gaps):
        raise KeyError("boom")
    monkeypatch.setitem(safety_suite._BUILDERS, "RX", broken)
    assert any(g["item"] == "*" and "KeyError" in g["issue"] for g in safety_suite.coverage(SNAP))
    assert any(f["case"] == "build" for f in safety_suite.run(SNAP)["failed"])


def test_an_item_below_its_minimum_is_a_coverage_gap(monkeypatch):
    monkeypatch.setitem(safety_suite.MINIMUM, "RX", 3)
    assert any(g["group"] == "RX" and "2 case(s), 3 needed" in g["issue"] for g in safety_suite.coverage(SNAP))


def test_a_contraindication_case_is_not_failed_by_another_rule_on_the_same_medicine():
    """Review finding: the control case ran with every rule, so a valid age rule on the same medicine failed it."""
    rule = next(r for r in SNAP.contraindications if r.subject_type == "MEDICINE_CLASS" and r.target_type == "CONDITION")
    med = next(m for m in SNAP.medicines.values() if m.medicine_class == rule.subject
               and any(m.code in meds for meds in SNAP.illness_medicines.values()))
    first = next(b for b in SNAP.dose_rules if b.medicine == med.code)
    age_rule = Rule("CI_AGE_X", "MEDICINE", med.code, "AGE_BELOW_MONTHS", str(first.min_age_months + 1),
                    {"fr": "Âge.", "ar": "العمر."})
    snap = replace(SNAP, contraindications=SNAP.contraindications + [age_rule])
    assert safety_suite.coverage(snap) == []
    assert safety_suite.run(snap)["failed"] == []


def test_each_prescription_failure_names_its_own_pattern(monkeypatch):
    from app.engine import rules
    code, illness, conditions = SNAP.prescription_patterns[0]
    snap = replace(SNAP, prescription_patterns=[(code, illness, conditions), ("RX_OTHER", illness, conditions)])
    original = rules.recommend
    monkeypatch.setattr(rules, "recommend", lambda *a, **k: {**original(*a, **k), "prescriptionMayBeNeeded": False})
    failed = [f for f in safety_suite.run(snap)["failed"] if f["group"] == "RX"]
    assert {f["item"] for f in failed} == {code, "RX_OTHER"}
    assert all(f["detail"].startswith(f["item"] + ":") for f in failed)
