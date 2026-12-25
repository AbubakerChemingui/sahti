"""The pharmacist review workbook can be built from the bundle and points at real dose gaps (OQ-01, NFR-23)."""
import importlib.util
import sys
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")  # dev dependency (requirements-dev.txt)

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("build_review_pack", ROOT / "scripts" / "build_review_pack.py")
pack = importlib.util.module_from_spec(spec)
sys.modules["build_review_pack"] = pack
spec.loader.exec_module(pack)


def test_review_workbook_has_every_sheet_and_a_decision_column(tmp_path):
    out = pack.build(pack.DEFAULT_BUNDLE, tmp_path / "review.xlsx")
    wb = openpyxl.load_workbook(out)
    for name in ("Lisez-moi", "Posologies", "Trous de posologie", "Contre-indications", "Matrice CI",
                 "Signes de danger", "Questions ouvertes"):
        assert name in wb.sheetnames
    headers = [c.value for c in wb["Posologies"][4]]
    assert "Décision" in headers and "Source / référence" in headers
    # every dose band of the bundle is listed
    bands = [r for r in wb["Posologies"].iter_rows(min_row=5, values_only=True) if r[0] and r[4]]
    assert len(bands) == len(pack.read(pack.DEFAULT_BUNDLE, "dose_rules.csv"))


@pytest.mark.parametrize("bundle, blank", [("demo_v1", 15), ("demo_v2", 0)])
def test_illnesses_without_data_get_a_blank_form(tmp_path, bundle, blank):
    wb = openpyxl.load_workbook(pack.build(pack.DEFAULT_BUNDLE.parent / bundle, tmp_path / "review.xlsx"))
    assert ("Maladies à compléter" in wb.sheetnames) == (blank > 0)
    if blank:
        assert len([r for r in wb["Maladies à compléter"].iter_rows(min_row=5, values_only=True) if r[0]]) == blank


def test_gap_check_finds_teenagers_under_40_kg_without_paracetamol():
    rules = pack.read(pack.DEFAULT_BUNDLE, "dose_rules.csv")
    tablet = [r for r in rules if r["medicineCode"] == "MED_PARA_500"]
    syrup = [r for r in rules if r["medicineCode"] == "MED_PARA_SYRUP"]
    gaps = pack.dose_gaps(tablet)
    teen = [g for g in gaps if g[0] == 144]
    assert teen and teen[0][2] == 8.0 and teen[0][3] == 39.9
    text, covered = pack.gap_covered_by(teen[0], [("sirop", syrup)])
    assert not covered and text.startswith("Non")


def test_a_band_covered_by_another_form_is_not_reported_as_a_hole():
    child_band = {"minAgeMonths": "24", "maxAgeMonths": "143", "minWeightKg": "10", "maxWeightKg": "39.9"}
    other = [("autre forme", [child_band])]
    text, covered = pack.gap_covered_by((24, 143, 10.0, 39.9), other)
    assert covered and text.startswith("Oui")


def test_the_workbook_fingerprint_is_the_version_hash_the_server_stores():
    """The reviewer signs the hash printed in the workbook; activation records the same hash."""
    from app import clinical
    folder = clinical.BUNDLE_DIR / "demo_v1"
    assert pack.bundle_hash(folder) == clinical.load_bundle("demo_v1").content_hash
