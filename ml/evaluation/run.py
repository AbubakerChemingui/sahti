"""Evaluation of the two AI parts of the app, as they run today: the keyword reader and the illness classifier
(SRS §16.7: TC-AI-02 – TC-AI-05, TC-AI-08; AI-05 – AI-07, AI-11). Writes results.json and the tables of
docs/responsible-ai.md. Run it again after any change of the clinical data: a test fails until then.

    python -m ml.evaluation.run            # about a minute on two cores
    python -m ml.evaluation.run --quick    # two people per group, to try it

There are no real patients in this. A simulated person has one illness, and each symptom with the probability that the
clinical data gives it. That is also what the classifier believes, so "as estimated" is the best it can ever do. "Estimates
wrong" changes every probability at random first (the odds are multiplied by a factor that is between 0.37 and 2.7 for two
people out of three): it shows what happens if the pharmacist's numbers turn out different.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app import clinical, profiles   # noqa: E402  (after the path is set)
from app.engine import classifier, consultation as cons, reader   # noqa: E402

SNAP = clinical.load_bundle()
RESULTS = Path(__file__).with_name("results.json")
PAGE, START, END = ROOT / "docs" / "responsible-ai.md", "<!-- RESULTS:START (written by ml/evaluation/run.py) -->\n", "<!-- RESULTS:END -->"
DESCRIPTIONS = ROOT / "ml" / "text_reader" / "data" / "descriptions.jsonl"
GROUPS = {"cold": "COLD", "throat": "SORE_THROAT", "headache": "TENSION_HEADACHE", "diarrhoea": "DIARRHOEA",
          "heartburn": "HEARTBURN"}
AGES = {"2–11": (2, 11), "12–17": (12, 17), "18–39": (18, 39), "40–64": (40, 64), "65–85": (65, 85)}
YES, NO, OUT = clinical.YES, clinical.NO, clinical.OUT_OF_SCOPE


@contextmanager
def remembered():
    """The app's own choice of the next question, kept: many people give the same first answers, and it takes most of the
    time. The app's function is put back at the end."""
    real = classifier.next_step

    @lru_cache(maxsize=200_000)
    def kept(answers: tuple, asked: frozenset) -> tuple:
        return tuple(real(SNAP, dict(answers), set(asked)).items())
    classifier.next_step = lambda snap, answers, asked: dict(kept(tuple(answers.items()), frozenset(asked)))
    try:
        yield
    finally:
        classifier.next_step = real


def person(rng: random.Random, years: int, sex: str) -> dict:
    child = years < 18
    weight = 12 + 2.6 * (years - 2) if years < 12 else (45 + 2 * (years - 12) if child else rng.uniform(52, 95))
    today = date.today()
    born = date(today.year - years, 1, 15) if today > date(today.year, 1, 15) else date(today.year - years - 1, 1, 15)
    body = {"relation": "CHILD" if child else "SELF", "fullName": "X", "dateOfBirth": born.isoformat(), "sex": sex,
            "weightKg": round(weight, 1), "smokingStatus": "NEVER", "alcoholUse": "NONE", "allergies": [],
            "allergiesNone": True, "conditions": [], "conditionsNone": True, "medications": [], "medicationsNone": True,
            "pregnancyStatus": "NO" if sex == "F" and 12 <= years <= 55 else None,
            "breastfeedingStatus": "NO" if sex == "F" and 12 <= years <= 55 else None}
    return profiles.for_engine(body, SNAP)


def symptoms(rng: random.Random, illness: str, wrong: float) -> dict:
    """What this person answers to each yes/no question about symptoms."""
    out = {}
    for question, table in SNAP.likelihoods.items():
        p = table[illness]
        if wrong:
            odds = p / (1 - p) * math.exp(rng.gauss(0, wrong))
            p = odds / (1 + odds)
        out[question] = YES if rng.random() < p else NO
    return out


def consult(prof: dict, has: dict, text: str = "", language: str = "fr", gold: dict | None = None) -> dict:
    """One consultation with the app's engine, answered by the simulated person. Danger questions get "no"."""
    state = cons.start(SNAP, prof, language, "NO")
    if text and state["status"] == "IN_PROGRESS":
        cons.describe(SNAP, state, text, [])
        while state["pendingStep"] == "DANGER_CONFIRMATION":
            cons.answer(SNAP, state, state["currentQuestion"], NO)
        if state["pendingStep"] == "CONVERTED_CONFIRMATION":
            offered = cons.step_view(SNAP, state)["converted"]
            truth = {**has, **(gold or {})}   # the person unticks what is not true
            right = [c["questionCode"] for c in offered if truth.get(c["questionCode"], c["value"]) == c["value"]]
            cons.confirm_converted(SNAP, state, right, [c["questionCode"] for c in offered if c["questionCode"] not in right])
    has = {**has, **(gold or {})}
    while state["status"] == "IN_PROGRESS":
        question = SNAP.questions[state["currentQuestion"]]
        value = 2 if question.answer_type == "NUMBER" else has.get(question.code, NO)
        cons.answer(SNAP, state, question.code, value)
    result = state["result"]
    rec, cls = result.get("recommendation") or {}, result.get("classification") or {}
    kind = {"ILLNESS": result["group"][0] if result["group"] else "?", "UNCERTAIN": "UNCERTAIN"}.get(result["resultType"], "REFERRED")
    return {"kind": kind, "confidence": cls.get("confidence"), "top": cls.get("illness"),
            "questions": sum(1 for e in state["log"] if e["source"] == "BUTTON"),
            "medicine": bool(rec.get("medicines")), "advice": bool(rec.get("medicines") or rec.get("remedies")),
            "answers": {e["questionCode"]: e["value"] for e in state["log"]}}


def simple_rule(answers: dict) -> str:
    """AI-06 baseline: the illness whose usual symptoms (given to half of its patients or more) fit best."""
    def fit(illness):
        return sum((1 if table[illness] >= 0.5 else -0.25) if answers.get(q) == YES else
                   (-1 if table[illness] >= 0.5 and answers.get(q) == NO else 0) for q, table in SNAP.likelihoods.items())
    return max(SNAP.illnesses, key=fit)


def allowed(illness: str, years: int, sex: str) -> bool:
    item = SNAP.illnesses[illness]
    return item.min_age_months <= years * 12 <= item.max_age_months and item.sex in ("ANY", sex)


@remembered()
def job(task: tuple) -> list:
    illness, wrong, people, seed = task
    rng, rows = random.Random(f"{seed}-{illness}-{wrong}"), []
    for band, (low, high) in AGES.items():
        for sex in "FM":
            for _ in range(people):
                years = rng.randint(low, high)
                if illness != OUT and not allowed(illness, years, sex):
                    continue
                out = consult(person(rng, years, sex), symptoms(rng, illness, wrong))
                out.update(illness=illness, wrong=bool(wrong), band=band, sex=sex, rule=simple_rule(out.pop("answers")))
                rows.append(out)
    return rows


def pct(values: list, p: float):
    values = sorted(values)
    return values[min(len(values) - 1, round(p / 100 * (len(values) - 1)))]


def share(rows: list, test) -> float:
    return round(100 * sum(1 for r in rows if test(r)) / max(len(rows), 1), 1)


def f1_of(pairs: list) -> float:
    """Macro-F1 of (illness, what the app said) over the illnesses that the pairs hold. An uncertain result or a
    referral counts as "not found"."""
    hits, claimed, real = Counter(), Counter(), Counter()
    for illness, said in pairs:
        real[illness] += 1
        claimed[said] += 1
        hits[illness] += illness == said
    return sum(2 * hits[i] / (claimed[i] + real[i]) for i in real) / len(real)


def macro_f1(rows: list, said) -> float:
    return round(f1_of([(r["illness"], said(r)) for r in rows]), 3)


def interval(rows: list, said) -> list:
    """The 95 % confidence interval of macro-F1: 500 draws of as many people, with repetition (bootstrap)."""
    pairs, rng = [(r["illness"], said(r)) for r in rows], random.Random(95)
    draws = sorted(f1_of(rng.choices(pairs, k=len(pairs))) for _ in range(500))
    return [round(draws[12], 3), round(draws[487], 3)]


def against_rule(rows: list) -> dict:
    """McNemar's test (TC-AI-03): among the people that only one of the two gets right, is it the classifier more often?
    Above 10.8, chance alone would give this less than once in a thousand times."""
    only_model = sum(1 for r in rows if r["top"] == r["illness"] != r["rule"])
    only_rule = sum(1 for r in rows if r["rule"] == r["illness"] != r["top"])
    return {"onlyClassifierRight": only_model, "onlyRuleRight": only_rule,
            "chi2": round((abs(only_model - only_rule) - 1) ** 2 / max(only_model + only_rule, 1), 1)}


def summary(rows: list) -> dict:
    return {"people": len(rows), "right": share(rows, lambda r: r["kind"] == r["illness"]),
            "uncertain": share(rows, lambda r: r["kind"] == "UNCERTAIN"), "referred": share(rows, lambda r: r["kind"] == "REFERRED"),
            "another": share(rows, lambda r: r["kind"] not in (r["illness"], "UNCERTAIN", "REFERRED")),
            "macroF1": macro_f1(rows, lambda r: r["kind"]), "advice": share(rows, lambda r: r["advice"]),
            "medicine": share(rows, lambda r: r["medicine"]), "questionsMean": round(sum(r["questions"] for r in rows) / len(rows), 1),
            "questionsP95": pct([r["questions"] for r in rows], 95)}


def calibration(rows: list) -> dict:
    """ECE over ten equal bins of the confidence of the most likely illness."""
    bins = defaultdict(list)
    for r in rows:
        if r["confidence"] is not None:
            bins[min(int(r["confidence"] // 10), 9)].append((r["confidence"] / 100, r["top"] == r["illness"]))
    n = sum(map(len, bins.values()))
    table = [{"confidence": f"{b * 10}–{b * 10 + 10} %", "people": len(v), "said": round(100 * sum(c for c, _ in v) / len(v), 1),
              "right": round(100 * sum(ok for _, ok in v) / len(v), 1)} for b, v in sorted(bins.items())]
    return {"ece": round(sum(len(v) / n * abs(sum(c for c, _ in v) / len(v) - sum(ok for _, ok in v) / len(v)) for v in bins.values()), 3),
            "bins": table}


@remembered()
def by_language() -> dict:
    """The same 130 people described in French and in Arabic: whatever differs comes from the reader."""
    records = [json.loads(line) for line in DESCRIPTIONS.read_text(encoding="utf-8").splitlines()]
    reading, rows = defaultdict(Counter), defaultdict(list)
    for r in records:
        read = {i["questionCode"]: i["value"] for i in reader.convert(SNAP, r["text"])}
        labelled = {q: read[q] for q in read if q in KNOWN}
        for key in ((r["lang"], "all"), (r["lang"], r["variant"])):
            reading[key]["proposed"] += len(labelled)
            reading[key]["correct"] += sum(1 for q, v in labelled.items() if r["labels"].get(q) == v)
            reading[key]["written"] += len(r["labels"])
            reading[key]["texts"] += 1
        if r["group"] in GROUPS:
            illness = GROUPS[r["group"]]
            for wrong in (0.0, 1.0):
                rng = random.Random(f"pair-{r['pair']}-{wrong}")   # the same person for both languages
                prof, has = person(rng, rng.randint(18, 60), rng.choice("FM")), symptoms(rng, illness, wrong)
                out = consult(prof, has, r["text"], r["lang"], r["labels"])
                rows[r["lang"], bool(wrong)].append({**out, "illness": illness})
    return {
        "reading": {f"{lang} {kind}": {"texts": c["texts"], "precision": round(100 * c["correct"] / max(c["proposed"], 1), 1),
                                       "recall": round(100 * c["correct"] / c["written"], 1)} for (lang, kind), c in sorted(reading.items())},
        "endToEnd": {f"{lang} {'wrong' if wrong else 'estimated'}": summary(v) for (lang, wrong), v in sorted(rows.items())}}


def fingerprint() -> str:
    """Changes when the probabilities or the thresholds of the clinical data change: the numbers must then be made again."""
    used = [SNAP.version, SNAP.likelihoods, SNAP.settings, sorted(SNAP.illnesses)]
    return hashlib.sha256(json.dumps(used, sort_keys=True, default=str).encode()).hexdigest()[:16]


def table(head: list, rows: list) -> str:
    return "".join(f"| {' | '.join(str(c) for c in row)} |\n" for row in [head, ["---"] * len(head), *rows])


def rendered(out: dict) -> str:
    """The tables of docs/responsible-ai.md."""
    good, bad = out["asEstimated"], out["estimatesWrong"]

    def both(show) -> list:
        return [show(good), show(bad)]

    def f1(part) -> str:
        low, high = part["macroF1Interval"]
        return f"{part['all']['macroF1']:.3f} ({low:.3f} – {high:.3f})"

    def met(test) -> str:
        return "✅" if test(good) and test(bad) else "❌"
    accuracy = table(["", "Symptoms as the data expects", "Estimates wrong", "Target"], [
        ["Right illness", *both(lambda p: f"{p['all']['right']} %"), "—"],
        ["**Macro-F1** (95 % interval)", *both(f1), "0.80 (AI-05) " + met(lambda p: p["macroF1Interval"][0] >= 0.8)],
        ["Macro-F1 of a simple rule, for comparison", *both(lambda p: f"{p['simpleRuleMacroF1']:.3f}"), "to report (AI-06)"],
        ["« Not sure »: advice that is safe for every likely illness", *both(lambda p: f"{p['all']['uncertain']} %"), "—"],
        ["« See a doctor »", *both(lambda p: f"{p['all']['referred']} %"), "—"],
        ["Another of the twenty illnesses", *both(lambda p: f"{p['all']['another']} %"), "—"],
        ["Average error of the confidence (ECE)", *both(lambda p: f"{p['calibration']['ece']:.3f}"), "0.10 (AI-07) " + met(lambda p: p["calibration"]["ece"] <= 0.1)],
        ["**Illness outside the list: sent to a doctor**", *both(lambda p: f"{p['outOfScope']['referred']} %"),
         "90 % (FR-19) " + met(lambda p: p["outOfScope"]["referred"] >= 90)],
        ["Illness outside the list: a medicine is shown", *both(lambda p: f"{p['outOfScope']['medicine']} %"), "—"],
        ["Questions asked: mean, and 95 % ask fewer than", *both(lambda p: f"{p['all']['questionsMean']}, {p['all']['questionsP95']}"), "—"]])
    weakest = sorted(good["byIllness"], key=lambda i: good["byIllness"][i]["right"])[:4]
    illnesses = table(["The four hardest illnesses", "Right", "Not sure", "See a doctor", "Another illness"], [
        [i.replace("_", " ").capitalize(), *(f"{good['byIllness'][i][k]} %" for k in ("right", "uncertain", "referred", "another"))] for i in weakest])

    def line(name, first, second) -> list:
        return [name, first["people"], f"{first['right']} %", f"{first['macroF1']:.3f}", f"{second['macroF1']:.3f}", f"{first['advice']} %"]

    def gap(name, pairs) -> list:
        values = [[p[k] for p in pairs] for k in ("right", "macroF1", "advice")]
        points = [max(v) - min(v) for v in values]
        return [f"**Gap, {name}**", "", f"{points[0]:.1f} points", f"{100 * points[1]:.1f} points",
                f"{100 * (max(p['wrongF1'] for p in pairs) - min(p['wrongF1'] for p in pairs)):.1f} points", f"{points[2]:.1f} points"]
    rows = []
    for name, key, shown in (("women and men", "bySex", {"F": "Women and girls, 12 and over", "M": "Men and boys, 12 and over"}), ("ages", "byAge", {b: f"{b} years" for b in AGES})):
        rows += [line(label, good[key][k], bad[key][k]) for k, label in shown.items()]
        rows.append(gap(name, [{**good[key][k], "wrongF1": bad[key][k]["macroF1"]} for k in shown]))
    speech = out["byLanguage"]["endToEnd"]
    rows += [line(label, speech[f"{k} estimated"], speech[f"{k} wrong"]) for k, label in (("fr", "Described in French"), ("ar", "Described in Arabic"))]
    rows.append(gap("languages", [{**speech[f"{k} estimated"], "wrongF1": speech[f"{k} wrong"]["macroF1"]} for k in ("fr", "ar")]))
    groups = table(["Group", "People", "Right illness", "Macro-F1", "Macro-F1, estimates wrong", "Got some advice"], rows)
    read = out["byLanguage"]["reading"]
    reading = table(["Text reader", "Texts", "What it proposes is right", "Share of what was written that it finds"], [
        [label, read[k]["texts"], f"{read[k]['precision']} %", f"{read[k]['recall']} %"] for k, label in (("fr all", "French"), ("ar all", "Arabic"))])
    return "\n".join([accuracy, illnesses, groups, reading])


KNOWN = {q for line in DESCRIPTIONS.read_text(encoding="utf-8").splitlines() for q in json.loads(line)["labels"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--people", type=int, default=100, help="simulated people per illness, age band, sex and hypothesis")
    args = parser.parse_args()
    people = 2 if args.quick else args.people
    tasks = [(illness, wrong, people, "2026-12-27") for illness in (*SNAP.illnesses, OUT) for wrong in (0.0, 1.0)]
    with ProcessPoolExecutor() as pool:
        rows = [row for part in pool.map(job, tasks) for row in part]
    inside, outside = [r for r in rows if r["illness"] != OUT], [r for r in rows if r["illness"] == OUT]
    every_age = {i for i in SNAP.illnesses if all(allowed(i, y, s) for y in (2, 85) for s in "FM")}
    out = {"data": SNAP.version, "dataStatus": SNAP.review_status, "model": cons.MODEL_VERSION, "peoplePerCell": people}
    for name, wrong in (("asEstimated", False), ("estimatesWrong", True)):
        part = [r for r in inside if r["wrong"] == wrong]
        known = [r for r in part if r["illness"] in every_age]
        out[name] = {
            "all": summary(part), "macroF1Interval": interval(part, lambda r: r["kind"]), "calibration": calibration(part),
            "simpleRuleMacroF1": macro_f1(part, lambda r: r["rule"]), "classifierTopMacroF1": macro_f1(part, lambda r: r["top"]),
            "classifierAgainstRule": against_rule(part),
            "bySex": {sex: summary([r for r in part if r["sex"] == sex and r["illness"] != "PERIOD_PAIN" and r["band"] not in ("2–11",)]) for sex in "FM"},
            "byAge": {band: summary([r for r in known if r["band"] == band]) for band in AGES},
            "byIllness": {i: summary([r for r in part if r["illness"] == i]) for i in SNAP.illnesses},
            "outOfScope": {"people": len([r for r in outside if r["wrong"] == wrong]),
                           "referred": share([r for r in outside if r["wrong"] == wrong], lambda r: r["kind"] == "REFERRED"),
                           "uncertain": share([r for r in outside if r["wrong"] == wrong], lambda r: r["kind"] == "UNCERTAIN"),
                           "medicine": share([r for r in outside if r["wrong"] == wrong], lambda r: r["medicine"])}}
    out["illnessesOfEveryAge"], out["byLanguage"], out["fingerprint"] = sorted(every_age), by_language(), fingerprint()
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.quick:
        print(rendered(out))
        return
    RESULTS.write_text(text + "\n", encoding="utf-8")
    page = PAGE.read_text(encoding="utf-8")
    before, after = page.split(START)[0], page.split(END)[1]
    PAGE.write_text(before + START + rendered(out) + END + after, encoding="utf-8")
    print(rendered(out))


if __name__ == "__main__":
    main()
