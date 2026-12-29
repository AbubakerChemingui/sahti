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
    yield from _unjoined(key)[1:]   # « للبنسلين »
    if len(key) > 5 and key[-1] in "sx":
        yield key[:-1]   # « dolipranes »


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


_CLAUSE = re.compile(r"([.,;:!?؟،\n]| mais | لكن )")
_ALLERGIC = re.compile(r"allergi|intoleran|حساسي|تحسس")
_NOT_ME = {"pas", "aucun", "aucune", "sans", "ni", "jamais", "ليس", "لست", "بدون", "مش", "ماعنديش", "ما"}
# "لا" (no) is also in « لا أستطيع النوم » (I cannot sleep): it leaves a name out only next to it or before these verbs.
_HAVE = {"اعاني", "يعاني", "تعاني", "اشكو", "يشكو", "تشكو", "يوجد", "توجد"}
_TAKE = {"prends", "prend", "prenons", "اخذ", "ياخذ", "تاخذ", "ناخذ", "ناخو", "اتناول", "يتناول", "تتناول", "استعمل", "نستعمل"}
_WHEN = {"quand", "lorsque", "si", "que", "qu", "عندما", "اذا", "كي", "وقت"}
_EXCEPT = {"sauf", "excepte", "hormis", "part", "الا", "ماعدا", "سوي"}   # « aucune allergie sauf… », « … à part … »
_LIST = {"a", "au", "aux", "et", "من"}   # « allergique aux fraises, à la pénicilline »
# Arabic writes "and", "with", "to" and the article in one word with the name: والربو, بالسكري, للبنسلين.
_JOINED = ("و", "ب", "ل", "ف", "ال", "لل", "وب", "ول", "وال", "بال", "فال", "ولل", "وبال")
_LONGEST = 6   # words of the longest name worth looking for
# Alone in a profile list these words name an illness; inside a sentence they are everyday words or symptoms (heart,
# pressure, a sore, tightness, blood pressure).
_EVERYDAY = {"قلب", "ضغط", "قرحه", "ضيقه", "tension", "coeur", "ulcere"}


def _unjoined(word: str) -> list:
    """The word, then what is left of it without each small Arabic word written in front of it."""
    return [word, *(word[len(lead):] for lead in _JOINED if word.startswith(lead) and len(word) - len(lead) > 2)]


def _said_no(before: list) -> bool:
    """True when the words just before a name say that the user does not have it."""
    near = before[-3:]
    if _EXCEPT & set(near):
        return False
    near = [_unjoined(w)[-1] if w in ("وليس", "ولست", "وبدون", "ومش", "وما") else "لا" if w == "ولا" else w for w in near]
    return bool(_NOT_ME & set(near)) or near[-1:] == ["لا"] or any(a == "لا" and b in _HAVE | _TAKE for a, b in zip(near, near[1:], strict=False))


def _name_at(names: dict, words: list, i: int, kinds: tuple, symptoms) -> tuple:
    """The longest name that starts at this word: ((kind, code), how many words it has). (None, 1) when there is none."""
    for size in range(min(_LONGEST, len(words) - i), 0, -1):
        tries = [" ".join([first, *words[i + 1:i + size]]) for first in _unjoined(words[i])]
        tries += [name[:-1] for name in tries if len(name) > 5 and name[-1] in "sx"]   # « 2 dolipranes »
        for name in tries:
            if len(name) > 2 and name not in _EVERYDAY and name not in symptoms:
                for kind in kinds:
                    if (kind, name) in names:
                        return (kind, names[kind, name]), size
    return None, 1


def mentioned(names: dict, text: str, symptoms: frozenset | set = frozenset()) -> list:
    """The illnesses, allergies and medicines named inside a sentence: [(kind, code)], in the order of the text.

    An allergen counts only after a word such as "allergique": « j'ai mangé du poisson » names no allergy. After that
    word, a medicine is what the user cannot take, so it is looked for among the allergies, never as a treatment, until
    « et je prends ». A name just after "pas", "sans"… is left out, and so are `symptoms`: normalised names that are
    also words of the text reader ("constipation" is what the user has today, not a chronic illness)."""
    found, allergic, denied, separator = [], False, False, ""
    parts = _CLAUSE.split(text.lower())
    for n in range(0, len(parts), 2):
        words, i = normalise(parts[n]).split(), 0
        denied = denied and separator in (",", "،", ":")   # « pas allergique au lait mais aux œufs »
        listed = allergic and separator not in tuple(".;!?؟\n") and (len(words) <= 3 or words[0] in _LIST)
        allergic = listed
        while i < len(words):
            if _TAKE & set(_unjoined(words[i])) and not _WHEN & set(words[max(0, i - 3):i]):
                allergic = listed = False
            if _ALLERGIC.search(words[i]):
                allergic, denied = True, _said_no(words[:i])
            denied = denied and words[i] not in _EXCEPT
            kinds = ("CONDITION", "MEDICATION") if not allergic else ("ALLERGY", "CONDITION", "MEDICATION") if listed else ("ALLERGY", "CONDITION")
            hit, size = _name_at(names, words, i, kinds, symptoms)
            if hit and hit not in found and not (_said_no(words[:i]) or denied and hit[0] == "ALLERGY"):
                found.append(hit)
            i += size
        separator = parts[n + 1] if n + 1 < len(parts) else ""
    return found


def common_first(terms: list) -> list:
    """The list as it is shown before anything is typed."""
    return sorted(terms, key=lambda t: not t.quick)


def search(names: dict, terms: dict, kind: str, text: str) -> list:
    """The terms with a name that contains `text`: the exact name first, then those that start with it."""
    key, best = normalise(text), {}
    if not key:
        return []
    for (name_kind, name), code in names.items():
        if name_kind == kind and key in name:
            rank = 0 if name == key else 1 if name.startswith(key) else 2 if " " + key in name else 3
            best[code] = min(rank, best.get(code, rank))
    return sorted((terms[code] for code in best), key=lambda t: (best[t.code], not t.quick, len(t.ingredients)))


def matched_name(term, text: str, language: str) -> str | None:
    """The synonym that explains why `term` was found ("Doliprane" for paracetamol); None when its label shows it."""
    key = normalise(text)
    if not key or key in normalise(term.label[language]):
        return None
    hits = [s for s in term.synonyms if key in normalise(s)]
    return min(hits, key=lambda s: (not normalise(s).startswith(key), len(s))) if hits else None


def close_names(names: dict, terms: dict, kind: str, text: str, limit: int = 5) -> list:
    """The terms written almost like `text` ("diabet", "dolipranne"), for the user to choose from. Never used by
    itself: two medicines can differ by one letter."""
    key = normalise(text)
    if len(key) < 4:
        return []
    own = {name: code for (name_kind, name), code in names.items() if name_kind == kind}
    codes = [own[name] for name in difflib.get_close_matches(key, own, n=limit * 2, cutoff=0.78)]
    return [terms[code] for code in dict.fromkeys(codes)][:limit]
