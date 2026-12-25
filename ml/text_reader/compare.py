"""Compare the bake-off results and apply the decision rule (model-selection note §5, steps 5–6).

Run from the repository root (in the notebook: python -m text_reader.compare):
  python -m ml.text_reader.compare   → a table, the decision, and results/bakeoff_summary.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data, metrics

RESULTS = data.HERE / "results"
SUMMARY = RESULTS / "bakeoff_summary.json"


def load_results(folder=RESULTS) -> dict:
    """Result files of models and baselines, by candidate name (probability and summary files are skipped)."""
    results = {}
    for path in sorted(folder.glob("*.json")):
        content = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(content, dict) and content.get("kind") in ("model", "baseline"):
            results[content["candidate"]] = content
    return results


def summarize(results: dict, test_sha256: str) -> dict:
    models = {n: r for n, r in results.items() if r["kind"] == "model"}
    decision = metrics.decide({n: {**r["test"]["mean"], "sizeMb": r["sizeMb"]} for n, r in models.items()})
    rows = [{"candidate": n, "kind": r["kind"], "model": r["model"], **r["test"]["mean"], "sizeMb": r["sizeMb"],
             "cpuMedianMs": r["latency"]["medianMs"],
             "chosenLearningRate": r.get("settings", {}).get("chosenLearningRate")}
            for n, r in sorted(results.items(), key=lambda item: (item[1]["kind"] != "model", item[0]))]
    other_test_sets = sorted(n for n, r in results.items() if r["testSha256"] != test_sha256)
    return {"testSha256": test_sha256, "decision": decision, "rows": rows,
            "resultsFromAnotherTestSet": other_test_sets,
            "thresholds": {"precisionMin": metrics.PRECISION_MIN, "gapMaxPoints": metrics.GAP_MAX_POINTS,
                           "recallMin": metrics.RECALL_MIN}}


def _cell(value, digits: int = 3) -> str:
    return "–" if value is None else f"{value:.{digits}f}"


def table(summary: dict) -> str:
    lines = ["| Candidate | Precision FR | Precision MSA | Gap (points) | Recall | Recall FR | Recall MSA | Size (MB) "
             "| CPU ms / description |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in summary["rows"]:
        lines.append(f"| {r['candidate']} | {_cell(r['fr'])} | {_cell(r['ar'])} | {_cell(r['gapPoints'], 2)} "
                     f"| {_cell(r['recall'])} | {_cell(r['recallFr'])} | {_cell(r['recallAr'])} "
                     f"| {_cell(r['sizeMb'], 1)} | {_cell(r['cpuMedianMs'], 1)} |")
    return "\n".join(lines)


def verdict(summary: dict) -> list:
    d = summary["decision"]
    lines = []
    if summary["resultsFromAnotherTestSet"]:
        lines.append(f"WARNING: scored on another test set: {', '.join(summary['resultsFromAnotherTestSet'])}")
    for name, reasons in d["notEligible"].items():
        lines.append(f"{name} is not eligible: {'; '.join(reasons)}")
    if d["winner"]:
        recall = "meets" if d["winnerMeetsRecall"] else "does not meet"
        lines.append(f"Winner: {d['winner']} (highest recall among {', '.join(d['eligible'])}); "
                     f"it {recall} the recall target of {metrics.RECALL_MIN}.")
    else:
        lines.append("No winner: no candidate reaches precision 0.90 in both languages with a gap of 5 points or "
                     "less. Per the plan, raise the per-question thresholds and measure again before switching model.")
    return lines


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the bake-off results and apply the decision rule.")
    parser.add_argument("--results-dir", type=Path, default=RESULTS, help="folder with the result files")
    folder = parser.parse_args(argv).results_dir
    results = load_results(folder)
    if not results:
        print("No results yet: run train (and baseline) first.")
        return 1
    summary = summarize(results, data.load_split()["testSha256"])
    output = folder / SUMMARY.name
    if output.is_symlink():
        raise SystemExit(f"{output} is a link; not writing through it")
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(table(summary))
    print()
    print("\n".join(verdict(summary)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
