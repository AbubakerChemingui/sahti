"""Micro-benchmark of question selection (classifier.next_step) and reasons (classifier.reasons).

Times both on the DRAFT demo bundle (5 illnesses) and on a synthetic bundle the size of v1
(20 illnesses, 80 questions; random likelihoods, fixed seed), because question selection grows
with illnesses x questions x answers and the demo data is too small to show it. Prints the median
time per call in milliseconds. Usage, from the repo root:

    python scripts/perf/bench_classifier.py [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import clinical  # noqa: E402
from app.engine import classifier  # noqa: E402


def synthetic(base: clinical.Snapshot, n_illnesses: int = 20, n_questions: int = 80, seed: int = 7):
    rng = random.Random(seed)
    illnesses = {f"ILL_{i:02d}": {} for i in range(n_illnesses)}
    classes = list(illnesses) + [clinical.OUT_OF_SCOPE]
    likelihoods = {f"Q_{q:03d}": {c: rng.uniform(0.02, 0.98) for c in classes} for q in range(n_questions)}
    return replace(base, illnesses=illnesses, likelihoods=likelihoods, screening={})


def states(snap, depth: int, count: int, seed: int = 11):
    """`count` answer sets of `depth` YES/NO answers, as met in the middle of a consultation."""
    rng = random.Random(seed)
    screened = dict.fromkeys(snap.screening.get("ALL", []), clinical.NO)   # past the general screening (FR-47)
    codes = [q for q in snap.likelihoods if q not in screened]
    return [{**screened, **{q: rng.choice((clinical.YES, clinical.NO)) for q in rng.sample(codes, depth)}}
            for _ in range(count)]


def median_ms(fn, inputs, repeat: int = 3) -> float:
    samples = []
    for _ in range(repeat):
        for item in inputs:
            start = time.perf_counter()
            fn(item)
            samples.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(samples), 3)


def run() -> dict:
    demo = clinical.load_bundle("demo_v1")
    big = synthetic(demo)
    out = {}
    for label, snap, depth in (("demo (5 illnesses)", demo, 1), ("v1 size (20 x 80)", big, 8)):
        answer_sets = states(snap, depth, 40)
        top = {i: max(snap.illnesses, key=lambda c, a=a: classifier.probabilities(snap, a)[c])
               for i, a in enumerate(answer_sets)}
        out[label] = {
            "next_step_ms": median_ms(lambda a, s=snap: classifier.next_step(s, a, set()), answer_sets),
            "reasons_ms": median_ms(lambda i, s=snap, sets=answer_sets, t=top: classifier.reasons(s, sets[i], t[i]),
                                    list(range(len(answer_sets)))),
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json")
    args = parser.parse_args()
    result = run()
    print(f"{'data':<22}{'next_step ms':>14}{'reasons ms':>12}")
    for label, r in result.items():
        print(f"{label:<22}{r['next_step_ms']:>14}{r['reasons_ms']:>12}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
