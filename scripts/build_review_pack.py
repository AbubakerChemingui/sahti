"""Build the pharmacist review workbook from a clinical data bundle.

    python scripts/build_review_pack.py [bundle_dir] [output.xlsx]

Defaults: backend/clinical_data/demo_v2 → docs/clinical-review/Sahti_revue_donnees_cliniques.xlsx

Why a generated workbook: the reviewer (NFR-23, OQ-01) must see exactly what the app uses, in
plain French, with a place to write a decision, a correction and a source for every row. Codes
such as `216` months or `MORNING|MIDDAY` are rendered as text; the raw code stays in column A so
corrections can be traced back to the CSV row. Nothing clinical is added here — the script only
re-presents the bundle, plus a few checks (gaps in dose coverage, empty cells of the
contraindication matrix) that point the reviewer at what is missing.

Requires openpyxl (requirements-dev.txt). Text is French: the reviewer is a Tunisian pharmacist
and the bundle's clinical labels are French; Arabic columns are kept for the MSA review (DQ-03).
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
except ImportError:  # pragma: no cover - dev tool only
    sys.exit("openpyxl is needed: pip install -r requirements-dev.txt")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "backend" / "clinical_data" / "demo_v2"
DEFAULT_OUT = ROOT / "docs" / "clinical-review" / "Sahti_revue_donnees_cliniques.xlsx"

# The 20 illnesses accepted for v1 (RE §1.1). Order is the stakeholder's estimate; OQ-16 asks the
# reviewer to confirm it. Only the bundle decides which illnesses the app actually handles.
SCOPE = [
    (1, "Rhume", "COLD"), (2, "Grippe", "FLU"), (3, "Mal de gorge (angine)", "SORE_THROAT"),
    (4, "Allergie saisonnière (rhinite allergique)", "ALLERGIC_RHINITIS"), (5, "Toux aiguë", "COUGH"),
    (6, "Céphalée de tension", "TENSION_HEADACHE"), (7, "Brûlures d'estomac / indigestion", "HEARTBURN"),
    (8, "Diarrhée aiguë", "DIARRHOEA"), (9, "Constipation", "CONSTIPATION"),
    (10, "Douleurs musculaires et du dos, petites entorses", "MUSCLE_PAIN"), (11, "Règles douloureuses", "PERIOD_PAIN"),
    (12, "Sinusite aiguë", "SINUSITIS"), (13, "Yeux qui grattent (conjonctivite allergique)", "ALLERGIC_EYES"),
    (14, "Mal des transports / nausées", "MOTION_SICKNESS"), (15, "Aphtes", "MOUTH_ULCER"),
    (16, "Piqûres d'insectes", "INSECT_BITE"), (17, "Coups de soleil et petites brûlures", "SUNBURN"),
    (18, "Pied d'athlète / teigne", "SKIN_FUNGUS"), (19, "Acné légère", "ACNE"), (20, "Pellicules", "DANDRUFF"),
]

# Profile weight limits applied by the app (SRS §8.5 defaults, OQ-14); used for the gap check.
CHILD_WEIGHT, ADULT_WEIGHT = (8.0, 150.0), (30.0, 300.0)
ADULT_MONTHS, NO_LIMIT_MONTHS = 216, 1440

DECISIONS = ["OK", "À corriger", "À supprimer", "Je ne sais pas"]
MOMENTS = {"MORNING": "matin", "MIDDAY": "midi", "EVENING": "soir", "NIGHT": "nuit"}
MEALS = {"AFTER_MEAL": "après le repas", "BEFORE_MEAL": "avant le repas", "WITH_MEAL": "pendant le repas",
         "ANY": "pendant ou en dehors des repas"}
UNITS = {"TABLET": "comprimé(s)", "ML": "ml", "SACHET": "sachet(s)", "SPRAY": "pulvérisation(s) dans chaque narine",
         "CAPSULE": "gélule(s)", "DROP": "goutte(s)", "SUPPOSITORY": "suppositoire(s)", "MEASURE": "mesure(s)"}
ANSWERS = {"YES": "Oui", "NO": "Non", "UNSURE": "Pas sûr"}
LEVELS = {"EMERGENCY": "URGENCE — « situation dangereuse », appeler le 190 (SAMU) / 198 (protection civile)",
          "URGENT": "Voir un médecin rapidement"}
CLASSES = {"ANALGESIC": "Antalgique", "NSAID": "Anti-inflammatoire (AINS)", "REHYDRATION": "Réhydratation",
           "ANTACID": "Antiacide", "SALINE": "Solution saline", "ANTICOAGULANT": "Anticoagulant",
           # classes of the medicines a patient already takes (terms.csv)
           "ANTIPLATELET": "Antiagrégant", "ACE_ARB": "IEC ou sartan", "DIURETIC": "Diurétique",
           "BETA_BLOCKER": "Bêtabloquant", "LITHIUM": "Lithium", "CORTICOSTEROID": "Corticoïde",
           "SEROTONIN": "Antidépresseur ISRS/IRSNa ou tramadol", "POTASSIUM": "Médicament qui augmente le potassium",
           "CARDIAC_GLYCOSIDE": "Digoxine", "NICORANDIL": "Nicorandil", "PENTOXIFYLLINE": "Pentoxifylline",
           "QUINOLONE": "Quinolone", "VITAMIN_K_ANTAGONIST": "Antivitamine K",
           "ENZYME_INDUCER": "Inducteur enzymatique (épilepsie, rifampicine, millepertuis)",
           "HEPATOTOXIC": "Médicament hépatotoxique", "FLUCLOXACILLIN": "Flucloxacilline",
           "ANTACID_SPACING": "Médicament à espacer d'un antiacide (cité par la notice)",
           "BOUND_BY_ANTACID": "Médicament à espacer d'un antiacide (non cité par la notice)",
           "ADSORBENT": "Pansement intestinal (argile, charbon)", "DIABETES_MEDICINE": "Médicament du diabète",
           "ASTHMA_MEDICINE": "Médicament de l'asthme", "HYPERTENSION_MEDICINE": "Médicament de la tension",
           "HEART_MEDICINE": "Médicament du cœur", "CHOLESTEROL_MEDICINE": "Médicament du cholestérol"}

# ---------------------------------------------------------------- styles
FONT = "Arial"
F_BODY = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_TITLE = Font(name=FONT, size=14, bold=True, color="00563B")
F_NOTE = Font(name=FONT, size=9, italic=True, color="555555")
FILL_HEAD = PatternFill("solid", fgColor="00563B")      # pharmacy green: data columns
FILL_REVIEW_HEAD = PatternFill("solid", fgColor="7A5C00")  # brown: reviewer columns
FILL_INPUT = PatternFill("solid", fgColor="FFF2A8")     # yellow: cells the reviewer fills in
FILL_BLOCK = PatternFill("solid", fgColor="F8D0D0")     # red: a rule already blocks
FILL_WARN = PatternFill("solid", fgColor="FCE4D6")
FILL_CALC = PatternFill("solid", fgColor="E8F0FA")      # blue: review aid, computed
THIN = Side(style="thin", color="BBBBBB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
WRAP_RTL = Alignment(wrap_text=True, vertical="top", horizontal="right", readingOrder=2)

REVIEW_COLS = [("Décision", 14), ("Correction proposée", 38), ("Source / référence", 26), ("Commentaire", 32)]


def read(bundle: Path, name: str) -> list[dict]:
    path = bundle / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def months_text(m: int) -> str:
    if m >= NO_LIMIT_MONTHS:
        return "sans limite"
    if m % 12 == 0:
        return f"{m // 12} ans"
    return f"{m} mois (≈ {m / 12:.1f} ans)"


def age_range_text(lo: int, hi: int) -> str:
    """Bundle ages are inclusive month counts; 215 means 'up to 17 years 11 months'."""
    if hi >= NO_LIMIT_MONTHS:
        return f"à partir de {months_text(lo)}"
    upper = f"{(hi + 1) // 12} ans" if (hi + 1) % 12 == 0 else months_text(hi)
    return f"de {months_text(lo)} à moins de {upper}" if (hi + 1) % 12 == 0 else f"de {months_text(lo)} à {upper}"


def num(x: str | float) -> str:
    f = float(x)
    return str(int(f)) if f.is_integer() else str(f).replace(".", ",")


def weight_text(lo: str, hi: str) -> str:
    if float(hi) >= 300:
        return f"{num(lo)} kg et plus"
    return f"{num(lo)} à {num(hi)} kg"


# ---------------------------------------------------------------- sheet helpers
def header(ws, row: int, cols: list[tuple[str, int]], review: bool = True) -> int:
    """Write data headers, then the four reviewer headers; return the first reviewer column."""
    all_cols = cols + (REVIEW_COLS if review else [])
    for i, (title, width) in enumerate(all_cols, start=1):
        c = ws.cell(row=row, column=i, value=title)
        c.font, c.alignment, c.border = F_HEAD, Alignment(wrap_text=True, vertical="center"), BORDER
        c.fill = FILL_REVIEW_HEAD if review and i > len(cols) else FILL_HEAD
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.row_dimensions[row].height = 30
    ws.freeze_panes = ws.cell(row=row + 1, column=2)
    return len(cols) + 1


def body_row(ws, row: int, values: list, rtl_cols: tuple = (), first_review: int | None = None,
             fill=None) -> None:
    for i, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=i, value=v)
        c.font, c.border = F_BODY, BORDER
        c.alignment = WRAP_RTL if i in rtl_cols else WRAP
        if fill is not None:
            c.fill = fill
    if first_review:
        for j in range(first_review, first_review + len(REVIEW_COLS)):
            c = ws.cell(row=row, column=j)
            c.fill, c.border, c.font, c.alignment = FILL_INPUT, BORDER, F_BODY, WRAP


def decision_dropdown(ws, col: int, first: int, last: int) -> None:
    if last < first:
        return
    dv = DataValidation(type="list", formula1='"' + ",".join(DECISIONS) + '"', allow_blank=True,
                        errorTitle="Décision", error="Choisissez dans la liste.", showErrorMessage=True)
    ws.add_data_validation(dv)
    letter = get_column_letter(col)
    dv.add(f"{letter}{first}:{letter}{last}")


def title(ws, text: str, note: str) -> int:
    ws["A1"] = text
    ws["A1"].font = F_TITLE
    ws["A2"] = note
    ws["A2"].font = F_NOTE
    ws["A2"].alignment = Alignment(wrap_text=False)
    return 4


def table(ws, cols, rows, note, sheet_title, rtl_cols=()):
    """Standard review sheet: title, header, rows with yellow reviewer cells and a dropdown."""
    start = title(ws, sheet_title, note)
    first_review = header(ws, start, cols)
    for k, values in enumerate(rows):
        body_row(ws, start + 1 + k, values, rtl_cols, first_review)
    decision_dropdown(ws, first_review, start + 1, start + len(rows))
    ws.auto_filter.ref = f"A{start}:{get_column_letter(first_review + len(REVIEW_COLS) - 1)}{start + len(rows)}"
    ws.sheet_view.zoomScale = 90
    return start, first_review


# ---------------------------------------------------------------- checks (review aids)
def _covers(bands: list[dict], age: int, weight: float) -> bool:
    return any(int(b["minAgeMonths"]) <= age <= int(b["maxAgeMonths"])
               and float(b["minWeightKg"]) <= weight <= float(b["maxWeightKg"]) for b in bands)


def dose_gaps(bands: list[dict]) -> list[tuple[int, int, float, float]]:
    """Age × weight areas a patient can be in but no band covers → the medicine is not shown there.

    Returns (age_from, age_to, weight_from, weight_to), all inclusive. Not shown is the safe
    outcome, but the reviewer should confirm each gap is intended.
    """
    lo_age = min(int(b["minAgeMonths"]) for b in bands)
    age_cuts = sorted({24, ADULT_MONTHS, NO_LIMIT_MONTHS + 1}
                      | {int(b["minAgeMonths"]) for b in bands} | {int(b["maxAgeMonths"]) + 1 for b in bands})
    w_cuts = sorted({CHILD_WEIGHT[0], ADULT_WEIGHT[0], CHILD_WEIGHT[1] + 0.1, ADULT_WEIGHT[1] + 0.1}
                    | {float(b["minWeightKg"]) for b in bands} | {round(float(b["maxWeightKg"]) + 0.1, 1) for b in bands})
    gaps = []
    for a0, a1 in zip(age_cuts, age_cuts[1:], strict=False):
        if a0 < lo_age or a0 > NO_LIMIT_MONTHS:
            continue
        wmin, wmax = CHILD_WEIGHT if a0 < ADULT_MONTHS else ADULT_WEIGHT
        open_from = None
        segments = [w0 for w0 in w_cuts if wmin <= w0 <= wmax]
        for w0 in segments + [None]:
            covered = w0 is None or _covers(bands, a0, w0)
            if not covered and open_from is None:
                open_from = w0
            if covered and open_from is not None:
                end = round(min(w0 if w0 is not None else wmax + 0.1, wmax + 0.1) - 0.1, 1)
                gaps.append((a0, a1 - 1, open_from, end))
                open_from = None
    return gaps


def gap_covered_by(gap, others: list[tuple[str, list[dict]]]) -> tuple[str, bool]:
    """Does another medicine with the same active ingredient cover this gap? Checked on a 0.1 kg grid."""
    a0, a1, w0, w1 = gap
    ages = sorted({a0, a1} | {int(b["minAgeMonths"]) for _, bs in others for b in bs if a0 <= int(b["minAgeMonths"]) <= a1})
    steps = int(round((w1 - w0) * 10)) + 1
    points = [(a, round(w0 + i / 10, 1)) for a in ages for i in range(steps)]
    if not others:
        return "Non — aucune autre forme de ce principe actif", False
    full = [label for label, bs in others if all(_covers(bs, a, w) for a, w in points)]
    if full:
        return f"Oui — {', '.join(full)}", True
    part = [label for label, bs in others if any(_covers(bs, a, w) for a, w in points)]
    if part:
        return f"En partie — {', '.join(part)}", False
    return "Non — aucune forme de ce principe actif n'est proposée", False


def strength_mg(label: str) -> float | None:
    """mg per dose unit, read from the label ('500 mg', '120 mg/5 ml'); None when not stated."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*mg\s*/\s*(\d+(?:[.,]\d+)?)\s*ml", label)
    if m:
        return float(m.group(1).replace(",", ".")) / float(m.group(2).replace(",", "."))
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*mg", label)
    return float(m.group(1).replace(",", ".")) if m else None


def bundle_hash(bundle: Path) -> str:
    """SHA-256 over the bundle's CSV files in name order: the version the reviewer signs."""
    h = hashlib.sha256()
    for path in sorted(bundle.glob("*.csv")):
        h.update(path.name.encode())
        h.update(path.read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------- the workbook
def build(bundle: Path, out: Path) -> Path:
    d = {name: read(bundle, f"{name}.csv") for name in (
        "manifest", "illnesses", "questions", "danger_signs", "danger_terms", "screening_questions", "terms",
        "medicines", "illness_medicines", "dose_rules", "contraindication_rules", "natural_remedies",
        "illness_remedies", "remedy_rules", "prescription_patterns", "symptom_likelihoods", "settings")}
    manifest = d["manifest"][0] if d["manifest"] else {}
    illnesses = {r["code"]: r for r in d["illnesses"]}
    questions = {r["code"]: r for r in d["questions"]}
    medicines = {r["code"]: r for r in d["medicines"]}
    remedies = {r["code"]: r for r in d["natural_remedies"]}
    terms = {r["code"]: r for r in d["terms"]}
    ill_label = lambda c: illnesses[c]["labelFr"] if c in illnesses else {"ALL": "Toutes les maladies", "OUT_OF_SCOPE": "un problème hors de la liste"}.get(c, c)  # noqa: E731
    q_label = lambda c: questions[c]["labelFr"] if c in questions else c  # noqa: E731
    meds_by_ill: dict[str, list] = {}
    for r in d["illness_medicines"]:
        meds_by_ill.setdefault(r["medicineCode"], []).append(ill_label(r["illness"]))
    rems_by_ill: dict[str, list] = {}
    for r in d["illness_remedies"]:
        rems_by_ill.setdefault(r["remedyCode"], []).append(ill_label(r["illness"]))
    screened_by: dict[str, list] = {}
    for r in d["screening_questions"]:
        screened_by.setdefault(r["questionCode"], []).append(ill_label(r["illnessCode"]))

    missing = [(rank, name) for rank, name, code in SCOPE if code not in illnesses]

    wb = Workbook()
    digest = bundle_hash(bundle)
    status = manifest.get("reviewStatus", "?")
    draft_note = (f"Version examinée : {manifest.get('bundleName', bundle.name)} · statut {status} · "
                  f"empreinte SHA-256 {digest[:16]}… · Données de DÉMONSTRATION, non validées.")

    # ---- 0. Lisez-moi
    ws = wb.active
    ws.title = "Lisez-moi"
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 95
    ws["A1"] = "Sahti — revue des données cliniques"
    ws["A1"].font = F_TITLE
    ws["A2"] = draft_note
    ws["A2"].font = F_NOTE
    lines = [
        ("Ce que vous examinez", "Toutes les données médicales qu'utilise l'application Sahti : maladies, questions, "
         "signes de danger, médicaments sans ordonnance, posologies, contre-indications et remèdes naturels. "
         "Le logiciel applique ces données à la lettre : aucune dose n'est calculée, aucun médicament n'est choisi "
         "par l'intelligence artificielle. Si une donnée est fausse, l'application sera fausse."),
        ("État actuel", f"{len(illnesses)} maladies sur {len(SCOPE)} ont des données. Elles ont été préparées par le développeur pour une "
         "démonstration et n'ont JAMAIS été vérifiées par un professionnel de santé. Votre revue est nécessaire "
         "avant tout usage réel (exigence NFR-23 : une version « VALIDÉE » porte le nom d'un pharmacien ou médecin)."),
        ("Comment remplir", "Seules les cellules JAUNES sont à remplir. Pour chaque ligne : choisissez une Décision "
         "dans la liste, écrivez la correction si besoin, et la source (RCP, notice, DPM, Vidal, recommandation…). "
         "Laissez vide ce qui vous semble juste. Ne modifiez pas les colonnes vertes : la correction va dans la colonne jaune."),
        ("Décision", "OK = juste tel quel · À corriger = voir colonne Correction · À supprimer = ne doit pas figurer · "
         "Je ne sais pas = à revoir ensemble."),
        ("Cellules bleues", "Calculs automatiques pour vous aider à vérifier (par ex. mg par prise, mg/kg). "
         "Ils ne sont PAS utilisés par l'application, qui n'utilise que les tranches de posologie."),
        ("Cellules rouges", "Une règle existe déjà (par ex. un médicament bloqué en cas d'asthme)."),
        ("Ordre conseillé", "1) Posologies  2) Contre-indications (et la matrice)  3) Signes de danger  "
         "4) Médicaments  5) Remèdes  6) Questions ouvertes  7) le reste."
         + (f" Les {len(missing)} maladies sans données : onglet « Maladies à compléter »." if missing else "")),
        ("Comment l'app utilise les données", "1) Des questions de dépistage de danger sont posées à tous. "
         "2) Les réponses donnent une probabilité par maladie (onglet « Probabilités »). "
         "3) Si un signe de danger apparaît, un avertissement permanent s'affiche (190 / 198 pour une urgence). "
         "4) Le moteur de règles garde seulement les médicaments sans ordonnance liés à la maladie, retire ceux "
         "contre-indiqués pour le profil, et affiche la posologie de la tranche âge × poids exacte. "
         "5) Les remèdes naturels sont affichés avant les médicaments."),
        ("Âges", "Les âges sont stockés en mois (216 mois = 18 ans). Ils sont affichés ici en années."),
        ("Signature", "Quand les corrections seront intégrées, une nouvelle version vous sera remise avec un nouvel "
         "onglet « Validation » à signer. Rien n'est signé sur cette version de démonstration."),
    ]
    r = 4
    for label, text in lines:
        ws.cell(row=r, column=1, value=label).font = F_BOLD
        c = ws.cell(row=r, column=2, value=text)
        c.font, c.alignment = F_BODY, WRAP
        ws.cell(row=r, column=1).alignment = WRAP
        ws.row_dimensions[r].height = max(15, 15 * (len(text) // 90 + 1))
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Exemple de ligne remplie").font = F_BOLD
    r += 1
    example_cols = [("Ligne", 28), ("Décision · Correction · Source · Commentaire", 95)]
    for i, (t, _) in enumerate(example_cols, start=1):
        c = ws.cell(row=r, column=i, value=t)
        c.font, c.fill, c.border = F_HEAD, FILL_REVIEW_HEAD, BORDER
    r += 1
    body_row(ws, r, ["Posologie : Paracétamol sirop, 15 à 19,9 kg",
                     "À corriger · « 7,5 ml → 10 ml » · RCP Doliprane 2,4 % (exemple de format uniquement) · "
                     "« Préciser la seringue graduée en kg »"])
    ws.cell(row=r, column=2).fill = FILL_INPUT
    ws.cell(row=r + 1, column=1, value="(Exemple de forme seulement : il ne s'agit pas d'une vraie correction.)").font = F_NOTE
    r += 3
    ws.cell(row=r, column=1, value="Onglets").font = F_BOLD
    r += 1
    sheets_doc = [
        ("Maladies", "Les 20 maladies prévues : périmètre, âges, délai de suivi, ordre de fréquence."),
        ("Médicaments", "Médicaments sans ordonnance de la démo, forme, classe, maladies concernées."),
        ("Posologies", "Chaque tranche âge × poids → dose, nombre de prises, moments, repas, intervalle, durée maximale."),
        ("Trous de posologie", "Âges/poids où un médicament n'a aucune tranche (il n'est alors pas proposé)."),
        ("Contre-indications", "Chaque règle qui bloque un médicament (allergie, maladie, grossesse, autre médicament)."),
        ("Matrice CI", "Médicament × situation : cases rouges = déjà bloqué ; cases jaunes = à compléter."),
        ("Remèdes", "Remèdes naturels et soins à domicile, instructions, règles de sécurité."),
        ("Signes de danger", "Réponse → niveau (urgence 190/198 ou médecin) et message affiché."),
        ("Mots de danger", "Mots qui, tapés par le patient, déclenchent une confirmation de danger."),
        ("Questions", "La banque de questions posées au patient (français et arabe)."),
        ("Probabilités", "Sur 100 malades, combien ont chaque symptôme ? (utilisé pour choisir la maladie)."),
        ("Ordonnance", "Situations où le message « une ordonnance peut être nécessaire » s'affiche."),
        ("Profil — listes", "Allergies, maladies chroniques et médicaments proposés dans le profil, avec noms commerciaux."),
        ("Réglages", "Seuils : confiance minimale, marge de poids incertain…"),
        ("Questions ouvertes", "Questions auxquelles seul un professionnel peut répondre."),
*([("Maladies à compléter", f"Fiche vide pour chacune des {len(missing)} maladies sans données.")] if missing else []),
    ]
    for name, text in sheets_doc:
        ws.cell(row=r, column=1, value=name).font = F_BODY
        c = ws.cell(row=r, column=2, value=text)
        c.font, c.alignment = F_BODY, WRAP
        r += 1

    # ---- 1. Maladies
    ws = wb.create_sheet("Maladies")
    start = title(ws, "Les 20 maladies prévues", draft_note)
    cols = [("Rang estimé", 8), ("Maladie", 34), ("Données dans la démo ?", 12), ("Âge minimum", 16),
            ("Âge maximum", 14), ("Sexe", 8), ("Délai de suivi (« si pas mieux après N jours, consultez »)", 22),
            ("Dans le périmètre ? (Oui/Non)", 14), ("Rang de fréquence en Tunisie", 14),
            ("Âge min. proposé", 14), ("Âge max. proposé", 14), ("Délai de suivi proposé (jours)", 14)]
    first_review = header(ws, start, cols)
    for k, (rank, name, code) in enumerate(SCOPE):
        ill = illnesses.get(code or "")
        vals = [rank, name, "Oui" if ill else "Non"]
        if ill:
            vals += [months_text(int(ill["minAgeMonths"])), months_text(int(ill["maxAgeMonths"])),
                     {"ANY": "Tous", "F": "F", "M": "M"}.get(ill["sexRestriction"], ill["sexRestriction"]),
                     int(ill["followUpDays"])]
        else:
            vals += ["—", "—", "—", "—"]
        row = start + 1 + k
        body_row(ws, row, vals, first_review=first_review)
        for j in range(8, 13):
            ws.cell(row=row, column=j).fill = FILL_INPUT
    decision_dropdown(ws, first_review, start + 1, start + len(SCOPE))
    ws.cell(row=start + len(SCOPE) + 2, column=1,
            value="Les maladies graves (cancer, etc.) sont exclues. Avant 2 ans, l'application oriente toujours vers un médecin.").font = F_NOTE

    # ---- 2. Médicaments
    ws = wb.create_sheet("Médicaments")
    rows = [[m["code"], m["labelFr"], m["activeIngredients"].replace("|", " + "),
             CLASSES.get(m["medicineClass"], m["medicineClass"]), UNITS.get(m["form"], m["form"]).split("(")[0],
             "Oui" if m["otc"] == "true" else "NON", ", ".join(meds_by_ill.get(m["code"], [])) or "—",
             m["labelAr"]] for m in medicines.values()]
    table(ws, [("Code", 16), ("Nom affiché", 36), ("Principe(s) actif(s)", 24), ("Classe", 20), ("Forme", 14),
               ("Sans ordonnance ?", 11), ("Proposé pour", 30), ("Nom en arabe", 30)],
          rows, draft_note, "Médicaments sans ordonnance", rtl_cols=(8,))

    # ---- 3. Posologies
    ws = wb.create_sheet("Posologies")
    start = title(ws, "Posologies — tranches âge × poids (aucune dose n'est calculée par l'application)", draft_note)
    cols = [("Médicament", 30), ("Âge", 24), ("Poids", 16), ("Dose par prise", 20), ("Prises / jour", 9),
            ("Moments", 20), ("Repas", 18), ("Intervalle min. (h)", 10), ("Durée max. (jours)", 10),
            ("Aide : mg par unité", 10), ("Aide : mg par prise", 10), ("Aide : mg par jour", 10),
            ("Aide : mg/kg par prise (poids min → max)", 16)]
    first_review = header(ws, start, cols)
    for k, b in enumerate(d["dose_rules"]):
        med = medicines.get(b["medicineCode"], {})
        row = start + 1 + k
        mg = strength_mg(med.get("labelFr", ""))
        vals = [med.get("labelFr", b["medicineCode"]),
                age_range_text(int(b["minAgeMonths"]), int(b["maxAgeMonths"])),
                weight_text(b["minWeightKg"], b["maxWeightKg"]),
                f"{num(b['doseQuantity'])} {UNITS.get(b['doseUnit'], b['doseUnit'])}",
                int(b["timesPerDay"]), ", ".join(MOMENTS.get(x, x) for x in b["moments"].split("|")),
                MEALS.get(b["mealRelation"], b["mealRelation"]), num(b["minHoursBetween"]), int(b["maxDays"])]
        body_row(ws, row, vals, first_review=first_review)
        # Review aids as formulas so a correction typed in the sheet updates them (blue = not used by the app).
        if mg is not None and b["doseUnit"] in ("TABLET", "ML", "CAPSULE"):
            ws.cell(row=row, column=10, value=round(mg, 3))
            ws.cell(row=row, column=11, value=f"=J{row}*{float(b['doseQuantity'])}")
            ws.cell(row=row, column=12, value=f"=K{row}*E{row}")
            if float(b["maxWeightKg"]) < 300:
                ws.cell(row=row, column=13,
                        value=f'=TEXT(K{row}/{float(b["minWeightKg"])},"0.0")&" → "&TEXT(K{row}/{float(b["maxWeightKg"])},"0.0")')
            else:
                ws.cell(row=row, column=13, value="(pas de poids max.)")
            ws.cell(row=row, column=10).comment = Comment(
                "Lu dans le nom du médicament. Aide à la vérification seulement.", "Sahti")
        for j in range(10, 14):
            c = ws.cell(row=row, column=j)
            c.fill, c.font, c.border, c.alignment = FILL_CALC, F_BODY, BORDER, WRAP
            if j in (10, 11, 12):
                c.number_format = "0.##"
    n = len(d["dose_rules"])
    decision_dropdown(ws, first_review, start + 1, start + n)
    ws.cell(row=start + n + 2, column=1, value=(
        "Lecture : une tranche s'applique si l'âge ET le poids sont dans les bornes (bornes incluses). "
        "Enfant dont le parent n'est pas sûr du poids : l'application prend la tranche du poids − 3 kg. "
        "Si aucune tranche ne correspond, le médicament n'est pas proposé.")).font = F_NOTE

    # ---- 4. Trous de posologie
    ws = wb.create_sheet("Trous de posologie")
    rows, uncovered = [], []
    for code, med in medicines.items():
        bands = [b for b in d["dose_rules"] if b["medicineCode"] == code]
        ills = ", ".join(meds_by_ill.get(code, []))
        if not bands:
            rows.append([med["labelFr"], "Aucune posologie : jamais proposé", "—", ills])
            uncovered.append(True)
            continue
        others = [(m["labelFr"], [b for b in d["dose_rules"] if b["medicineCode"] == m["code"]])
                  for m in medicines.values()
                  if m["code"] != code and m["activeIngredients"] == med["activeIngredients"]]
        for gap in dose_gaps(bands):
            text, ok = gap_covered_by(gap, others)
            rows.append([med["labelFr"], f"Âge {age_range_text(gap[0], gap[1])}, poids {num(gap[2])} à {num(gap[3])} kg",
                         text, ills])
            uncovered.append(not ok)
    order = sorted(range(len(rows)), key=lambda i: not uncovered[i])  # true holes first
    rows, uncovered = [rows[i] for i in order], [uncovered[i] for i in order]
    start, _ = table(ws, [("Médicament", 32), ("Âge et poids sans posologie → ce médicament n'est pas proposé", 52),
                          ("Une autre forme du même principe actif est-elle proposée ?", 40), ("Maladies concernées", 30)],
                     rows, f"{draft_note} Poids possibles dans l'app : enfant 8–150 kg, adulte 30–300 kg (à confirmer, OQ-14). "
                     "Orange = le patient n'a aucune forme de ce principe actif.",
                     "Trous de posologie — est-ce voulu ?")
    for k, hole in enumerate(uncovered):
        if hole:
            for j in range(1, 5):
                ws.cell(row=start + 1 + k, column=j).fill = FILL_WARN

    # ---- 5. Contre-indications
    target_text = {
        "ALLERGY_GROUP": lambda v: next((t["labelFr"] for t in terms.values() if t["allergyGroup"] == v), f"Allergie : {v}"), "CONDITION": lambda v: f"Maladie : {terms.get(v, {}).get('labelFr', v)}",
        "MEDICINE_CLASS": lambda v: f"Prend déjà : {CLASSES.get(v, v)}", "MEDICINE": lambda v: f"Prend déjà : {v}",
        "PREGNANT": lambda v: "Enceinte (ou pas sûre)", "BREASTFEEDING": lambda v: "Allaite (ou pas sûre)",
        "AGE_BELOW_MONTHS": lambda v: f"Âge inférieur à {months_text(int(v))}",
        "AGE_ABOVE_MONTHS": lambda v: f"Âge supérieur à {months_text(int(v))}",
        "ALCOHOL_REGULAR": lambda v: "Boit de l'alcool régulièrement", "SMOKING_CURRENT": lambda v: "Fume",
        "SUBSTANCE": lambda v: f"Substance : {v}"}

    def subject_text(stype, scode):
        if stype == "MEDICINE_CLASS":
            meds = [m["labelFr"] for m in medicines.values() if m["medicineClass"] == scode]
            return f"{CLASSES.get(scode, scode)} — " + (", ".join(meds) or "aucun médicament de cette classe")
        if stype == "REMEDY":
            return remedies.get(scode, {}).get("labelFr", scode)
        return medicines.get(scode, {}).get("labelFr", scode)

    ws = wb.create_sheet("Contre-indications")
    rows = [[r["code"], subject_text(r["subjectType"], r["subjectCode"]),
             target_text.get(r["targetType"], lambda v, t=r["targetType"]: t)(r["targetValue"]),
             r["reasonFr"], r["reasonAr"], r["source"]] for r in d["contraindication_rules"]]
    table(ws, [("Code", 7), ("Médicament(s) bloqué(s)", 40), ("…si le patient", 32), ("Raison affichée", 40),
               ("Raison en arabe", 34), ("Source actuelle", 40)], rows, draft_note,
          "Contre-indications — chaque règle BLOQUE le médicament", rtl_cols=(5,))

    # ---- 6. Matrice CI: one row per situation, one column per medicine
    ws = wb.create_sheet("Matrice CI")
    start = title(ws, "Matrice : situation du patient × médicament", draft_note +
                  " Rouge = déjà bloqué. Jaune = écrivez « bloquer » ou « OK » (ou une précaution).")
    groups = {t["allergyGroup"]: t["labelFr"] for t in reversed(list(terms.values())) if t["kind"] == "ALLERGY"}
    classes = sorted({c for t in terms.values() if t["kind"] == "MEDICATION" for c in t["medicineClass"].split("|") if c})
    situations = ([("PREGNANT", "", "Grossesse"), ("BREASTFEEDING", "", "Allaitement"),
                   ("ALCOHOL_REGULAR", "", "Alcool régulier"), ("SMOKING_CURRENT", "", "Tabac")]
                  + [("ALLERGY_GROUP", g, label) for g, label in reversed(list(groups.items()))]
                  + [("CONDITION", t["code"], t["labelFr"]) for t in terms.values() if t["kind"] == "CONDITION"]
                  + [("MEDICINE_CLASS", c, f"Prend déjà : {CLASSES.get(c, c)}") for c in classes])
    for j, label in enumerate(["Situation", *(m["labelFr"] for m in medicines.values())], start=1):
        c = ws.cell(row=start, column=j, value=label)
        c.font, c.fill, c.border = F_HEAD, FILL_HEAD, BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = 46 if j == 1 else 20
    ws.row_dimensions[start].height = 58
    for i, (ttype, tval, label) in enumerate(situations, start=start + 1):
        c = ws.cell(row=i, column=1, value=label)
        c.font, c.border, c.alignment = F_BOLD, BORDER, WRAP
        for j, med in enumerate(medicines.values(), start=2):
            hits = [r["code"] for r in d["contraindication_rules"]
                    if ((r["subjectType"] == "MEDICINE" and r["subjectCode"] == med["code"])
                        or (r["subjectType"] == "MEDICINE_CLASS" and r["subjectCode"] == med["medicineClass"]))
                    and r["targetType"] == ttype and (r["targetValue"] or "") == tval]
            cell = ws.cell(row=i, column=j, value=f"BLOQUÉ ({', '.join(hits)})" if hits else None)
            cell.font, cell.border = F_BODY, BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.fill = FILL_BLOCK if hits else FILL_INPUT
    ws.freeze_panes = ws.cell(row=start + 1, column=2)
    ws.cell(row=start + len(situations) + 2, column=1, value=(
        "Déjà prévu par le logiciel : un médicament n'est jamais proposé si le patient prend déjà le même principe actif ; "
        "si le profil contient un élément non reconnu, ou reconnu mais « pas encore vérifié » (onglet Profil — listes), "
        "aucun médicament n'est proposé.")).font = F_NOTE

    # ---- 7. Remèdes
    ws = wb.create_sheet("Remèdes")
    rules_by_rem: dict[str, list] = {}
    for r in d["remedy_rules"]:
        rules_by_rem.setdefault(r["subjectCode"], []).append(
            f"{r['code']} : bloqué si {target_text.get(r['targetType'], lambda v, t=r['targetType']: t)(r['targetValue']).lower()} — {r['reasonFr']}")
    rows = [[rem["code"], rem["labelFr"], rem["instructionsFr"], ", ".join(rems_by_ill.get(rem["code"], [])) or "—",
             "\n".join(rules_by_rem.get(rem["code"], [])) or "Aucune restriction", rem["labelAr"], rem["instructionsAr"]]
            for rem in remedies.values()]
    table(ws, [("Code", 16), ("Remède", 22), ("Instructions affichées", 44), ("Proposé pour", 26),
               ("Restrictions", 36), ("Nom en arabe", 20), ("Instructions en arabe", 40)],
          rows, draft_note + " Les remèdes s'affichent AVANT les médicaments.",
          "Remèdes naturels et soins à domicile", rtl_cols=(6, 7))

    # ---- 8. Signes de danger
    ws = wb.create_sheet("Signes de danger")

    def condition_text(r):
        q = questions.get(r["questionCode"], {})
        if r["operator"] == "IN":
            vals = " ou ".join(ANSWERS.get(v, v) for v in r["value"].split("|"))
            return f"« {q.get('textFr', r['questionCode'])} » → {vals}"
        op = {"GT": "plus de", "LT": "moins de", "GE": "au moins", "LE": "au plus"}.get(r["operator"], r["operator"])
        return f"« {q.get('textFr', r['questionCode'])} » → {op} {r['value']} {q.get('unit', '')}".strip()

    rows = [[r["code"], LEVELS.get(r["level"], r["level"]), condition_text(r), r["messageFr"],
             ", ".join(screened_by.get(r["questionCode"], [])) or "Non (seulement si le patient en parle)",
             "Arrête la consultation : aucun remède ni médicament, « appelez le 190 ou le 198 »" if r["stopsConsultation"] == "true"
             else "Avertissement permanent, la consultation continue",
             r["messageAr"]] for r in d["danger_signs"]]
    table(ws, [("Code", 18), ("Niveau", 30), ("Déclenché par la réponse", 46), ("Message affiché", 30),
               ("Question posée systématiquement pour", 28), ("Ce que fait l'application", 34), ("Message en arabe", 28)], rows,
          draft_note + " Un signe de danger affiche un avertissement qui reste sur tous les écrans. Un signe qui peut être mortel arrête la consultation.",
          "Signes de danger", rtl_cols=(7,))

    # ---- 9. Mots de danger
    ws = wb.create_sheet("Mots de danger")
    lang = {"fr": "Français", "ar": "Arabe standard", "dialect": "Tunisien (darija)"}
    ds_msg = {r["code"]: r["messageFr"] for r in d["danger_signs"]}
    rows = [[ds_msg.get(r["dangerSignCode"], r["dangerSignCode"]), lang.get(r["language"], r["language"]),
             r["phrase"].replace("|", " / ").replace("*", "…").replace(" + ", "  +  ")] for r in d["danger_terms"]]
    table(ws, [("Signe de danger", 34), ("Langue", 18), ("Mot ou phrase", 60)], rows,
          draft_note + " Si le patient écrit l'un de ces mots, l'app lui demande de confirmer le danger avant tout. "
          "« visage / lèvre…  +  gonfl… » veut dire : un mot de chaque côté du +, dans n'importe quel ordre, dans la même phrase. "
          "Ajoutez les formulations fréquentes au comptoir.", "Mots qui déclenchent une confirmation de danger",
          rtl_cols=(3,))

    # ---- 10. Questions
    ws = wb.create_sheet("Questions")
    atype = {"YES_NO_UNSURE": "Oui / Non / Pas sûr", "NUMBER": "Nombre"}
    rows = [[q["code"], q["textFr"], atype.get(q["answerType"], q["answerType"]) +
             (f" ({q['min']}–{q['max']} {q['unit']})" if q["answerType"] == "NUMBER" else ""),
             "Oui" if q["code"] in screened_by else "", q["textAr"]] for q in questions.values()]
    table(ws, [("Code", 26), ("Question (français)", 50), ("Réponse", 22), ("Dépistage de danger ?", 12),
               ("Question (arabe)", 46)], rows, draft_note, "Banque de questions", rtl_cols=(5,))

    # ---- 11. Probabilités
    ws = wb.create_sheet("Probabilités")
    start = title(ws, "Sur 100 malades, combien présentent ce symptôme ?", draft_note +
                  " Utilisé pour estimer la maladie la plus probable. Corrigez dans la grille de droite (laisser vide si d'accord).")
    ill_cols = [c for c in (d["symptom_likelihoods"][0].keys() if d["symptom_likelihoods"] else []) if c != "questionCode"]
    head = ["Symptôme"] + [ill_label(c) if c != "OUT_OF_SCOPE" else "Autre problème (hors périmètre)" for c in ill_cols]
    gap_col = len(head) + 2
    for j, t in enumerate(head, start=1):
        c = ws.cell(row=start, column=j, value=t)
        c.font, c.fill, c.border = F_HEAD, FILL_HEAD, BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = 13
        if j > 1:
            c2 = ws.cell(row=start, column=gap_col + j - 1, value=f"Votre estimation — {t}")
            c2.font, c2.fill, c2.border = F_HEAD, FILL_REVIEW_HEAD, BORDER
            c2.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            ws.column_dimensions[get_column_letter(gap_col + j - 1)].width = 13
    ws.column_dimensions["A"].width = 30
    ws.row_dimensions[start].height = 60
    for i, r in enumerate(d["symptom_likelihoods"], start=start + 1):
        c = ws.cell(row=i, column=1, value=q_label(r["questionCode"]))
        c.font, c.border = F_BOLD, BORDER
        for j, col in enumerate(ill_cols, start=2):
            c = ws.cell(row=i, column=j, value=round(float(r[col]) * 100))
            c.font, c.border, c.alignment = F_BODY, BORDER, Alignment(horizontal="center")
            c2 = ws.cell(row=i, column=gap_col + j - 1)
            c2.fill, c2.border, c2.font = FILL_INPUT, BORDER, F_BODY
    ws.freeze_panes = ws.cell(row=start + 1, column=2)

    # ---- 12. Ordonnance
    ws = wb.create_sheet("Ordonnance")

    def pattern_text(cond):
        parts = []
        for part in cond.split("&"):
            q, _, v = part.partition("=")
            parts.append(f"{q_label(q)} = {ANSWERS.get(v, v)}")
        return " ET ".join(parts)

    rows = [[p["code"], ill_label(p["illnessCode"]), pattern_text(p["conditions"]),
             "« Une ordonnance peut être nécessaire : consultez un médecin. » Aucun médicament sur ordonnance n'est nommé."]
            for p in d["prescription_patterns"]]
    table(ws, [("Code", 18), ("Maladie", 22), ("Condition", 52), ("Effet", 44)], rows, draft_note,
          "Quand afficher « une ordonnance peut être nécessaire »")

    # ---- 13. Profil — listes
    ws = wb.create_sheet("Profil — listes")
    kind = {"ALLERGY": "Allergie", "CONDITION": "Maladie chronique", "MEDICATION": "Médicament pris"}
    rows = [[t["code"], kind.get(t["kind"], t["kind"]), t["labelFr"],
             t["allergyGroup"] or t["activeIngredients"].replace("|", " + ") or "",
             t["synonyms"].replace("|", ", "), "Oui" if t["checked"] == "true" else "Pas encore",
             t["labelAr"]] for t in terms.values()]
    table(ws, [("Code", 18), ("Type", 16), ("Libellé", 36), ("Groupe / principe actif", 22),
               ("Autres noms reconnus (marques, abréviations)", 36), ("Vérifié ?", 12), ("Libellé arabe", 28)], rows,
          draft_note + " Le patient cherche dans ces listes ou écrit un nom. Ce qui n'est pas reconnu, et ce qui n'est « pas "
          "encore » vérifié, bloque tous les médicaments.",
          "Listes du profil : allergies, maladies chroniques, médicaments", rtl_cols=(7,))

    # ---- 14. Réglages
    ws = wb.create_sheet("Réglages")
    meaning = {
        "uncertainThreshold": ("Confiance minimale (%) pour annoncer une maladie ; en dessous, résultat « incertain » "
                               "avec seulement les conseils communs aux maladies encore probables.", "OQ-06"),
        "stopTarget": ("Confiance (%) à partir de laquelle l'app arrête de poser des questions.", ""),
        "epsilon": ("Seuil technique : arrêter si une question n'apporte presque plus d'information.", "Technique"),
        "stillLikelyMass": ("Part de probabilité couverte par les « maladies encore probables » (0,90 = 90 %).", ""),
        "uncertainWeightMarginKg": ("Poids enlevé (kg) quand le parent n'est pas sûr du poids de l'enfant.", "Décision I7-Q1"),
        "outOfScopePrior": ("Part de patients supposée « hors périmètre » au départ (0,10 = 10 %).", ""),
    }
    rows = [[s["key"], s["value"], *meaning.get(s["key"], ("", ""))] for s in d["settings"]]
    table(ws, [("Réglage", 24), ("Valeur", 10), ("Signification", 70), ("Référence", 14)], rows, draft_note,
          "Réglages de décision")

    # ---- 15. Questions ouvertes
    ws = wb.create_sheet("Questions ouvertes")
    start = title(ws, "Questions pour le pharmacien", draft_note)
    oq = [
        ("OQ-02", "Quelle liste officielle des médicaments autorisés en Tunisie faut-il citer (DPM / nomenclature) ? Est-elle accessible ?"),
        ("OQ-03", "Quelle source pour les posologies et les moments de prise (RCP, notices des spécialités vendues en Tunisie, autre) ?"),
        ("OQ-04", "Quelle source pour les remèdes naturels et les soins à domicile ?"),
        ("OQ-05", "Liste exacte des signes de danger par maladie, et lesquels sont une URGENCE (190/198) plutôt que « voir un médecin rapidement » ?"),
        ("OQ-05b", "Durée maximale par maladie avant de voir un médecin (actuellement une seule règle : plus de 7 jours pour toutes). "
                   "Exemple : la diarrhée a un suivi de 2 jours mais le signe de danger n'apparaît qu'après 7 jours. Quelle durée N pour chaque maladie ?"),
        ("OQ-06", "60 % de confiance est-il le bon seuil pour annoncer une maladie (sinon résultat « incertain ») ?"),
        ("OQ-14", "Limites de poids acceptées dans le profil : enfant 8–150 kg, adulte 30–300 kg. Correct ?"),
        ("OQ-16", "Ordre de fréquence des 20 maladies en officine en Tunisie (voir onglet Maladies)."),
        ("OQ-17", "Quelles substances (en plus de l'alcool et du tabac) faut-il demander, et quels médicaments en dépendent ?"),
        ("R-17", "Décision du propriétaire : 9 signes qui peuvent être mortels arrêtent la consultation (190/198, aucun remède ni "
                 "médicament). Après les autres signes, l'avertissement reste affiché mais la consultation CONTINUE et le résultat "
                 "montre médicaments et remèdes. La liste des signes qui arrêtent est-elle la bonne (onglet Signes de danger) ?"),
        ("I7-Q1", "Poids de l'enfant incertain : l'app utilise la tranche du poids − 3 kg. Est-ce une marge sûre et suffisante ?"),
        ("I6-Q2", "Un médicament, une allergie ou une maladie tapé en texte libre (non reconnu) bloque tous les médicaments ; seuls les remèdes "
                  "sans règle restent. Trop strict, ou correct ?"),
        ("FR-14", "Avant 2 ans : jamais de conseil, toujours « consultez un médecin ». D'accord ?"),
        ("FR-43", "Mal de gorge : fièvre ET douleur en avalant ET pas de toux → « une ordonnance peut être nécessaire ». "
                  "Ce critère est-il adapté (score de Centor / McIsaac) ? Sinon lequel ?"),
        ("AINS", "Mal de gorge : l'ibuprofène est encore proposé. Le site ameli.fr le déconseille pour le rhume, la grippe et la "
                 "sinusite. Faut-il aussi le retirer pour le mal de gorge ?"),
        ("Dos", "Douleur musculaire ou du dos : paracétamol et ibuprofène sont proposés. Le NHS déconseille le paracétamol seul "
                "pour le dos ; ameli.fr le conseille en premier. Que retenir ?"),
        ("Sans médicament", "Allergie, toux, constipation, mal des transports, piqûre, mycose, acné et pellicules n'ont aucun médicament "
                            "dans l'app (remèdes et « demandez à un pharmacien »). Lesquels ajouter, avec quelle posologie ?"),
        ("Dose", "Les tranches de posologie suffisent-elles, ou faut-il aussi afficher une dose maximale par 24 h ?"),
        ("Spray", "Spray d'eau salée : la dose « 2 pulvérisations » s'entend-elle dans chaque narine (c'est ce que l'app affiche) ?"),
        ("Âge 12–17", "Enfants de 12 à 17 ans de moins de 40 kg : aucune posologie de paracétamol (ni sirop, ni comprimé). Quelle tranche faut-il ?"),
        ("Arabe", "Les textes arabes doivent être relus par un lecteur natif (DQ-03). Pouvez-vous le faire ou recommander quelqu'un ?"),
        ("Validation", "Sous quel nom, qualité et numéro d'inscription (CNOPT) souhaitez-vous apparaître comme réviseur de la version validée ?"),
    ]
    first_review = header(ws, start, [("Réf.", 10), ("Question", 90), ("Votre réponse", 60)], review=False)
    for k, (ref, q) in enumerate(oq):
        row = start + 1 + k
        body_row(ws, row, [ref, q, None])
        ws.cell(row=row, column=3).fill = FILL_INPUT
        ws.row_dimensions[row].height = max(28, 14 * (len(q) // 85 + 1))

    # ---- 16. Maladies à compléter
    if missing:
        ws = wb.create_sheet("Maladies à compléter")
        start = title(ws, f"Fiche à remplir pour chacune des {len(missing)} maladies sans données", draft_note +
                      " Une ligne par maladie ; plusieurs éléments par cellule (Alt+Entrée pour aller à la ligne).")
        cols = [("Maladie", 30), ("Symptômes qui la distinguent (questions à poser)", 40),
                ("Signes de danger → URGENCE 190/198", 32), ("Signes de danger → voir un médecin", 32),
                ("Durée max. avant médecin (jours)", 12), ("Médicaments sans ordonnance (DCI, forme, dosage)", 36),
                ("Posologie par âge et poids", 40), ("Contre-indications", 34), ("Remèdes / soins à domicile", 34),
                ("Quand une ordonnance est nécessaire", 30), ("Âge / sexe concernés", 16), ("Sources", 26)]
        header(ws, start, cols, review=False)
        for k, (rank, name) in enumerate(missing):
            row = start + 1 + k
            body_row(ws, row, [f"{rank}. {name}"] + [None] * (len(cols) - 1))
            for j in range(2, len(cols) + 1):
                ws.cell(row=row, column=j).fill = FILL_INPUT
            ws.row_dimensions[row].height = 60

    for sheet in wb.worksheets:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.print_title_rows = "4:4" if sheet.title != "Lisez-moi" else None
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main(argv: list[str]) -> None:
    bundle = Path(argv[1]) if len(argv) > 1 else DEFAULT_BUNDLE
    out = Path(argv[2]) if len(argv) > 2 else DEFAULT_OUT
    path = build(bundle, out)
    print(f"Review workbook written to {path} (bundle hash {bundle_hash(bundle)})")


if __name__ == "__main__":
    main(sys.argv)
