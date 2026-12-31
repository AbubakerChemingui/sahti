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
    assert 0.01 < max(gaps) < 0.025 and "the largest gap in macro-F1 is 2 points" in PAGE
    found = {language: round(languages["reading"][f"{language} all"]["recall"]) for language in ("fr", "ar")}
    assert f"It finds {found['ar']} % of the answers in them and {found['fr']} % in French" in PAGE
    assert good["byIllness"]["COLD"]["right"] < 50 and "Fewer than half of the simulated colds" in PAGE
    missed = 100 - good["outOfScope"]["referred"] - good["outOfScope"]["uncertain"]
    assert 13 < missed < 16 and "One person out of seven is told one of the twenty" in PAGE
    at_75 = next(b for b in good["calibration"]["bins"] if b["confidence"] == "70–80 %")
    assert round(at_75["said"]) == 75 and round(at_75["right"]) == 87 and "the result is right 87 times out of 100" in PAGE


def test_i11q14_most_people_with_another_illness_are_sent_to_a_doctor():
    """FR-19 asks for 90 %. Until a trained classifier reaches it, the settings must not fall back below 80 %."""
    assert RESULTS["asEstimated"]["outOfScope"]["referred"] >= 80 and RESULTS["estimatesWrong"]["outOfScope"]["referred"] >= 80


def test_ai_05_a_simulated_person_goes_through_the_app_and_nothing_of_it_is_changed():
    real = classifier.next_step
    rows = run.job(("DIARRHOEA", 0.0, 1, "test"))
    assert len(rows) == 10 and classifier.next_step is real   # five age groups, women and men
    assert {row["kind"] for row in rows} <= {*run.SNAP.illnesses, "UNCERTAIN", "REFERRED"}
    assert sum(row["kind"] == "DIARRHOEA" for row in rows) >= 6
    assert all(row["questions"] > 0 for row in rows)
