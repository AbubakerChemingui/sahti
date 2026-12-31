"""Profile validation (SRS FR-08 – FR-12, FR-44, §8.5) and conversion to the rules engine's view."""
from __future__ import annotations

import math
import re
from datetime import date

from app.clinical import Snapshot
from app.engine.consultation import ConsultationError, age_in_months
from app.engine.rules import asks_pregnancy
from app.terms import recognise

_NAME = re.compile(r"^[A-Za-zÀ-ÿ؀-ۿ' -]{2,80}$")
LIST_KINDS = {"allergies": "ALLERGY", "conditions": "CONDITION", "medications": "MEDICATION"}
# FR-44: a list of substance codes, NONE or PREFER_NOT_TO_SAY. The substance codes come from clinical data that
# does not exist yet, so only the two answers that need no list are accepted for now.
# TODO(abubaker), issue #52: OQ-17 — accept the substance codes of the active clinical data once the list is decided.
SUBSTANCE_ANSWERS = ("NONE", "PREFER_NOT_TO_SAY")


def _bad(field: str, issue: str, code: str = "E-VAL-001") -> ConsultationError:
    err = ConsultationError(code, 400, f"{field}: {issue}")
    err.details = [{"field": field, "issue": issue}]
    return err


def _choice(body: dict, field: str, options: tuple, required: bool = True):
    value = body.get(field)
    if value is None and not required:
        return None
    if value not in options:
        raise _bad(field, f"must be one of {', '.join(options)}")
    return value


def _is_adult(relation: str, years: int) -> bool:
    """A child's profile whose child has turned 18 follows the adult ranges (I10-Q5)."""
    return relation == "SELF" or years >= 18


def check_weight(weight: float, adult: bool) -> float:
    """§8.5: CHILD 8–150 kg, adult 30–300 kg (defaults, OQ-14), else E-VAL-002. Kept to 100 g, as the dose bands are
    (14.9, then 15 kg), and rounded down, so that no weight falls between two bands and none gets a larger dose."""
    low, high = (30, 300) if adult else (8, 150)
    if not low <= weight <= high:
        raise _bad("weightKg", f"must be {low}–{high} kg", "E-VAL-002")
    return math.floor(round(weight * 10, 6)) / 10


def _substance_use(value) -> list | None:
    """FR-44 (optional question): None when it was not answered. One answer only, and never an empty list."""
    if value is None:
        return None
    if len(value) != 1 or value[0] not in SUBSTANCE_ANSWERS:
        raise _bad("substanceUse", "must be [\"NONE\"] or [\"PREFER_NOT_TO_SAY\"] (substance list not decided yet)")
    return list(value)


def _full_name(body: dict) -> str:
    name = str(body.get("fullName", "")).strip()
    if not _NAME.match(name):
        raise _bad("fullName", "2–80 letters, spaces, hyphens or apostrophes")
    return name


def reconfirmed_weight(weight: float, profile: dict) -> float:
    """The weight re-confirmed before a consultation (SCR-15): same range as the profile's, because it chooses the
    dose band."""
    return check_weight(weight, _is_adult(profile["relation"], age_in_months(profile["dateOfBirth"]) // 12))


def _date_of_birth(body: dict, relation: str, saved_birth: str | None) -> tuple[date, int]:
    """The date of birth and the age in whole years; SELF 18–120, CHILD under 18 (§8.5). A child who has turned 18
    since the profile was saved (same date of birth) can still be edited (I10-Q5)."""
    try:
        born = date.fromisoformat(str(body.get("dateOfBirth")))
    except ValueError:
        raise _bad("dateOfBirth", "use YYYY-MM-DD") from None
    if born > date.today():
        raise _bad("dateOfBirth", "cannot be in the future", "E-VAL-002")
    years = age_in_months(born.isoformat()) // 12
    if relation == "SELF" and not 18 <= years <= 120:
        raise _bad("dateOfBirth", "your own profile must be 18–120 years old", "E-VAL-002")
    if relation == "CHILD" and years >= 18 and born.isoformat() != saved_birth:
        raise _bad("dateOfBirth", "a child profile must be under 18", "E-VAL-002")
    return born, years


def _weight(body: dict, adult: bool) -> float:
    try:
        weight = float(body.get("weightKg"))
    except (TypeError, ValueError):
        raise _bad("weightKg", "a number is required (FR-09)") from None
    return check_weight(weight, adult)


def _height(body: dict, adult: bool) -> float | None:
    """Optional: CHILD 50–200 cm, adult 120–230 cm (§8.5)."""
    height = body.get("heightCm")
    if height in (None, ""):
        return None
    try:
        height = float(height)
    except (TypeError, ValueError):
        raise _bad("heightCm", "must be a number") from None
    low, high = (120, 230) if adult else (50, 200)
    if not low <= height <= high:
        raise _bad("heightCm", f"must be {low}–{high} cm", "E-VAL-002")
    return height


def _list_item(field: str, kind: str, item: dict | None, snap: Snapshot) -> list:
    """One entry of the form: a code of the right kind from the active data, or a typed text, which becomes the terms
    it names; what is not recognised stays free text (FR-10, I11-Q1)."""
    code, text = (item or {}).get("termCode"), str((item or {}).get("freeText") or "").strip()
    if bool(code) == bool(text):
        raise _bad(field, "each item needs exactly one of termCode or freeText")
    if code:
        term = snap.terms.get(code)
        if term is None or term.kind != kind:
            raise _bad(field, f"unknown {kind.lower()} code {code}")
        return [{"termCode": code}]
    if len(text) > 100:
        raise _bad(field, "free text must be 1–100 characters")
    return recognise(snap.names, kind, text)


def _unique(items: list) -> list:
    """The items without repeats, in their order: "Doliprane" typed next to a ticked paracetamol is one item."""
    return [item for i, item in enumerate(items) if item not in items[:i]]


def _health_list(body: dict, field: str, kind: str, snap: Snapshot) -> tuple[list, bool]:
    """A list of at most 30 items and its "none" flag. Exactly one of the two: a list left blank is not an answer
    (§6.2 "explicit none", I10-Q2)."""
    items = body.get(field) or []
    if not isinstance(items, list) or len(items) > 30:
        raise _bad(field, "must be a list of at most 30 items")
    cleaned = _unique([found for item in items for found in _list_item(field, kind, item, snap)])
    if len(cleaned) > 30:   # one typed text can name several
        raise _bad(field, "must be a list of at most 30 items")
    none_flag = bool(body.get(field + "None", False))
    if none_flag and cleaned:
        raise _bad(field + "None", "cannot be true when items are listed")
    if not none_flag and not cleaned:
        raise _bad(field, f"list the items, or set {field}None to true")
    return cleaned, none_flag


def recognised(profile: dict, snap: Snapshot) -> dict:
    """A saved profile read with today's lists: a text typed before a name was added to them is recognised now."""
    lists = {field: _unique([found for item in profile.get(field, [])
                             for found in (recognise(snap.names, kind, item["freeText"]) if item.get("freeText") else [item])])
             for field, kind in LIST_KINDS.items()}
    return {**profile, **lists}


def with_labels(profile: dict, snap: Snapshot, language: str) -> dict:
    """The profile for the edit form (API-13): each coded item with its label, and whether a pharmacist has checked it.
    A code that the active data no longer has gets no label."""
    def shown(item: dict) -> dict:
        term = snap.terms.get(item.get("termCode") or "")
        return {**item, "label": term.label[language], "checked": term.checked} if term else item
    return {**profile, **{field: [shown(item) for item in profile.get(field, [])] for field in LIST_KINDS}}


def validate(body: dict, snap: Snapshot, saved: dict | None = None) -> dict:
    """Return the cleaned profile (API field names) or raise E-VAL-001 / E-VAL-002.

    Fields are checked in a fixed order, so the first problem reported does not depend on the request. `saved` is the
    profile being edited: its relation cannot change.
    """
    relation = saved["relation"] if saved else _choice(body, "relation", ("SELF", "CHILD"))
    name = _full_name(body)
    born, years = _date_of_birth(body, relation, saved["dateOfBirth"] if saved else None)
    adult = _is_adult(relation, years)
    sex = _choice(body, "sex", ("F", "M"))
    weight = _weight(body, adult)
    height = _height(body, adult)
    clean = {
        "relation": relation, "fullName": name, "dateOfBirth": born.isoformat(), "sex": sex,
        "weightKg": weight, "weightUncertain": bool(body.get("weightUncertain", False)), "heightCm": height,
        "smokingStatus": _choice(body, "smokingStatus", ("NEVER", "FORMER", "CURRENT")),
        "alcoholUse": _choice(body, "alcoholUse", ("NONE", "OCCASIONAL", "REGULAR")),
        "substanceUse": _substance_use(body.get("substanceUse")),   # P3: stored encrypted with the profile
    }
    if asks_pregnancy(sex, age_in_months(born.isoformat())):  # FR-12: required iff F and 12–55
        clean["pregnancyStatus"] = _choice(body, "pregnancyStatus", ("YES", "NO", "NOT_SURE"))
        clean["breastfeedingStatus"] = _choice(body, "breastfeedingStatus", ("YES", "NO", "NOT_SURE"))
    for field, kind in LIST_KINDS.items():
        clean[field], clean[field + "None"] = _health_list(body, field, kind, snap)
    return clean


def _blank_lists(profile: dict) -> list:
    """Lists left blank in a profile saved before a blank list was refused (I10-Q2)."""
    return [f for f in LIST_KINDS if not profile.get(f) and not profile.get(f + "None")]


def missing_answers(profile: dict) -> list:
    """What the profile must still say before it can be trusted: a list left blank, or pregnancy and breastfeeding for
    a girl who has turned 12 since it was saved. The app opens the profile on these first."""
    missing = _blank_lists(profile)
    if asks_pregnancy(profile["sex"], age_in_months(profile["dateOfBirth"])):
        missing += [f for f in ("pregnancyStatus", "breastfeedingStatus") if not profile.get(f)]
    return missing


def for_engine(profile: dict, snap: Snapshot) -> dict:
    """The rules engine's view: coded facts only, no name.

    TODO(abubaker), issue #52: FR-44 — pass substanceUse once SUBSTANCE contraindication rules exist (OQ-17). Then
    PREFER_NOT_TO_SAY, and a question left unanswered, must match every SUBSTANCE rule (treated as possible use).
    """
    profile = recognised(profile, snap)
    items = [{"kind": kind, **item} for field, kind in LIST_KINDS.items() for item in profile.get(field, [])]
    return {
        "dateOfBirth": profile["dateOfBirth"], "sex": profile["sex"], "weightKg": profile["weightKg"],
        "weightUncertain": profile.get("weightUncertain", False),
        "smoking": profile.get("smokingStatus"),
        "alcohol": profile.get("alcoholUse"),
        "pregnancy": profile.get("pregnancyStatus"),
        "breastfeeding": profile.get("breastfeedingStatus"),
        "items": items,
        "unanswered": _blank_lists(profile),
    }


def summary(profile_id: str, profile: dict, snap: Snapshot) -> dict:
    """Card view for the home screen."""
    months = age_in_months(profile["dateOfBirth"])
    profile = recognised(profile, snap)
    return {"profileId": profile_id, "relation": profile["relation"], "fullName": profile["fullName"],
            "ageYears": months // 12, "ageMonths": months, "sex": profile["sex"],
            "eligible": months >= 24,
            "uncodedItems": sum(1 for f in LIST_KINDS for i in profile.get(f, []) if "freeText" in i),
            "needsPregnancyCheck": asks_pregnancy(profile["sex"], months),
            "isChild": profile["relation"] == "CHILD"}
