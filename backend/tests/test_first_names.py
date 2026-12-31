"""FR-41 step 2 / `I6-Q4`: common first names are removed from the own words before the text reader sees them."""
import json
import re
from pathlib import Path

import pytest

from app import clinical
from app.engine import reader
from tests.test_api import client, new_profile, register   # noqa: F401 - `client` is a fixture

ROOT = Path(__file__).resolve().parents[2]
SNAP = clinical.load_bundle()


@pytest.mark.parametrize("text, name", [
    ("Mon fils Skander tousse depuis hier", "Skander"), ("la fille de MONIA a de la fièvre", "MONIA"),
    ("j'ai mal à la tête, dit Hélène", "Hélène"), ("le bébé d'Ahmed vomit", "Ahmed"), ("Marie-Claire a mal au dos", "Marie-Claire"),
    ("ابنتي سلمى تسعل", "سلمى"), ("عندي سخانة وأحمد كذلك", "أحمد"), ("ابن خالتي يوسف عنده إسهال", "يوسف")])
def test_i6q4_a_common_first_name_is_removed(text, name):
    kept = reader.redact(text, [])
    assert name not in kept and "[…]" in kept
    assert reader.convert(SNAP, kept) == reader.convert(SNAP, text)   # nothing said about the illness is lost


# Names that are also words of a complaint are not in the list. « ليلي » (at night) is how the search writes the name « ليلى ».
@pytest.mark.parametrize("text", [
    "mes urines sont claires", "j'ai la langue blanche et de la fièvre", "une pierre au rein", "j'ai mal à la pomme d'Adam",
    "allergie aux coquilles Saint-Jacques", "je prends du millepertuis, l'herbe de la Saint-Jean", "mon œil est rouge autour de l'iris",
    "un goût amer dans la bouche", "du sang comme du marc de café", "العين اليمنى حمراء", "تفاحة آدم تؤلمني", "ma se9aya t7arkch", "nkoh yasser",
    "يصعب علي البلع", "عمر ابني خمس سنوات", "سعال ليلي منذ يومين", "وضعت كريم على الحبوب", "ألم في جانب أيمن", "كرشي توجعني ياسر", "براز لين"])
def test_i6q4_a_name_that_is_also_a_word_of_a_complaint_stays(text):
    assert reader.redact(text, []) == text


def test_i6q4_no_listed_name_is_a_word_of_the_app_or_of_the_example_sentences():
    """The danger check reads the whole text, but a symptom taken for a name would never reach the reader."""
    rows = (ROOT / "ml/text_reader/data/descriptions.jsonl").read_text(encoding="utf-8").splitlines()
    texts = [json.loads(row)["text"] for row in rows]
    texts += [keyword for _question, _language, keyword in SNAP.keywords] + [phrase for _sign, _language, phrase in SNAP.danger_terms]
    texts += [name for _kind, name in SNAP.names]
    texts += [t for q in SNAP.questions.values() for t in q.text.values()]
    texts += [t for i in SNAP.illnesses.values() for t in i.label.values()]
    words = {w for text in texts for w in re.split(r"[^\w]+", text)}
    assert len(words) > 3000
    assert sorted(w for w in words if reader.is_first_name(w)) == []


def test_i6q4_a_name_that_is_in_no_profile_does_not_reach_the_reader(client, monkeypatch):
    seen = []
    original = reader.convert
    monkeypatch.setattr(reader, "convert", lambda snap, text: seen.append(text) or original(snap, text))
    headers, _ = register(client)
    cid = client.post("/api/v1/consultations", json={"profileId": new_profile(client, headers)}, headers=headers).json()["consultationId"]
    text = "Ma voisine Samira et son fils Nizar toussent, moi aussi"
    assert client.post(f"/api/v1/consultations/{cid}/description", json={"text": text}, headers=headers).status_code == 200
    assert len(seen) == 1 and "Samira" not in seen[0] and "Nizar" not in seen[0]
