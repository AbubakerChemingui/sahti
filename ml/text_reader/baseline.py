"""Keyword-reader baseline: the app's current rule-based reader (backend/app/engine/reader.py), scored on the
same frozen split as the candidates, so the bake-off shows what the fine-tuned reader adds (AI-06).

Run from the repository root:  python -m ml.text_reader.baseline   → results/keyword_reader.json
It needs the backend, so the notebook carries the result file instead of running it.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

from . import data, metrics
from .labels import QUESTIONS

BACKEND = Path(__file__).resolve().parents[2] / "backend"
RESULTS = data.HERE / "results"
OUTPUT = RESULTS / "keyword_reader.json"


def keyword_reader():
    """read(text) → {questionCode: YES|NO} with the active clinical data's keywords, and that data's version."""
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    from app.clinical import load_bundle
    from app.engine.reader import convert

    snap = load_bundle("demo_v1")   # the question bank the descriptions were labelled with

    def read(text: str) -> dict:
        return {i["questionCode"]: i["value"] for i in convert(snap, text) if i["questionCode"] in QUESTIONS}

    return read, snap.version


def scores(records: list, split: dict) -> dict:
    """Validation and test scores of the keyword reader (deterministic: no timing)."""
    read, version = keyword_reader()
    out = {"clinicalData": version}
    for name, recs in data.parts(records, split).items():
        if name == "train":
            continue
        result = metrics.score([data.gold(r) for r in recs], [read(r["text"]) for r in recs], [r["lang"] for r in recs])
        out[name] = {"headline": metrics.headline(result), "score": result}
    return out


def latency_ms(texts: list) -> dict:
    read, _ = keyword_reader()
    times = []
    for text in texts:
        start = time.perf_counter()
        read(text)
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return {"medianMs": round(statistics.median(times), 3), "p95Ms": round(times[int(0.95 * (len(times) - 1))], 3),
            "descriptions": len(times), "device": "cpu"}


def evaluate(records: list, split: dict) -> dict:
    result = scores(records, split)
    test = result["test"]
    return {
        "kind": "baseline",
        "candidate": "keyword-reader",
        "model": f"rule-based keyword reader, clinical data {result['clinicalData']}",
        "parameters": 0,
        "sizeMb": 0.0,
        "testSha256": split["testSha256"],
        "validation": result["validation"],
        "test": {"mean": test["headline"], "runs": [{"seed": None, "thresholds": None, **test}]},
        "latency": latency_ms([r["text"] for r in data.parts(records, split)["test"]]),
    }


def main() -> int:
    records = data.load()
    split = data.load_split()
    problems = data.check(records) + data.verify(records, split)
    if problems:
        print("\n".join(f"PROBLEM: {p}" for p in problems))
        return 1
    result = evaluate(records, split)
    RESULTS.mkdir(exist_ok=True)
    if OUTPUT.is_symlink():
        raise SystemExit(f"{OUTPUT} is a link; not writing through it")
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    mean = result["test"]["mean"]
    print(f"keyword reader on test: precision FR {mean['fr']:.3f}, MSA {mean['ar']:.3f}, gap {mean['gapPoints']} "
          f"points, recall {mean['recall']:.3f} → {OUTPUT.relative_to(data.HERE)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
