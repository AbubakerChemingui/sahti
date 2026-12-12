"""Freeze the test set: record the SHA-256 of data/test.jsonl in data/test.sha256 (SRS AI-12).

    python ml/reader/freeze_test.py

Run this once, before any model is trained. evaluate.py and the tests refuse a test set whose hash
no longer matches. Re-freezing later is allowed only on purpose (e.g. adding descriptions for new
illnesses) — say so in docs/CHANGELOG.md, and never after looking at a model's errors on it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, file_hash, label_set, read_jsonl, validate_row  # noqa: E402

rows = read_jsonl(DATA_DIR / "test.jsonl")
labels = label_set()
bad = {r.get("id"): validate_row(r, labels) for r in rows if validate_row(r, labels)}
if bad:
    raise SystemExit(f"invalid test rows: {bad}")
digest = file_hash(DATA_DIR / "test.jsonl")
(DATA_DIR / "test.sha256").write_text(f"{digest}  test.jsonl\n", encoding="utf-8", newline="\n")
print(f"frozen {len(rows)} descriptions: {digest}")
