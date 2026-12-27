"""Clinical data bundle: load, validate and hold one immutable version (SRS FR-39, §8.7).

All medical content lives in CSV files — nothing medical is hard-coded (AI_CONTEXT §5). A bundle
comes either from a folder under ``backend/clinical_data/<bundle>/`` (the DRAFT demo shipped with the
code) or from the administrator's import (API-22), stored in the database. Both go through
``load_files``, which checks the rules of §8.7 (all but rule 10, see the TODO in ``load_files``) and lists
**every** problem with its file, row and column, so the administrator can fix them all in one pass (AC-18).
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Callable

from app import terms
from app.engine import danger as danger_words

BUNDLE_DIR = Path(__file__).resolve().parent.parent / "clinical_data"
DEFAULT_BUNDLE = "demo_v2"
OUT_OF_SCOPE = "OUT_OF_SCOPE"
YES, NO, UNSURE = "YES", "NO", "UNSURE"


class BundleError(ValueError):
    """The bundle is invalid (SRS E-DATA-001).

    ``errors`` holds one ``{"file", "row", "column", "issue"}`` entry per problem (API-23); ``str()``
    joins the issues. ``row`` counts like a spreadsheet: the header is row 1.
    """

    def __init__(self, message: str, errors: list | None = None, column: str | None = None):
        super().__init__(message)
        self.column = column
        self.errors = errors if errors is not None else [
            {"file": None, "row": None, "column": column, "issue": message}]


@dataclass(frozen=True)
class Question:
    code: str
    text: dict  # {"fr": ..., "ar": ...}
    label: dict
    answer_type: str  # YES_NO_UNSURE | NUMBER
    min: float | None = None
    max: float | None = None
    unit: dict = field(default_factory=lambda: {"fr": "", "ar": ""})
    implies: tuple = ()   # questions that a YES here also answers with YES: a sore throat is a problem of the throat
    only_if: str = ""     # a NO to that question answers this one with NO: no fever, so no fever above 39 °C


@dataclass(frozen=True)
class Illness:
    code: str
    label: dict
    min_age_months: int
    max_age_months: int
    sex: str  # ANY | F | M
    follow_up_days: int


@dataclass(frozen=True)
class DangerSign:
    code: str
    level: str  # EMERGENCY | URGENT
    question: str
    operator: str  # IN | GT
    value: str
    message: dict
    stops: bool = False   # can be fatal: the consultation ends there, with nothing to take (I10-Q6)

    def matches(self, answers: dict) -> bool:
        if self.question not in answers:
            return False
        given = answers[self.question]
        if self.operator == "IN":
            return str(given) in self.value.split("|")
        if self.operator == "GT":
            try:
                return float(given) > float(self.value)
            except (TypeError, ValueError):
                return False
        return False


@dataclass(frozen=True)
class Medicine:
    code: str
    label: dict
    ingredients: tuple
    medicine_class: str
    form: str
    otc: bool


@dataclass(frozen=True)
class DoseRule:
    medicine: str
    min_age_months: int
    max_age_months: int
    min_weight: float
    max_weight: float
    quantity: float
    unit: str
    times_per_day: int
    moments: tuple
    meal: str
    min_hours_between: int
    max_days: int

    def matches(self, age_months: int, weight: float) -> bool:
        return (self.min_age_months <= age_months <= self.max_age_months
                and self.min_weight <= weight <= self.max_weight)


@dataclass(frozen=True)
class Rule:
    """A contraindication or remedy rule; the action is always BLOCK."""
    code: str
    subject_type: str  # MEDICINE | MEDICINE_CLASS | REMEDY
    subject: str
    target_type: str
    target_value: str
    reason: dict


@dataclass(frozen=True)
class Remedy:
    code: str
    label: dict
    instructions: dict


@dataclass(frozen=True)
class Term:
    code: str
    kind: str
    label: dict
    allergy_group: str
    ingredients: tuple
    medicine_classes: tuple
    synonyms: tuple
    checked: bool = True    # False: recognised, but no medicine is shown until a pharmacist has classified it (I11-Q2)
    quick: bool = False     # shown at once; the others are found by typing (SCR-05)


@dataclass
class Snapshot:
    """Read-only view of one clinical data version."""
    version: str
    review_status: str
    settings: dict
    illnesses: dict = field(default_factory=dict)
    questions: dict = field(default_factory=dict)
    likelihoods: dict = field(default_factory=dict)  # question -> {class: P(YES)}
    screening: dict = field(default_factory=dict)    # illness or ALL -> [question codes]
    danger_signs: list = field(default_factory=list)
    danger_terms: list = field(default_factory=list)  # (sign code, language, phrase)
    terms: dict = field(default_factory=dict)
    names: dict = field(default_factory=dict)      # (kind, normalised name) -> term code, for what the user types
    medicines: dict = field(default_factory=dict)
    illness_medicines: dict = field(default_factory=dict)
    dose_rules: list = field(default_factory=list)
    contraindications: list = field(default_factory=list)
    remedies: dict = field(default_factory=dict)
    illness_remedies: dict = field(default_factory=dict)
    remedy_rules: list = field(default_factory=list)
    prescription_patterns: list = field(default_factory=list)  # (code, illness, {q: value})
    keywords: list = field(default_factory=list)   # (question code, language, keyword) for the text reader
    content_hash: str = ""   # SHA-256 of the files: the exact version a reviewer signed
    bank_hash: str = ""      # SHA-256 of the question bank (codes, answer types, classes) — FR-39 check 3

    @property
    def classes(self) -> list:
        return list(self.illnesses) + [OUT_OF_SCOPE]

    def setting(self, key: str) -> float:
        return float(self.settings[key])


# Rule targets the rules engine applies (rules._rule_blocks). Anything else is refused at import:
# a rule the engine does not understand would otherwise load and never block (fail closed).
# TODO(abubaker): MEDICINE, AGE_ABOVE_MONTHS and SUBSTANCE are in the SRS §8.1 enum, but their
# meaning is not specified yet (for MEDICINE: is targetValue a Medicine code or a MEDICATION term
# code?). They stay refused until that is decided.
RULE_TARGETS = {"ALLERGY_GROUP", "CONDITION", "MEDICINE_CLASS", "PREGNANT", "BREASTFEEDING", "AGE_BELOW_MONTHS",
                "ALCOHOL_REGULAR", "SMOKING_CURRENT"}
DANGER_LEVELS = {"EMERGENCY", "URGENT"}
YES_NO_UNSURE = {"YES", "NO", "UNSURE"}


def _need_source(row: dict, what: str) -> None:
    """§8.7 rule 7: every clinical row cites where it comes from (DQ-02)."""
    if not (row.get("source") or "").strip():
        raise BundleError(f"{what} {row.get('code') or row.get('medicineCode')} has no source (§8.7 rule 7)",
                          column="source")


def _check_rule(snap: Snapshot, r: dict, subject_types: set) -> None:
    """§8.7 rule 2: a contraindication or remedy rule must name things that exist and that the engine can apply."""
    code, stype, subject = r["code"], r["subjectType"], r["subjectCode"]
    if stype not in subject_types:
        raise BundleError(f"rule {code}: subject type {stype} is not allowed here")
    known = {"MEDICINE": subject in snap.medicines,
             "MEDICINE_CLASS": any(m.medicine_class == subject for m in snap.medicines.values()),
             "REMEDY": subject in snap.remedies}[stype]
    if not known:
        raise BundleError(f"rule {code}: unknown subject {subject}")
    target, value = r["targetType"], r["targetValue"]
    if target not in RULE_TARGETS:
        raise BundleError(f"rule {code}: target type {target} is not supported by the rules engine")
    listed = snap.terms.values()
    if target == "CONDITION" and not (value in snap.terms and snap.terms[value].kind == "CONDITION"):
        raise BundleError(f"rule {code}: {value} is not a condition of the profile list")
    if target == "ALLERGY_GROUP" and not any(t.kind == "ALLERGY" and t.allergy_group == value for t in listed):
        raise BundleError(f"rule {code}: no allergy of the profile list has group {value}, so it could never apply")
    if target == "MEDICINE_CLASS" and not any(t.kind == "MEDICATION" and value in t.medicine_classes for t in listed):
        raise BundleError(f"rule {code}: no medication of the profile list has class {value}, so it could never apply")
    if target == "AGE_BELOW_MONTHS" and not value.strip().isdigit():
        raise BundleError(f"rule {code}: AGE_BELOW_MONTHS needs a whole number of months")
    _need_source(r, "rule")


def _check_danger_sign(snap: Snapshot, r: dict) -> None:
    """§8.7 rule 6: a danger sign the checker cannot evaluate would never fire, so it is refused."""
    code, question = r["code"], snap.questions.get(r["questionCode"])
    if question is None:
        raise BundleError(f"danger sign {code} uses unknown question")
    if r["level"] not in DANGER_LEVELS:
        raise BundleError(f"danger sign {code}: level {r['level']} must be EMERGENCY or URGENT")
    if r["operator"] == "IN":
        if question.answer_type == "YES_NO_UNSURE":
            for value in r["value"].split("|"):
                if value not in YES_NO_UNSURE:
                    raise BundleError(f"danger sign {code}: answer value {value} is not one of YES, NO, UNSURE")
    elif r["operator"] == "GT":
        if question.answer_type != "NUMBER":
            raise BundleError(f"danger sign {code}: GT needs a number question ({question.code} is {question.answer_type})")
        try:
            float(r["value"])
        except ValueError:
            raise BundleError(f"danger sign {code}: GT needs a number") from None
    else:
        raise BundleError(f"danger sign {code}: operator {r['operator']} is not supported (IN or GT)")
    _need_source(r, "danger sign")
    if r["stopsConsultation"] not in ("true", "false"):
        raise BundleError(f"danger sign {code}: stopsConsultation must be true or false", column="stopsConsultation")
    if r["stopsConsultation"] == "true" and r["level"] != "EMERGENCY":   # it sends the user to 190 / 198
        raise BundleError(f"danger sign {code}: only an EMERGENCY sign can stop the consultation", column="stopsConsultation")


# The files the engine reads. TODO(abubaker): SRS §8.7 also lists illness_defaults.csv, substances.csv
# and names.csv, which no code uses yet, and does not list symptom_likelihoods.csv and
# reader_keywords.csv, which the stand-in models need. Align the SRS list with this one.
COLUMNS = {
    "manifest.csv": ("bundleName", "preparedBy", "reviewStatus", "reviewerName", "notes"),
    "settings.csv": ("key", "value"),
    "illnesses.csv": ("code", "labelFr", "labelAr", "minAgeMonths", "maxAgeMonths", "sexRestriction",
                      "followUpDays"),
    "questions.csv": ("code", "textFr", "textAr", "answerType", "min", "max", "unit", "labelFr", "labelAr"),
    "symptom_likelihoods.csv": ("questionCode",),  # plus one column per illness and OUT_OF_SCOPE
    "screening_questions.csv": ("illnessCode", "questionCode", "order"),
    "danger_signs.csv": ("code", "level", "questionCode", "operator", "value", "messageFr", "messageAr", "source",
                         "stopsConsultation"),
    "danger_terms.csv": ("dangerSignCode", "language", "phrase"),
    "terms.csv": ("code", "kind", "labelFr", "labelAr", "allergyGroup", "activeIngredients", "medicineClass",
                  "synonyms", "checked", "quickPick"),
    "medicines.csv": ("code", "labelFr", "labelAr", "activeIngredients", "medicineClass", "form", "otc", "source"),
    "illness_medicines.csv": ("illness", "medicineCode"),
    "dose_rules.csv": ("medicineCode", "minAgeMonths", "maxAgeMonths", "minWeightKg", "maxWeightKg",
                       "doseQuantity", "doseUnit", "timesPerDay", "moments", "mealRelation", "minHoursBetween",
                       "maxDays", "source"),
    "contraindication_rules.csv": ("code", "subjectType", "subjectCode", "targetType", "targetValue",
                                   "reasonFr", "reasonAr", "source"),
    "natural_remedies.csv": ("code", "labelFr", "labelAr", "instructionsFr", "instructionsAr", "source"),
    "illness_remedies.csv": ("illness", "remedyCode"),
    "remedy_rules.csv": ("code", "subjectType", "subjectCode", "targetType", "targetValue", "reasonFr",
                         "reasonAr", "source"),
    "prescription_patterns.csv": ("code", "illnessCode", "conditions"),
    "reader_keywords.csv": ("questionCode", "language", "keyword"),
}
FILES = tuple(COLUMNS)
# The key column of each file, used for unique codes (§8.7 rule 2) and for the import diff (API-23).
KEYS = {"settings.csv": ("key",), "symptom_likelihoods.csv": ("questionCode",),
        "screening_questions.csv": ("illnessCode", "questionCode"), "danger_terms.csv": ("dangerSignCode", "language", "phrase"),
        "illness_medicines.csv": ("illness", "medicineCode"),
        "dose_rules.csv": ("medicineCode", "minAgeMonths", "maxAgeMonths", "minWeightKg", "maxWeightKg"),
        "illness_remedies.csv": ("illness", "remedyCode"), "reader_keywords.csv": ("questionCode", "language", "keyword"),
        "manifest.csv": ("bundleName",)}
# Settings the engine reads, with the range that makes the arithmetic meaningful (not clinical values:
# those stay in settings.csv). (low, high, low inclusive)
SETTINGS = {"uncertainThreshold": (0, 100, True), "stopTarget": (0, 100, False), "epsilon": (0, 1, False),
            "stillLikelyMass": (0, 1, False), "uncertainWeightMarginKg": (0, 200, True),
            "outOfScopePrior": (0, 1, False)}
# Settings a version may leave out. The two fever limits let the text reader understand « j'ai 39,5 »: without them it
# reads no temperature. outOfScopeStop: the probability of "outside the list" that ends the questions (FR-16).
OPTIONAL_SETTINGS = {"feverFrom": (35, 42, True), "highFeverAbove": (35, 42, True), "outOfScopeStop": (50, 100, True)}
# A cell a spreadsheet would evaluate as a formula (TC-ADV-04, OWASP "CSV injection").
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def key_of(name: str, row: dict) -> tuple:
    return tuple(row.get(c, "") for c in KEYS.get(name, ("code",)))


def content_hash(files: dict) -> str:
    """SHA-256 over the CSV files in name order — the same value the review workbook prints."""
    h = hashlib.sha256()
    for name in sorted(n for n in files if n.endswith(".csv")):
        h.update(name.encode())
        h.update(files[name])
    return h.hexdigest()


def bundle_files(folder: Path) -> dict:
    """Read a bundle folder as {file name: bytes}, the shape an upload has."""
    return {p.name: p.read_bytes() for p in sorted(Path(folder).iterdir()) if p.is_file()}


def parse_csv(name: str, data: bytes) -> list:
    """Decode and parse one file for the diff; raises BundleError if it is not UTF-8."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BundleError(f"{name} is not UTF-8 (§8.7 rule 1)") from None
    return list(csv.DictReader(io.StringIO(text, newline="")))


def _int(r: dict, column: str) -> int:
    try:
        return int(r[column])
    except ValueError:
        raise BundleError(f"{column} must be a whole number, got {r[column]!r}", column=column) from None


def _float(r: dict, column: str) -> float:
    try:
        return float(r[column])
    except ValueError:
        raise BundleError(f"{column} must be a number, got {r[column]!r}", column=column) from None


def _fr_ar(row: dict, prefix: str) -> dict:
    fr, ar = row.get(prefix + "Fr", "").strip(), row.get(prefix + "Ar", "").strip()
    if not fr or not ar:
        raise BundleError(f"{row.get('code') or prefix}: {prefix} must exist in French and Arabic",
                          column=prefix + ("Ar" if fr else "Fr"))
    return {"fr": fr, "ar": ar}


def _split(value: str) -> tuple:
    return tuple(v.strip().lower() for v in (value or "").split("|") if v.strip())


class _Loader:
    """Reads the files and collects every problem instead of stopping at the first (AC-18)."""

    def __init__(self, files: dict):
        self.files = files
        self.errors: list = []
        self.tables: dict = {}
        for name in sorted(files):
            if name not in COLUMNS:
                self.add(name, None, None, f"unexpected file {name}")
        for name in FILES:
            if name not in files:
                self.add(name, None, None, f"missing file {name} (§8.7 rule 1)")
                self.tables[name] = []
            else:
                self.tables[name] = self._parse(name, files[name])

    def add(self, file, row, column, issue) -> None:
        self.errors.append({"file": file, "row": row, "column": column, "issue": issue})

    def _parse(self, name: str, data: bytes) -> list:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            self.add(name, None, None, f"{name} is not UTF-8 (§8.7 rule 1, byte {exc.start})")
            return []
        if "\x00" in text:
            self.add(name, None, None, f"{name} contains a NUL character")
            return []
        reader = csv.reader(io.StringIO(text, newline=""))
        header = next(reader, None)
        if not header:
            self.add(name, 1, None, "empty file: the header row is missing")
            return []
        header = [h.strip() for h in header]
        missing = [c for c in COLUMNS[name] if c not in header]
        for column in missing:
            self.add(name, 1, column, "missing column")
        if missing:
            return []
        rows, seen = [], {}
        for number, values in enumerate(reader, start=2):
            if not any(v.strip() for v in values):
                continue  # blank line
            if len(values) != len(header):
                self.add(name, number, None, f"{len(values)} values, the header has {len(header)}")
            row = dict(zip(header, values + [""] * (len(header) - len(values)), strict=False))  # extra values: reported above
            for column, value in row.items():
                if value[:1] in _FORMULA_START:
                    self.add(name, number, column, f"cell starts with {value[:1]!r}: refused as a spreadsheet formula")
            key = key_of(name, row)
            if key in seen:
                self.add(name, number, None, f"duplicate code {'/'.join(key)} (also row {seen[key]}, §8.7 rule 2)")
            seen.setdefault(key, number)
            rows.append((number, row))
        return rows

    def each(self, name: str, handle: Callable[[dict], None], rows: list | None = None) -> None:
        for number, row in (self.tables[name] if rows is None else rows):
            self.at(name, number, handle, row)

    def at(self, name, number, handle, *args) -> None:
        try:
            handle(*args)
        except BundleError as exc:
            self.add(name, number, exc.column, str(exc))


def _bank_hash(snap: Snapshot) -> str:
    bank = {"questions": sorted((q.code, q.answer_type) for q in snap.questions.values()),
            "classes": sorted(snap.classes)}
    return hashlib.sha256(json.dumps(bank, ensure_ascii=False).encode()).hexdigest()


def load_bundle(name: str = DEFAULT_BUNDLE) -> Snapshot:
    """Load a bundle folder shipped with the code (the DRAFT demo)."""
    folder = BUNDLE_DIR / name
    if not folder.is_dir():
        raise BundleError(f"unknown clinical bundle {name}")
    return load_files(bundle_files(folder), version=name)


# ---------------------------------------------------------------------------- load_files stages
# Each stage reads one file of the bundle into the snapshot and records every problem in the loader, so one
# upload reports all its errors at once (UC-06 2a). The stages run in this order because later files refer to
# earlier ones (questions before likelihoods, medicines before dose rules, danger signs before danger terms).

def _manifest(ld: _Loader, files: dict) -> str:
    """manifest.csv: exactly one row; reviewStatus DRAFT or VALIDATED; VALIDATED needs a reviewer (§8.7 rule 8)."""
    rows = ld.tables["manifest.csv"]
    if "manifest.csv" in files and not rows and not any(e["file"] == "manifest.csv" for e in ld.errors):
        ld.add("manifest.csv", 2, None, "manifest.csv needs one data row (bundleName, reviewStatus, …)")
    if len(rows) > 1:
        ld.add("manifest.csv", rows[1][0], None, "manifest.csv has more than one data row")
    manifest = rows[0][1] if rows else {}
    status = manifest.get("reviewStatus", "").strip()
    if rows and status not in ("DRAFT", "VALIDATED"):
        ld.add("manifest.csv", 2, "reviewStatus", "reviewStatus must be DRAFT or VALIDATED")
    if status == "VALIDATED" and not manifest.get("reviewerName", "").strip():
        ld.add("manifest.csv", 2, "reviewerName", "a VALIDATED bundle needs a reviewer name (§8.7 rule 8)")
    return status


def _settings(ld: _Loader, snap: Snapshot) -> None:
    """settings.csv: every key of SETTINGS present, numeric and in its range."""
    def setting(r):
        snap.settings[r["key"]] = r["value"]
    ld.each("settings.csv", setting)
    numbers = {r["key"]: n for n, r in ld.tables["settings.csv"]}
    for key, (low, high, low_ok) in (SETTINGS | OPTIONAL_SETTINGS).items():
        if key not in snap.settings:
            if key in OPTIONAL_SETTINGS:
                continue
            ld.add("settings.csv", None, "key", f"setting {key} is missing")
            continue
        try:
            value = float(snap.settings[key])
        except ValueError:
            ld.add("settings.csv", numbers.get(key), "value", f"setting {key} must be a number")
            continue
        if not (low <= value <= high if low_ok else low < value <= high):
            ld.add("settings.csv", numbers.get(key), "value", f"setting {key} = {value} is out of range "
                                                              f"({'[' if low_ok else ']'}{low}, {high}])")


def _illness(snap: Snapshot, r: dict) -> None:
    snap.illnesses[r["code"]] = Illness(r["code"], _fr_ar(r, "label"), _int(r, "minAgeMonths"),
                                        _int(r, "maxAgeMonths"), r["sexRestriction"], _int(r, "followUpDays"))


def _question(snap: Snapshot, r: dict) -> None:
    if r["answerType"] not in ("YES_NO_UNSURE", "NUMBER"):
        raise BundleError(f"question {r['code']}: answerType must be YES_NO_UNSURE or NUMBER", column="answerType")
    snap.questions[r["code"]] = Question(
        r["code"], _fr_ar(r, "text"), _fr_ar(r, "label"), r["answerType"],
        _float(r, "min") if r["min"] else None, _float(r, "max") if r["max"] else None,
        {"fr": r["unit"], "ar": r.get("unitAr") or ""},   # without it, the Arabic question shows no unit
        tuple(c for c in (r.get("implies") or "").split("|") if c), r.get("onlyIf") or "")


def _likelihood(snap: Snapshot, r: dict) -> None:
    r = dict(r)
    q = r.pop("questionCode")
    if q not in snap.questions:
        raise BundleError(f"likelihood for unknown question {q}", column="questionCode")
    probs = {c: _float(r, c) for c in r}
    if set(probs) != set(snap.classes):
        raise BundleError(f"likelihood row {q} must cover every illness and {OUT_OF_SCOPE}")
    if not all(0 < p < 1 for p in probs.values()):
        raise BundleError(f"likelihoods of {q} must be strictly between 0 and 1")
    snap.likelihoods[q] = probs


def _check_screening_row(snap: Snapshot, r: dict) -> None:
    if r["questionCode"] not in snap.questions:
        raise BundleError(f"screening question {r['questionCode']} unknown", column="questionCode")
    if r["illnessCode"] not in ("ALL", OUT_OF_SCOPE) and r["illnessCode"] not in snap.illnesses:
        raise BundleError(f"screening for unknown illness {r['illnessCode']}", column="illnessCode")
    _int(r, "order")


def _screening(ld: _Loader, snap: Snapshot) -> None:
    """screening_questions.csv: per illness, ALL or OUT_OF_SCOPE, the questions in their `order` (FR-47)."""
    ordered = []
    for number, r in ld.tables["screening_questions.csv"]:
        with contextlib.suppress(BundleError):   # reported by _check_screening_row below
            ordered.append((_int(r, "order"), number, r))
    ld.each("screening_questions.csv", lambda r: _check_screening_row(snap, r))
    for _, _number, r in sorted(ordered, key=lambda x: (x[0], x[1])):
        if r["questionCode"] in snap.questions:
            snap.screening.setdefault(r["illnessCode"], []).append(r["questionCode"])


def _danger_sign(snap: Snapshot, r: dict) -> None:
    _check_danger_sign(snap, r)
    snap.danger_signs.append(DangerSign(r["code"], r["level"], r["questionCode"], r["operator"],
                                        r["value"], _fr_ar(r, "message"), r["stopsConsultation"] == "true"))


def _danger_term(snap: Snapshot, r: dict) -> None:
    if r["dangerSignCode"] not in {d.code for d in snap.danger_signs}:
        raise BundleError(f"danger term for unknown sign {r['dangerSignCode']}", column="dangerSignCode")
    if not r["phrase"].strip():
        raise BundleError("a danger term needs a phrase", column="phrase")
    if danger_words.is_group(r["phrase"]):
        try:
            danger_words.group(r["phrase"])
        except ValueError as error:
            raise BundleError(f"danger term {r['phrase']!r}: {error}", column="phrase") from None
    snap.danger_terms.append((r["dangerSignCode"], r["language"], r["phrase"].strip()))


def _term(snap: Snapshot, r: dict) -> None:
    for column in ("checked", "quickPick"):
        if r[column] not in ("true", "false"):
            raise BundleError(f"term {r['code']}: {column} must be true or false", column=column)
    term = Term(r["code"], r["kind"], _fr_ar(r, "label"), r["allergyGroup"], _split(r["activeIngredients"]),
                tuple(filter(None, r["medicineClass"].split("|"))), _split(r["synonyms"]),
                r["checked"] == "true", r["quickPick"] == "true")
    for name in sorted(terms.names_of(term)):   # one name, one term: what the user types must never be ambiguous
        owner = snap.names.setdefault((term.kind, name), term.code)
        if owner != term.code:
            raise BundleError(f"term {term.code}: the name \"{name}\" already belongs to {owner}", column="synonyms")
    snap.terms[term.code] = term


def _medicine(snap: Snapshot, r: dict) -> None:
    _need_source(r, "medicine")
    if r["otc"] not in ("true", "false"):
        raise BundleError(f"medicine {r['code']}: otc must be true or false", column="otc")
    snap.medicines[r["code"]] = Medicine(r["code"], _fr_ar(r, "label"), _split(r["activeIngredients"]),
                                         r["medicineClass"], r["form"], r["otc"] == "true")


def _illness_medicine(snap: Snapshot, r: dict) -> None:
    med = snap.medicines.get(r["medicineCode"])
    if med is None:
        raise BundleError(f"unknown medicine {r['medicineCode']}", column="medicineCode")
    if r["illness"] not in snap.illnesses:
        raise BundleError(f"unknown illness {r['illness']}", column="illness")
    if not med.otc:
        raise BundleError(f"{med.code} is not OTC and cannot be linked to an illness (FR-25)", column="medicineCode")
    snap.illness_medicines.setdefault(r["illness"], []).append(med.code)


def _dose_rule(snap: Snapshot, r: dict) -> None:
    if r["medicineCode"] not in snap.medicines:
        raise BundleError(f"dose rule for unknown medicine {r['medicineCode']}", column="medicineCode")
    _need_source(r, "dose rule")
    rule = DoseRule(r["medicineCode"], _int(r, "minAgeMonths"), _int(r, "maxAgeMonths"),
                    _float(r, "minWeightKg"), _float(r, "maxWeightKg"), _float(r, "doseQuantity"),
                    r["doseUnit"], _int(r, "timesPerDay"), tuple(m for m in r["moments"].split("|") if m),
                    r["mealRelation"], _int(r, "minHoursBetween"), _int(r, "maxDays"))
    if rule.quantity <= 0 or not rule.unit or rule.times_per_day < 1 or rule.max_days < 1 or not rule.moments:
        raise BundleError(f"dose rule for {rule.medicine} is incomplete (§8.7 rules 5 and 11)")
    snap.dose_rules.append(rule)


def _bands_overlap(a: DoseRule, b: DoseRule) -> bool:
    return (a.medicine == b.medicine
            and a.min_age_months <= b.max_age_months and b.min_age_months <= a.max_age_months
            and a.min_weight <= b.max_weight and b.min_weight <= a.max_weight)


def _dose_rules(ld: _Loader, snap: Snapshot) -> None:
    """dose_rules.csv: complete bands, never two overlapping bands for one medicine (§8.7 rules 5 and 11)."""
    dose_rows = []   # the CSV row number of each rule kept, for the overlap message
    for number, r in ld.tables["dose_rules.csv"]:
        before = len(snap.dose_rules)
        ld.at("dose_rules.csv", number, _dose_rule, snap, r)
        if len(snap.dose_rules) > before:
            dose_rows.append(number)
    rules = snap.dose_rules
    for i, a in enumerate(rules):
        for j in range(i + 1, len(rules)):
            if _bands_overlap(a, rules[j]):
                ld.add("dose_rules.csv", dose_rows[j], None,
                       f"overlapping dose bands for {a.medicine} (with row {dose_rows[i]}, §8.7 rule 5)")


def _contraindication(snap: Snapshot, r: dict) -> None:
    _check_rule(snap, r, {"MEDICINE", "MEDICINE_CLASS"})
    snap.contraindications.append(Rule(r["code"], r["subjectType"], r["subjectCode"], r["targetType"],
                                       r["targetValue"], _fr_ar(r, "reason")))


def _remedy(snap: Snapshot, r: dict) -> None:
    _need_source(r, "remedy")
    snap.remedies[r["code"]] = Remedy(r["code"], _fr_ar(r, "label"), _fr_ar(r, "instructions"))


def _illness_remedy(snap: Snapshot, r: dict) -> None:
    if r["remedyCode"] not in snap.remedies:
        raise BundleError(f"unknown remedy {r['remedyCode']}", column="remedyCode")
    if r["illness"] not in snap.illnesses:
        raise BundleError(f"unknown illness {r['illness']}", column="illness")
    snap.illness_remedies.setdefault(r["illness"], []).append(r["remedyCode"])


def _remedy_rule(snap: Snapshot, r: dict) -> None:
    _check_rule(snap, r, {"REMEDY"})
    snap.remedy_rules.append(Rule(r["code"], r["subjectType"], r["subjectCode"], r["targetType"],
                                  r["targetValue"], _fr_ar(r, "reason")))


def _pattern(snap: Snapshot, r: dict) -> None:
    try:
        conditions = dict(part.split("=") for part in r["conditions"].split("&"))
    except ValueError:
        raise BundleError(f"prescription pattern {r['code']}: conditions must read Q_CODE=VALUE&…",
                          column="conditions") from None
    if r["illnessCode"] not in snap.illnesses:
        raise BundleError(f"prescription pattern {r['code']}: unknown illness {r['illnessCode']}",
                          column="illnessCode")
    for q in conditions:
        if q not in snap.questions:
            raise BundleError(f"prescription pattern {r['code']}: unknown question {q}", column="conditions")
    snap.prescription_patterns.append((r["code"], r["illnessCode"], conditions))


def _keyword(snap: Snapshot, r: dict) -> None:
    if r["questionCode"] not in snap.questions:
        raise BundleError(f"keyword for unknown question {r['questionCode']}", column="questionCode")
    if not r["keyword"].strip():
        raise BundleError("a keyword needs a text", column="keyword")
    snap.keywords.append((r["questionCode"], r["language"], r["keyword"].strip()))


def _rows(file: str, handle: Callable[[Snapshot, dict], None]) -> Callable[[_Loader, Snapshot], None]:
    """A stage that reads every row of `file` with `handle(snap, row)`."""
    def stage(ld: _Loader, snap: Snapshot) -> None:
        ld.each(file, lambda r: handle(snap, r))
    return stage


_STAGES = (
    _settings,
    _rows("illnesses.csv", _illness),
    _rows("questions.csv", _question),
    _rows("symptom_likelihoods.csv", _likelihood),
    _screening,
    _rows("danger_signs.csv", _danger_sign),
    _rows("danger_terms.csv", _danger_term),
    _rows("terms.csv", _term),
    _rows("medicines.csv", _medicine),
    _rows("illness_medicines.csv", _illness_medicine),
    _dose_rules,
    _rows("contraindication_rules.csv", _contraindication),
    _rows("natural_remedies.csv", _remedy),
    _rows("illness_remedies.csv", _illness_remedy),
    _rows("remedy_rules.csv", _remedy_rule),
    _rows("prescription_patterns.csv", _pattern),
    _rows("reader_keywords.csv", _keyword),
)


def load_files(files: dict, version: str) -> Snapshot:
    """Parse and validate a bundle given as {file name: bytes}; raise BundleError listing every problem."""
    # TODO(abubaker): §8.7 rule 10 (every illness has an URGENT danger sign on symptom duration with an N set
    # by the reviewer) is not checked: danger signs have no illness column, so "per illness" cannot be read from
    # the data yet. The demo has one global sign (DS_LONG_DURATION). Decide how a sign is tied to an illness.
    ld = _Loader(files)
    snap = Snapshot(version=version, review_status=_manifest(ld, files), settings={})
    for stage in _STAGES:
        stage(ld, snap)
    for q in snap.questions.values():
        for other in filter(None, (*q.implies, q.only_if)):
            if other not in snap.questions or {q.answer_type, snap.questions[other].answer_type} != {"YES_NO_UNSURE"}:
                ld.add("questions.csv", None, "implies", f"question {q.code} refers to {other}, which is no yes/no question")
    for issue in _screening_issues(snap):
        ld.add("screening_questions.csv", None, None, issue)
    if ld.errors:
        raise BundleError("; ".join(e["issue"] for e in ld.errors), errors=ld.errors)
    snap.content_hash = content_hash(files)
    snap.bank_hash = _bank_hash(snap)
    return snap


def _screening_issues(snap: Snapshot) -> list:
    """§8.7 rule 9: general screening exists, every illness has screening, each is used by a danger sign."""
    issues = []
    if not snap.screening.get("ALL"):
        issues.append("at least one general (ALL) screening question is required")
    used = {d.question for d in snap.danger_signs}
    for illness in snap.illnesses:
        if not snap.screening.get(illness):
            issues.append(f"illness {illness} has no screening question (FR-47)")
    for questions in snap.screening.values():
        for q in questions:
            if q not in used:
                issues.append(f"screening question {q} is not used by any danger sign")
    return issues
