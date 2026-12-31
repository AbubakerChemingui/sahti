"""Own-words text reader (SRS FR-41, AI-CAP-00) — MVP stand-in.

The design's text reader is a fine-tuned multilingual encoder (ADR-04). The bake-off chose mmBERT-base
(ADR 0012), but trained on the few draft descriptions it finds less than this **rule-based keyword
reader** (the "rule-based baseline" of AI-06), which keeps its place until enough descriptions exist.
Same interface: text in, yes/no labels for question-bank questions out, each one confirmed by the user
before use. It can only output codes of the active question bank; it never names a medicine, dose or
remedy.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.clinical import NO, YES, Snapshot
from app.engine.danger import normalise

_NEGATIONS = ("pas de ", "pas d'", "sans ", "aucun", "aucune", "ni ", "لا ", "ليس ", "بدون ", "ما عنديش", "ماعنديش", "مافماش")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_EMAIL = re.compile(r"\S+@\S+")
_PHONE = re.compile(r"(?:\+?216[\s.-]?)?\b\d{2}[\s.-]?\d{3}[\s.-]?\d{3}\b")


def _same_in(text: str) -> str:
    """One way to write the Arabic "in", which is a word or a joined letter: « ألم في الحلق », « ألم بالحلق »."""
    return re.sub(r"(^|\s)في\s+", r"\1ب", text)


def _keywords(snap: Snapshot) -> list:
    """Keywords come from the snapshot, so an imported version (stored in the database) works too."""
    return [(code, _same_in(normalise(keyword))) for code, _language, keyword in snap.keywords]


# Common Tunisian, Arabic and French first names (`I6-Q4`). A name that is also a word of a complaint is left out: « عمر »
# (age), « علي » (on me), « ليلى » (written like « ليلي », at night), « Claire » (clear urine), « Adam » (his apple).
_FIRST_NAMES = frozenset(normalise((Path(__file__).parents[1] / "first_names.txt").read_text(encoding="utf-8")).split())
_WORD = re.compile(r"[\w\u064b-\u0652-]+")   # with the Arabic vowel signs, and the hyphen of « Marie-Claire »


def is_first_name(word: str) -> bool:
    """A listed name, alone or behind one joined Arabic letter: « وأحمد » (and Ahmed), « ليوسف » (to Youssef)."""
    plain = normalise(word)
    return plain in _FIRST_NAMES or (len(plain) > 4 and plain[0] in "وفبلك" and plain[1:] in _FIRST_NAMES)


def redact(text: str, known_names: list) -> str:
    """Remove emails, phone numbers, the names in the user's profiles and common first names (FR-41 step 2, best effort)."""
    text = _EMAIL.sub("[…]", text)
    text = _PHONE.sub("[…]", text)
    for name in known_names:
        for part in (name or "").split():
            if len(part) >= 3:
                text = re.sub(re.escape(part), "[…]", text, flags=re.IGNORECASE)
    return _WORD.sub(lambda word: "[…]" if any(map(is_first_name, word[0].split("-"))) else word[0], text)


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

# Not a symptom of today: a vaccine, an illness of last month, a fever that is gone. Proposes nothing, never NO.
_NOT_NOW = re.compile(r"\bvaccin|\b(?:mois|semaine|annee|an) derni|\bplus maintenant|\bil y a (?:\w+ )?(?:mois|ans?)\b"
                      r"|لقاح|تلقيح|تطعيم|(?:الماضي|الماضيه|الفايت|الفايته)(?:\s|$)")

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
    if _NOT_NOW.search(clause):
        return _UNSURE
    if _negated(clause, position):
        return _UNSURE if _CANNOT.search(before) else NO
    after = clause[position + len(keyword):position + len(keyword) + 25]
    if _KEEPS_ON_AFTER.search(after):
        return YES
    return _UNSURE if _NEGATED_AFTER.search(after) else YES


# Numbers written in words, as `normalise` leaves them (no accents, ة → ه).
_NUMBER_WORDS = {
    "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "quinze": 15, "ثلاثه": 3, "ثلاث": 3, "اربعه": 4, "اربع": 4, "خمسه": 5, "خمس": 5, "سته": 6, "ست": 6,
    "douze": 12, "سبعه": 7, "سبع": 7, "ثمانيه": 8, "ثماني": 8, "تسعه": 9, "تسع": 9, "عشره": 10, "عشر": 10}
_COUNT = r"(\d{1,2}|" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + ")"
# « un jour sur deux » is no duration: "one day" counts only after "since", below.
_DAYS = re.compile(rf"(?<!\w)(?!une? ){_COUNT}\s*(?:jours?|jrs?|يوم|ايام)")
# Weeks and months count only after "since": « mon fils de 18 mois » is an age.
_SINCE = r"(?:depuis|ca fait|il y a|منذ|من)\s+(?:environ |presque |plus d[e'] ?|bientot |حوالي |اكثر من )?"
# "More than a week" is not 7 days: the rule "more than 7 days → see a doctor" would miss it.
_MORE_THAN = re.compile(r"plus d(?:e |')\s*$|اكثر من $")
_HOURS = re.compile(rf"{_SINCE}(\d{{1,3}})\s*(?:heures?|h\b|ساعه|ساعات)")
_LONG = ((7, re.compile(rf"{_SINCE}{_COUNT}\s*(?:semaines?|اسابيع|اسبوع)")),
         (30, re.compile(rf"{_SINCE}{_COUNT}\s*(?:mois|اشهر|شهر)")))
# Said without a number, most specific first: « أسبوعين » (two weeks) before « أسبوع » (one).
_SAID = ((2, re.compile(r"depuis avant[ -]hier|اول امس")), (0, re.compile(r"depuis (?:ce matin|cette nuit|quelques heures)|(?:منذ|من) (?:هذا )?الصباح")),
         (2, re.compile(r"من نهارين|ليا نهارين")), (14, re.compile(r"(?:ليا|هاذي|من) جمعتين")), (7, re.compile(r"(?:ليا|هاذي) جمعه")),
         (1, re.compile(r"depuis (?:hier|un jour)|من البارح|(?:منذ|من) (?:ال)?امس")),
         (2, re.compile(r"(?:منذ|من) (?:اكثر من )?يومين")), (14, re.compile(r"(?:منذ|من) (?:اكثر من )?اسبوعين")),
         (7, re.compile(r"(?:منذ|من) (?:اكثر من )?اسبوع")), (60, re.compile(r"(?:منذ|من) (?:اكثر من )?شهرين")), (30, re.compile(r"(?:منذ|من) (?:اكثر من )?شهر")))


def _count(written: str) -> int:
    return int(written) if written.isdigit() else _NUMBER_WORDS[written]


def read_numbers(text: str) -> dict:
    """Deterministic number reader: symptom duration in days (FR-41 step 3b). The user confirms it like the rest."""
    norm = normalise(text).translate(_ARABIC_DIGITS)
    for days, pattern in (*_LONG, (1, _DAYS)):
        if match := pattern.search(norm):
            more = 1 if _MORE_THAN.search(norm[:match.start(1)]) else 0
            return {"Q_DURATION_DAYS": _count(match.group(1)) * days + more}
    if match := _HOURS.search(norm):
        return {"Q_DURATION_DAYS": int(match.group(1)) // 24}
    for days, pattern in _SAID:
        if match := pattern.search(norm):
            return {"Q_DURATION_DAYS": days + ("اكثر من" in match.group())}
    return {}


# A body temperature: a number from 34 to 43 next to a word for fever, or to a degree sign. Never an age or a weight.
_T = r"(?<![\d.,])((?:3[4-9]|4[0-3])(?:[.,]\d)?)"
_NOT_T = r"(?![\d.,]*\d)(?!\s*(?:ans?|kg|kilos?|jours?|mois|heures?|h|semaines?|سن\w*|عام\w*|كغ|كيلو|يوم\w*|ايام|شهر\w*|ساع\w*|%)\b)"
_HEAT = r"(?:fievre|temperature|حرار\w*|سخان\w*|حمي|حمه)"
_TEMPERATURE = re.compile(rf"{_HEAT}\D{{0,20}}{_T}{_NOT_T}|{_T}\s*(?:°|degres?|de fievre|de temperature|درج\w*|حرار\w*|سخان\w*)")


def read_temperature(snap: Snapshot, text: str) -> dict:
    """Fever and high fever from a temperature. The two limits are clinical data (settings.csv); without them, nothing."""
    if not {"feverFrom", "highFeverAbove"} <= set(snap.settings):
        return {}
    norm = normalise(text).translate(_ARABIC_DIGITS).replace("٫", ".")
    said = [float((a or b).replace(",", ".")) for a, b in _TEMPERATURE.findall(norm)]
    if not said:
        return {}
    if max(said) < snap.setting("feverFrom"):
        return {"Q_FEVER": _UNSURE}   # « 37,2 de température »: the word alone would have proposed a fever
    return {"Q_FEVER": YES, "Q_HIGH_FEVER": YES if max(said) > snap.setting("highFeverAbove") else NO}


def convert(snap: Snapshot, text: str) -> list:
    """Labels for bank questions found in the text: [{"questionCode", "value"}], first match wins."""
    norm = _same_in(normalise(text))
    norm = norm.replace(" mais plus maintenant", " plus maintenant")   # one idea: "I had a fever but not any more"
    sentences = re.split(r"[.,;!?؟،]| mais | et | لكن", norm)
    # " و" is "and" joined to the next word, but also the first letter of words such as « وجهي » (my face): a keyword
    # that holds such a word is looked for before the cut, or it could never be found.
    clauses = [c for sentence in sentences for c in sentence.split(" و")]
    found: dict = {}
    for code, keyword in _keywords(snap):
        if code in found:
            continue
        for clause in sentences if re.search(r"(?:^|\s)و", keyword) else clauses:
            position = clause.find(keyword)
            if position >= 0:
                found[code] = _label(clause, position, keyword)
                break
    found.update(read_temperature(snap, text) | read_numbers(text))
    found = {code: value for code, value in found.items() if value is not _UNSURE and code in snap.questions}
    return [{"questionCode": q, "value": v} for q, v in found.items()]
