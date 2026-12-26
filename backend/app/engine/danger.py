"""Deterministic danger detection (SRS FR-17, FR-18, FR-42, AI-09). No AI involved."""
from __future__ import annotations

import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:   # app.clinical checks the lexicon with this module
    from app.clinical import Snapshot

LEVEL_ORDER = {"NONE": 0, "URGENT": 1, "EMERGENCY": 2}


def check_answers(snap: Snapshot, answers: dict) -> list:
    """Codes of every danger sign whose rule matches the answers (OR across rules)."""
    return [d.code for d in snap.danger_signs if d.matches(answers)]


def highest_level(snap: Snapshot, codes: list, current: str = "NONE") -> str:
    """Highest level among `codes` and `current` — a danger level only ever goes up."""
    level = current
    for d in snap.danger_signs:
        if d.code in codes and LEVEL_ORDER[d.level] > LEVEL_ORDER[level]:
            level = d.level
    return level


def normalise(text: str) -> str:
    """Lower case, strip accents and Arabic diacritics, unify Arabic letter variants (FR-42)."""
    text = unicodedata.normalize("NFKD", text.lower().replace("œ", "oe"))   # "cœur" is often typed "coeur"
    text = "".join(c for c in text if not unicodedata.combining(c))
    for variants, plain in (("أإآ", "ا"), ("ى", "ي"), ("ة", "ه")):
        for v in variants:
            text = text.replace(v, plain)
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text)


# A lexicon entry is a phrase ("nuque raide") or a word group ("visage|langue + gonfl*|enfl*"): one word of every part,
# in any order, in the same sentence and close together. "|" separates choices, "*" ends the beginning of a word.
# People say one thing in many ways, and a phrase only finds the exact one. A wrong match costs one yes/no question.
WINDOW = 8
_AR_PREFIXES = [re.compile(p) for p in ("^[وف]", "^[وف]?[بلك]", "^[وف]?[بلك]?ال", "^[وف]?لل")]   # "and", "with", "the"


def is_group(phrase: str) -> bool:
    return any(mark in phrase for mark in ("+", "|", "*"))


def group(phrase: str) -> list:
    """[["visage", "langue"], ["gonfl*", "enfl*"]] — raises ValueError when a part or a choice is empty."""
    parts = [[normalise(choice.strip()) for choice in part.split("|")] for part in phrase.split("+")]
    for choice in (c for part in parts for c in part):
        if not re.fullmatch(r"\w+|\w{2,}\*", choice):
            raise ValueError(f"{choice!r} is not a word")
    return parts


def example(phrase: str) -> str:
    """The shortest text an entry must find."""
    return " ".join(part[0].rstrip("*") for part in group(phrase)) if is_group(phrase) else phrase


def _sentences(norm: str) -> list:
    """Every sentence as a list of words; an Arabic word comes with its forms without a joined "and", "with" or "the"."""
    return [[{w} | {short for p in _AR_PREFIXES if len(short := p.sub("", w)) >= 2} for w in re.findall(r"\w+", sentence)]
            for sentence in re.split(r"[.!?؟;]", norm)]


def _has_group(parts: list, sentence: list) -> bool:
    places = [[i for i, forms in enumerate(sentence)
               if any(f.startswith(c[:-1]) if c.endswith("*") else f == c for c in part for f in forms)] for part in parts]
    return all(places) and any(all(any(abs(i - j) <= WINDOW for j in other) for other in places[1:]) for i in places[0])


def scan_text(snap: Snapshot, text: str) -> list:
    """Danger signs with a lexicon entry in the raw own-words text."""
    norm = normalise(text)
    sentences = _sentences(norm)
    found = []
    for code, _language, phrase in snap.danger_terms:
        if code in found:
            continue
        if any(_has_group(group(phrase), s) for s in sentences) if is_group(phrase) else normalise(phrase) in norm:
            found.append(code)
    return found
