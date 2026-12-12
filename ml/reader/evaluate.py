"""Score a text reader on the frozen test set (SRS §10.0 acceptance thresholds, model-selection §5).

    python ml/reader/evaluate.py --reader keyword                      # the current MVP baseline
    python ml/reader/evaluate.py --predictions results/mmbert_test_predictions.jsonl --name mmbert-base

A prediction file has one line per test description: {"id": "te-fr-001", "items": [{"questionCode", "value"}]}
(the notebook writes it). Only YES/NO items count as proposed; anything else is ignored.

Metrics (an item is one (question, value) pair the reader proposes):
- precision = proposed items that match the gold label / all proposed items  (wrong answers are worse, I3-Q22)
- recall    = proposed items that match / all gold YES/NO items
The headline excludes the dialect descriptions (out of scope, risk MS-1); they are reported separately.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, NO, RESULTS_DIR, ROOT, YES, file_hash, label_set, read_jsonl  # noqa: E402

PRECISION_MIN, RECALL_MIN, GAP_MAX = 0.90, 0.70, 0.05   # I3-Q22, SRS §10.0 [Proposed], AI-11


def frozen_test() -> list:
    path = DATA_DIR / "test.jsonl"
    expected = (DATA_DIR / "test.sha256").read_text(encoding="utf-8").split()[0]
    if file_hash(path) != expected:
        raise SystemExit("test.jsonl does not match test.sha256: the test set is frozen (SRS AI-12). "
                         "Revert your change, or re-freeze deliberately with freeze_test.py and say so in the CHANGELOG.")
    return read_jsonl(path)


def keyword_predictions(rows: list) -> dict:
    """Run the MVP keyword reader (backend/app/engine/reader.py) on every test text."""
    sys.path.insert(0, str(ROOT / "backend"))
    from app.clinical import load_bundle
    from app.engine import reader
    snap = load_bundle()
    out = {}
    for row in rows:
        items = reader.convert(snap, row["text"])
        out[row["id"]] = {"items": items, "durationDays": reader.read_numbers(row["text"]).get("Q_DURATION_DAYS")}
    return out


def score(rows: list, preds: dict, labels: list) -> dict:
    """Counts per group: (language, question, tag) → tp / proposed / gold."""
    counts = defaultdict(lambda: {"tp": 0, "proposed": 0, "gold": 0})
    missing = [r["id"] for r in rows if r["id"] not in preds]
    if missing:
        raise SystemExit(f"no prediction for {len(missing)} test rows, e.g. {missing[:3]}")
    for row in rows:
        proposed = {i["questionCode"]: i["value"] for i in preds[row["id"]]["items"]
                    if i.get("value") in (YES, NO) and i.get("questionCode") in labels}
        group = "dialect" if "dialect" in row["tags"] else row["language"]
        keys = [group] + [f"tag|{t}" for t in row["tags"]]
        for code in labels:
            gold, guess = row["labels"].get(code), proposed.get(code)
            for key in keys + [f"q|{code}"] if group != "dialect" else keys:
                c = counts[key]
                c["gold"] += gold is not None
                c["proposed"] += guess is not None
                c["tp"] += guess is not None and guess == gold
    return counts


def pr(c: dict) -> tuple:
    p = c["tp"] / c["proposed"] if c["proposed"] else float("nan")
    r = c["tp"] / c["gold"] if c["gold"] else float("nan")
    return p, r


def duration_accuracy(rows: list, preds: dict) -> str:
    gold = [r for r in rows if r.get("durationDays") is not None and "dialect" not in r["tags"]]
    if not gold or "durationDays" not in next(iter(preds.values())):
        return "not measured (the predictions carry no durationDays)"
    right = sum(preds[r["id"]].get("durationDays") == r["durationDays"] for r in gold)
    wrong = sum(preds[r["id"]].get("durationDays") not in (None, r["durationDays"]) for r in gold)
    return f"{right}/{len(gold)} read correctly, {wrong} read wrong, {len(gold) - right - wrong} missed"


def report(name: str, rows: list, preds: dict, labels: list) -> str:
    counts = score(rows, preds, labels)
    fmt = lambda x: "–" if x != x else f"{x:.2f}"   # noqa: E731  (nan → dash)
    pf, rf = pr(counts["fr"])
    pa, ra = pr(counts["ar"])
    gap = abs(pf - pa) if pf == pf and pa == pa else float("nan")
    lines = [f"# Text reader evaluation — {name}", "",
             f"Test set: `ml/reader/data/test.jsonl`, sha256 `{file_hash(DATA_DIR / 'test.jsonl')[:16]}…`, "
             f"{len(rows)} descriptions ({sum('dialect' not in r['tags'] for r in rows)} scored, "
             f"{sum('dialect' in r['tags'] for r in rows)} dialect reported apart).", "",
             "## Headline", "", "| Language | Precision | Recall | Proposed | Gold items |", "|---|---|---|---|---|"]
    for lang, label in (("fr", "French"), ("ar", "MSA (incl. French words)")):
        p, r = pr(counts[lang])
        lines.append(f"| {label} | {fmt(p)} | {fmt(r)} | {counts[lang]['proposed']} | {counts[lang]['gold']} |")
    checks = [("Precision ≥ 0.90 in both languages", pf >= PRECISION_MIN and pa >= PRECISION_MIN),
              ("Recall ≥ 0.70 in both languages", rf >= RECALL_MIN and ra >= RECALL_MIN),
              ("FR–MSA precision gap ≤ 5 points", gap <= GAP_MAX)]
    lines += ["", f"FR–MSA precision gap: {fmt(gap)}", "", "| Acceptance check (SRS §10.0) | Result |", "|---|---|"]
    lines += [f"| {text} | {'✅ pass' if ok else '❌ fail'} |" for text, ok in checks]
    lines += ["", "## By question (French + MSA)", "", "| Question | Precision | Recall | Proposed | Gold |", "|---|---|---|---|---|"]
    for code in labels:
        c = counts[f"q|{code}"]
        p, r = pr(c)
        lines.append(f"| {code} | {fmt(p)} | {fmt(r)} | {c['proposed']} | {c['gold']} |")
    lines += ["", "## By kind of text", "", "| Kind | Precision | Recall | Gold items |", "|---|---|---|---|"]
    for tag in ("typo", "mixed", "dialect", "latin"):
        c = counts[f"tag|{tag}"]
        if c["gold"]:
            p, r = pr(c)
            lines.append(f"| {tag} | {fmt(p)} | {fmt(r)} | {c['gold']} |")
    lines += ["", f"Duration (number reader, FR-41 step 3b): {duration_accuracy(rows, preds)}.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--reader", choices=["keyword"])
    source.add_argument("--predictions", type=Path)
    parser.add_argument("--name", help="name used in the report file (default: reader name or file stem)")
    args = parser.parse_args()
    rows, labels = frozen_test(), label_set()
    if args.reader:
        preds, name = keyword_predictions(rows), args.name or "keyword-reader-1"
    else:
        preds = {p["id"]: p for p in read_jsonl(args.predictions)}
        name = args.name or args.predictions.stem
    text = report(name, rows, preds, labels)
    out = RESULTS_DIR / f"{name}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    print(f"(saved to {out.relative_to(ROOT)})")


if __name__ == "__main__":
    main()
