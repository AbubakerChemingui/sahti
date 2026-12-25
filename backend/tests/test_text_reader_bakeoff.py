"""Text reader bake-off kit (OQ-07, ml/text_reader): data, frozen split, metrics, decision rule, notebook."""
import copy
import json
import re

import pytest

from app.clinical import load_bundle
from ml.text_reader import baseline, build_notebook, compare, data, metrics
from ml.text_reader.labels import NO, NOT_MENTIONED, QUESTIONS, YES

RECORDS = data.load()
SPLIT = data.load_split()


def test_the_labelled_questions_are_the_yes_no_questions_of_the_bank():
    snap = load_bundle("demo_v1")
    assert tuple(code for code, q in snap.questions.items() if q.answer_type == "YES_NO_UNSURE") == QUESTIONS


def test_the_descriptions_have_no_problem():
    assert data.check(RECORDS) == []


def test_the_data_follows_the_bakeoff_plan():
    """Model-selection note §5: 150 French and 150 MSA, 30 MSA with French words, 20 with typos; all drafts."""
    s = data.summary(RECORDS)
    assert s["byLanguage"] == {"fr": 150, "ar": 150}
    assert s["byVariant"]["ar-loanword"] == 30
    assert s["byVariant"]["fr-typo"] + s["byVariant"]["ar-typo"] == 20
    assert {r["origin"] for r in RECORDS} == {"SYNTHETIC"}
    assert {r["review"] for r in RECORDS} == {"DRAFT"}
    assert all(s["labels"][q][YES] > 0 for q in QUESTIONS)


def test_variant_tags_match_the_text():
    """French descriptions have no Arabic letters; an MSA description has French words exactly when tagged."""
    for r in RECORDS:
        if r["lang"] == "fr":
            assert not re.search("[؀-ۿ]", r["text"]), r["id"]
        else:
            assert bool(re.search("[A-Za-zÀ-ÿ]{3,}", r["text"])) == (r["variant"] == "loanword"), r["id"]


@pytest.mark.parametrize("change, expected", [
    (lambda r: r["labels"].update({"Q_UNKNOWN": YES}), "Q_UNKNOWN is not a yes/no question of the bank"),
    (lambda r: r["labels"].update({"Q_FEVER": "MAYBE"}), "Q_FEVER: a label is YES or NO"),
    (lambda r: r.update(variant="loanword"), "the loanword variant is for MSA descriptions"),
    (lambda r: r.update(text="   "), "text is empty"),
    (lambda r: r.update(text="x" * 1001), "text is longer than 1000 characters"),
    (lambda r: r.update(id="fr-999"), "id must be fr-001"),
    (lambda r: r.update(group="flu"), "group must be one of"),
    (lambda r: r.pop("labels"), "missing fields ['labels']"),
    (lambda r: r.update(extra=1), "unexpected fields ['extra']"),
])
def test_check_reports_each_kind_of_problem(change, expected):
    records = copy.deepcopy(RECORDS)
    change(records[0])  # fr-001
    assert any(expected in p for p in data.check(records)), data.check(records)


def test_check_reports_a_duplicate_and_a_broken_pair():
    records = copy.deepcopy(RECORDS) + [copy.deepcopy(RECORDS[0])]
    problems = data.check(records)
    assert any("duplicate id" in p for p in problems)
    assert any(p.startswith("pair 1: needs one French and one MSA description") for p in problems)


def test_the_split_is_frozen_and_follows_its_recipe():
    """AI-12: the test set's hash was recorded before any training; the split is the documented recipe."""
    assert data.verify(RECORDS, SPLIT) == []
    assert data.make_split(RECORDS) == {name: SPLIT[name] for name in data.SETS}
    assert SPLIT["counts"] == {"train": 160, "validation": 40, "test": 100}
    for name in data.SETS:
        languages = [i.split("-")[0] for i in SPLIT[name]]
        assert languages.count("fr") == languages.count("ar")


def test_changing_a_test_label_breaks_the_freeze():
    records = copy.deepcopy(RECORDS)
    record = next(r for r in records if r["id"] == SPLIT["test"][0])
    record["labels"]["Q_FEVER"] = NO if record["labels"].get("Q_FEVER") == YES else YES
    assert any("testSha256 differs" in p for p in data.verify(records, SPLIT))


def test_reviewing_the_descriptions_keeps_the_freeze():
    records = copy.deepcopy(RECORDS)
    for r in records:
        r["review"] = "REVIEWED"
    assert data.verify(records, SPLIT) == []


def test_a_pair_split_across_sets_is_refused():
    split = copy.deepcopy(SPLIT)
    split["train"].append(split["test"].pop(0))
    assert any("pairs split across sets" in p for p in data.verify(RECORDS, split))


def test_freezing_never_replaces_an_existing_split(tmp_path):
    path = tmp_path / "split.json"
    assert data.freeze(RECORDS, path)["testSha256"] == SPLIT["testSha256"]
    with pytest.raises(FileExistsError):
        data.freeze(RECORDS, path)


def test_precision_and_recall_count_proposals_per_language():
    golds = [{"Q_FEVER": YES, "Q_COUGH": NO}, {"Q_FEVER": NO}, {"Q_HEADACHE": YES}]
    preds = [{"Q_FEVER": YES, "Q_COUGH": YES}, {"Q_FEVER": NO, "Q_RUNNY_NOSE": YES}, {}]
    s = metrics.score(golds, preds, ["fr", "fr", "ar"])
    # French: 4 proposals, 2 right (a wrong value and an unmentioned question both count against precision)
    assert (s["fr"]["proposed"], s["fr"]["correct"], s["fr"]["gold"]) == (4, 2, 3)
    assert s["fr"]["precision"] == 0.5
    assert s["fr"]["recall"] == pytest.approx(2 / 3)
    assert s["fr"]["macroPrecision"] == pytest.approx(1 / 3)  # fever 1.0, cough 0, runny nose 0
    assert s["fr"]["perQuestion"]["Q_FEVER"]["precision"] == 1.0
    # MSA: nothing proposed, so no precision and no gap
    assert s["ar"]["precision"] is None and s["ar"]["recall"] == 0
    assert s["gapPoints"] is None
    with pytest.raises(ValueError):
        metrics.score(golds, preds, ["fr"])


def _flat(**chosen):
    probs = {q: {YES: 0.0, NO: 0.0} for q in QUESTIONS}
    probs.update(chosen)
    return probs


def test_a_threshold_is_raised_until_validation_precision_reaches_090():
    probs = [_flat(Q_FEVER={YES: 0.95, NO: 0.0}), _flat(Q_FEVER={YES: 0.75, NO: 0.1}),
             _flat(Q_FEVER={YES: 0.0, NO: 0.85})]
    golds = [{"Q_FEVER": YES}, {"Q_FEVER": NO}, {"Q_FEVER": NO}]
    thresholds = metrics.tune_thresholds(probs, golds)
    assert thresholds["Q_FEVER"] == 0.80  # at 0.70 and 0.75 the wrong YES (0.75) is still proposed
    assert thresholds["Q_COUGH"] == 0.70  # never proposed: keeps the default
    assert [p["Q_FEVER"] for p in metrics.predict(probs, thresholds)] == [YES, NOT_MENTIONED, NO]


def test_a_question_that_never_reaches_090_is_switched_off():
    probs = [_flat(Q_COUGH={YES: 0.999, NO: 0.0})]
    thresholds = metrics.tune_thresholds(probs, [{"Q_COUGH": NO}])
    assert thresholds["Q_COUGH"] is None
    assert metrics.predict(probs, thresholds)[0]["Q_COUGH"] == NOT_MENTIONED


def test_the_mean_of_runs_and_the_gap_of_the_means():
    runs = [
        {"fr": 0.9, "ar": 0.8, "precision": 0.85, "recall": 0.7, "recallFr": 0.7, "recallAr": 0.7, "gapPoints": 10.0},
        {"fr": 1.0, "ar": 1.0, "precision": 1.0, "recall": 0.8, "recallFr": 0.8, "recallAr": 0.8, "gapPoints": 0.0},
    ]
    mean = metrics.average(runs)
    assert mean["fr"] == pytest.approx(0.95) and mean["ar"] == pytest.approx(0.9)
    assert mean["gapPoints"] == 5.0 and mean["meanRunGapPoints"] == 5.0 and mean["runs"] == 2
    assert metrics.average(runs + [dict(runs[0], fr=None, gapPoints=None)])["fr"] is None


def _candidate(fr, ar, recall, size):
    return {"fr": fr, "ar": ar, "gapPoints": round(abs(fr - ar) * 100, 2), "recall": recall, "sizeMb": size}


def test_the_decision_picks_the_highest_recall_among_eligible_models():
    decision = metrics.decide({"a": _candidate(0.95, 0.93, 0.80, 1200), "b": _candidate(0.96, 0.94, 0.85, 1100),
                               "c": _candidate(0.99, 0.80, 0.99, 900)})
    assert decision["winner"] == "b" and decision["eligible"] == ["a", "b"]
    assert decision["notEligible"]["c"][0] == "ar precision 0.800 is below 0.9"
    assert decision["winnerMeetsRecall"] is True


def test_a_recall_tie_goes_to_the_smaller_model():
    decision = metrics.decide({"big": _candidate(0.95, 0.94, 0.6001, 1230), "small": _candidate(0.92, 0.91, 0.6, 1110)})
    assert decision["winner"] == "small"
    assert decision["winnerMeetsRecall"] is False


def test_no_winner_when_the_gap_is_too_wide_or_nothing_is_proposed():
    decision = metrics.decide({"a": _candidate(0.99, 0.92, 0.9, 1000),
                               "b": {"fr": None, "ar": None, "gapPoints": None, "recall": 0.0, "sizeMb": 1}})
    assert decision["winner"] is None and decision["winnerMeetsRecall"] is None
    assert decision["notEligible"]["a"] == ["FR–MSA gap 7.0 points is above 5.0"]
    assert decision["notEligible"]["b"][0] == "no fr proposal on the test set, so no fr precision"


def test_the_stored_keyword_baseline_matches_the_current_reader():
    """The notebook carries this file: run python -m ml.text_reader.baseline when keywords or descriptions change."""
    stored = json.loads(baseline.OUTPUT.read_text(encoding="utf-8"))
    current = baseline.scores(RECORDS, SPLIT)
    assert stored["testSha256"] == SPLIT["testSha256"]
    assert stored["test"]["mean"] == current["test"]["headline"]
    assert stored["validation"] == current["validation"]


def test_the_comparison_shows_the_baseline_but_only_models_can_win(tmp_path):
    model = {"kind": "model", "candidate": "tiny", "model": "local", "sizeMb": 1.0, "testSha256": "another",
             "latency": {"medianMs": 5.0}, "settings": {"chosenLearningRate": 3e-5},
             "test": {"mean": {"fr": 0.95, "ar": 0.92, "precision": 0.93, "recall": 0.75, "recallFr": 0.8,
                               "recallAr": 0.7, "gapPoints": 3.0, "runs": 3}}}
    files = {"keyword_reader.json": json.loads(baseline.OUTPUT.read_text(encoding="utf-8")), "tiny.json": model,
             "tiny.probabilities.json": {"runs": []}}
    for name, content in files.items():
        (tmp_path / name).write_text(json.dumps(content), encoding="utf-8")
    results = compare.load_results(tmp_path)
    assert sorted(results) == ["keyword-reader", "tiny"]
    summary = compare.summarize(results, SPLIT["testSha256"])
    assert summary["decision"]["winner"] == "tiny"
    assert [r["candidate"] for r in summary["rows"]] == ["tiny", "keyword-reader"]
    assert summary["resultsFromAnotherTestSet"] == ["tiny"]
    assert "| keyword-reader | 0.976 | 0.975 | 0.12 |" in compare.table(summary)
    assert compare.verdict(summary)[0] == "WARNING: scored on another test set: tiny"


def test_the_notebook_carries_the_current_code_and_data():
    """bakeoff.ipynb is generated: run python -m ml.text_reader.build_notebook after changing ml/text_reader."""
    assert build_notebook.NOTEBOOK.read_text(encoding="utf-8") == build_notebook.render()
    notebook = json.loads(build_notebook.render())
    written = {"".join(c["source"]).split("\n", 1)[0].split()[1] for c in notebook["cells"]
               if c["cell_type"] == "code" and "".join(c["source"]).startswith("%%writefile")}
    assert written == {f"text_reader/{name}" for name in build_notebook.EMBEDDED}
    assert notebook["metadata"]["accelerator"] == "GPU"
