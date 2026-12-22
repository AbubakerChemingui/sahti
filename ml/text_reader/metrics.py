"""Bake-off metrics and decision rule (SRS §10.0; model-selection note §5).

For each description and question the reader proposes YES or NO, or nothing (NOT_MENTIONED):
  precision = correct proposals / proposals
  recall    = correct proposals / gold answers that are YES or NO
A proposal is correct when it equals the gold answer, so proposing NO for a gold YES counts against precision
and not for recall. Precision and recall are counted over all (description, question) items of a language
("micro"); the mean over questions ("macro") is reported next to them.

Pure Python on purpose: the tests and the notebook use it without numpy.
"""
from __future__ import annotations

from .labels import LANGUAGES, NO, NOT_MENTIONED, QUESTIONS, YES

PRECISION_MIN = 0.90  # acceptance, I3-Q22
RECALL_MIN = 0.70  # acceptance [Proposed]
GAP_MAX_POINTS = 5.0  # FR–MSA precision gap, AI-11
THRESHOLD_STEPS = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 0.97, 0.99)  # starts at the 0.7 default of §10.0


def _ratio(numerator: int, denominator: int):
    return None if denominator == 0 else numerator / denominator


def _counts(golds: list, preds: list, questions) -> dict:
    proposed = correct = expected = 0
    for g, p in zip(golds, preds, strict=True):
        for q in questions:
            truth, guess = g.get(q, NOT_MENTIONED), p.get(q, NOT_MENTIONED)
            if guess != NOT_MENTIONED:
                proposed += 1
                correct += guess == truth
            expected += truth != NOT_MENTIONED
    return {"proposed": proposed, "correct": correct, "gold": expected,
            "precision": _ratio(correct, proposed), "recall": _ratio(correct, expected)}


def _mean(values: list):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def score(golds: list, preds: list, langs: list) -> dict:
    """Precision and recall overall ("all") and per language, per question, and the FR–MSA precision gap.

    golds and preds: one {questionCode: value} per description (a missing question is NOT_MENTIONED).
    """
    if not len(golds) == len(preds) == len(langs):
        raise ValueError("golds, preds and langs must have one entry per description")
    out = {}
    for name in ("all",) + LANGUAGES:
        keep = [i for i, lang in enumerate(langs) if name in ("all", lang)]
        g, p = [golds[i] for i in keep], [preds[i] for i in keep]
        block = _counts(g, p, QUESTIONS)
        per_question = {q: _counts(g, p, (q,)) for q in QUESTIONS}
        block["macroPrecision"] = _mean([c["precision"] for c in per_question.values()])
        block["macroRecall"] = _mean([c["recall"] for c in per_question.values()])
        block["descriptions"] = len(keep)
        block["perQuestion"] = per_question
        out[name] = block
    fr, ar = out["fr"]["precision"], out["ar"]["precision"]
    out["gapPoints"] = None if fr is None or ar is None else round(abs(fr - ar) * 100, 2)
    return out


def headline(result: dict) -> dict:
    """The numbers the decision rule uses, from one score() result."""
    return {"fr": result["fr"]["precision"], "ar": result["ar"]["precision"],
            "precision": result["all"]["precision"], "recall": result["all"]["recall"],
            "recallFr": result["fr"]["recall"], "recallAr": result["ar"]["recall"],
            "gapPoints": result["gapPoints"]}


def average(headlines: list) -> dict:
    """Mean of several runs (seeds). A number missing from any run leaves the mean missing.

    gapPoints is the gap between the mean French and mean MSA precisions (what the decision uses);
    meanRunGapPoints, the mean of each run's own gap, shows how much the gap moves from seed to seed.
    """
    out = {}
    for key in ("fr", "ar", "precision", "recall", "recallFr", "recallAr"):
        values = [h[key] for h in headlines]
        out[key] = None if not values or None in values else sum(values) / len(values)
    out["gapPoints"] = None if out["fr"] is None or out["ar"] is None else round(abs(out["fr"] - out["ar"]) * 100, 2)
    gaps = [h["gapPoints"] for h in headlines]
    out["meanRunGapPoints"] = None if not gaps or None in gaps else round(sum(gaps) / len(gaps), 2)
    out["runs"] = len(headlines)
    return out


def propose(probabilities: dict, threshold) -> str:
    """One question: propose the likelier of YES and NO if its probability reaches the threshold.

    probabilities: {"YES": p, "NO": p} (NOT_MENTIONED takes the rest). A threshold of None switches the
    question off: it is never proposed.
    """
    if threshold is None:
        return NOT_MENTIONED
    value = YES if probabilities[YES] >= probabilities[NO] else NO
    return value if probabilities[value] >= threshold else NOT_MENTIONED


def predict(probs: list, thresholds: dict) -> list:
    """Answers for each description, from per-question probabilities and thresholds."""
    return [{q: propose(item[q], thresholds[q]) for q in QUESTIONS} for item in probs]


def tune_thresholds(probs: list, golds: list, target: float = PRECISION_MIN, steps=THRESHOLD_STEPS) -> dict:
    """Per question: start at 0.70 and raise until precision on validation reaches the target (SRS §10.0).

    A question stops at the first step where it proposes nothing on validation (nothing left to correct). A
    question that is still below the target at the last step is switched off (None).
    """
    thresholds = {}
    for q in QUESTIONS:
        thresholds[q] = None
        for step in steps:
            guesses = [(propose(item[q], step), g.get(q, NOT_MENTIONED)) for item, g in zip(probs, golds, strict=True)]
            proposals = [(guess, truth) for guess, truth in guesses if guess != NOT_MENTIONED]
            if not proposals or sum(guess == truth for guess, truth in proposals) / len(proposals) >= target:
                thresholds[q] = step
                break
    return thresholds


def decide(candidates: dict) -> dict:
    """The bake-off decision rule (model-selection note §5, step 6).

    candidates: {name: {"fr": precision, "ar": precision, "gapPoints": points, "recall": recall, "sizeMb": size}}.
    Eligible: precision ≥ 0.90 in both languages and a gap ≤ 5 points. Winner: the highest recall; on a tie
    (equal to 3 decimals) the smaller model. No eligible model: no winner — per §5, raise the per-question
    thresholds and measure again before switching model.
    """
    not_eligible, eligible = {}, []
    for name, c in candidates.items():
        reasons = [f"no {lang} proposal on the test set, so no {lang} precision" if c[lang] is None
                   else f"{lang} precision {c[lang]:.3f} is below {PRECISION_MIN}"
                   for lang in LANGUAGES if c[lang] is None or c[lang] < PRECISION_MIN]
        if c["gapPoints"] is not None and c["gapPoints"] > GAP_MAX_POINTS:
            reasons.append(f"FR–MSA gap {c['gapPoints']} points is above {GAP_MAX_POINTS}")
        elif c["gapPoints"] is None and not reasons:
            reasons.append("FR–MSA gap unknown")
        if reasons:
            not_eligible[name] = reasons
        else:
            eligible.append(name)
    winner = min(eligible, key=lambda n: (-round(candidates[n]["recall"] or 0.0, 3), candidates[n]["sizeMb"], n),
                 default=None)
    return {
        "winner": winner,
        "eligible": sorted(eligible),
        "notEligible": not_eligible,
        "winnerMeetsRecall": None if winner is None else (candidates[winner]["recall"] or 0.0) >= RECALL_MIN,
    }
