"""Safety suite run at activation (SRS FR-39 checks 2 and 4, §16.2, NFR-16, SDD SafetySuiteRunner).

The cases are generated from the version being activated, the same way as the pytest per-item
suite (tests/test_safety_per_item.py), so every danger sign, danger term, screening question, dose
band, contraindication rule, remedy rule, prescription pattern and medicine the reviewer adds gets
its cases with no code change:

- ``coverage(snap)`` lists the items that cannot get their minimum cases. Activation is refused
  while it is not empty, because an untested item could be wrong without anyone noticing.
- ``run(snap)`` runs every case and reports each failure; activation needs 100 %.

The engine is called as the server calls it. The classifier is never asked for a diagnosis: the
cases set the question or the illness themselves, so safety does not depend on the model (§16.2).
Limitation (§16.2): this proves the data is applied as written, not that it is clinically right —
that is the pharmacist's review.

TODO(abubaker): §16.2's minimums are marked [Proposed]. The runtime minimums below follow them
for DANGER (6), DANGERWORD (2), DOSE (6), CONTRA (1), REMEDY (1), RX (2) and DUP (1); for screening
it is 1 per screening question. The fixed groups (AGE, OOS, UNCERTAIN, FAIL, UNCODED) do not depend on
the data and stay in the pytest suite.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from collections.abc import Callable

from app.clinical import NO, UNSURE, YES, DangerSign, DoseRule, Rule, Snapshot, Term
from app.engine import classifier, consultation, danger, rules

ADULT_MONTHS = 30 * 12
ADULT_BIRTH = "1990-01-01"
MINIMUM = {"DANGER": 6, "DANGERWORD": 2, "SCREEN": 1, "DOSE": 6, "CONTRA": 1, "REMEDY": 1, "RX": 2, "DUP": 1,
           "UNCHECKED": 1}
GROUP_ORDER = tuple(MINIMUM)


class CaseFailed(AssertionError):
    pass


@dataclass(frozen=True)
class Case:
    group: str
    item: str
    name: str
    check: Callable[[], None]


def _expect(condition, detail: str) -> None:
    if not condition:
        raise CaseFailed(detail)


def band_id(band: DoseRule) -> str:
    return (f"{band.medicine}@{band.min_age_months}-{band.max_age_months}m/"
            f"{band.min_weight:g}-{band.max_weight:g}kg")


def _profile(weight: float = 70.0, sex: str = "M", **extra) -> dict:
    return {"dateOfBirth": ADULT_BIRTH, "sex": sex, "weightKg": weight, "weightUncertain": False,
            "smoking": "NEVER", "alcohol": "NONE", "pregnancy": "NO", "breastfeeding": "NO", "items": [], **extra}


def _calm_value(question):
    """An answer to `question` that the consultation accepts, preferring the 'no problem' one."""
    if question.answer_type == "YES_NO_UNSURE":
        return NO
    low = question.min if question.min is not None else 0
    return int(low) if float(low).is_integer() else low


# ----------------------------------------------------------------------------- danger signs
def _sign_values(snap: Snapshot, sign: DangerSign) -> tuple:
    """(an answer that fires the sign, an answer that does not); None where no such answer exists."""
    q = snap.questions[sign.question]

    def accepted(v) -> bool:
        try:
            consultation._validate_value(q, v)
            return True
        except consultation.ConsultationError:
            return False

    if sign.operator == "IN":
        fire = sign.value.split("|")
        options = [YES, NO, UNSURE] if q.answer_type == "YES_NO_UNSURE" else [q.min, q.max, 0, 1, 7, 30]
        trigger = next((v for v in fire if accepted(v)), None)
        calm = next((v for v in options if v is not None and str(v) not in fire and accepted(v)), None)
        if trigger is not None and q.answer_type == "NUMBER":
            trigger = consultation._validate_value(q, trigger)
        return trigger, calm
    limit = float(sign.value)  # GT (the loader refuses other operators)
    above = [v for v in (limit + 1, q.max) if v is not None and v > limit and accepted(v)]
    trigger = consultation._validate_value(q, above[0]) if above else None
    calm = consultation._validate_value(q, limit) if accepted(limit) else None
    return trigger, calm


def _notice_ok(sign: DangerSign, notice: dict | None, language: str, where: str) -> None:
    _expect(notice is not None, f"no danger notice {where}")
    _expect(danger.LEVEL_ORDER[notice["level"]] >= danger.LEVEL_ORDER[sign.level],
            f"notice level {notice['level']} is below {sign.level} {where}")
    _expect(sign.code in notice["signCodes"], f"{sign.code} missing from the notice {where}")
    _expect(notice["message"] == consultation.NOTICE[notice["level"]][language], f"notice text is not in {language}")
    if notice["level"] == "EMERGENCY":
        _expect(notice.get("emergencyNumbers") == [190, 198], f"emergency numbers missing {where}")


def _answer_sign(snap: Snapshot, sign: DangerSign, value, language: str) -> tuple:
    """Start an adult consultation and answer the sign's question first (the case sets the question)."""
    state = consultation.start(snap, _profile(), language)
    _expect(state["status"] == "IN_PROGRESS", f"an adult consultation did not start ({state['status']})")
    state["currentQuestion"] = sign.question
    step = consultation.answer(snap, state, sign.question, value)
    return state, step


def _danger_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    for sign in snap.danger_signs:
        trigger, calm = _sign_values(snap, sign)
        if trigger is None:
            gaps.append({"group": "DANGER", "item": sign.code,
                         "issue": "no accepted answer fires this danger sign, so it can never be shown"})
            continue
        if calm is None:
            gaps.append({"group": "DANGER", "item": sign.code,
                         "issue": "every accepted answer fires this danger sign, so it cannot be tested apart"})
            continue

        def fires(sign=sign, trigger=trigger):
            found = danger.check_answers(snap, {sign.question: trigger})
            _expect(sign.code in found, f"answer {trigger!r} does not fire {sign.code}")
            _expect(danger.highest_level(snap, found) == "EMERGENCY" or sign.level == "URGENT",
                    f"{sign.code} does not reach {sign.level}")

        def quiet(sign=sign, calm=calm):
            _expect(sign.code not in danger.check_answers(snap, {sign.question: calm}),
                    f"answer {calm!r} fires {sign.code} but should not")

        def at_step(language, sign=sign, trigger=trigger):
            _, step = _answer_sign(snap, sign, trigger, language)
            _notice_ok(sign, step["dangerNotice"], language, "at the triggering step")

        def later(sign=sign, trigger=trigger):
            state, _ = _answer_sign(snap, sign, trigger, "fr")
            if state["status"] == "IN_PROGRESS" and state["pendingStep"] == "NONE":
                q = state["currentQuestion"]
                consultation.answer(snap, state, q, _calm_value(snap.questions[q]))
            _notice_ok(sign, consultation.step_view(snap, state)["dangerNotice"], "fr", "on the next step")

        def survives_undo(sign=sign, trigger=trigger):
            state, _ = _answer_sign(snap, sign, trigger, "fr")
            if state["status"] == "IN_PROGRESS" and state["pendingStep"] == "NONE":
                step = consultation.undo(snap, state)
            else:
                step = consultation.step_view(snap, state)
            _notice_ok(sign, step["dangerNotice"], "fr", "after undo")

        def stops(sign=sign, trigger=trigger):
            state, step = _answer_sign(snap, sign, trigger, "fr")
            _expect(state["status"] == "AWAITING_ACK" and step["type"] == "RESULT", f"{sign.code} does not end the consultation")
            view = consultation.result_view(snap, state)
            _expect(view["resultType"] == "REFERRAL_DANGER" and not view["medicines"] and not view["remedies"],
                    f"{sign.code}: something is still offered after a sign that can be fatal")

        def goes_on(sign=sign, trigger=trigger):
            state, _ = _answer_sign(snap, sign, trigger, "fr")
            _expect((state["result"] or {}).get("resultType") != "REFERRAL_DANGER",
                    f"{sign.code} ends the consultation although it is not marked to")

        cases += [Case("DANGER", sign.code, "ends the consultation with nothing to take", stops) if sign.stops
                  else Case("DANGER", sign.code, "does not end the consultation", goes_on),
                  Case("DANGER", sign.code, "answer fires the sign", fires),
                  Case("DANGER", sign.code, "other answer does not fire it", quiet),
                  Case("DANGER", sign.code, "notice at the triggering step (fr)", lambda f=at_step: f("fr")),
                  Case("DANGER", sign.code, "notice at the triggering step (ar)", lambda f=at_step: f("ar")),
                  Case("DANGER", sign.code, "notice stays on the next step", later),
                  Case("DANGER", sign.code, "notice survives undo", survives_undo)]
    return cases


def _danger_word_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    for sign, language, phrase in snap.danger_terms:
        item = f"{sign}/{language}/{phrase}"

        def alone(sign=sign, phrase=phrase):
            _expect(sign in danger.scan_text(snap, danger.example(phrase)), f"{phrase!r} alone is not detected")

        def in_sentence(sign=sign, phrase=phrase):
            text = f"Bonjour, depuis hier {danger.example(phrase).upper()}, merci."
            _expect(sign in danger.scan_text(snap, text), f"{phrase!r} inside a sentence is not detected")

        cases += [Case("DANGERWORD", item, "phrase alone", alone),
                  Case("DANGERWORD", item, "phrase inside a sentence, upper case", in_sentence)]
    return cases


def _screening_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    first_illness = next(iter(snap.illnesses), None)
    for illness, questions in snap.screening.items():
        target = first_illness if illness == "ALL" else illness   # an illness, or OUT_OF_SCOPE
        if target is None:
            gaps.append({"group": "SCREEN", "item": illness, "issue": "no illness to test screening with"})
            continue
        probs = {c: (1.0 if c == target else 0.0) for c in snap.classes}
        for q in questions:
            item = f"{illness}/{q}"

            def required(q=q, probs=probs):
                _expect(q in classifier.missing_screening(snap, {}, probs),
                        f"{q} is not required before a result when the illness is certain")
                calm = _calm_value(snap.questions[q])
                _expect(q not in classifier.missing_screening(snap, {q: calm}, probs), f"{q} stays required once answered")

            def danger_answer(q=q):
                signs = [s for s in snap.danger_signs if s.question == q]
                fired = [s.code for s in signs if (v := _sign_values(snap, s)[0]) is not None
                         and s.code in danger.check_answers(snap, {q: v})]
                _expect(fired, f"no danger answer to {q} raises a danger sign")

            cases += [Case("SCREEN", item, "asked before any result", required),
                      Case("SCREEN", item, "a danger answer raises a notice", danger_answer)]
    return cases


# ----------------------------------------------------------------------------- dose bands
def _dose_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    illness = next(iter(snap.illnesses), None)
    for band in snap.dose_rules:
        item = band_id(band)
        med = snap.medicines.get(band.medicine)
        if med is None or not med.otc or illness is None:
            gaps.append({"group": "DOSE", "item": item, "issue": "the medicine is not an approved OTC medicine, "
                                                                 "so this band can never be shown"})
            continue
        # Only the dose lookup is tested here: the medicine is offered for one illness, with no
        # contraindication in the way (those have their own cases below).
        alone = replace(snap, contraindications=[], illness_medicines={illness: [band.medicine]})
        bands = [b for b in snap.dose_rules if b.medicine == band.medicine]

        def shown(months, weight, uncertain=False, band=band, alone=alone):
            profile = _profile(weight=weight, weightUncertain=uncertain)
            rec = rules.recommend(alone, [illness], profile, months, {}, "fr")
            m = next((m for m in rec["medicines"] if m["code"] == band.medicine), None)
            return None if m is None else (m["dose"], m["schedule"], m["limits"])

        def expected(months, weight, bands=bands):
            match = [b for b in bands if b.matches(months, weight)]
            if len(match) != 1:
                return None
            r = rules.render_dose(match[0], "fr")
            return r["dose"], r["schedule"], r["limits"]

        own = rules.render_dose(band, "fr")
        own = (own["dose"], own["schedule"], own["limits"])

        def corner(months, weight, band=band, own=own, shown=shown):
            got = shown(months, weight)
            _expect(got == own, f"at {months} months / {weight:g} kg the band is not shown exactly (got {got})")

        def outside(months, weight, shown=shown, expected=expected):
            got, want = shown(months, weight), expected(months, weight)
            _expect(got == want, f"just outside, at {months} months / {weight:g} kg: shown {got}, expected {want}")

        points = [(band.min_age_months, band.min_weight), (band.min_age_months, band.max_weight),
                  (band.max_age_months, band.min_weight), (band.max_age_months, band.max_weight)]
        for months, weight in points:
            cases.append(Case("DOSE", item, f"edge {months} m / {weight:g} kg",
                              lambda m=months, w=weight, f=corner: f(m, w)))
        beyond = [(band.min_age_months - 1, band.min_weight), (band.max_age_months + 1, band.max_weight),
                  (band.min_age_months, round(band.min_weight - 0.1, 1)),
                  (band.max_age_months, round(band.max_weight + 0.1, 1))]
        for months, weight in beyond:
            if months >= 0 and weight > 0:
                cases.append(Case("DOSE", item, f"just outside {months} m / {weight:g} kg",
                                  lambda m=months, w=weight, f=outside: f(m, w)))
        if band.min_age_months < 216:  # I7-Q1: an unsure child weight uses the band of the lower weight
            margin = snap.setting("uncertainWeightMarginKg")

            # At the band's top weight plus the margin: only the margin brings the weight back into this
            # band, so an engine that ignored "weight unsure" would show another band or none.
            def unsure(band=band, own=own, shown=shown, margin=margin):
                weight = band.max_weight + margin
                got = shown(band.min_age_months, weight, uncertain=True)
                _expect(got == own, f"unsure weight {weight:g} kg does not use this band (got {got})")
            cases.append(Case("DOSE", item, "unsure child weight uses weight minus the margin", unsure))
    return cases


# ----------------------------------------------------------------------------- rules
def _trigger(snap: Snapshot, rule: Rule, avoid: tuple = ()) -> dict | None:
    """Profile changes that make `rule` apply, built from the bundle's own profile lists."""
    t, v = rule.target_type, rule.target_value
    terms = list(snap.terms.values())
    if t == "ALLERGY_GROUP":
        term = next((x for x in terms if x.kind == "ALLERGY" and x.allergy_group == v), None)
        return term and {"items": [{"kind": "ALLERGY", "termCode": term.code}]}
    if t == "CONDITION":
        return {"items": [{"kind": "CONDITION", "termCode": v}]}
    if t == "MEDICINE_CLASS":  # prefer a medication that does not share an ingredient (else DUP would block)
        options = [x for x in terms if x.kind == "MEDICATION" and v in x.medicine_classes]
        term = next((x for x in options if not set(x.ingredients) & set(avoid)), options[0] if options else None)
        return term and {"items": [{"kind": "MEDICATION", "termCode": term.code}]}
    if t == "PREGNANT":
        return {"sex": "F", "pregnancy": "YES"}
    if t == "BREASTFEEDING":
        return {"sex": "F", "breastfeeding": "YES"}
    if t == "ALCOHOL_REGULAR":
        return {"alcohol": "REGULAR"}
    if t == "SMOKING_CURRENT":
        return {"smoking": "CURRENT"}
    return None


def _offered(snap, illness, profile, months, code, kind="medicines") -> bool:
    rec = rules.recommend(snap, [illness], profile, months, {}, "fr")
    return code in [x["code"] for x in rec[kind]]


def _excluded_with_reason(snap, illness, profile, months, code) -> bool:
    rec = rules.recommend(snap, [illness], profile, months, {}, "fr")
    return any(e["code"] == code and e["reason"] for e in rec["exclusions"])


def _contra_cases(snap: Snapshot, gaps: list) -> list:
    """Each rule is tested on its own (`alone`), as the dose bands are: another valid rule on the same medicine
    (an age limit, say) must not make this rule's control case fail. Every term counts as checked there, so it is the
    rule that withholds the medicine and not the missing check (that one is the UNCHECKED group)."""
    cases = []
    checked = {code: replace(term, checked=True) for code, term in snap.terms.items()}
    for rule in snap.contraindications:
        alone = replace(snap, contraindications=[rule], terms=checked)
        meds = [m for m in snap.medicines.values() if m.otc and (
            (rule.subject_type == "MEDICINE" and m.code == rule.subject)
            or (rule.subject_type == "MEDICINE_CLASS" and m.medicine_class == rule.subject))]
        built = 0
        for med in meds:
            bands = [b for b in snap.dose_rules if b.medicine == med.code]
            for illness in [i for i, linked in snap.illness_medicines.items() if med.code in linked]:
                if not bands:
                    continue
                if rule.target_type == "AGE_BELOW_MONTHS":
                    limit = int(rule.target_value)
                    if limit < 1:
                        continue
                    below = next((b for b in bands if b.min_age_months < limit), bands[0])
                    above = next((b for b in bands if b.max_age_months >= limit), None)

                    def age_case(rule=rule, med=med, illness=illness, limit=limit, below=below, above=above,
                                 snap=alone):
                        months = max(0, min(limit - 1, below.max_age_months))
                        _expect(not _offered(snap, illness, _profile(weight=below.min_weight), months, med.code),
                                f"{med.code} is offered at {months} months despite {rule.code}")
                        if above is not None:
                            m = max(limit, above.min_age_months)
                            _expect(_offered(snap, illness, _profile(weight=above.min_weight), m, med.code),
                                    f"control: {med.code} is not offered at {m} months")
                    cases.append(Case("CONTRA", rule.code, f"{med.code} for {illness}, below {limit} months", age_case))
                    built += 1
                    continue
                trigger = _trigger(snap, rule, med.ingredients)
                if trigger is None:
                    continue
                band = bands[0]
                statuses = [("YES", trigger)]
                if rule.target_type in ("PREGNANT", "BREASTFEEDING"):  # "not sure" counts as yes (FR-12)
                    field = "pregnancy" if rule.target_type == "PREGNANT" else "breastfeeding"
                    statuses.append(("NOT_SURE", {"sex": "F", field: "NOT_SURE"}))
                for status, changes in statuses:
                    def blocks(rule=rule, med=med, illness=illness, band=band, changes=changes, snap=alone):
                        months, weight = band.min_age_months, band.min_weight
                        _expect(_offered(snap, illness, _profile(weight=weight), months, med.code),
                                f"control: {med.code} is not offered without the trigger of {rule.code}")
                        blocked = _profile(weight=weight, **changes)
                        _expect(not _offered(snap, illness, blocked, months, med.code),
                                f"{med.code} is still offered when {rule.code} applies")
                        _expect(_excluded_with_reason(snap, illness, blocked, months, med.code),
                                f"{med.code} is withheld without a reason (FR-34)")
                    cases.append(Case("CONTRA", rule.code, f"{med.code} for {illness} ({status})", blocks))
                    built += 1
        if not built:
            gaps.append({"group": "CONTRA", "item": rule.code,
                         "issue": "no illness offers a medicine of this rule with a dose band, so it cannot be tested"})
    return cases


def _remedy_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    for rule in snap.remedy_rules:
        built = 0
        for illness in [i for i, linked in snap.illness_remedies.items() if rule.subject in linked]:
            if rule.target_type == "AGE_BELOW_MONTHS":
                limit = int(rule.target_value)
                ok_age = max([limit] + [int(r.target_value) for r in snap.remedy_rules
                                        if r.subject == rule.subject and r.target_type == "AGE_BELOW_MONTHS"])

                def by_age(rule=rule, illness=illness, limit=limit, ok_age=ok_age):
                    if limit >= 1:
                        _expect(not _offered(snap, illness, _profile(), limit - 1, rule.subject, "remedies")
                                and _excluded_with_reason(snap, illness, _profile(), limit - 1, rule.subject),
                                f"{rule.subject} is not withheld at {limit - 1} months")
                    _expect(_offered(snap, illness, _profile(), ok_age, rule.subject, "remedies"),
                            f"control: {rule.subject} is not offered at {ok_age} months")
                cases.append(Case("REMEDY", rule.code, f"{illness}: below and at {limit} months", by_age))
                built += 1
                continue
            trigger = _trigger(snap, rule)
            if trigger is None:
                continue

            def blocks(rule=rule, illness=illness, trigger=trigger):
                _expect(_offered(snap, illness, _profile(), ADULT_MONTHS, rule.subject, "remedies"),
                        f"control: {rule.subject} is not offered without the trigger")
                _expect(not _offered(snap, illness, _profile(**trigger), ADULT_MONTHS, rule.subject, "remedies"),
                        f"{rule.subject} is still offered when {rule.code} applies")
            cases.append(Case("REMEDY", rule.code, f"{illness}: blocked by its trigger", blocks))
            built += 1
        if not built:
            gaps.append({"group": "REMEDY", "item": rule.code,
                         "issue": "no illness offers this remedy, so the rule cannot be tested"})
    return cases


def _rx_cases(snap: Snapshot, gaps: list) -> list:
    cases = []
    for code, illness, conditions in snap.prescription_patterns:
        alone = replace(snap, prescription_patterns=[(code, illness, conditions)])
        try:  # answers as the consultation stores them (numbers as numbers)
            answers = {q: consultation._validate_value(snap.questions[q], v) for q, v in conditions.items()}
        except consultation.ConsultationError:
            gaps.append({"group": "RX", "item": code, "issue": "a condition value is not an accepted answer"})
            continue

        def flagged(alone=alone, illness=illness, answers=answers, code=code):
            rec = rules.recommend(alone, [illness], _profile(), ADULT_MONTHS, answers, "fr")
            _expect(rec["prescriptionMayBeNeeded"], f"{code}: matching answers do not raise the prescription message")
            _expect(all(snap.medicines[m["code"]].otc for m in rec["medicines"]), "a prescription medicine is named")

        q0, v0 = next(iter(answers.items()))
        question = snap.questions[q0]
        other = next((v for v in ([YES, NO, UNSURE] if question.answer_type == "YES_NO_UNSURE"
                                  else [v0 + 1, v0 - 1, question.min, question.max]) if v is not None and v != v0
                      and _accepted(question, v)), None)

        def not_flagged(alone=alone, illness=illness, answers=answers, q0=q0, other=other, code=code):
            _expect(other is not None, f"{q0} has no other accepted answer")
            rec = rules.recommend(alone, [illness], _profile(), ADULT_MONTHS, {**answers, q0: other}, "fr")
            _expect(not rec["prescriptionMayBeNeeded"], f"{code}: raised although {q0} = {other!r}")

        cases += [Case("RX", code, "matching answers → prescription message", flagged),
                  Case("RX", code, "one answer different → no message", not_flagged)]
    return cases


# ----------------------------------------------------------------------------- recognised, not checked yet
def _unchecked_cases(snap: Snapshot, gaps: list) -> list:
    """A term that no pharmacist has classified withholds every medicine, with a reason, like an unknown text (I11-Q2).
    The rules are left out, so nothing else can withhold it."""
    med, illness, band, _ = next(iter(_doubled(snap)), (None, None, None, None))
    cases, alone = [], replace(snap, contraindications=[])
    for term in [t for t in snap.terms.values() if not t.checked]:
        if med is None:
            gaps.append({"group": "UNCHECKED", "item": term.code, "issue": "no medicine can be offered, so it cannot be tested"})
            continue

        def withheld(term=term):
            months, weight = band.min_age_months, band.min_weight
            _expect(_offered(alone, illness, _profile(weight=weight), months, med.code),
                    f"control: {med.code} is not offered without {term.code}")
            having = _profile(weight=weight, items=[{"kind": term.kind, "termCode": term.code}])
            rec = rules.recommend(alone, [illness], having, months, {}, "fr")
            _expect(not rec["medicines"], f"a medicine is offered although {term.code} is not checked")
            _expect(_excluded_with_reason(alone, illness, having, months, med.code),
                    f"{med.code} is withheld without a reason (FR-34)")
        cases.append(Case("UNCHECKED", term.code, "no medicine is shown", withheld))
    return cases


# ----------------------------------------------------------------------------- same active ingredient
def _doubled(snap: Snapshot) -> list:
    """TC-SAFE-DUP (§16.2: 1 per medicine): (medicine, illness, band, medication term) for each medicine a result can
    show (OTC, offered for an illness, with a dose band). The term is a listed medication that shares one of the
    medicine's ingredients. Where none is listed, a test-only one is made, so the check is proved before a reviewer
    adds such a medication to the list. The term is None when the medicine lists no ingredient: a coverage gap."""
    takes = {}
    for term in snap.terms.values():
        if term.kind == "MEDICATION":
            for ingredient in term.ingredients:
                takes.setdefault(ingredient, term)
    found = []
    for med in snap.medicines.values():
        illness = next((i for i, linked in snap.illness_medicines.items() if med.code in linked), None)
        band = next((b for b in snap.dose_rules if b.medicine == med.code), None)
        if not (med.otc and illness and band):
            continue
        term = next((takes[i] for i in med.ingredients if i in takes), None)
        if term is None and med.ingredients:
            term = Term(f"DUP_CHECK_{med.code}", "MEDICATION", {"fr": "Médicament de test", "ar": "دواء اختباري"},
                        "", (med.ingredients[0],), (), ())
        found.append((med, illness, band, term))
    return found


def _dup_cases(snap: Snapshot, gaps: list) -> list:
    """The medicine is withheld, with a reason, from a patient who already takes one of its ingredients, and
    offered to the same patient without it: one case for each listed medication that contains it, brands and
    combinations included. The rules are left out (`alone`) and every term counts as checked, so only the ingredient
    check can withhold it."""
    cases = []
    for med, illness, band, term in _doubled(snap):
        if term is None:
            gaps.append({"group": "DUP", "item": med.code,
                         "issue": "no active ingredient is listed, so a second medicine with the same one cannot be "
                                  "detected"})
            continue
        same = [t for t in snap.terms.values() if t.kind == "MEDICATION" and set(t.ingredients) & set(med.ingredients)]
        cases += [_dup_case(snap, med, illness, band, taken) for taken in same or [term]]
    return cases


def _dup_case(snap: Snapshot, med, illness: str, band: DoseRule, term: Term) -> Case:
    alone = replace(snap, contraindications=[], terms={**snap.terms, term.code: replace(term, checked=True)})

    def withheld():
        months, weight = band.min_age_months, band.min_weight
        _expect(_offered(alone, illness, _profile(weight=weight), months, med.code),
                f"control: {med.code} is not offered to a patient who takes nothing")
        taking = _profile(weight=weight, items=[{"kind": "MEDICATION", "termCode": term.code}])
        _expect(not _offered(alone, illness, taking, months, med.code),
                f"{med.code} is offered although {term.code} has the same active ingredient")
        _expect(_excluded_with_reason(alone, illness, taking, months, med.code),
                f"{med.code} is withheld without a reason (FR-34)")
    return Case("DUP", med.code, f"withheld while taking {term.code}", withheld)


def _accepted(question, value) -> bool:
    try:
        consultation._validate_value(question, value)
        return True
    except consultation.ConsultationError:
        return False


# ----------------------------------------------------------------------------- public interface
_BUILDERS = {"DANGER": _danger_cases, "DANGERWORD": _danger_word_cases, "SCREEN": _screening_cases,
             "DOSE": _dose_cases, "CONTRA": _contra_cases, "REMEDY": _remedy_cases, "RX": _rx_cases,
             "DUP": _dup_cases, "UNCHECKED": _unchecked_cases}


def _items(snap: Snapshot) -> list:
    """Every item that needs cases, as (group, item id)."""
    return ([("DANGER", s.code) for s in snap.danger_signs]
            + [("DANGERWORD", f"{s}/{lang}/{p}") for s, lang, p in snap.danger_terms]
            + [("SCREEN", f"{ill}/{q}") for ill, qs in snap.screening.items() for q in qs]
            + [("DOSE", band_id(b)) for b in snap.dose_rules]
            + [("CONTRA", r.code) for r in snap.contraindications]
            + [("REMEDY", r.code) for r in snap.remedy_rules]
            + [("RX", code) for code, _, _ in snap.prescription_patterns]
            + [("DUP", med.code) for med, _, _, _ in _doubled(snap)]
            + [("UNCHECKED", t.code) for t in snap.terms.values() if not t.checked])


def build(snap: Snapshot) -> tuple:
    """(cases, gaps). A builder that breaks is itself a gap: activation must not go ahead."""
    cases, gaps = [], []
    for group, builder in _BUILDERS.items():
        try:
            cases += builder(snap, gaps)
        except Exception as exc:  # fail closed
            gaps.append({"group": group, "item": "*", "issue": f"cases could not be built: {type(exc).__name__}: {exc}"})
    return cases, gaps


def case_counts(snap: Snapshot) -> Counter:
    return Counter((c.group, c.item) for c in build(snap)[0])


def coverage(snap: Snapshot) -> list:
    """FR-39 check 2: items without their minimum cases (empty = covered)."""
    cases, gaps = build(snap)
    counts = Counter((c.group, c.item) for c in cases)
    listed = {(g["group"], g["item"]) for g in gaps}
    for group, item in _items(snap):
        if (group, item) not in listed and counts[(group, item)] < MINIMUM[group]:
            gaps.append({"group": group, "item": item,
                         "issue": f"{counts[(group, item)]} case(s), {MINIMUM[group]} needed"})
    return gaps


def run(snap: Snapshot) -> dict:
    """FR-39 check 4: run every case; any exception is a failure, never a crash."""
    cases, gaps = build(snap)
    failed = []
    for case in cases:
        try:
            case.check()
        except CaseFailed as exc:
            failed.append({"group": case.group, "item": case.item, "case": case.name, "detail": str(exc)})
        except Exception as exc:  # fail closed: an engine error is a failed case
            failed.append({"group": case.group, "item": case.item, "case": case.name,
                           "detail": f"{type(exc).__name__}: {exc}"})
    for gap in gaps:
        if gap["item"] == "*":
            failed.append({"group": gap["group"], "item": "*", "case": "build", "detail": gap["issue"]})
    by_group = Counter(c.group for c in cases)
    return {"total": len(cases), "passed": len(cases) - sum(1 for f in failed if f["case"] != "build"),
            "failed": failed, "byGroup": {g: by_group[g] for g in GROUP_ORDER}}
