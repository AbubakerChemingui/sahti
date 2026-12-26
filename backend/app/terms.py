"""Recognise what the user types in the profile lists (FR-10, FR-11, I11-Q1).

"doliprane 500", "allergique aux œufs" and "السكري" become the term of the active clinical data that has this label
or synonym, so the rules can check it. Nothing is guessed: only the writing may differ (accents, capitals, an article,
"je prends", the strength and the form of a medicine). What is not recognised stays free text and still blocks every
medicine (I6-Q2, I8-Q1); `close_names` proposes the nearest names, and only the user can choose one.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

_AR_LETTERS = str.maketrans({"ى": "ي", "ة": "ه", "ـ": None})
_NOT_WORD = re.compile(r"[^\w]+|_+")
_SEPARATORS = re.compile(r"[;،؛\n]+|(?<!\d)[,/+]+|[,/+]+(?!\d)")   # not the comma of "2,5 mg"
_AND = re.compile(r"\s+(?:et|and|ainsi que)\s+|\s+و\s*(?=\S)")

# Words around the name, removed one after the other from the start of the text (already normalised).
_LEAD = {
    "ALLERGY": ("allergie", "allergies", "allergique", "intolerance", "intolerant", "intolerante", "حساسيه", "من"),
    "CONDITION": ("maladie", "maladies", "probleme", "problemes", "antecedent", "antecedents", "مرض", "داء"),
    "MEDICATION": ("medicament", "medicaments", "traitement", "comprime", "comprimes", "sirop", "دواء", "علاج"),
}
_SMALL = {"je", "j", "ai", "suis", "prends", "prend", "fais", "une", "un", "le", "la", "les", "l", "de", "du", "des", "d",
          "a", "au", "aux", "mon", "ma", "mes", "عندي", "لدي", "انا", "اخذ", "اتناول"}
# What can follow the name of a medicine: its strength and its form. A word that is not here is never dropped, so
# "glucophage 850 mg aspirine" is not read as one medicine.
_TRAIL = {"mg", "g", "mcg", "µg", "ug", "ml", "ui", "cp", "cps", "comprime", "comprimes", "gelule", "gelules", "sirop",
          "sachet", "sachets", "effervescent", "effervescents", "creme", "gel", "spray", "goutte", "gouttes", "injection",
          "injections", "suppositoire", "suppositoires", "adulte", "adultes", "enfant", "enfants", "bebe", "nourrisson",
          "nourrissons", "lp", "ملغ", "غ", "مل", "حبوب", "شراب", "قرص"}
_NUMBER = re.compile(r"\d+(?:mg|g|mcg|µg|ug|ml|ui)?")


def normalise(text: str) -> str:
    """The same key for every way of writing one name: lower case, no accent or Arabic vowel mark, no punctuation, and
    no Arabic article ("السكري" and "سكري")."""
    text = text.lower().replace("œ", "oe").replace("æ", "ae")
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).translate(_AR_LETTERS)
    words = _NOT_WORD.sub(" ", text).split()
    return " ".join(w[2:] if w.startswith("ال") and len(w) > 4 else w for w in words)


def names_of(term) -> set:
    """The keys that name `term`: its two labels, each also without its text in brackets, and its synonyms."""
    labels = [*term.label.values(), *(re.sub(r"\s*\([^)]*\)", "", label) for label in term.label.values())]
    return {key for key in map(normalise, [*labels, *term.synonyms]) if key}


def _without_lead(key: str, kind: str) -> str:
    words = key.split()
    while len(words) > 1 and (words[0] in _SMALL or words[0] in _LEAD[kind]):
        words.pop(0)
    return " ".join(words)


def _spellings(text: str, kind: str):
    """The keys to look for, from the text as typed to the shortest one."""
    key = normalise(text)
    yield key
    key = _without_lead(key, kind)
    yield key
    words = key.split()
    while kind == "MEDICATION" and len(words) > 1 and (words[-1] in _TRAIL or _NUMBER.fullmatch(words[-1])):
        words.pop()
        yield " ".join(words)


def _one(names: dict, kind: str, text: str) -> str | None:
    return next((names[kind, key] for key in _spellings(text, kind) if (kind, key) in names), None)


def recognise(names: dict, kind: str, text: str) -> list:
    """`text` cut into its items, as ``{"termCode"}`` for a name of the list and ``{"freeText"}`` for the rest.

    `names` is ``Snapshot.names``. "diabète, hypertension" is always two items; "diabète et asthme" is cut only when
    both parts are names, because "et" can also be part of one name.
    """
    items = []
    whole = _one(names, kind, text)
    for part in [text] if whole else filter(str.strip, _SEPARATORS.split(text)):
        code = whole or _one(names, kind, part)
        if code:
            items.append({"termCode": code})
            continue
        codes = [_one(names, kind, piece) for piece in _AND.split(part)]
        items += [{"termCode": c} for c in codes] if all(codes) else [{"freeText": part.strip()}]
    return items


def search(terms: list, text: str) -> list:
    """The terms whose name contains `text`, those that start with it first. An empty text gives the whole list, the
    common ones first."""
    key = normalise(text)
    if not key:
        return sorted(terms, key=lambda t: not t.quick)
    ranked = []
    for term in terms:
        ranks = [0 if name == key else 1 if name.startswith(key) else 2 if " " + key in name else 3
                 for name in names_of(term) if key in name]
        if ranks:
            ranked.append((min(ranks), not term.quick, len(term.ingredients), term))
    return [r[-1] for r in sorted(ranked, key=lambda r: r[:-1])]


def matched_name(term, text: str, language: str) -> str | None:
    """The synonym that explains why `term` was found ("Doliprane" for paracetamol); None when its label shows it."""
    key = normalise(text)
    if not key or key in normalise(term.label[language]):
        return None
    hits = [s for s in term.synonyms if key in normalise(s)]
    return min(hits, key=lambda s: (not normalise(s).startswith(key), len(s))) if hits else None


def close_names(terms: list, text: str, limit: int = 5) -> list:
    """The terms written almost like `text` ("diabet", "dolipranne"), for the user to choose from. Never used by
    itself: two medicines can differ by one letter."""
    key = normalise(text)
    if len(key) < 4:
        return []
    owner = {name: term for term in terms for name in names_of(term)}
    found = []
    for name in difflib.get_close_matches(key, owner, n=limit * 2, cutoff=0.78):
        if owner[name] not in found:
            found.append(owner[name])
    return found[:limit]
