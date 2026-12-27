"""docs/responsible-ai.md (AI-05 – AI-07, AI-11, AI-17): its numbers are the measured ones, on today's clinical data, and its
sentences still fit them. When one of these fails: `python -m ml.evaluation.run` (one minute), then read section 2 again."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.engine import classifier  # noqa: E402
from ml.evaluation import run  # noqa: E402

RESULTS = json.loads(run.RESULTS.read_text(encoding="utf-8"))
PAGE = run.PAGE.read_text(encoding="utf-8")
AGAIN = "run `python -m ml.evaluation.run` again"


def test_ai_17_the_measurements_belong_to_the_clinical_data_of_today():
    assert RESULTS["fingerprint"] == run.fingerprint(), AGAIN


def test_ai_17_the_tables_of_the_page_are_the_measured_ones():
    assert PAGE.split(run.START)[1].split(run.END)[0] == run.rendered(RESULTS), AGAIN


def test_ai_11_what_the_page_says_fits_the_numbers():
    good, languages = RESULTS["asEstimated"], RESULTS["byLanguage"]
    gaps = [max(v) - min(v) for part in (good, RESULTS["estimatesWrong"]) for v in (
        [g["macroF1"] for g in part["bySex"].values()], [g["macroF1"] for g in part["byAge"].values()])]
    gaps.append(abs(languages["endToEnd"]["fr estimated"]["macroF1"] - languages["endToEnd"]["ar estimated"]["macroF1"]))
    assert max(gaps) < 0.015 and "the largest gap in macro-F1 is about 1 point" in PAGE
    fewer = languages["reading"]["fr all"]["recall"] - languages["reading"]["ar all"]["recall"]
    assert 4 < fewer < 6 and "It finds 5 % fewer of the answers" in PAGE
    assert good["byIllness"]["COLD"]["right"] < 50 and "Fewer than half of the simulated colds" in PAGE
    missed = 100 - good["outOfScope"]["referred"] - good["outOfScope"]["uncertain"]
    assert 22 < missed < 30 and "One person out of four is told one of the twenty" in PAGE


def test_ai_05_a_simulated_person_goes_through_the_app_and_nothing_of_it_is_changed():
    real = classifier.next_step
    rows = run.job(("DIARRHOEA", 0.0, 1, "test"))
    assert len(rows) == 10 and classifier.next_step is real   # five age groups, women and men
    assert {row["kind"] for row in rows} <= {*run.SNAP.illnesses, "UNCERTAIN", "REFERRED"}
    assert sum(row["kind"] == "DIARRHOEA" for row in rows) >= 6
    assert all(row["questions"] > 0 for row in rows)
