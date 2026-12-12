"""Generate the SYNTHETIC training and validation descriptions for the text reader (SRS §10.0, §10.4).

    python ml/reader/generate_train.py      # writes data/train.jsonl, data/val.jsonl and data/labels.json

How it works ("systematic variations", SRS §10.4):
1. pick an illness of the demo bundle (or OUT_OF_SCOPE, or a text with no symptom at all);
2. for each reader question, say YES with the bundle's symptom likelihood, sometimes say NO explicitly;
3. write every stated answer with a random phrase from the banks below, in French or MSA;
4. add variation: openers, filler sentences, a duration, typos, French words inside Arabic.

The frozen test set (data/test.jsonl) is NOT made by this script: it is written by hand with other
phrasings, so the test measures generalisation and not the templates. Output is deterministic (seeded).
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json  # noqa: E402
from common import BUNDLE, DATA_DIR, NO, YES, label_set, validate_row, write_jsonl  # noqa: E402

# --- Phrase banks -------------------------------------------------------------------------------
# PHRASES[question][language][value] = list of clauses. Every clause states exactly one answer.
# A clause may imply another YES (a band-like headache implies a headache): see IMPLIES below.
PHRASES = {
    "Q_FEVER": {
        "fr": {YES: ["j'ai de la fièvre", "je suis fiévreux", "j'ai de la température", "j'ai chaud et des frissons",
                     "j'ai un peu de fièvre", "je fais de la fièvre le soir", "le thermomètre indique 38"],
               NO: ["je n'ai pas de fièvre", "pas de fièvre", "aucune fièvre", "pas de température", "ma température est normale"]},
        "ar": {YES: ["عندي حمى", "أعاني من الحمى", "حرارتي مرتفعة", "أشعر بالحمى والقشعريرة", "عندي ارتفاع في درجة الحرارة",
                     "تأتيني الحمى في المساء", "ميزان الحرارة يشير إلى 38"],
               NO: ["ليس لدي حمى", "لا توجد حمى", "حرارتي طبيعية", "بدون حمى", "لم ترتفع حرارتي"]},
    },
    "Q_RUNNY_NOSE": {
        "fr": {YES: ["j'ai le nez qui coule", "j'ai le nez bouché", "je me mouche sans arrêt", "mon nez coule tout le temps",
                     "j'ai le nez pris"],
               NO: ["mon nez n'est pas bouché", "pas de nez qui coule", "je n'ai pas le nez bouché", "le nez est dégagé"]},
        "ar": {YES: ["أنفي يسيل", "عندي سيلان في الأنف", "أنفي مسدود", "عندي انسداد في الأنف", "أمسح أنفي طوال الوقت"],
               NO: ["أنفي ليس مسدودا", "لا يوجد سيلان في الأنف", "أنفي سليم", "ليس لدي انسداد في الأنف"]},
    },
    "Q_SNEEZING": {
        "fr": {YES: ["j'éternue beaucoup", "j'éternue souvent", "j'ai des éternuements", "j'éternue sans arrêt"],
               NO: ["je n'éternue pas", "pas d'éternuements"]},
        "ar": {YES: ["أعطس كثيرا", "أعطس باستمرار", "عندي عطس متكرر", "لا أتوقف عن العطس"],
               NO: ["لا أعطس", "ليس لدي عطس"]},
    },
    "Q_SORE_THROAT": {
        "fr": {YES: ["j'ai mal à la gorge", "la gorge me fait mal", "ma gorge est irritée", "j'ai la gorge qui gratte",
                     "j'ai une douleur à la gorge"],
               NO: ["je n'ai pas mal à la gorge", "pas de mal de gorge", "la gorge va bien"]},
        "ar": {YES: ["عندي ألم في الحلق", "حلقي يؤلمني", "عندي التهاب في الحلق", "أشعر بحكة في الحلق", "حلقي متهيج"],
               NO: ["حلقي لا يؤلمني", "لا يوجد ألم في الحلق", "ليس لدي ألم في الحلق"]},
    },
    "Q_PAIN_SWALLOWING": {
        "fr": {YES: ["j'ai mal quand j'avale", "avaler me fait mal", "ça fait mal en avalant", "j'ai du mal à avaler tellement ça fait mal"],
               NO: ["j'avale sans douleur", "pas de douleur en avalant", "avaler ne fait pas mal"]},
        "ar": {YES: ["أتألم عند البلع", "البلع مؤلم", "يؤلمني البلع", "أجد ألما عندما أبلع الطعام"],
               NO: ["أبلع بدون ألم", "البلع ليس مؤلما", "لا ألم عند البلع"]},
    },
    "Q_COUGH": {
        "fr": {YES: ["je tousse", "j'ai une toux sèche", "j'ai une toux grasse", "je tousse beaucoup la nuit", "j'ai de la toux"],
               NO: ["je ne tousse pas", "pas de toux", "aucune toux"]},
        "ar": {YES: ["أسعل", "عندي سعال", "عندي سعال جاف", "أسعل كثيرا في الليل", "عندي كحة"],
               NO: ["لا أسعل", "بدون سعال", "ليس لدي سعال"]},
    },
    "Q_HEADACHE": {
        "fr": {YES: ["j'ai mal à la tête", "la tête me fait mal", "j'ai des maux de tête", "j'ai une douleur à la tête",
                     "j'ai un mal de crâne"],
               NO: ["je n'ai pas mal à la tête", "pas de mal de tête", "aucun mal de tête"]},
        "ar": {YES: ["عندي صداع", "رأسي يؤلمني", "أشعر بألم في الرأس", "أعاني من الصداع", "عندي وجع في الرأس"],
               NO: ["ليس لدي صداع", "لا يوجد صداع", "رأسي لا يؤلمني"]},
    },
    "Q_HEAD_BAND": {
        "fr": {YES: ["ma tête est serrée comme dans un étau", "ça serre autour de la tête comme un bandeau",
                     "je sens une pression tout autour du front", "j'ai l'impression d'un casque trop serré sur la tête"],
               NO: ["la douleur ne serre pas la tête", "ce n'est pas comme un bandeau"]},
        "ar": {YES: ["كأن حزاما يشد رأسي", "أشعر بضغط حول رأسي", "ألم ضاغط حول الجبهة", "رأسي مشدود كأنه في كماشة"],
               NO: ["الألم لا يضغط حول الرأس", "ليس مثل الحزام"]},
    },
    "Q_LOOSE_STOOLS": {
        "fr": {YES: ["j'ai la diarrhée", "j'ai des selles liquides", "je vais aux toilettes tout le temps", "j'ai la courante",
                     "mes selles sont très liquides"],
               NO: ["je n'ai pas de diarrhée", "pas de diarrhée", "les selles sont normales"]},
        "ar": {YES: ["عندي إسهال", "برازي سائل", "أدخل الحمام كثيرا", "أعاني من الإسهال", "عندي براز سائل عدة مرات"],
               NO: ["ليس لدي إسهال", "لا يوجد إسهال", "البراز طبيعي"]},
    },
    "Q_STOMACH_CRAMPS": {
        "fr": {YES: ["j'ai des crampes au ventre", "j'ai mal au ventre", "j'ai des coliques", "mon ventre me tord",
                     "j'ai des douleurs au ventre"],
               NO: ["je n'ai pas mal au ventre", "pas de crampes", "le ventre va bien"]},
        "ar": {YES: ["عندي تقلصات في البطن", "عندي مغص", "بطني يؤلمني", "أشعر بألم في البطن", "عندي مغص شديد"],
               NO: ["بطني لا يؤلمني", "لا يوجد مغص", "ليس لدي تقلصات"]},
    },
    "Q_BURNING_AFTER_MEALS": {
        "fr": {YES: ["j'ai des brûlures d'estomac après manger", "ça brûle derrière le sternum après les repas",
                     "après le repas j'ai une brûlure dans la poitrine", "j'ai des aigreurs après chaque repas"],
               NO: ["pas de brûlure après les repas", "je n'ai pas de brûlures d'estomac"]},
        "ar": {YES: ["عندي حرقة في المعدة بعد الأكل", "أشعر بحرقة خلف الصدر بعد الطعام", "تأتيني حرقة بعد كل وجبة",
                     "بعد الأكل أحس بحرقان في صدري"],
               NO: ["ليس لدي حرقة بعد الأكل", "لا توجد حرقة في المعدة"]},
    },
    "Q_SOUR_TASTE": {
        "fr": {YES: ["j'ai un goût acide dans la bouche", "j'ai des remontées acides", "ça remonte acide dans la gorge",
                     "j'ai un goût amer et acide qui remonte"],
               NO: ["pas de goût acide", "rien ne remonte dans la bouche"]},
        "ar": {YES: ["عندي طعم حامض في فمي", "أشعر بارتجاع حمضي", "يصعد طعم حامض إلى فمي", "عندي حموضة تصعد إلى الفم"],
               NO: ["لا يوجد طعم حامض", "لا يصعد شيء إلى فمي"]},
    },
}

# French clauses used inside Arabic text (FR-41: French words inside Arabic), YES only.
LOANWORDS = {
    "Q_FEVER": ["عندي fièvre", "عندي température"],
    "Q_RUNNY_NOSE": ["عندي nez bouché", "أنفي bouché"],
    "Q_SORE_THROAT": ["عندي mal à la gorge", "عندي angine في الحلق"],
    "Q_COUGH": ["عندي toux", "عندي la toux"],
    "Q_HEADACHE": ["عندي mal de tête"],
    "Q_LOOSE_STOOLS": ["عندي diarrhée"],
    "Q_STOMACH_CRAMPS": ["عندي des crampes في البطن"],
    "Q_BURNING_AFTER_MEALS": ["عندي des brûlures بعد الأكل"],
    "Q_SOUR_TASTE": ["عندي reflux وطعم حامض"],
}

IMPLIES = {("Q_HEAD_BAND", YES): ("Q_HEADACHE", YES), ("Q_PAIN_SWALLOWING", YES): ("Q_SORE_THROAT", YES)}

OPENERS = {"fr": ["", "", "Bonjour, ", "Salut, ", "Bonjour docteur, ", "Voilà, ", "Je ne me sens pas bien : "],
           "ar": ["", "", "مرحبا، ", "السلام عليكم، ", "صباح الخير، ", "لست بخير: "]}
JOINERS = {"fr": [", ", " et ", ". ", ", et aussi ", ". En plus, ", " mais "],
           "ar": ["، ", " و", "، كذلك ", ". ", "، وأيضا ", " لكن "]}
FILLERS = {"fr": ["je suis très fatigué", "je dors mal", "je travaille beaucoup en ce moment", "je ne sais pas quoi prendre",
                  "j'ai peu d'appétit", "je me sens faible"],
           "ar": ["أشعر بتعب شديد", "لا أنام جيدا", "أعمل كثيرا هذه الأيام", "لا أعرف ماذا آخذ", "ليست لدي شهية", "أشعر بالضعف"]}
DURATIONS = {"fr": [("depuis {n} jours", None), ("depuis hier", 1), ("ça a commencé il y a {n} jours", None), ("depuis {n} jours environ", None)],
             "ar": [("منذ {n} أيام", None), ("منذ أمس", 1), ("بدأ ذلك قبل {n} أيام", None), ("منذ حوالي {n} أيام", None)]}


def likelihoods() -> dict:
    with (BUNDLE / "symptom_likelihoods.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    illnesses = [c for c in rows[0] if c != "questionCode"]
    return {ill: {r["questionCode"]: float(r[ill]) for r in rows} for ill in illnesses}


def typo(text: str, rng: random.Random, language: str) -> str:
    """One or two realistic slips: dropped accents, Arabic letter variants, a swapped or doubled letter."""
    if language == "fr" and rng.random() < 0.6:
        text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    if language == "ar" and rng.random() < 0.6:
        for a, b in (("أ", "ا"), ("إ", "ا"), ("ة", "ه"), ("ى", "ي")):
            text = text.replace(a, b)
    words = text.split(" ")
    for _ in range(rng.randint(1, 2)):
        i = rng.randrange(len(words))
        w = words[i]
        if len(w) > 3:
            j = rng.randrange(len(w) - 1)
            w = w[:j] + w[j + 1] + w[j] + w[j + 2:] if rng.random() < 0.5 else w[:j] + w[j] + w[j:]
            words[i] = w
    return " ".join(words)


def make(rng: random.Random, language: str, labels_ok: list, likes: dict, n: int) -> dict:
    kind = rng.random()
    answers: dict = {}
    if kind < 0.06:                                   # no relevant symptom at all
        pass
    elif kind < 0.14:                                 # OUT_OF_SCOPE-like: one or two random symptoms
        for code in rng.sample(labels_ok, rng.randint(1, 2)):
            answers[code] = YES
    else:
        illness = rng.choice([i for i in likes if i != "OUT_OF_SCOPE"])
        for code in labels_ok:
            p = likes[illness].get(code, 0.05)
            r = rng.random()
            if r < p * 0.85:
                answers[code] = YES
            elif r > 1 - 0.12:                        # sometimes an explicit "no"
                answers[code] = NO
        yes = [c for c, v in answers.items() if v == YES]
        if not yes:
            top = max(labels_ok, key=lambda c: likes[illness].get(c, 0))
            answers[top] = YES
        while sum(v == YES for v in answers.values()) > 4:
            answers.pop(rng.choice([c for c, v in answers.items() if v == YES]))
        while sum(v == NO for v in answers.values()) > 2:
            answers.pop(rng.choice([c for c, v in answers.items() if v == NO]))

    tags = []
    mixed = language == "ar" and rng.random() < 0.2
    clauses, labels = [], {}
    for code, value in answers.items():
        if mixed and value == YES and code in LOANWORDS and "mixed" not in tags:
            clauses.append(rng.choice(LOANWORDS[code]))
            tags.append("mixed")
        else:
            clauses.append(rng.choice(PHRASES[code][language][value]))
        labels[code] = value
        implied = IMPLIES.get((code, value))
        if implied and labels.get(implied[0]) != NO:
            labels[implied[0]] = implied[1]
    # an implied YES must not contradict an explicit NO in the same text: drop that NO clause
    for (code, value), (target, tvalue) in IMPLIES.items():
        if answers.get(code) == value and answers.get(target) == NO:
            clauses.remove(next(c for c in clauses if c in PHRASES[target][language][NO]))
            labels[target] = tvalue
    if rng.random() < 0.3:
        clauses.insert(rng.randrange(len(clauses) + 1), rng.choice(FILLERS[language]))
    rng.shuffle(clauses) if rng.random() < 0.5 else None

    duration = None
    if rng.random() < 0.5:
        pattern, fixed = rng.choice(DURATIONS[language])
        duration = fixed if fixed is not None else rng.randint(3, 9)   # 3–9: Arabic plural "أيام"
        clauses.append(pattern.format(n=duration))
    if not clauses:
        clauses = [rng.choice(FILLERS[language])]

    text = clauses[0]
    for clause in clauses[1:]:
        text += rng.choice(JOINERS[language]) + clause
    text = rng.choice(OPENERS[language]) + text
    if language == "fr":                              # capital letter at the start of each sentence
        text = ". ".join(part[:1].upper() + part[1:] for part in text.split(". "))
    text += rng.choice([".", ".", "", "!", " ..."])
    if rng.random() < 0.2:
        text = typo(text, rng, language)
        tags.append("typo")
    return {"id": f"{language}-{n:05d}", "origin": "SYNTHETIC", "language": language, "text": text,
            "labels": dict(sorted(labels.items())), "durationDays": duration, "tags": sorted(tags)}


def generate(count: int, seed: int, prefix: str) -> list:
    rng = random.Random(seed)
    labels_ok = label_set()
    missing = set(labels_ok) - set(PHRASES)
    if missing:
        raise SystemExit(f"no phrases for {sorted(missing)}: add them to PHRASES first")
    likes = likelihoods()
    rows, seen = [], set()
    n = 0
    while len(rows) < count:
        language = "fr" if len(rows) % 2 == 0 else "ar"   # 50 % MSA (SRS §10.0 asks ≥ 40 %)
        row = make(rng, language, labels_ok, likes, n)
        n += 1
        if row["text"] in seen:
            continue
        seen.add(row["text"])
        row["id"] = f"{prefix}-{row['id']}"
        problems = validate_row(row, labels_ok)
        if problems:
            raise SystemExit(f"generator bug in {row['id']}: {problems}")
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--train", type=int, default=1600)
    parser.add_argument("--val", type=int, default=300)
    args = parser.parse_args()
    train = generate(args.train, seed=488, prefix="tr")
    val = generate(args.val, seed=2026, prefix="va")
    train_texts = {r["text"] for r in train}
    val = [r for r in val if r["text"] not in train_texts]
    write_jsonl(DATA_DIR / "train.jsonl", train)
    write_jsonl(DATA_DIR / "val.jsonl", val)
    # The notebook has no clinical bundle: give it the label order (question-bank order).
    (DATA_DIR / "labels.json").write_text(json.dumps(label_set()) + "\n", encoding="utf-8", newline="\n")
    print(f"train: {len(train)}  val: {len(val)}  (written to {DATA_DIR})")


if __name__ == "__main__":
    main()
