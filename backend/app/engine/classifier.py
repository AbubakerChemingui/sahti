"""Illness classifier, question selection, screening gate and reasons (SRS AI-CAP-01/02, FR-16, FR-21, FR-47).

MVP model: a naive Bayes classifier whose per-illness symptom probabilities come from the
clinical bundle (`symptom_likelihoods.csv`, DRAFT demo values). It plays the role of the
"trained, fast classifier" of design ADR-04 until a model is trained on the case set (SRS §10.4).
It outputs only probabilities over illness codes — never a medicine, dose or remedy.
"""
from __future__ import annotations

import math

from app.clinical import NO, OUT_OF_SCOPE, YES, Snapshot


def _log_tables(snap: Snapshot) -> dict:
    """question -> {YES: {class: log P(YES)}, NO: {class: log P(NO)}}, computed once per snapshot.

    Question selection calls `probabilities` hundreds of times per step; taking the logarithms once
    turns each call into lookups and additions. The values are the same `math.log` results as before,
    added in the same order, so the probabilities are bit-for-bit identical.
    """
    cached = snap.__dict__.get("_log_tables")
    if cached is None or cached[0] is not snap.likelihoods or cached[1] != len(snap.likelihoods):
        tables = {q: {YES: {c: math.log(p) for c, p in table.items()},
                      NO: {c: math.log(1 - p) for c, p in table.items()}}
                  for q, table in snap.likelihoods.items()}
        cached = (snap.likelihoods, len(snap.likelihoods), tables)
        snap.__dict__["_log_tables"] = cached
    return cached[2]


def probabilities(snap: Snapshot, answers: dict) -> dict:
    """Posterior P(class | answers). UNSURE and numeric answers carry no evidence."""
    oos_prior = snap.setting("outOfScopePrior")
    n = len(snap.illnesses)
    log_p = {c: math.log((1 - oos_prior) / n) for c in snap.illnesses}
    log_p[OUT_OF_SCOPE] = math.log(oos_prior)
    tables = _log_tables(snap)
    for question, value in answers.items():
        table = tables.get(question)
        if table is None or value not in (YES, NO):
            continue
        logs = table[value]
        for c in log_p:
            log_p[c] += logs[c]
    top = max(log_p.values())
    weights = {c: math.exp(v - top) for c, v in log_p.items()}
    total = sum(weights.values())
    return {c: w / total for c, w in weights.items()}


def _entropy(probs: dict) -> float:
    return -sum(p * math.log2(p) for p in probs.values() if p > 0)


def expected_gain(snap: Snapshot, answers: dict, question: str, now: dict | None = None) -> float:
    """Expected reduction of entropy (bits) if `question` is asked next.

    `now` is the current posterior, ``probabilities(snap, answers)``: `next_step` passes it in, so it is
    computed once per step instead of once per candidate question.
    """
    if now is None:
        now = probabilities(snap, answers)
    p_yes = sum(now[c] * snap.likelihoods[question][c] for c in now)
    after_yes = probabilities(snap, {**answers, question: YES})
    after_no = probabilities(snap, {**answers, question: NO})
    return _entropy(now) - (p_yes * _entropy(after_yes) + (1 - p_yes) * _entropy(after_no))


def still_likely(probs: dict, mass: float) -> list:
    """Smallest set of illnesses whose probabilities add up to >= mass (PD-18).

    The mass is a share of what the illnesses hold together, without "out of scope". Counted on the whole, 0.90 can't
    be reached once "out of scope" holds more than 0.10: every illness then became "still likely", with all its
    danger questions, and one of them outside the patient's age or sex limits turned the result into a referral.
    """
    chosen, total = [], 0.0
    mass *= sum(p for c, p in probs.items() if c != OUT_OF_SCOPE)
    for c, p in sorted(probs.items(), key=lambda kv: kv[1], reverse=True):
        if c == OUT_OF_SCOPE:
            continue
        chosen.append(c)
        total += p
        if total >= mass:
            break
    return chosen


def missing_screening(snap: Snapshot, answers: dict, probs: dict) -> list:
    """Required screening questions not yet answered: general first, then still-likely illnesses (FR-47). Outside the
    list, the result only says "see a doctor": the few questions of OUT_OF_SCOPE are enough, to send an emergency on."""
    required = list(snap.screening.get("ALL", []))
    if snap.screening.get(OUT_OF_SCOPE) and max(probs, key=probs.get) == OUT_OF_SCOPE:
        return [q for q in [*required, *snap.screening[OUT_OF_SCOPE]] if q not in answers]
    for illness in still_likely(probs, snap.setting("stillLikelyMass")):
        required += [q for q in snap.screening.get(illness, []) if q not in required]
    return [q for q in required if q not in answers]


def result_group(snap: Snapshot, probs: dict) -> list:
    """The illnesses a result reached now would be about: none when out of scope, the likely one, or below the
    uncertain threshold the still-likely set (FR-19, FR-20, FR-22)."""
    if max(probs, key=probs.get) == OUT_OF_SCOPE:
        return []
    top = max((c for c in probs if c != OUT_OF_SCOPE), key=probs.get)
    if round(probs[top] * 100) < snap.setting("uncertainThreshold"):
        return still_likely(probs, snap.setting("stillLikelyMass"))
    return [top]


def missing_pattern_questions(snap: Snapshot, answers: dict, probs: dict) -> list:
    """FR-43: the unanswered questions of every prescription pattern that can still match, for the illnesses of the
    result. Without them the stop rule could end the consultation before the pattern is known, and the message "a
    prescription may be needed" would be missed. One answer that rules a pattern out ends its questions."""
    group = result_group(snap, probs)
    missing = []
    for _code, illness, conditions in snap.prescription_patterns:
        if illness in group and all(answers.get(q, v) == v for q, v in conditions.items()):
            missing += [q for q in conditions if q not in answers and q not in missing]
    return missing


def next_step(snap: Snapshot, answers: dict, asked: set) -> dict:
    """Return {"action": "ASK", "question": code} or {"action": "CLASSIFY", "stopReason": ...}.

    Order (FR-47, FR-16): general screening first; then expected-gain questions until the stop rule;
    then the screening questions of every still-likely illness; then the questions a prescription pattern still
    needs (FR-43); only then CLASSIFY.
    """
    probs = probabilities(snap, answers)
    general = [q for q in snap.screening.get("ALL", []) if q not in answers]
    if general:
        return {"action": "ASK", "question": general[0]}

    confidence = max(p for c, p in probs.items() if c != OUT_OF_SCOPE)
    candidates = [q for q in snap.likelihoods if q not in answers and q not in asked]
    stop_reason = None
    if confidence * 100 >= snap.setting("stopTarget"):
        stop_reason = "target reached"
    elif probs[OUT_OF_SCOPE] * 100 >= float(snap.settings.get("outOfScopeStop", 101)):
        stop_reason = "outside the list"   # FR-16: the patient needs a doctor, not thirty more questions
    elif not candidates:
        stop_reason = "bank exhausted"
    else:
        gains = {q: expected_gain(snap, answers, q, probs) for q in candidates}
        best = max(gains, key=gains.get)
        if gains[best] < snap.setting("epsilon"):
            stop_reason = "no useful question"
        else:
            return {"action": "ASK", "question": best}

    missing = missing_screening(snap, answers, probs) or missing_pattern_questions(snap, answers, probs)
    if missing:
        return {"action": "ASK", "question": missing[0]}
    return {"action": "CLASSIFY", "stopReason": stop_reason}


def classify(snap: Snapshot, answers: dict) -> dict:
    """Result object of AI-CAP-02: illness or out of scope, confidence 0–100, probabilities, reasons."""
    probs = probabilities(snap, answers)
    best = max(probs, key=probs.get)
    illness_probs = {c: p for c, p in probs.items() if c != OUT_OF_SCOPE}
    top_illness = max(illness_probs, key=illness_probs.get)
    return {
        "illness": None if best == OUT_OF_SCOPE else top_illness,
        "outOfScope": best == OUT_OF_SCOPE,
        "confidence": round(illness_probs[top_illness] * 100),
        "probabilities": probs,
        "reasons": reasons(snap, answers, top_illness),
    }


def unexplained(snap: Snapshot, answers: dict, group: list) -> list:
    """What the user said yes to and none of the illnesses of the result explains: someone can have two problems at once,
    and a result is about one."""
    return [q for q, v in answers.items() if v == YES and q in snap.likelihoods
            and max(snap.likelihoods[q][c] for c in group) <= 0.10]


def reasons(snap: Snapshot, answers: dict, illness: str, limit: int = 4) -> list:
    """Answered questions whose removal lowers the top illness's probability most (leave-one-out, FR-21)."""
    base = probabilities(snap, answers)[illness]
    drops = []
    for q in answers:
        if q not in snap.likelihoods or answers[q] not in (YES, NO):
            continue
        without = {k: v for k, v in answers.items() if k != q}
        drop = base - probabilities(snap, without)[illness]
        if drop > 0:
            drops.append((drop, q))
    return [q for _, q in sorted(drops, reverse=True)[:limit]]
