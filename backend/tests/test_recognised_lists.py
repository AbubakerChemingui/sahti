"""The profile lists: what the user types is recognised, and recognised never means "safe" by itself (Round 11).

I11-Q1: a typed illness, allergy or medicine becomes the term it names. I11-Q2: a term that no pharmacist has
classified blocks every medicine, like an unknown text did.
"""
from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import clinical, profiles, terms
from app.config import Settings
from app.engine import rules, safety_suite
from app.main import create_app
from tests.test_safety_engine import born

SNAP = clinical.load_bundle("demo_v2")
KINDS = {"ALLERGY": "allergies", "CONDITION": "conditions", "MEDICATION": "medications"}
PATIENT = {"weightKg": 70.0, "sex": "M", "weightUncertain": False, "smoking": "NEVER", "alcohol": "NONE",
           "pregnancy": None, "breastfeeding": None, "items": []}
BODY = {"relation": "SELF", "fullName": "Test Personne", "dateOfBirth": "1990-05-01", "sex": "M", "weightKg": 70,
        "smokingStatus": "NEVER", "alcoholUse": "NONE", "allergies": [], "allergiesNone": True, "conditions": [],
        "conditionsNone": True, "medications": [], "medicationsNone": True}


def found(kind: str, text: str) -> list:
    return [item.get("termCode") or f"?{item['freeText']}" for item in terms.recognise(SNAP.names, kind, text)]


def offered(illness: str, kind: str, code: str, months: int = 360) -> list:
    profile = {**PATIENT, "items": [{"kind": kind, "termCode": code}]}
    return [m["code"] for m in rules.recommend(SNAP, [illness], profile, months, {}, "fr")["medicines"]]


# ------------------------------------------------------------------ recognising what is typed
@pytest.mark.parametrize("kind, text, codes", [
    ("CONDITION", "Diabète", ["CND_DIABETES"]), ("CONDITION", "DIABETE", ["CND_DIABETES"]),
    ("CONDITION", "je suis diabétique", ["CND_DIABETES"]), ("CONDITION", "السكري", ["CND_DIABETES"]),
    ("CONDITION", "مرض السكر", ["CND_DIABETES"]), ("CONDITION", "HTA", ["CND_HYPERTENSION"]),
    ("CONDITION", "diabète de type 2, hypertension", ["CND_DIABETES", "CND_HYPERTENSION"]),
    ("CONDITION", "asthme et diabète", ["CND_ASTHMA", "CND_DIABETES"]),
    ("CONDITION", "السكري والضغط", ["CND_DIABETES", "CND_HYPERTENSION"]),
    ("CONDITION", "cancer du sein", ["CND_CANCER"]), ("CONDITION", "insuffisance cardiaque", ["CND_HEART_FAILURE"]),
    ("ALLERGY", "allergique aux œufs", ["ALG_EGG"]), ("ALLERGY", "fraises", ["ALG_STRAWBERRY"]),
    ("ALLERGY", "حساسية من البيض", ["ALG_EGG"]), ("ALLERGY", "l'arachide", ["ALG_PEANUT"]),
    ("ALLERGY", "Augmentin", ["ALG_PENICILLIN"]), ("ALLERGY", "aspirine", ["ALG_NSAID"]),
    ("ALLERGY", "Doliprane", ["ALG_PARACETAMOL"]),
    ("MEDICATION", "Doliprane 500 mg", ["MDT_PARACETAMOL"]), ("MEDICATION", "adol 500mg comprimés", ["MDT_PARACETAMOL"]),
    ("MEDICATION", "Bisoprolol 2,5 mg", ["MDT_BISOPROLOL"]), ("MEDICATION", "je prends du sintrom", ["MDT_ACENOCOUMAROL"]),
    ("MEDICATION", "أسبرين", ["MDT_ACIDE_ACETYLSALICYLIQUE"]), ("MEDICATION", "Coumadine", ["MDT_WARFARIN"]),
    ("MEDICATION", "Glucophage 850mg, Amlodipine 5 mg", ["MDT_METFORMINE", "MDT_AMLODIPINE"])])
def test_i11q1_a_typed_name_is_recognised(kind, text, codes):
    assert found(kind, text) == codes


@pytest.mark.parametrize("kind, text", [
    ("CONDITION", "diabet"), ("CONDITION", "pas de diabète"), ("CONDITION", "mon père est diabétique"),
    ("MEDICATION", "dolipranne"), ("MEDICATION", "un sirop"), ("MEDICATION", "comprimé 500 mg"),
    ("MEDICATION", "doliprane 500 aspirine"), ("MEDICATION", "asthme"), ("ALLERGY", "un produit du voisin")])
def test_i11q1_nothing_is_guessed(kind, text):
    """A misspelling, a negation or an unknown word stays free text, which blocks every medicine (I6-Q2)."""
    assert found(kind, text) == [f"?{text}"]


def test_i11q1_an_unknown_part_is_kept_next_to_a_known_one():
    assert found("MEDICATION", "doliprane, tisane de ma tante") == ["MDT_PARACETAMOL", "?tisane de ma tante"]
    assert found("CONDITION", "asthme et bidule") == ["?asthme et bidule"]


def test_i11q1_every_label_and_synonym_finds_its_own_term():
    for term in SNAP.terms.values():
        for text in (*term.label.values(), *term.synonyms):
            assert found(term.kind, text) == [term.code], text


def test_i11q1_no_letter_of_a_typed_text_is_lost():
    """Two medicines written together are never read as one: every word not used by the name is a number, a unit, a
    form or a small word."""
    brands = [t.synonyms[0] for t in SNAP.terms.values() if t.kind == "MEDICATION" and t.synonyms][:200]
    for first, second in zip(brands, brands[1:], strict=False):
        got = found("MEDICATION", f"{first} 500 mg {second}")
        assert got == [f"?{first} 500 mg {second}"] or len(got) > 1, (first, second, got)


def test_i11q1_a_near_name_is_only_proposed():
    def near(text):
        return [t.code for t in terms.close_names(SNAP.names, SNAP.terms, "MEDICATION", text)]
    assert near("dolipranne")[0] == "MDT_PARACETAMOL" and near("xyz") == near("qqqqqqqq") == []
    assert near("advi") == ["MDT_IBUPROFEN"] and near("adv") == []   # from four letters


def test_i11q1_the_name_shown_is_the_one_that_starts_with_what_was_typed():
    paracetamol = SNAP.terms["MDT_PARACETAMOL"]
    assert terms.matched_name(paracetamol, "dol", "fr").startswith("dol")      # not "panadol", which only contains it
    assert terms.matched_name(paracetamol, "para", "fr") is None               # the label itself: nothing to add


def test_i11q1_search_puts_the_exact_name_first_and_the_common_ones_when_nothing_is_typed():
    def first(text):
        return terms.search(SNAP.names, SNAP.terms, "MEDICATION", text)[0].code
    assert first("Doliprane") == "MDT_PARACETAMOL" and first("amlor") == "MDT_AMLODIPINE"
    shown = terms.common_first([t for t in SNAP.terms.values() if t.kind == "MEDICATION"])
    assert all(t.quick for t in shown[:10]) and not any(t.quick for t in shown[10:])


# ------------------------------------------------------------------ recognised is not "safe"
def test_i11q2_a_term_nobody_has_checked_blocks_every_medicine_with_a_reason():
    profile = {**PATIENT, "items": [{"kind": "CONDITION", "termCode": "CND_TRANSPLANT"}]}
    for language, label in (("fr", "Greffe d'organe"), ("ar", "زراعة عضو")):
        rec = rules.recommend(SNAP, ["COLD"], profile, 360, {}, language)
        assert rec["medicines"] == [] and rec["noSafeMedicine"] and rec["uncheckedProfileItems"] == [label]
        assert {e["reasonCode"] for e in rec["exclusions"] if e["code"].startswith("MED_")} == {"UNCHECKED_TERM"}


@pytest.mark.parametrize("code", ["CND_CANCER", "CND_TRANSPLANT", "CND_IMMUNODEFICIENCY", "CND_DIALYSIS", "CND_CIRRHOSIS",
                                  "CND_HAEMOPHILIA", "CND_SICKLE_CELL", "CND_ADRENAL", "CND_G6PD", "ALG_PEANUT", "ALG_SOYA",
                                  "MDT_METHOTREXATE", "MDT_LITHIUM", "MDT_CICLOSPORINE", "MDT_TACROLIMUS", "MDT_ISONIAZIDE"])
def test_i11q2_the_serious_ones_are_not_checked(code):
    assert not SNAP.terms[code].checked


@pytest.mark.parametrize("code, gone, stays", [
    ("CND_DIABETES", "MED_IBU_200", "MED_PARA_500"), ("CND_HEART_FAILURE", "MED_IBU_200", "MED_PARA_500"),
    ("CND_CORONARY", "MED_IBU_200", "MED_PARA_500"), ("CND_STROKE", "MED_IBU_200", "MED_PARA_500"),
    ("CND_CROHN", "MED_IBU_200", "MED_PARA_500"), ("CND_CHICKENPOX", "MED_IBU_200", "MED_PARA_500"),
    ("CND_GILBERT", "MED_PARA_500", "MED_IBU_200"), ("CND_MIGRAINE", None, "MED_IBU_200"),
    ("CND_HYPOTHYROID", None, "MED_PARA_500"), ("CND_LIVER_DISEASE", "MED_IBU_200", None),
    ("CND_KIDNEY_DISEASE", "MED_PARA_500", None)])
def test_i11q2_the_illnesses_named_in_a_leaflet_withhold_that_medicine(code, gone, stays):
    shown = offered("SORE_THROAT", "CONDITION", code)
    assert gone not in shown and (stays is None or stays in shown)


@pytest.mark.parametrize("code, gone", [
    ("MDT_ACIDE_ACETYLSALICYLIQUE", "MED_IBU_200"), ("MDT_CLOPIDOGREL", "MED_IBU_200"), ("MDT_RAMIPRIL", "MED_IBU_200"),
    ("MDT_FUROSEMIDE", "MED_IBU_200"), ("MDT_PREDNISOLONE", "MED_IBU_200"), ("MDT_SERTRALINE", "MED_IBU_200"),
    ("MDT_METFORMINE", "MED_IBU_200"), ("MDT_DICLOFENAC", "MED_IBU_200"), ("MDT_RIVAROXABAN", "MED_IBU_200"),
    ("MDT_ACENOCOUMAROL", "MED_PARA_500"), ("MDT_CARBAMAZEPINE", "MED_PARA_500"), ("MDT_WARFARIN", "MED_PARA_500")])
def test_i11q2_the_medicines_named_in_a_leaflet_withhold_that_medicine(code, gone):
    assert gone not in offered("SORE_THROAT", "MEDICATION", code)


@pytest.mark.parametrize("illness, code", [("DIARRHOEA", "CND_DIABETES"), ("DIARRHOEA", "CND_KIDNEY_DISEASE")])
def test_i11q2_rehydration_salts_are_withheld_where_their_leaflet_says_so(illness, code):
    assert offered(illness, "CONDITION", code) == []


def test_i11q2_the_antacid_is_withheld_with_the_medicines_it_would_stop():
    assert offered("HEARTBURN", "MEDICATION", "MDT_LEVOTHYROXINE") == []
    assert offered("HEARTBURN", "MEDICATION", "MDT_OMEPRAZOLE") == ["MED_ANTACID"]


def test_i11q2_every_listed_medicine_with_paracetamol_or_ibuprofen_is_a_duplicate():
    for term in SNAP.terms.values():
        if term.kind == "MEDICATION" and {"paracetamol", "ibuprofen"} & set(term.ingredients):
            shown = offered("SORE_THROAT", "MEDICATION", term.code)
            assert "paracetamol" not in term.ingredients or not {"MED_PARA_500", "MED_PARA_SYRUP"} & set(shown), term.code
            assert "ibuprofen" not in term.ingredients or "MED_IBU_200" not in shown, term.code


def test_i11q2_an_allergy_to_paracetamol_withholds_it():
    assert offered("COLD", "ALLERGY", "ALG_PARACETAMOL") == ["MED_SALINE"]


def test_i11q2_honey_is_withheld_from_a_diabetic_and_from_an_allergic_person():
    for kind, code in (("CONDITION", "CND_DIABETES"), ("ALLERGY", "ALG_HONEY"), ("ALLERGY", "ALG_CITRUS")):
        profile = {**PATIENT, "items": [{"kind": kind, "termCode": code}]}
        rec = rules.recommend(SNAP, ["COLD"], profile, 360, {}, "fr")
        assert "REM_HONEY_LEMON" not in [r["code"] for r in rec["remedies"]]


@pytest.mark.parametrize("item, withheld", [
    ({"kind": "ALLERGY", "freeText": "un fruit rare"}, {"REM_HONEY_LEMON"}),
    ({"kind": "MEDICATION", "freeText": "un sirop"}, {"REM_HONEY_LEMON"}),
    ({"kind": "CONDITION", "freeText": "une maladie rare"}, {"REM_HONEY_LEMON", "REM_FLUIDS"})])
def test_fr11_an_unknown_item_also_withholds_the_remedies_it_could_forbid(item, withheld):
    """I6-Q2: with an item that cannot be checked, a remedy with a rule on allergies, medicines or illnesses is not
    shown. A remedy that no profile can forbid stays."""
    rec = rules.recommend(SNAP, ["COLD"], {**PATIENT, "items": [item]}, 360, {}, "fr")
    assert {e["code"] for e in rec["exclusions"] if e["code"].startswith("REM_")} == withheld
    assert "REM_REST" in [r["code"] for r in rec["remedies"]]


def test_i10q2_a_list_left_blank_withholds_the_same_remedies():
    profile = {**PATIENT, "unanswered": ["conditions"]}
    rec = rules.recommend(SNAP, ["COLD"], profile, 360, {}, "fr")
    assert {"REM_HONEY_LEMON", "REM_FLUIDS"} <= {e["code"] for e in rec["exclusions"]}


def test_i11q2_the_safety_suite_checks_every_unchecked_term_and_catches_an_engine_that_ignores_them(monkeypatch):
    listed = [t for t in SNAP.terms.values() if not t.checked]
    report = safety_suite.run(SNAP)
    assert report["byGroup"]["UNCHECKED"] == len(listed) > 100 and report["failed"] == []
    real = rules._profile_facts
    monkeypatch.setattr(rules, "_profile_facts", lambda *a: {**real(*a), "unchecked": []})
    assert len([f for f in safety_suite.run(SNAP)["failed"] if f["group"] == "UNCHECKED"]) == len(listed)


# ------------------------------------------------------------------ the data
def test_the_lists_cover_the_common_names():
    count = {kind: sum(t.kind == kind for t in SNAP.terms.values()) for kind in KINDS}
    assert count["CONDITION"] >= 130 and count["ALLERGY"] >= 60 and count["MEDICATION"] >= 800


def test_the_first_codes_are_kept_for_the_profiles_already_saved():
    assert set(clinical.load_bundle("demo_v1").terms) <= set(SNAP.terms)


def _bundle(change) -> dict:
    files = dict(clinical.bundle_files(clinical.BUNDLE_DIR / "demo_v2"))
    table = files["terms.csv"].decode().replace("\r\n", "\n")   # a copy made by Git for Windows
    files["terms.csv"] = change(table).encode()
    assert files["terms.csv"].decode() != table
    return files


@pytest.mark.parametrize("change, issue", [
    (lambda t: t.replace(",true,true\n", ",yes,true\n", 1), "checked must be true or false"),
    (lambda t: t.replace(",true,true\n", ",true,\n", 1), "quickPick must be true or false"),
    (lambda t: t + "MDT_TWICE,MEDICATION,Autre,آخر,,autre,,doliprane,true,false\n", 'the name "doliprane" already belongs')])
def test_i11q1_the_import_refuses_an_unclear_list(change, issue):
    with pytest.raises(clinical.BundleError, match=issue):
        clinical.load_files(_bundle(change), "x")


# ------------------------------------------------------------------ through the API
@pytest.fixture()
def client():
    return TestClient(create_app(Settings("sqlite:///:memory:", False, "test-only-key", "demo_v2")))


@pytest.fixture()
def headers(client):
    reply = client.post("/api/v1/auth/register", json={
        "email": "listes@example.tn", "password": "correct-horse-1", "language": "fr", "isAdultConfirmed": True,
        "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"})
    return {"Authorization": "Bearer " + reply.json()["accessToken"]}


def test_api30_the_reply_says_what_a_typed_text_would_be_saved_as(client, headers):
    def ask(kind, q):
        return client.post("/api/v1/reference/terms/search", json={"kind": kind, "q": q}, headers=headers).json()
    out = ask("MEDICATION", "Doliprane 500 mg")
    assert [(t["code"], t["checked"]) for t in out["recognised"]] == [("MDT_PARACETAMOL", True)]
    assert [t["code"] for t in ask("CONDITION", "diabète, asthme")["recognised"]] == ["CND_DIABETES", "CND_ASTHMA"]
    assert [(t["label"], t["match"]) for t in ask("MEDICATION", "amlor")["items"]][:1] == [("Amlodipine", "amlor")]
    assert ask("MEDICATION", "amlodip")["items"][0]["match"] is None
    unsure = ask("CONDITION", "diabette")
    assert unsure["recognised"] == [] and unsure["close"][0]["code"] == "CND_DIABETES"
    assert ask("MEDICATION", " ") == {"dataVersion": "demo_v2", "items": [], "recognised": [], "close": []}


def test_api10_the_common_items_come_first(client, headers):
    items = client.get("/api/v1/reference/terms", params={"kind": "MEDICATION"}, headers=headers).json()["items"]
    assert len(items) == 50 and items[0]["quick"] and not items[-1]["quick"]


def test_nfr09_a_searched_illness_is_not_in_the_logs(client, headers, caplog):
    """The text is in the body, never in the address, which servers and proxies write in their logs."""
    with caplog.at_level("DEBUG"):
        client.post("/api/v1/reference/terms/search", json={"kind": "CONDITION", "q": "sida"}, headers=headers)
    assert "sida" not in caplog.text and "reference/terms/search" in caplog.text
    assert "q" not in {p["name"] for p in client.app.openapi()["paths"]["/api/v1/reference/terms"]["get"]["parameters"]}


def test_sec09_searching_the_lists_does_not_use_up_the_requests_of_the_app(client, headers):
    """One search per word typed: the lists have their own limit, four times the general one (SRS §9.1, I11-Q3)."""
    codes = [client.post("/api/v1/reference/terms/search", json={"kind": "ALLERGY", "q": "lait"}, headers=headers).status_code
             for _ in range(241)]
    assert codes == [200] * 240 + [429]
    assert client.get("/api/v1/me", headers=headers).status_code == 200


def test_fr11_a_typed_text_is_saved_as_the_terms_it_names(client, headers):
    body = {**BODY, "conditions": [{"freeText": "diabète et hta"}, {"termCode": "CND_DIABETES"}], "conditionsNone": False,
            "medications": [{"freeText": "Glucophage 850"}, {"freeText": "un sirop"}], "medicationsNone": False}
    created = client.post("/api/v1/profiles", json=body, headers=headers).json()
    assert created["uncodedItems"] == 1
    saved = client.get(f"/api/v1/profiles/{created['profileId']}", headers=headers).json()
    assert saved["conditions"] == [{"termCode": "CND_DIABETES", "label": "Diabète", "checked": True},
                                   {"termCode": "CND_HYPERTENSION", "label": "Hypertension", "checked": True}]
    assert saved["medications"][0]["termCode"] == "MDT_METFORMINE" and saved["medications"][1] == {"freeText": "un sirop"}


def test_fr11_a_text_that_names_too_many_items_is_refused(client, headers):
    allergies = [{"freeText": "chat, lait, œuf, kiwi, riz, ail, soja"}]
    many = [{"freeText": f"produit {i} a, produit {i} b"} for i in range(16)]
    ok = client.post("/api/v1/profiles", json={**BODY, "allergies": allergies, "allergiesNone": False}, headers=headers)
    assert ok.status_code == 201 and ok.json()["uncodedItems"] == 0
    bad = client.post("/api/v1/profiles", json={**BODY, "relation": "CHILD", "dateOfBirth": born(7), "weightKg": 20,
                                                "allergies": many, "allergiesNone": False}, headers=headers)
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "E-VAL-001"


def test_i11q1_a_text_saved_before_the_name_was_listed_is_recognised_when_read():
    short = replace(SNAP, names={}, terms={})
    old = {**BODY, "conditions": [{"freeText": "épilepsie"}], "conditionsNone": False}
    assert profiles.for_engine(old, short)["items"] == [{"kind": "CONDITION", "freeText": "épilepsie"}]
    assert profiles.for_engine(old, SNAP)["items"] == [{"kind": "CONDITION", "termCode": "CND_EPILEPSY"}]


@pytest.mark.parametrize("kind, text, code", [
    ("MEDICATION", "dolipranes", "MDT_PARACETAMOL"), ("ALLERGY", "للبنسلين", "ALG_PENICILLIN"), ("CONDITION", "بالسكري", "CND_DIABETES")])
def test_a_plural_and_a_joined_arabic_word_are_recognised(kind, text, code):
    from app import terms
    from app.clinical import load_bundle
    assert terms.recognise(load_bundle().names, kind, text) == [{"termCode": code}]
