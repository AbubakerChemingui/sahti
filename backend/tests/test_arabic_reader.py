"""FR-41: the small Arabic words « في » and « بـ » (in) say the same thing, and a burning feeling is not always heartburn."""
import pytest

from app import clinical
from app.engine import reader

SNAP = clinical.load_bundle()


def read(text):
    return {i["questionCode"]: i["value"] for i in reader.convert(SNAP, text)}


@pytest.mark.parametrize("text, code", [
    ("عندي ألم في الرأس", "Q_HEADACHE"), ("عندي ألم بالرأس", "Q_HEADACHE"), ("رأسي يؤلمني", "Q_HEADACHE"), ("وجع الرأس", "Q_HEADACHE"),
    ("ألم في الحلق", "Q_SORE_THROAT"), ("أشكو من ألم بالحلق", "Q_SORE_THROAT"),
    ("حكة بالعينين", "Q_ITCHY_EYES"), ("عندي إسهال وقيء", "Q_NAUSEA"), ("عندي استفراغ", "Q_NAUSEA"),
    ("أشعر بحرقة بالمعدة", "Q_BURNING_AFTER_MEALS"), ("عندي حرقة في المعدة", "Q_BURNING_AFTER_MEALS"), ("حرقة بعد الأكل", "Q_BURNING_AFTER_MEALS")])
def test_the_same_complaint_is_read_however_the_small_word_is_written(text, code):
    assert read(text).get(code) == "YES"


@pytest.mark.parametrize("text", ["عندي حرقة في البول", "لدي ألم عند التبول وحرقة", "حرقة في العين", "حرقة في الجلد", "حرقة بعد التبول",
                                  "brûlures après avoir uriné", "brûlure après un coup de soleil"])
def test_a_burning_feeling_elsewhere_is_not_heartburn(text):
    assert "Q_BURNING_AFTER_MEALS" not in read(text)


@pytest.mark.parametrize("text, code", [("ليس عندي ألم بالرأس", "Q_HEADACHE"), ("بدون قيء", "Q_NAUSEA")])
def test_a_no_before_the_words_still_gives_no(text, code):
    assert read(text)[code] == "NO"


@pytest.mark.parametrize("text, code", [
    ("j'ai le nez bouché et mal au front", "Q_FACE_PRESSURE"), ("جبهتي تؤلمني", "Q_FACE_PRESSURE"), ("أشعر بآلام في الجسم", "Q_BODY_ACHES"),
    ("je ne vais pas à la selle depuis 4 jours", "Q_FEWER_STOOLS"), ("لم أتبرز منذ أربعة أيام", "Q_FEWER_STOOLS"), ("je ne suis pas allé à la selle depuis 3 jours", "Q_FEWER_STOOLS"),
    ("ألم أسفل الظهر بعد حمل صندوق", "Q_LOCAL_PAIN"), ("مغص منذ البارحة", "Q_STOMACH_CRAMPS"), ("j'ai des douleurs au ventre", "Q_STOMACH_CRAMPS")])
def test_common_ways_to_say_a_covered_complaint_are_read(text, code):
    assert read(text).get(code) == "YES"
