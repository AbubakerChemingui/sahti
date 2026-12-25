"""The faster question selection gives exactly the same results as before (refactor R1).

`reference_*` below is the classifier code as it was before the optimization (taking the logarithms
on every call and recomputing the current posterior for every candidate question). The optimized code
must give bit-for-bit the same probabilities and the same next step, on the demo data and on a bundle
the size of v1, so question choice (SRS FR-16) cannot change.
"""
import math
import random
from dataclasses import replace

import pytest

from app import clinical
from app.clinical import NO, OUT_OF_SCOPE, YES
from app.engine import classifier


def reference_probabilities(snap, answers):
    oos_prior = snap.setting("outOfScopePrior")
    n = len(snap.illnesses)
    log_p = {c: math.log((1 - oos_prior) / n) for c in snap.illnesses}
    log_p[OUT_OF_SCOPE] = math.log(oos_prior)
    for question, value in answers.items():
        table = snap.likelihoods.get(question)
        if table is None or value not in (YES, NO):
            continue
        for c in log_p:
            p_yes = table[c]
            log_p[c] += math.log(p_yes if value == YES else 1 - p_yes)
    top = max(log_p.values())
    weights = {c: math.exp(v - top) for c, v in log_p.items()}
    total = sum(weights.values())
    return {c: w / total for c, w in weights.items()}


def reference_gain(snap, answers, question):
    entropy = classifier._entropy
    now = reference_probabilities(snap, answers)
    p_yes = sum(now[c] * snap.likelihoods[question][c] for c in now)
    after_yes = reference_probabilities(snap, {**answers, question: YES})
    after_no = reference_probabilities(snap, {**answers, question: NO})
    return entropy(now) - (p_yes * entropy(after_yes) + (1 - p_yes) * entropy(after_no))


def _demo():
    return clinical.load_bundle("demo_v1")


def _v1_size():
    rng = random.Random(3)
    base = _demo()
    illnesses = {f"ILL_{i:02d}": {} for i in range(20)}
    classes = list(illnesses) + [OUT_OF_SCOPE]
    likelihoods = {f"Q_{q:03d}": {c: rng.uniform(0.02, 0.98) for c in classes} for q in range(80)}
    return replace(base, illnesses=illnesses, likelihoods=likelihoods, screening={})


def _answer_sets(snap, count=60, seed=5):
    rng = random.Random(seed)
    screened = dict.fromkeys(snap.screening.get("ALL", []), NO)
    codes = [q for q in snap.likelihoods if q not in screened]
    sets = []
    for _ in range(count):
        depth = rng.randint(0, min(10, len(codes)))
        values = (YES, NO, clinical.UNSURE)
        sets.append({**screened, **{q: rng.choice(values) for q in rng.sample(codes, depth)}})
    return sets


@pytest.mark.parametrize("make", [_demo, _v1_size], ids=["demo", "v1-size"])
def test_probabilities_are_bit_for_bit_identical(make):
    snap = make()
    for answers in _answer_sets(snap):
        assert classifier.probabilities(snap, answers) == reference_probabilities(snap, answers)


@pytest.mark.parametrize("make", [_demo, _v1_size], ids=["demo", "v1-size"])
def test_fr16_question_choice_is_unchanged(make):
    snap = make()
    for answers in _answer_sets(snap):
        now = classifier.probabilities(snap, answers)
        candidates = [q for q in snap.likelihoods if q not in answers]
        for q in candidates:
            assert classifier.expected_gain(snap, answers, q, now) == reference_gain(snap, answers, q)
        if candidates:
            reference = {q: reference_gain(snap, answers, q) for q in candidates}
            step = classifier.next_step(snap, answers, set())
            if step["action"] == "ASK" and step["question"] in reference:
                assert step["question"] == max(reference, key=reference.get)


def test_log_tables_follow_a_changed_question_bank():
    snap = _demo()
    classifier.probabilities(snap, {})
    question = next(iter(snap.likelihoods))
    snap.likelihoods = {**snap.likelihoods, question: dict.fromkeys(snap.likelihoods[question], 0.5)}
    answers = {question: YES}
    assert classifier.probabilities(snap, answers) == reference_probabilities(snap, answers)
