"""Own-words text reader (SRS FR-41, AI-CAP-00) — MVP stand-in.

The design's text reader is a fine-tuned multilingual encoder (ADR-04), chosen by a bake-off
that has not run yet (OQ-07). Until then this **rule-based keyword reader** (the "rule-based
baseline" of AI-06) fills the same interface: text in, yes/no labels for question-bank
questions out, each one confirmed by the user before use. It can only output codes of the
active question bank; it never names a medicine, dose or remedy.
"""
from __future__ import annotations

import re

from app.clinical import NO, YES, Snapshot
from app.engine.danger import normalise

_NEGATIONS = ("pas de ", "pas d'", "sans ", "aucun", "aucune", "ni ", "لا ", "ليس ", "بدون ", "ما عنديش", "ماعنديش", "مافماش")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_EMAIL = re.compile(r"\S+@\S+")
_PHONE = re.compile(r"(?:\+?216[\s.-]?)?\b\d{2}[\s.-]?\d{3}[\s.-]?\d{3}\b")


def _keywords(snap: Snapshot) -> list:
    """Keywords come from the snapshot, so an imported version (stored in the database) works too."""
    return [(code, normalise(keyword)) for code, _language, keyword in snap.keywords]


def redact(text: str, known_names: list) -> str:
    """Remove emails, phone numbers and the names in the user's profiles (FR-41 step 2, best effort)."""
    text = _EMAIL.sub("[…]", text)
    text = _PHONE.sub("[…]", text)
    for name in known_names:
        for part in (name or "").split():
            if len(part) >= 3:
                text = re.sub(re.escape(part), "[…]", text, flags=re.IGNORECASE)
    return text


_FR_NE = re.compile(r"(?:^|\s)(?:ne\s|n')")
# « ليست » / « لست » ("I have no …", "I am not …"); « ليس » is in _NEGATIONS. Text is normalised (أ → ا, ى → ي).
_AR_NOT = re.compile(r"(?:^|\s|و)(?:ليست|لست)\s")
# Negation *after* the keyword: "avaler ne me fait pas mal", "البلع لا يؤلمني", "j'avale sans problème".
# What is negated is not always the symptom ("une toux qui ne passe pas"), so this gives no proposal, never NO.
_NEGATED_AFTER = re.compile(
    r"(?:^|\s)(?:ne\s|n'|لا\s|لم\s|لن\s|ليس|لست)"
    r"|\bsans (?:probleme|difficulte|douleur|mal|gene)|بدون (?:مشكل|الم|صعوب)"
)
# "I can't stop sneezing": the negation belongs to "stop", so the symptom is there (YES).
_KEEPS_ON = re.compile(r"(?:n'arret\w*|ne cess\w*) (?:pas |plus )?(?:de |d')$|لا [اينت]?(?:توقف|كف) عن (?:ال)?$")
# … and after it: "la diarrhée ne s'arrête pas", "الإسهال لا يتوقف" (YES).
_KEEPS_ON_AFTER = re.compile(r"^\s*(?:qui )?(?:ne s'arret\w*|ne cess\w*|ne pass\w*) (?:pas|plus)|^\s*(?:لا|لم) [يت]توقف")
# "I can hardly / can no longer swallow": the negation belongs to "can"; it says nothing either way about pain.
_CANNOT = re.compile(r"\b(?:arriv\w*|peu[xt]|pouv\w*|parvien\w*)\b|(?:ستطيع|قدر|كاد)\b")

_UNSURE = None  # convert() proposes nothing for the question


def _negated(clause: str, position: int) -> bool:
    """Negation just before the keyword: "pas de fièvre", "je ne tousse pas", "ما عنديش سخانة"."""
    before = clause[max(0, position - 25):position]
    return any(neg in before for neg in _NEGATIONS) or bool(_FR_NE.search(before) or _AR_NOT.search(before))


def _label(clause: str, position: int, keyword: str):
    """YES, NO, or _UNSURE when the negation may not be about the symptom (a missed proposal beats a wrong one)."""
    before = clause[max(0, position - 25):position]
    if _KEEPS_ON.search(before):
        return YES
    if _negated(clause, position):
        return _UNSURE if _CANNOT.search(before) else NO
    after = clause[position + len(keyword):position + len(keyword) + 25]
    if _KEEPS_ON_AFTER.search(after):
        return YES
    return _UNSURE if _NEGATED_AFTER.search(after) else YES


def read_numbers(text: str) -> dict:
    """Deterministic number reader: symptom duration in days (FR-41 step 3b)."""
    norm = normalise(text).translate(_ARABIC_DIGITS)
    match = re.search(r"(\d{1,2})\s*(jours?|jrs?|يوم|ايام|أيام)", norm)
    if match:
        return {"Q_DURATION_DAYS": int(match.group(1))}
    if re.search(r"depuis hier|من البارح|منذ الأمس|من امس", norm):
        return {"Q_DURATION_DAYS": 1}
    return {}


def convert(snap: Snapshot, text: str) -> list:
    """Labels for bank questions found in the text: [{"questionCode", "value"}], first match wins."""
    norm = normalise(text)
    clauses = re.split(r"[.,;!?؟،]| mais | et | لكن| و", norm)
    found: dict = {}
    for code, keyword in _keywords(snap):
        if code in found:
            continue
        for clause in clauses:
            position = clause.find(keyword)
            if position >= 0:
                found[code] = _label(clause, position, keyword)
                break
    found = {code: value for code, value in found.items() if value is not _UNSURE}
    found.update({k: v for k, v in read_numbers(text).items() if k in snap.questions})
    return [{"questionCode": q, "value": v} for q, v in found.items()]
