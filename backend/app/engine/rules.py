"""Deterministic rules engine (SRS §6.4, FR-22, FR-24 – FR-34, FR-43, FR-45, FR-46). No AI.

Fixed order: candidates (approved OTC, linked to the illness) → safety filters (contraindications,
duplicates) → exact dose band (no calculation) → remedies with their own safety rules →
prescription-need patterns → remedies first.
"""
from __future__ import annotations

from app.clinical import DoseRule, Snapshot

# French: one, several. Arabic: one, two, 3–10, 11 and more (the noun changes with the number).
_UNIT_TEXT = {
    "TABLET": (("comprimé", "comprimés"), ("قرص", "قرصان", "أقراص", "قرصًا")),
    "ML": (("ml", "ml"), ("مل", "", "مل", "مل")),
    "SACHET": (("sachet", "sachets"), ("كيس", "كيسان", "أكياس", "كيسًا")),
    "SPRAY": (("pulvérisation dans chaque narine", "pulvérisations dans chaque narine"),
              ("بخة في كل فتحة أنف", "بختان في كل فتحة أنف", "بخات في كل فتحة أنف", "بخة في كل فتحة أنف")),
}
_AR_TIMES = ("مرة واحدة", "مرتين", "مرات", "مرة")
_AR_HOURS = ("ساعة واحدة", "ساعتان", "ساعات", "ساعة")
_AR_DAYS = ("يوم واحد", "يومان", "أيام", "يومًا")
_AR_AFTER_DAYS = ("يوم واحد", "يومين", "أيام", "يومًا")
_MOMENT_TEXT = {"MORNING": ("matin", "صباحًا"), "MIDDAY": ("midi", "ظهرًا"), "EVENING": ("soir", "مساءً"), "NIGHT": ("nuit", "ليلًا")}
_MEAL_TEXT = {"AFTER_MEAL": ("après le repas", "بعد الأكل"), "BEFORE_MEAL": ("avant le repas", "قبل الأكل"),
              "WITH_MEAL": ("pendant le repas", "مع الأكل"), "ANY": ("", "")}


def _number(value: float) -> str:
    """With a comma, as in French and in the Arabic of Tunisia (locales fr-TN and ar-TN): « 7,5 ml »."""
    return str(int(value)) if float(value).is_integer() else str(value).replace(".", ",")


def _arabic(value: float, forms: tuple) -> str:
    """The number with its noun as Arabic writes them: 1 and 2 are said by the noun itself."""
    one, two, few, many = forms
    if value in (1, 2):
        return one if value == 1 else two
    return f"{_number(value)} {few if 3 <= value <= 10 else many}"


def _arabic_dose(value: float, forms: tuple) -> str:
    """A dose always shows its digit too, so it cannot be misread: "1 قرص", "قرصان (2)"."""
    if value == 2 and forms[1]:
        noun, _, rest = forms[1].partition(" ")
        return f"{noun} (2) {rest}".strip()
    return f"{_number(value)} {forms[2] if 3 <= value <= 10 else forms[3] if value > 10 else forms[0]}"


def render_dose(rule: DoseRule, language: str) -> dict:
    """FR and AR text are rendered from the same numbers, so they can't disagree (ADR-22). Digits 0–9 in both."""
    french, arabic = _UNIT_TEXT[rule.unit]
    i = 0 if language == "fr" else 1
    moments = [_MOMENT_TEXT[m][i] for m in rule.moments]
    meal = _MEAL_TEXT.get(rule.meal, ("", ""))[i]
    if language == "fr":
        schedule = f"{rule.times_per_day} fois par jour : " + ", ".join(moments) + (f" — {meal}" if meal else "")
        limits = (f"au moins {rule.min_hours_between} h entre deux prises · {rule.max_days} "
                  f"jour{'s' if rule.max_days > 1 else ''} maximum")
        dose = f"{_number(rule.quantity)} {french[rule.quantity >= 2]}"
    else:
        schedule = f"{_arabic(rule.times_per_day, _AR_TIMES)} في اليوم: " + "، ".join(moments) + (f" — {meal}" if meal else "")
        limits = (f"{_arabic(rule.min_hours_between, _AR_HOURS)} على الأقل بين جرعتين · "
                  f"{_arabic(rule.max_days, _AR_DAYS)} كحد أقصى")
        dose = _arabic_dose(rule.quantity, arabic)
    return {"dose": dose, "schedule": schedule, "limits": limits}


def _profile_facts(profile: dict, snap: Snapshot) -> dict:
    """Coded facts used by the rules: allergy groups, conditions, current ingredients and classes."""
    allergy_groups, conditions, ingredients, classes, uncoded, unchecked = set(), set(), set(), set(), [], []
    for item in profile.get("items", []):
        term = snap.terms.get(item.get("termCode") or "")
        if term is None:
            uncoded.append(item)
            continue
        if not term.checked:
            unchecked.append(term)
        if term.kind == "ALLERGY":
            allergy_groups.add(term.allergy_group)
        elif term.kind == "CONDITION":
            conditions.add(term.code)
        elif term.kind == "MEDICATION":
            ingredients.update(term.ingredients)
            classes.update(term.medicine_classes)
    return {"allergy_groups": allergy_groups, "conditions": conditions, "ingredients": ingredients,
            "classes": classes, "uncoded": uncoded, "unchecked": unchecked, "unanswered": list(profile.get("unanswered", ()))}


def asks_pregnancy(sex: str | None, age_months: int) -> bool:
    """FR-12: pregnancy and breastfeeding are asked of women aged 12 to 55."""
    return sex == "F" and 12 * 12 <= age_months < 56 * 12


def _maybe(profile: dict, field: str, age_months: int) -> bool:
    """Pregnancy or breastfeeding: "not sure" counts as yes (FR-12). So does an answer that is missing although it is
    asked at this age, such as in a girl's profile saved before she was 12 (I10-Q4)."""
    answer = profile.get(field)
    if answer is None:
        return asks_pregnancy(profile.get("sex"), age_months)
    return answer != "NO"   # a value the app does not know can never open a medicine


def _rule_blocks(rule, facts: dict, profile: dict, age_months: int) -> bool:
    t, v = rule.target_type, rule.target_value
    if t == "ALLERGY_GROUP":
        return v in facts["allergy_groups"]
    if t == "CONDITION":
        return v in facts["conditions"]
    if t == "MEDICINE_CLASS":
        return v in facts["classes"]
    if t == "PREGNANT":
        return _maybe(profile, "pregnancy", age_months)
    if t == "BREASTFEEDING":
        return _maybe(profile, "breastfeeding", age_months)
    if t == "AGE_BELOW_MONTHS":
        return age_months < int(v)
    if t == "ALCOHOL_REGULAR":
        return profile.get("alcohol") == "REGULAR"
    if t == "SMOKING_CURRENT":
        return profile.get("smoking") == "CURRENT"
    return False


def outside_limits(snap: Snapshot, illness: str, age_months: int, sex: str) -> bool:
    """FR-46: the patient is outside the age/sex limits of this illness."""
    ill = snap.illnesses[illness]
    if not ill.min_age_months <= age_months <= ill.max_age_months:
        return True
    return ill.sex != "ANY" and ill.sex != sex


def prescription_illnesses(snap: Snapshot, illnesses: list, answers: dict) -> list:
    """The illnesses of `illnesses` whose prescription-need pattern the answers match (E-SAFE-006), in their order."""
    return [ill for ill in illnesses if any(ill == p_ill and all(answers.get(q) == v for q, v in cond.items())
                                            for _, p_ill, cond in snap.prescription_patterns)]


_UNCHECKED_ITEM = {"fr": "Un élément de votre profil n'a pas pu être vérifié.", "ar": "تعذر التحقق من عنصر في ملفك."}
_UNCHECKED_TERM = {"fr": "Un pharmacien doit d'abord vérifier un élément de votre profil.",
                   "ar": "يجب أن يتحقق صيدلي أولًا من عنصر في ملفك."}
_UNANSWERED_LIST = {"fr": "Votre profil est incomplet : allergies, maladies ou médicaments non indiqués.",
                    "ar": "ملفك غير مكتمل: لم تُذكر الحساسية أو الأمراض أو الأدوية."}
_SAME_INGREDIENT = {"fr": "Vous prenez déjà ce principe actif.", "ar": "أنت تتناول هذه المادة الفعالة بالفعل."}


def _dose_weight(snap: Snapshot, profile: dict, age_months: int) -> tuple[float, bool]:
    """The weight that chooses the dose band, and whether the uncertain-weight margin was used."""
    weight = float(profile["weightKg"])
    uncertain_weight = age_months < 216 and profile.get("weightUncertain")
    if uncertain_weight:  # I7-Q1: use the band of the lower weight so the dose cannot be too high
        weight = round(weight - snap.setting("uncertainWeightMarginKg"), 1)   # 17.9 - 3 is 14.899999…
    return weight, uncertain_weight


def _shared(table: dict, illnesses: list) -> list:
    """Codes linked to the first illness that every other illness of the group also has, in the first's order."""
    return [c for c in table.get(illnesses[0], []) if all(c in table.get(i, []) for i in illnesses[1:])]


def _medicine_exclusion(snap: Snapshot, med, facts: dict, profile: dict, age_months: int,
                        language: str) -> dict | None:
    """Why this OTC medicine is excluded for the profile (reasonCode for the metrics, §15.2, and the reason shown),
    or None if it is allowed (FR-26, FR-27, I6-Q2, I8-Q1, I10-Q2, I11-Q2)."""
    if facts["unanswered"]:   # nobody knows whether there is an allergy, an illness or a medicine
        return {"reasonCode": "UNANSWERED_LIST", "reason": _UNANSWERED_LIST[language]}
    # A medication, allergy or illness typed as free text can't be checked → no medicine (I6-Q2, I8-Q1).
    if facts["uncoded"]:
        return {"reasonCode": "UNCODED_ITEM", "reason": _UNCHECKED_ITEM[language]}
    if facts["unchecked"]:   # recognised, but nobody has said yet which medicines it allows (I11-Q2)
        return {"reasonCode": "UNCHECKED_TERM", "reason": _UNCHECKED_TERM[language]}
    blocked = [r for r in snap.contraindications
               if ((r.subject_type == "MEDICINE" and r.subject == med.code)
                   or (r.subject_type == "MEDICINE_CLASS" and r.subject == med.medicine_class))
               and _rule_blocks(r, facts, profile, age_months)]
    if blocked:
        return {"reasonCode": blocked[0].code, "reason": blocked[0].reason[language]}
    if set(med.ingredients) & facts["ingredients"]:
        return {"reasonCode": "SAME_INGREDIENT", "reason": _SAME_INGREDIENT[language]}
    return None


def _medicine_with_dose(snap: Snapshot, med, label: str, age_months: int, weight: float, language: str) -> dict | None:
    """The medicine with its exact dose band (FR-28), or None when no single band fits this age and weight."""
    bands = [r for r in snap.dose_rules if r.medicine == med.code and r.matches(age_months, weight)]
    if len(bands) != 1:
        return None  # no band for this age/weight (or a data error, prevented at import) → not shown
    band = bands[0]
    return {"code": med.code, "label": label, **render_dose(band, language),
            "timesPerDay": band.times_per_day, "moments": list(band.moments),
            "meal": band.meal, "minHoursBetween": band.min_hours_between, "maxDays": band.max_days}


def _medicines(snap: Snapshot, illnesses: list, facts: dict, profile: dict, age_months: int, weight: float,
               language: str) -> tuple[list, list]:
    """OTC medicines allowed for every illness of the group, with doses, and the excluded ones with a reason."""
    candidate_codes = set(snap.illness_medicines.get(illnesses[0], []))
    for ill in illnesses[1:]:
        candidate_codes &= set(snap.illness_medicines.get(ill, []))
    medicines, exclusions = [], []
    for code in sorted(candidate_codes):
        med = snap.medicines[code]
        if not med.otc:
            continue
        label = med.label[language]
        reason = _medicine_exclusion(snap, med, facts, profile, age_months, language)
        if reason is not None:
            exclusions.append({"code": code, "label": label, **reason})
            continue
        item = _medicine_with_dose(snap, med, label, age_months, weight, language)
        if item is not None:
            medicines.append(item)
    return medicines, exclusions


# What an unknown item could forbid (I6-Q2): the approved three for any item, and the illness rules for an illness.
_UNKNOWN_BLOCKS = {"ALLERGY": {"ALLERGY_GROUP", "MEDICINE_CLASS", "MEDICINE"},
                   "MEDICATION": {"ALLERGY_GROUP", "MEDICINE_CLASS", "MEDICINE"},
                   "CONDITION": {"ALLERGY_GROUP", "MEDICINE_CLASS", "MEDICINE", "CONDITION"}}
_LIST_KIND = {"allergies": "ALLERGY", "conditions": "CONDITION", "medications": "MEDICATION"}


def _remedy_exclusion(snap: Snapshot, code: str, facts: dict, profile: dict, age_months: int,
                      language: str) -> dict | None:
    """Why this remedy is not shown to this profile, or None if it is (FR-31, FR-11)."""
    own = [r for r in snap.remedy_rules if r.subject == code]
    blocked = next((r for r in own if _rule_blocks(r, facts, profile, age_months)), None)
    if blocked:
        return {"reasonCode": blocked.code, "reason": blocked.reason[language]}
    unknown = {i.get("kind", "CONDITION") for i in facts["uncoded"]} | {_LIST_KIND[f] for f in facts["unanswered"]}
    if any(r.target_type in _UNKNOWN_BLOCKS[kind] for r in own for kind in unknown):
        return {"reasonCode": "UNCODED_ITEM", "reason": _UNCHECKED_ITEM[language]}
    return None


def _remedies(snap: Snapshot, illnesses: list, facts: dict, profile: dict, age_months: int,
              language: str) -> tuple[list, list]:
    """Natural remedies allowed for every illness of the group, and the excluded ones with a reason (FR-31, FR-32)."""
    remedies, exclusions = [], []
    for code in _shared(snap.illness_remedies, illnesses):
        rem = snap.remedies[code]
        reason = _remedy_exclusion(snap, code, facts, profile, age_months, language)
        if reason is not None:
            exclusions.append({"code": code, "label": rem.label[language], **reason})
            continue
        remedies.append({"code": code, "label": rem.label[language], "instructions": rem.instructions[language]})
    return remedies, exclusions


def _follow_up(snap: Snapshot, illnesses: list, medicines: list, language: str) -> str:
    """See a doctor after the shortest medicine course, or the illness's follow-up days without medicine."""
    days = min([m["maxDays"] for m in medicines] or [min(snap.illnesses[i].follow_up_days for i in illnesses)])
    return {"fr": f"Si cela ne va pas mieux après {days} jour{'s' if days > 1 else ''}, ou si cela s'aggrave, consultez "
                  "un médecin.",
            "ar": f"إذا لم تتحسن بعد {_arabic(days, _AR_AFTER_DAYS)}، أو إذا ساءت الحالة، استشر طبيبًا."}[language]


def recommend(snap: Snapshot, illnesses: list, profile: dict, age_months: int, answers: dict,
              language: str) -> dict:
    """Remedies and medicines allowed for EVERY illness in `illnesses` (one illness, or the still-likely set)."""
    facts = _profile_facts(profile, snap)
    weight, uncertain_weight = _dose_weight(snap, profile, age_months)
    medicines, medicine_exclusions = _medicines(snap, illnesses, facts, profile, age_months, weight, language)
    remedies, remedy_exclusions = _remedies(snap, illnesses, facts, profile, age_months, language)
    return {
        "remedies": remedies,          # remedies always come first (FR-45)
        "medicines": medicines,
        # each with a reasonCode for the metrics (§15.2), kept out of the reply
        "exclusions": medicine_exclusions + remedy_exclusions,
        "noSafeMedicine": not medicines,
        "prescriptionMayBeNeeded": bool(prescription_illnesses(snap, illnesses, answers)),
        "followUp": _follow_up(snap, illnesses, medicines, language),
        "uncheckedProfileItems": [i.get("freeText") for i in facts["uncoded"]]
        + [term.label[language] for term in facts["unchecked"]],
        "weightUncertainUsed": bool(uncertain_weight),
    }
