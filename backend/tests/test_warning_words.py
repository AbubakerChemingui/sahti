"""FR-42, I11-Q11: a warning sign written in one's own words is asked about, not only the signs that stop the consultation."""
import pytest

from app import clinical
from app.engine import consultation as cons
from app.engine import danger
from app.engine.safety_suite import _profile

SNAP = clinical.load_bundle()

FOUND = {
    "DS_SEVERE_BELLY_PAIN": ["j'ai la diarrhée et un mal de ventre insupportable", "j'ai très mal au ventre", "douleur atroce au ventre",
                             "mal au ventre à me plier en deux", "crampes horribles au ventre", "ألم شديد في البطن", "ألم شديد بالبطن",
                             "بطني يؤلمني بشدة", "كرشي توجع فيا برشا", "kerchi touja3 fia barcha"],
    "DS_CANNOT_USE_LIMB": ["je n'arrive plus à marcher", "impossible de bouger le bras", "je ne peux pas poser le pied", "لا أستطيع المشي",
                           "لا أستطيع تحريك ذراعي", "ما نجمش نمشي"],
    "DS_DEHYDRATION": ["mon fils a très soif et fait très peu pipi", "je crois qu'il est déshydraté", "عطش شديد", "أشعر بالعطش الشديد"],
    "DS_BLISTERS": ["coup de soleil avec des cloques", "je me suis brûlé, il y a des ampoules", "حروق الشمس مع فقاعات"],
    "DS_LARGE_BURN": ["une grande brûlure sur la jambe", "brûlure très étendue", "حرق كبير في الساق"],
    "DS_SPREADING_REDNESS": ["la rougeur s'étend autour de la piqûre", "c'est rouge et ça s'étend", "الاحمرار ينتشر حول اللسعة"],
    "DS_BLOOD_VOMIT": ["تقيؤ بالدم"], "DS_STROKE": ["تنميل بالوجه", "ثقل بالكلام", "ضعف مفاجئ بالذراع"], "DS_CONFUSION": ["صعوبة بالاستيقاظ"]}


@pytest.mark.parametrize("code, text", [(c, t) for c, texts in FOUND.items() for t in texts])
def test_a_warning_sign_in_own_words_is_asked_about(code, text):
    assert code in danger.scan_text(SNAP, text)


@pytest.mark.parametrize("text", [
    "j'ai un peu mal au ventre", "mal au ventre et diarrhée", "mal de gorge très fort", "j'ai mal au genou quand je marche",
    "coup de soleil sur les épaules", "brûlures d'estomac après manger", "j'ai une petite brûlure au doigt", "j'ai la bouche sèche",
    "une plaque rouge qui gratte", "ألم خفيف في البطن", "عندي إسهال ومغص", "حرقة في المعدة", "ركبتي تؤلمني عندما أمشي", "j'ai soif"])
def test_an_everyday_complaint_raises_no_warning(text):
    assert danger.scan_text(SNAP, text) == []


def test_the_warning_is_shown_and_the_consultation_goes_on():
    state = cons.start(SNAP, _profile(), "fr")
    reply = cons.describe(SNAP, state, "j'ai la diarrhée et un mal de ventre insupportable", [])
    assert [d["dangerSignCode"] for d in reply["dangerConfirmations"]] == ["DS_SEVERE_BELLY_PAIN"]
