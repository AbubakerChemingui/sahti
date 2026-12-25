"""Raise the per-question thresholds and measure again (model-selection note §5 step 6, "if none reaches 0.90").

Re-scores the saved probabilities of each kept run; nothing is retrained. For each floor, every question's
threshold starts at that floor (instead of 0.70) and is raised on validation as before; the test set is then
scored. Exploratory: it reads the test set at several floors, so a floor picked from this table is informed by
the test set and must be confirmed on new data before it counts as a result.

Run from the repository root:  python -m ml.text_reader.rethreshold [--results-dir DIR]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data, metrics

RESULTS = data.HERE / "results"
FLOORS = (0.70, 0.80, 0.90, 0.95, 0.97, 0.99)


def rescore(probabilities: dict, records: list, floor: float) -> dict:
    """Mean test headline over the kept runs, with thresholds tuned from the given floor."""
    by_id = {r["id"]: r for r in records}
    golds = {name: [data.gold(by_id[i]) for i in ids] for name, ids in probabilities["ids"].items()}
    langs = {name: [by_id[i]["lang"] for i in ids] for name, ids in probabilities["ids"].items()}
    steps = tuple(s for s in metrics.THRESHOLD_STEPS if s >= floor) or (floor,)
    heads = []
    for run in probabilities["runs"]:
        thresholds = metrics.tune_thresholds(run["validation"], golds["validation"], steps=steps)
        test = metrics.score(golds["test"], metrics.predict(run["test"], thresholds), langs["test"])
        heads.append(metrics.headline(test))
    return metrics.average(heads)


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Re-score saved probabilities with higher threshold floors.")
    parser.add_argument("--results-dir", type=Path, default=RESULTS)
    folder = parser.parse_args(argv).results_dir
    records = data.load()
    out = {}
    print("| Candidate | Floor | Precision FR | Precision MSA | Gap | Recall |")
    print("|---|---|---|---|---|---|")
    for path in sorted(folder.glob("*.probabilities.json")):
        probabilities = json.loads(path.read_text(encoding="utf-8"))
        name = probabilities["candidate"]
        out[name] = {}
        for floor in FLOORS:
            m = rescore(probabilities, records, floor)
            out[name][f"{floor:.2f}"] = m
            cells = [("–" if m[k] is None else f"{m[k]:.3f}") for k in ("fr", "ar")]
            print(f"| {name} | {floor:.2f} | {cells[0]} | {cells[1]} | {m['gapPoints']} | {m['recall']:.3f} |")
    target = folder / "rethreshold.json"
    if target.is_symlink():
        raise SystemExit(f"{target} is a link; not writing through it")
    target.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
