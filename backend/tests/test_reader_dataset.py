"""Own-words text reader data (SRS §10.0, §10.4, AI-12): the datasets are valid and the test set stays frozen."""
import json
import sys
from pathlib import Path

import pytest

READER = Path(__file__).resolve().parents[2] / "ml" / "reader"
sys.path.insert(0, str(READER))
from common import DATA_DIR, file_hash, label_set, read_jsonl, validate_row  # noqa: E402
import generate_train  # noqa: E402


@pytest.fixture(scope="module")
def splits():
    return {name: read_jsonl(DATA_DIR / f"{name}.jsonl") for name in ("train", "val", "test")}


def test_labels_follow_the_question_bank_and_skip_danger_questions():
    labels = label_set()
    assert json.loads((DATA_DIR / "labels.json").read_text(encoding="utf-8")) == labels
    assert "Q_FEVER" in labels and "Q_BREATHING_DIFFICULTY" not in labels and "Q_DURATION_DAYS" not in labels


@pytest.mark.parametrize("name", ["train", "val", "test"])
def test_every_row_is_valid_and_ids_are_unique(splits, name):
    labels = label_set()
    rows = splits[name]
    assert rows
    assert {r["id"]: validate_row(r, labels) for r in rows if validate_row(r, labels)} == {}
    assert len({r["id"] for r in rows}) == len(rows)


def test_test_set_is_frozen():
    expected = (DATA_DIR / "test.sha256").read_text(encoding="utf-8").split()[0]
    assert file_hash(DATA_DIR / "test.jsonl") == expected, "test.jsonl changed: the test set is frozen (AI-12)"


def test_no_test_text_leaks_into_training_data(splits):
    def norm(text):
        return " ".join(text.lower().split())
    seen = {norm(r["text"]) for name in ("train", "val") for r in splits[name]}
    assert [r["id"] for r in splits["test"] if norm(r["text"]) in seen] == []


def test_training_data_is_at_least_40_percent_msa(splits):
    rows = splits["train"]
    assert sum(r["language"] == "ar" for r in rows) / len(rows) >= 0.40


def test_generator_is_deterministic():
    first = generate_train.generate(40, seed=7, prefix="x")
    assert first == generate_train.generate(40, seed=7, prefix="x")


def test_generated_labels_never_contradict_an_implied_answer():
    """A band-like headache is a headache: the generator must not label it YES and the headache NO."""
    for row in generate_train.generate(400, seed=11, prefix="x"):
        for (code, value), (target, implied) in generate_train.IMPLIES.items():
            if row["labels"].get(code) == value:
                assert row["labels"].get(target) == implied, row
