"""Clinical data bundle validation (SRS FR-39, §8.7)."""
import shutil

import pytest

from app import clinical
from app.clinical import BundleError, load_bundle


def test_demo_bundle_loads_and_is_marked_draft():
    snap = load_bundle("demo_v1")
    assert snap.review_status == "DRAFT"
    assert set(snap.illnesses) == {"COLD", "SORE_THROAT", "TENSION_HEADACHE", "DIARRHOEA", "HEARTBURN"}


def _copy_bundle(tmp_path, monkeypatch):
    shutil.copytree(clinical.BUNDLE_DIR / "demo_v1", tmp_path / "broken")
    monkeypatch.setattr(clinical, "BUNDLE_DIR", tmp_path)
    return tmp_path / "broken"


def _append(path, line):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def test_overlapping_dose_bands_are_refused(tmp_path, monkeypatch):
    folder = _copy_bundle(tmp_path, monkeypatch)
    _append(folder / "dose_rules.csv",
            "MED_PARA_500,216,1440,60,80,3,TABLET,3,MORNING|MIDDAY|EVENING,AFTER_MEAL,6,3,test")
    with pytest.raises(BundleError, match="overlapping"):
        load_bundle("broken")


def test_non_otc_medicine_cannot_be_linked(tmp_path, monkeypatch):
    folder = _copy_bundle(tmp_path, monkeypatch)
    text = (folder / "medicines.csv").read_text(encoding="utf-8")
    (folder / "medicines.csv").write_text(text.replace(",true,", ",false,", 1), encoding="utf-8")
    with pytest.raises(BundleError, match="OTC"):
        load_bundle("broken")


def test_missing_arabic_text_is_refused(tmp_path, monkeypatch):
    folder = _copy_bundle(tmp_path, monkeypatch)
    _append(folder / "natural_remedies.csv", "REM_X,Repos,,Reposez-vous.,استرح.,test")
    with pytest.raises(BundleError, match="French and Arabic"):
        load_bundle("broken")


def test_validated_bundle_needs_a_reviewer(tmp_path, monkeypatch):
    folder = _copy_bundle(tmp_path, monkeypatch)
    text = (folder / "manifest.csv").read_text(encoding="utf-8")
    (folder / "manifest.csv").write_text(text.replace("DRAFT", "VALIDATED"), encoding="utf-8")
    with pytest.raises(BundleError, match="reviewer"):
        load_bundle("broken")


# A rule the engine cannot apply must be refused at import, never loaded and silently ignored
# (§8.7 rules 2, 6 and 7). Every case below loaded without error before.
@pytest.mark.parametrize("file, line, message", [
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,PREGANT,,Grossesse.,الحمل.,test", "target type"),
    ("contraindication_rules.csv", "CRX,MEDICINE,MED_IBU_200,MEDICINE,MED_PARA_500,Raison.,سبب.,test", "target type"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,SUBSTANCE,CANNABIS,Raison.,سبب.,test", "target type"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,CONDITION,CND_UNKNOWN,Raison.,سبب.,test", "CND_UNKNOWN"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,ALLERGY_GROUP,SULFA,Raison.,سبب.,test", "SULFA"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,MEDICINE_CLASS,STATIN,Raison.,سبب.,test", "STATIN"),
    ("contraindication_rules.csv", "CRX,MEDICINE,MED_NOPE,PREGNANT,,Grossesse.,الحمل.,test", "MED_NOPE"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NOPE_CLASS,PREGNANT,,Grossesse.,الحمل.,test", "NOPE_CLASS"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,AGE_BELOW_MONTHS,six,Raison.,سبب.,test", "AGE_BELOW_MONTHS"),
    ("contraindication_rules.csv", "CRX,MEDICINE_CLASS,NSAID,PREGNANT,,Grossesse.,الحمل.,", "source"),
    ("remedy_rules.csv", "RRX,REMEDY,REM_NOPE,AGE_BELOW_MONTHS,72,Raison.,سبب.,test", "REM_NOPE"),
    ("remedy_rules.csv", "RRX,REMEDY,REM_STEAM,AGE_BELOW_MONTHS,72,Raison.,سبب.,", "source"),
    ("natural_remedies.csv", "REM_X,Repos,استرح,Reposez-vous.,استرح.,", "source"),
    ("danger_signs.csv", "DS_X,EMERGENCY,Q_FEVER,GE,1,Fièvre.,حمى.", "operator"),
    ("danger_signs.csv", "DS_X,CRITICAL,Q_FEVER,IN,YES,Fièvre.,حمى.", "level"),
    ("danger_signs.csv", "DS_X,URGENT,Q_FEVER,IN,OUI,Fièvre.,حمى.", "OUI"),
    ("danger_signs.csv", "DS_X,URGENT,Q_FEVER,GT,7,Fièvre.,حمى.", "number"),
    ("prescription_patterns.csv", "RX_X,SORE_THROAT,Q_NOPE=YES", "Q_NOPE"),
    ("prescription_patterns.csv", "RX_X,FLU,Q_FEVER=YES", "FLU"),
])
def test_rules_the_engine_cannot_apply_are_refused(tmp_path, monkeypatch, file, line, message):
    folder = _copy_bundle(tmp_path, monkeypatch)
    _append(folder / file, line)
    with pytest.raises(BundleError, match=message):
        load_bundle("broken")
