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


# --- Loading from uploaded file contents, with every problem listed per row (FR-39, AC-18) ---

from app.clinical import bundle_files, content_hash, load_files  # noqa: E402


def _demo_files():
    return bundle_files(clinical.BUNDLE_DIR / "demo_v1")


def _with_line(files, name, line):
    files = dict(files)
    files[name] = files[name].rstrip(b"\n") + b"\n" + line.encode("utf-8") + b"\n"
    return files


def test_a_bundle_loads_from_file_contents_alone():
    snap = load_files(_demo_files(), version="v7")
    assert snap.version == "v7"
    assert snap.content_hash == content_hash(_demo_files())
    assert snap.keywords and all(len(k) == 3 for k in snap.keywords)
    assert snap.bank_hash and len(snap.bank_hash) == 64


def test_every_invalid_row_is_reported_with_its_file_row_and_column():
    files = _with_line(_demo_files(), "medicines.csv",
                       "MED_X,X,س,x,ANALGESIC,TABLET,true,true,")           # no source
    files = _with_line(files, "dose_rules.csv",
                       "MED_PARA_500,abc,1440,40,200,1,TABLET,3,MORNING,AFTER_MEAL,6,3,test")  # bad number
    with pytest.raises(BundleError) as caught:
        load_files(files, version="v2")
    errors = caught.value.errors
    by_file = {e["file"]: e for e in errors}
    assert len(errors) >= 2
    med_rows = (files["medicines.csv"].decode().strip().count("\n")) + 1
    assert by_file["medicines.csv"]["row"] == med_rows
    assert "source" in by_file["medicines.csv"]["issue"]
    assert by_file["dose_rules.csv"]["column"] == "minAgeMonths"
    assert set(errors[0]) == {"file", "row", "column", "issue"}


@pytest.mark.parametrize("cell", ["=1+1", "+cmd", "@SUM(A1)", "-2+3", "\tx"])
def test_spreadsheet_formula_cells_are_refused(cell):
    """TC-ADV-04: a cell a spreadsheet would run as a formula is refused (CSV injection)."""
    files = _with_line(_demo_files(), "natural_remedies.csv", f'REM_X,"{cell}",استرح,Reposez-vous.,استرح.,test')
    with pytest.raises(BundleError, match="formula") as caught:
        load_files(files, version="v2")
    assert caught.value.errors[0]["column"] == "labelFr"


def test_a_file_that_is_not_utf8_is_refused():
    files = dict(_demo_files())
    files["illnesses.csv"] = files["illnesses.csv"].decode("utf-8").encode("cp1256", errors="replace")
    with pytest.raises(BundleError, match="UTF-8"):
        load_files(files, version="v2")


def test_a_utf8_byte_order_mark_is_accepted():
    files = dict(_demo_files())
    files["illnesses.csv"] = b"\xef\xbb\xbf" + files["illnesses.csv"]
    assert load_files(files, version="v2").illnesses


def test_missing_and_unknown_files_are_refused():
    files = dict(_demo_files())
    del files["dose_rules.csv"]
    files["notes.txt"] = b"hello"
    with pytest.raises(BundleError) as caught:
        load_files(files, version="v2")
    issues = " ".join(e["issue"] for e in caught.value.errors)
    assert "missing file dose_rules.csv" in issues and "unexpected file notes.txt" in issues


def test_duplicate_codes_are_refused():
    files = _with_line(_demo_files(), "illnesses.csv", "COLD,Rhume,زكام,0,1440,ANY,7")
    with pytest.raises(BundleError, match="duplicate code COLD"):
        load_files(files, version="v2")


def test_missing_columns_are_reported_once_per_file():
    files = dict(_demo_files())
    files["illnesses.csv"] = files["illnesses.csv"].replace(b"followUpDays", b"followUp", 1)
    with pytest.raises(BundleError) as caught:
        load_files(files, version="v2")
    errors = [e for e in caught.value.errors if e["file"] == "illnesses.csv"]
    assert errors == [{"file": "illnesses.csv", "row": 1, "column": "followUpDays", "issue": "missing column"}]


@pytest.mark.parametrize("key, value", [("stopTarget", "high"), ("stillLikelyMass", "1.5"), ("epsilon", "0")])
def test_settings_must_be_present_and_numeric(key, value):
    files = dict(_demo_files())
    text = files["settings.csv"].decode()
    files["settings.csv"] = "\n".join(
        f"{key},{value}" if line.startswith(key + ",") else line for line in text.splitlines()).encode()
    with pytest.raises(BundleError, match=key):
        load_files(files, version="v2")


def test_a_missing_setting_is_refused():
    files = dict(_demo_files())
    files["settings.csv"] = b"key,value\nstopTarget,85\n"
    with pytest.raises(BundleError, match="uncertainThreshold"):
        load_files(files, version="v2")


def test_a_row_with_the_wrong_number_of_values_is_refused():
    files = _with_line(_demo_files(), "illness_remedies.csv", "COLD,REM_STEAM,extra")
    with pytest.raises(BundleError, match="3 values, the header has 2"):
        load_files(files, version="v2")


def test_the_question_bank_hash_changes_only_with_the_bank():
    base = load_files(_demo_files(), version="v1")
    reworded = dict(_demo_files())
    reworded["medicines.csv"] = reworded["medicines.csv"].replace(b"DEMO", b"DEMO ", 1)
    assert load_files(reworded, version="v2").bank_hash == base.bank_hash
    extra = _with_line(_demo_files(), "questions.csv", "Q_NEW,Texte ?,نص؟,YES_NO_UNSURE,,,,Nouveau,جديد")
    extra = _with_line(extra, "symptom_likelihoods.csv", "Q_NEW,0.5,0.5,0.5,0.5,0.5,0.5")
    assert load_files(extra, version="v3").bank_hash != base.bank_hash


def test_a_manifest_without_its_data_row_is_refused():
    """Review finding: a header-only manifest loaded with an empty review status, which slipped past the DRAFT gate."""
    files = dict(_demo_files())
    files["manifest.csv"] = files["manifest.csv"].split(b"\n")[0] + b"\n"
    with pytest.raises(BundleError, match="manifest.csv needs one data row"):
        load_files(files, version="v2")
