"""Bake-off data: load and check the labelled descriptions, make and verify the frozen split (SRS AI-12).

descriptions.jsonl holds one description per line:
  {"id": "fr-001", "pair": 1, "lang": "fr", "group": "cold", "variant": "plain", "origin": "SYNTHETIC",
   "review": "DRAFT", "text": "...", "labels": {"Q_FEVER": "NO", "Q_RUNNY_NOSE": "YES"}}
A question missing from "labels" is NOT_MENTIONED. Pair n is one scenario written in French (fr-n) and in MSA
(ar-n). The split keeps both descriptions of a pair in the same set, so a translation of a test description
is never trained on.

Run from the repository root:
  python -m ml.text_reader.data            check the descriptions and the frozen split
  python -m ml.text_reader.data --freeze   write data/split.json, once, before any model is trained
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from collections import Counter
from pathlib import Path

from .labels import LANGUAGES, NO, NOT_MENTIONED, QUESTIONS, YES

HERE = Path(__file__).resolve().parent
DESCRIPTIONS = HERE / "data" / "descriptions.jsonl"
SPLIT = HERE / "data" / "split.json"

FIELDS = ("id", "pair", "lang", "group", "variant", "origin", "review", "text", "labels")
GROUPS = ("cold", "throat", "headache", "diarrhoea", "heartburn", "mixed")
VARIANTS = ("plain", "typo", "loanword")  # loanword: French words inside an MSA description
ORIGINS = ("SYNTHETIC", "GUIDELINE", "CLINICIAN")  # SRS §10.4
REVIEWS = ("DRAFT", "REVIEWED")
MAX_TEXT = 1000  # API-27: 1–1,000 characters once trimmed
SETS = ("train", "validation", "test")
SALT = "sahti-text-reader-bakeoff-v1"
TEST_EVERY = 3  # every 3rd pair in stratified order is a test pair: 50 of 150 pairs, 100 descriptions
VALIDATION_EVERY = 5  # then every 5th remaining pair is a validation pair: 20 pairs, 40 descriptions


def load(path: Path = DESCRIPTIONS) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_split(path: Path = SPLIT) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def gold(record: dict) -> dict:
    """The record's answer for every question: YES, NO or NOT_MENTIONED."""
    return {q: record["labels"].get(q, NOT_MENTIONED) for q in QUESTIONS}


def _check_record(r: dict) -> list:
    problems = []
    if r["lang"] not in LANGUAGES:
        problems.append(f"lang must be one of {LANGUAGES}")
    if not isinstance(r["pair"], int) or isinstance(r["pair"], bool) or r["pair"] < 1:
        problems.append("pair must be a whole number from 1")
    elif r["id"] != f"{r['lang']}-{r['pair']:03d}":
        problems.append(f"id must be {r['lang']}-{r['pair']:03d}")
    for field, allowed in (("group", GROUPS), ("variant", VARIANTS), ("origin", ORIGINS), ("review", REVIEWS)):
        if r[field] not in allowed:
            problems.append(f"{field} must be one of {allowed}")
    if r["variant"] == "loanword" and r["lang"] != "ar":
        problems.append("the loanword variant is for MSA descriptions with French words in them")
    if not isinstance(r["text"], str) or not r["text"].strip():
        problems.append("text is empty")
    elif len(r["text"].strip()) > MAX_TEXT:
        problems.append(f"text is longer than {MAX_TEXT} characters (API-27)")
    if not isinstance(r["labels"], dict):
        return problems + ["labels must be an object"]
    for q, value in r["labels"].items():
        if q not in QUESTIONS:
            problems.append(f"{q} is not a yes/no question of the bank")
        if value not in (YES, NO):
            problems.append(f"{q}: a label is YES or NO (leave the question out for NOT_MENTIONED)")
    return problems


def check(records: list) -> list:
    """Every problem in the descriptions, as readable lines; an empty list means the data can be used."""
    problems, seen, pairs = [], set(), {}
    for n, r in enumerate(records, 1):
        where = f"line {n} ({r.get('id', '?')})"
        missing = [k for k in FIELDS if k not in r]
        unexpected = [k for k in r if k not in FIELDS]
        if missing or unexpected:
            problems.append(f"{where}: missing fields {missing}, unexpected fields {unexpected}")
            continue
        problems += [f"{where}: {p}" for p in _check_record(r)]
        if r["id"] in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(r["id"])
        pairs.setdefault(r["pair"], []).append(r)
    for pair, members in pairs.items():
        languages = sorted(m["lang"] for m in members)
        if languages != sorted(LANGUAGES):
            problems.append(f"pair {pair}: needs one French and one MSA description, has {languages}")
        elif len({m["group"] for m in members}) > 1:
            problems.append(f"pair {pair}: both descriptions must have the same group")
    return problems


def _pairs(records: list) -> dict:
    pairs = {}
    for r in records:
        pairs.setdefault(r["pair"], []).append(r)
    return pairs


def _stratum(members: list) -> tuple:
    """A pair's stratum: its group and its variant (typo pairs are typo in both languages; loanword is MSA only)."""
    variants = {m["variant"] for m in members}
    variant = "typo" if "typo" in variants else "loanword" if "loanword" in variants else "plain"
    return members[0]["group"], variant


def make_split(records: list) -> dict:
    """Deterministic stratified split by pair: lists of description ids for train, validation and test.

    Pairs are ordered by stratum, then by a salted hash of the pair number; every 3rd pair is a test pair and
    every 5th of the others a validation pair, so each stratum is spread over the three sets.
    """
    pairs = _pairs(records)
    order = sorted(pairs, key=lambda p: (_stratum(pairs[p]), hashlib.sha256(f"{SALT}:{p}".encode()).hexdigest()))
    test = order[TEST_EVERY - 1::TEST_EVERY]
    rest = [p for p in order if p not in test]
    validation = rest[VALIDATION_EVERY - 1::VALIDATION_EVERY]
    train = [p for p in rest if p not in validation]
    return {name: sorted(m["id"] for p in chosen for m in pairs[p])
            for name, chosen in (("train", train), ("validation", validation), ("test", test))}


def content_hash(records: list) -> str:
    """SHA-256 of what is evaluated (id, language, text, labels), whatever the order of the records.

    Review status and origin are left out, so marking a description REVIEWED does not unfreeze the test set;
    changing its text or labels does.
    """
    lines = sorted(json.dumps({k: r[k] for k in ("id", "lang", "text", "labels")}, ensure_ascii=False,
                              sort_keys=True, separators=(",", ":")) for r in records)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def parts(records: list, split: dict) -> dict:
    """The records of each set, in id order."""
    by_id = {r["id"]: r for r in records}
    return {name: [by_id[i] for i in split[name] if i in by_id] for name in SETS}


def verify(records: list, split: dict) -> list:
    """Problems with the frozen split: every description in exactly one set, pairs kept together, test unchanged."""
    problems = []
    listed = [i for name in SETS for i in split[name]]
    if sorted(listed) != sorted(r["id"] for r in records):
        problems.append("the split does not list every description exactly once")
    sets_of_pair = {}
    for name in SETS:
        for i in split[name]:
            sets_of_pair.setdefault(i.split("-", 1)[-1], set()).add(name)
    crossing = sorted(p for p, names in sets_of_pair.items() if len(names) > 1)
    if crossing:
        problems.append(f"pairs split across sets: {crossing}")
    if content_hash(parts(records, split)["test"]) != split["testSha256"]:
        problems.append("the test descriptions changed after the split was frozen (testSha256 differs)")
    return problems


def freeze(records: list, path: Path = SPLIT, today: datetime.date | None = None) -> dict:
    """Write the split once. An existing split is never replaced: unfreezing is a deliberate, visible change."""
    if path.exists() or path.is_symlink():
        raise FileExistsError(f"{path.name} exists: the test set is frozen. To make a new split, delete it on "
                              "purpose and say why in docs/CHANGELOG.md.")
    split = make_split(records)
    frozen = {
        "about": "Frozen bake-off split (SRS AI-12). Do not edit by hand; see ml/text_reader/README.md.",
        "unit": "pair",
        "salt": SALT,
        "frozenOn": (today or datetime.date.today()).isoformat(),
        "counts": {name: len(ids) for name, ids in split.items()},
        "testSha256": content_hash(parts(records, split)["test"]),
        **split,
    }
    path.write_text(json.dumps(frozen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return frozen


def summary(records: list) -> dict:
    labels = Counter((q, v) for r in records for q, v in r["labels"].items())
    return {
        "descriptions": len(records),
        "byLanguage": dict(Counter(r["lang"] for r in records)),
        "byVariant": dict(Counter(f"{r['lang']}-{r['variant']}" for r in records)),
        "byGroup": dict(Counter(r["group"] for r in records)),
        "labels": {q: {YES: labels[q, YES], NO: labels[q, NO]} for q in QUESTIONS},
    }


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the bake-off descriptions and the frozen split.")
    parser.add_argument("--freeze", action="store_true", help="write data/split.json (once, before training)")
    args = parser.parse_args(argv)
    records = load()
    problems = check(records)
    if args.freeze and not problems:
        freeze(records)
    if not problems:
        if SPLIT.exists():
            split = load_split()
            problems = verify(records, split)
            print("split:", {name: len(split[name]) for name in SETS}, "test SHA-256:", split["testSha256"])
        else:
            problems = ["data/split.json is missing: run with --freeze before any training"]
    print(json.dumps(summary(records), ensure_ascii=False))
    for p in problems:
        print("PROBLEM:", p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
