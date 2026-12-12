"""Shared helpers for the own-words text reader work (SRS §10.0, OQ-07).

Everything here is plain standard-library Python so it runs on the laptop, in CI and in Colab.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # repository root
READER_DIR = Path(__file__).resolve().parent         # ml/reader
DATA_DIR = READER_DIR / "data"
RESULTS_DIR = READER_DIR / "results"
BUNDLE = ROOT / "backend" / "clinical_data" / "demo_v1"

YES, NO, NOT_MENTIONED = "YES", "NO", "NOT_MENTIONED"
CLASSES = (NOT_MENTIONED, YES, NO)                   # index 0 = not mentioned (the most common class)
LANGUAGES = ("fr", "ar")


def _csv(name: str) -> list:
    with (BUNDLE / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def label_set() -> list:
    """Bank questions the reader labels: YES/NO/UNSURE questions that are not danger-sign questions.

    Danger-sign questions are found by CMP-DANGER's lexicon and confirmed before any conversion
    (SRS FR-42); the reader must not be the thing that answers them. The list is read from the
    active bundle so it follows the question bank, in bank order.
    """
    danger = {row["questionCode"] for row in _csv("danger_signs.csv")}
    return [row["code"] for row in _csv("questions.csv")
            if row["answerType"] == "YES_NO_UNSURE" and row["code"] not in danger]


def read_jsonl(path: Path) -> list:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: Path, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def file_hash(path: Path) -> str:
    """SHA-256 of the file's bytes with line endings unified, so a Windows checkout gives the same hash."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def validate_row(row: dict, labels: list) -> list:
    """Problems with one dataset row (empty list = valid). Used by the tests and the scripts."""
    problems = []
    for key in ("id", "origin", "language", "text", "labels", "tags"):
        if key not in row:
            problems.append(f"missing {key}")
    if problems:
        return problems
    if row["origin"] not in ("SYNTHETIC", "CLINICIAN", "GUIDELINE"):
        problems.append(f"bad origin {row['origin']}")
    if row["language"] not in LANGUAGES:
        problems.append(f"bad language {row['language']}")
    if not 1 <= len(row["text"]) <= 1000:                # FR-41: 1–1,000 characters
        problems.append("text length outside 1–1000")
    for code, value in row["labels"].items():
        if code not in labels:
            problems.append(f"unknown question {code}")
        if value not in (YES, NO):                       # NOT_MENTIONED is the absence of a key
            problems.append(f"bad value {code}={value}")
    duration = row.get("durationDays")
    if duration is not None and not (isinstance(duration, int) and 0 <= duration <= 60):
        problems.append("durationDays outside 0–60")
    return problems
