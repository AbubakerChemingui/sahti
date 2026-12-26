"""The pharmacist's questionnaire (scripts/build_review_form.py) asks about everything in the review workbook."""
import json
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("openpyxl")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import build_review_form as form  # noqa: E402


def test_every_illness_and_dose_band_has_a_card(tmp_path, monkeypatch):
    monkeypatch.setattr(form, "OUT", tmp_path / "form.html")
    form.build()
    page = (tmp_path / "form.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"const DATA = (.*);\n", page).group(1))
    cards = {s["id"]: s["cards"] for s in data["sections"]}
    assert len([c for c in cards["maladies"] if c["id"] != "maladie/nouvelles"]) == 20
    assert len(cards["Posologies"]) == 11 + 1   # every dose band, plus "is one missing?"
    assert not {"Questions", "Mots de danger", "Réglages"} & set(cards)   # not the pharmacist's job
    ids = [c["id"] for s in data["sections"] for c in s["cards"]]
    assert len(ids) == len(set(ids))            # answers are stored by card id: a duplicate would overwrite


def test_no_excel_formula_reaches_the_pharmacist():
    assert '"=' not in (form.FOLDER / "Sahti_questionnaire_pharmacien.html").read_text(encoding="utf-8")
