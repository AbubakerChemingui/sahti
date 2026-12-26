"""Build the pharmacist's questionnaire: one offline HTML file, short steps, one question per screen, saved as he answers.

    python scripts/build_review_form.py

It reads the review workbook (build_review_pack.py) and keeps only what needs a pharmacist's judgement; software
settings, question wording, search words and training examples stay in the workbook for the developer. The answers
stay in the browser (localStorage); he sends them back as a file, which the same page reads.
"""
import json
import re
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs" / "clinical-review"
BOOK = FOLDER / "Sahti_revue_donnees_cliniques.xlsx"
OUT = FOLDER / "Sahti_questionnaire_pharmacien.html"
HEADER_ROW = 4
DECISIONS = ["Correct", "À corriger", "À supprimer", "Je ne sais pas"]
TITLE_FROM = {"Signes de danger": ["Message affiché"],
              "Remèdes": ["Remède"], "Médicaments": ["Nom affiché"], "Ordonnance": ["Maladie"]}
HIDDEN = {"Code", "Référence", "Données dans la démo ?"}   # internal codes mean nothing to the reviewer
NOT_HIS_JOB = {"Validation", "OQ-06", "OQ-14", "I6-Q2", "Arabe"}
# The open questions in plain words (the workbook's wording carries project codes and history): title, question, choices
OPEN = {
    "OQ-02": ("Liste officielle des médicaments", "Quelle liste officielle des médicaments autorisés en Tunisie faut-il citer ? Où la trouver ?", []),
    "OQ-03": ("Source des posologies", "Quelle source utiliser pour les doses et les moments de prise (notices des produits vendus en Tunisie, autre) ?", []),
    "OQ-04": ("Source des remèdes naturels", "Quelle source utiliser pour les remèdes naturels et les soins à domicile ?", []),
    "OQ-05": ("Signes de danger et urgences", "Quels signes de danger manquent ? Lesquels sont une URGENCE (190/198) plutôt que « voir un médecin vite » ?", []),
    "OQ-05b": ("Durée avant de consulter", "Aujourd'hui : « consultez un médecin » après 7 jours pour TOUTES les maladies. Il faut une durée par maladie : vous pouvez la noter dans la fiche de chaque maladie (« Ajouter des détails »).", ["7 jours partout, c'est correct", "Une durée différente par maladie"]),
    "OQ-06": ("Quand l'application hésite", "L'application ne nomme une maladie que si elle est sûre à 60 % au moins. Sinon elle dit « incertain ». Ce seuil vous convient-il ?", ["Oui, 60 %", "Plus haut", "Plus bas"]),
    "OQ-14": ("Poids acceptés", "Poids acceptés : enfant de 8 à 150 kg, adulte de 30 à 300 kg. Correct ?", ["Correct", "À changer"]),
    "OQ-16": ("Maladies les plus fréquentes", "Quelles sont les maladies les plus fréquentes au comptoir en Tunisie ? (Citez-les dans l'ordre.)", []),
    "OQ-17": ("Autres substances", "En plus de l'alcool et du tabac, quelles substances faut-il demander au patient, et quels médicaments sont concernés ?", []),
    "R-17": ("Après un signe de danger", "Neuf signes qui peuvent être mortels ARRÊTENT la consultation : l'application donne le 190 et le 198, sans remède ni médicament. Ce sont : mal à respirer, douleur dans la poitrine à l'effort, nuque raide, mal de tête brutal, confusion, visage ou langue gonflés, plaques sur tout le corps ou malaise, sang craché, sang vomi. Après les autres signes, l'alerte reste affichée mais la consultation continue. Est-ce la bonne règle ?", ["Oui, cette liste est bonne", "Arrêter aussi pour d'autres signes (préciser)", "Arrêter pour moins de signes (préciser)"]),
    "I7-Q1": ("Poids de l'enfant incertain", "Si le parent n'est pas sûr du poids, l'application prend la dose correspondant à 3 kg de moins. Est-ce sûr et suffisant ?", ["Oui", "Non"]),
    "I6-Q2": ("Texte libre non reconnu", "Si le patient écrit un médicament, une allergie ou une maladie que l'application ne reconnaît pas, elle ne propose AUCUN médicament. Est-ce correct ?", ["Correct", "Trop strict"]),
    "FR-14": ("Bébés de moins de 2 ans", "Avant 2 ans : aucun conseil, seulement « consultez un médecin ». D'accord ?", ["D'accord", "Pas d'accord"]),
    "FR-43": ("Angine et ordonnance", "Fièvre + douleur en avalant + pas de toux → « une ordonnance peut être nécessaire ». Ce critère est-il adapté ?", ["Oui", "Non, à changer"]),
    "AINS": ("Ibuprofène et mal de gorge", "L'ibuprofène est proposé pour le mal de gorge. Faut-il le retirer ?", ["Le garder", "Le retirer"]),
    "Dos": ("Mal de dos", "Paracétamol et ibuprofène sont proposés pour les douleurs musculaires et du dos. Que garder ?", ["Les deux", "Paracétamol seul", "Ibuprofène seul"]),
    "Sans médicament": ("Maladies sans médicament", "Allergie, toux, constipation, mal des transports, piqûre, mycose, acné, pellicules : aucun médicament proposé. Lesquels ajouter, avec quelle dose et quelle source ?", []),
    "Dose": ("Dose maximale par jour", "Faut-il aussi afficher une dose maximale par 24 heures ?", ["Oui", "Non"]),
    "Spray": ("Spray d'eau salée", "L'application écrit « 2 pulvérisations dans chaque narine ». Correct ?", ["Correct", "À changer"]),
    "Âge 12–17": ("Paracétamol, 12–17 ans de moins de 40 kg", "Aucune dose n'est prévue (ni sirop, ni comprimé). Quelle dose faut-il ?", []),
    "Arabe": ("Relecture de l'arabe", "Pouvez-vous relire les textes en arabe, ou recommander quelqu'un ?", ["Je peux les relire", "Je recommande quelqu'un", "Non"]),
}
INPUTS = {"Dans le périmètre ? (Oui/Non)", "Rang de fréquence en Tunisie", "Âge min. proposé", "Âge max. proposé",
          "Délai de suivi proposé (jours)", "Décision", "Correction proposée", "Source / référence", "Commentaire",
          "Votre réponse"}
SYMPTOM_FLOOR = 20   # symptoms below this (out of 100) are not listed for an illness; a free field asks for them


def computed(value, row):
    """The workbook's guide columns are Excel formulas; show the pharmacist the number instead."""
    if not str(value).startswith("="):
        return value

    def cell(ref):
        return float(computed(row[openpyxl.utils.column_index_from_string(ref) - 1], row))   # may be a formula too

    if m := re.fullmatch(r"=([A-Z]+)\d+\*([A-Z]+)\d+", value):
        return f"{cell(m[1]) * cell(m[2]):g}"
    if m := re.fullmatch(r"=([A-Z]+)\d+\*([\d.]+)", value):
        return f"{cell(m[1]) * float(m[2]):g}"
    parts = re.findall(r'TEXT\(([A-Z]+)\d+/([\d.]+),"0\.0"\)', value)
    if parts:
        return " → ".join(f"{cell(ref) / float(kg):.1f}" for ref, kg in parts)
    raise ValueError(f"unknown formula in the review workbook: {value}")


def rows(sheet):
    header = [str(c.value) for c in sheet[HEADER_ROW]]
    for values in sheet.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
        values = [computed(v, values) for v in values]
        filled = [str(v) for v in values if v not in (None, "")]
        if filled and not (len(filled) == 1 and len(filled[0]) > 60):   # a lone long cell is a footnote
            yield dict(zip(header, ["" if v is None else str(v) for v in values], strict=False))


def field(key, label, kind="text", **extra):
    return {"k": key, "l": label, "t": kind, **extra}


def card(key, title, context, fields):
    return {"id": key, "title": title, "context": [[k, v] for k, v in context if v and k not in HIDDEN],
            "fields": fields}


def generic(header):
    if header == "Décision":
        return field(header, "Votre avis", "choice", o=DECISIONS)
    if header == "Correction proposée":
        return field(header, "Qu'est-ce qu'il faut écrire à la place ?", "long", when="À corriger")
    if header in {"Source / référence", "Commentaire"}:
        return field(header, "Source (livre, notice, liste…)" if header != "Commentaire" else "Commentaire",
                     "long" if header == "Commentaire" else "text", extra=True)
    if header.startswith("Dans le périmètre"):
        return field(header, "Garder dans l'application ?", "choice", o=["Oui", "Non"])
    return field(header, header, "long" if header == "Votre réponse" else "text")


def sheet_section(book, name, title, intro, key_columns, missing=None):
    cards = []
    for n, row in enumerate(rows(book[name])):
        key = "|".join(row[c] for c in key_columns) or str(n)
        fields = [generic(h) for h in row if h in INPUTS]
        heading = " · ".join(row[c] for c in TITLE_FROM.get(name, key_columns))
        shown = TITLE_FROM.get(name, key_columns)
        cards.append(card(f"{name}/{key}", heading,
                          [(k.replace("Aide :", "Repère :"), v) for k, v in row.items() if k not in INPUTS and k not in shown], fields))
    if missing:
        cards.append(card(f"{name}/manquant", "Il manque quelque chose ?", [], [field("manquant", missing, "long")]))
    return {"id": name, "title": title, "intro": intro, "cards": cards}


def gap_choices(section):
    """For an age/weight gap, "Correct" would be ambiguous: ask whether the gap is intended."""
    for c in section["cards"]:
        for f in c["fields"]:
            if f["k"] == "Décision":
                f.update(l="Ce trou est-il normal ?", o=["Oui, c'est voulu", "Non, il faut une dose", "Je ne sais pas"])
            if f["k"] == "Correction proposée":
                f.update(l="Quelle dose ? (quantité, fois par jour, durée maximale)", when="Non, il faut une dose")
    return section


def open_section(book):
    cards = []
    for row in rows(book["Questions ouvertes"]):
        ref = row["Réf."]
        if ref in NOT_HIS_JOB:   # software choices, translation, or asked elsewhere
            continue
        title, question, choices = OPEN.get(ref, (ref, row["Question"], []))
        fields = [field("choix", "Votre réponse", "choice", o=choices)] if choices else []
        fields.append(field("Votre réponse", "Précisions" if choices else "Votre réponse", "long"))
        cards.append(card(f"ouverte/{ref}", title, [("Question", question)], fields))
    return {"id": "ouvertes", "title": "Vos décisions", "essential": True,
            "intro": "Les questions auxquelles seul un professionnel peut répondre.", "cards": cards}


# The lists of the profile are long (hundreds of rules, about 1,000 names), so he reads them by group: one card, one
# answer. Row by row they are in the workbook.
GROUPS = {"Maladie : ": "maladies", "Prend déjà : ": "autres médicaments", "Allergie": "allergies", "": "autres situations"}
WHOLE_LIST = ["Correct", "À corriger", "Je ne sais pas"]


def whole_list(ask, change):
    return [field("Décision", ask, "choice", o=WHOLE_LIST), field("Correction proposée", change, "long", when="À corriger"),
            generic("Source / référence")]


def rules_section(book):
    """One card per medicine and kind of situation, with every situation that blocks it."""
    cards = {}
    for row in rows(book["Contre-indications"]):
        medicine, case = row["Médicament(s) bloqué(s)"].split(" — ")[-1], row["…si le patient"]
        prefix = next(p for p in GROUPS if case.startswith(p))
        origin = ("Cité par la notice officielle" if "RCP" in row["Source actuelle"] or "SmPC" in row["Source actuelle"]
                  else "Ajouté par prudence, ou règle de la première version")
        cards.setdefault((medicine, GROUPS[prefix]), {}).setdefault(origin, []).append(case.removeprefix(prefix) if prefix != "Allergie" else case)
    return {"id": "Contre-indications", "title": "Règles de blocage",
            "intro": "Pour chaque médicament, ce qui le bloque. Une seule réponse par liste.",
            "cards": [card(f"Contre-indications/{medicine}/{kind}", f"{medicine} : {kind}",
                           [(f"{origin} ({len(cases)})", " · ".join(cases)) for origin, cases in origins.items()],
                           whole_list("Cette liste est-elle correcte ?", "Que faut-il retirer ou ajouter ?"))
                      for (medicine, kind), origins in cards.items()]
            + [card("Contre-indications/manquant", "Il manque quelque chose ?", [],
                    [field("manquant", "Règle à ajouter (dont substances consommées, personnes âgées, adulte de moins de 50 kg)", "long")])]}


def matrix_section(book):
    """The four situations that are not in the lists: pregnancy, breastfeeding, alcohol, tobacco."""
    cards = []
    situations = [row for row, _ in zip(rows(book["Matrice CI"]), range(4), strict=False)]
    for medicine in [name for name in situations[0] if name != "Situation"]:
        blocked = [(row["Situation"], "Déjà bloqué") for row in situations if row[medicine]]
        open_cells = [field(row["Situation"], row["Situation"], "choice", when="Oui",
                            o=["Bloquer", "Avertir", "Autoriser", "Je ne sais pas"]) for row in situations if not row[medicine]]
        ask = field("Décision", "Faut-il bloquer ou avertir dans d'autres situations ?", "choice",
                    o=["Non, rien d'autre", "Oui", "Je ne sais pas"])
        cards.append(card(f"matrice/{medicine}", medicine, blocked,
                          [ask, *open_cells, field("manquant", "Autre situation à risque ?", "long", when="Oui")]))
    return {"id": "matrice", "title": "Grossesse, allaitement, alcool, tabac",
            "intro": "Les situations déjà bloquées sont affichées. Une seule question : en faut-il d'autres ? "
                     "Si « Oui », choisissez lesquelles.", "cards": cards}


def lists_section(book):
    """What the patient can put in the profile: the names that wait for his decision, and what is missing."""
    kinds = {"Maladie chronique": "Maladies", "Allergie": "Allergies", "Médicament pris": "Médicaments"}
    waiting = {kind: [] for kind in kinds}
    for row in rows(book["Profil — listes"]):
        if row["Vérifié ?"] != "Oui":
            waiting[row["Type"]].append(row["Libellé"])
    cards = [card(f"Profil — listes/{kind}", f"{title} reconnues mais pas encore vérifiées" if kind != "Médicament pris"
                  else "Médicaments reconnus mais pas encore vérifiés",
                  [("Aujourd'hui", "L'application ne propose aucun médicament à ces personnes."),
                   (f"Liste ({len(waiting[kind])})", " · ".join(waiting[kind]))],
                  [field("Décision", "Peut-on proposer quelque chose à certaines de ces personnes ?", "choice",
                         o=["Non, garder ainsi", "Oui", "Je ne sais pas"]),
                   field("Correction proposée", "Lesquelles, et avec quel médicament ?", "long", when="Oui")])
             for kind, title in kinds.items() if waiting[kind]]
    cards.append(card("Profil — listes/manquant", "Il manque quelque chose ?", [],
                      [field("manquant", "Allergies, maladies ou noms commerciaux tunisiens manquants", "long")]))
    return {"id": "Profil — listes", "title": "Listes du profil",
            "intro": "Allergies, maladies et médicaments que le patient peut indiquer.", "cards": cards}


def offered(items, column, illness):
    return ", ".join(i[column] for i in items if illness in i["Proposé pour"]) or "Aucun"


def illness_section(book):
    illnesses = list(rows(book["Maladies"]))
    likelihoods = list(rows(book["Probabilités"]))
    remedies = list(rows(book["Remèdes"]))
    medicines = list(rows(book["Médicaments"]))
    cards = []
    for row in illnesses:
        name = row["Maladie"]
        symptoms = [s for s in likelihoods if s.get(name) and float(s[name]) >= SYMPTOM_FLOOR]
        fields = [field("Décision", "Cette fiche (âges, délai, remèdes, médicaments) est…", "choice",
                        o=DECISIONS),
                  generic("Correction proposée"),
                  field("consulter_jours", "Consulter un médecin si ça dure plus de combien de jours ?",
                        ph="ex. 3"),
                  field("danger", "Quels signes obligent à voir un médecin ?", "long"),
                  field("remedes", "Remèdes ou conseils à retirer ou à ajouter", "long"),
                  field("medicaments", "Médicaments à retirer ou à ajouter", "long",
                        ph="Si vous ajoutez : nom, dose par âge et poids, source"),
                  field("ordonnance", "Quand faut-il une ordonnance ?", "long"),
                  field("Commentaire", "Commentaire", "long", extra=True),
                  field("Source / référence", "Source (livre, notice, liste…)", extra=True)]
        fields.append(field("Dans le périmètre ? (Oui/Non)", "Garder cette maladie dans l'application ?", "choice",
                            o=["Oui", "Non"], group="Autres réglages de cette maladie"))
        fields += [field(h, label) for h, label in [
            ("Rang de fréquence en Tunisie", "Fréquence au comptoir (1 = la plus fréquente)"),
            ("Âge min. proposé", "Âge minimum"), ("Âge max. proposé", "Âge maximum"),
            ("Délai de suivi proposé (jours)", "« Si pas mieux après … jours, consultez »")]]
        for n, s in enumerate(symptoms):
            extra = {"group": "Sur 100 patients, combien ont ce symptôme ? (vide = le chiffre actuel est juste)"} if not n else {}
            fields.append(field(f"symptome:{s['Symptôme']}", f"{s['Symptôme']} (actuel : {s[name]} sur 100)", **extra))
        fields += [field("symptomes_manquants", "Symptômes ou questions qui manquent", "long"),
                   field("confusion", "Avec quelle maladie la confond-on ? Quelle question les départage ?", "long")]
        for f in fields:
            if f["k"] not in {"Décision", "Correction proposée"}:
                f["extra"] = True
        context = [(k, v) for k, v in row.items() if k not in INPUTS and k != "Maladie"]
        context += [("Remèdes actuels", offered(remedies, "Remède", name)),
                    ("Médicaments actuels", offered(medicines, "Nom affiché", name))]
        cards.append(card(f"maladie/{name}", name, context, fields))
    cards.append(card("maladie/nouvelles", "Autres maladies bénignes à ajouter", [],
                      [field("manquant", "Lesquelles, et pourquoi ?", "long")]))
    return {"id": "maladies", "title": "Les maladies, une par une",
            "intro": "Une fiche par maladie : un seul bouton suffit si tout est correct.", "cards": cards}


def build():
    book = openpyxl.load_workbook(BOOK)
    version = next(str(v) for row in book["Maladies"].iter_rows(values_only=True) for v in row
                   if v and str(v).startswith("Version examinée"))
    reviewer = {"id": "vous", "title": "Vous", "intro": "Votre nom apparaît sur la version validée.",
                "cards": [card("vous/identite", "Votre nom", [], [field("nom", "Nom et prénom")])]}
    sections = [
        reviewer,
        open_section(book),
        sheet_section(book, "Posologies", "Posologies", "Chaque tranche âge × poids. L'application n'en calcule "
                      "aucune.", ["Médicament", "Âge", "Poids"], "Quelle tranche ou forme manque ?"),
        gap_choices(sheet_section(book, "Trous de posologie", "Âges et poids sans dose", "Est-ce voulu ? Sinon, quelle dose ?",
                      ["Médicament", "Âge et poids sans posologie → ce médicament n'est pas proposé"])),
        sheet_section(book, "Médicaments", "Médicaments", "Tous sans ordonnance.", ["Code", "Nom affiché"],
                      "Médicament sans ordonnance à ajouter, avec posologie et source"),
        rules_section(book),
        matrix_section(book),
        sheet_section(book, "Signes de danger", "Signes de danger", "L'avertissement affiché et la question qui le "
                      "déclenche.", ["Code"], "Signe de danger oublié"),
        illness_section(book),
        sheet_section(book, "Remèdes", "Remèdes naturels et soins", "Texte français et arabe.", ["Code", "Remède"],
                      "Remède à ajouter"),
        sheet_section(book, "Ordonnance", "Ordonnance possible", "Quand l'application dit de consulter pour une "
                      "ordonnance.", ["Code"], "Autre situation"),
        lists_section(book),
        {"id": "fin", "title": "Sources et validation", "intro": "La dernière page.", "cards": [
            card("fin/sources", "Sources", [], [field("sources", "Références à citer (liste DPM, RCP, notices…)",
                                                      "long"),
                                                field("general", "Remarques générales", "long")]),
            card("fin/validation", "Validation", [("Important", "Toute modification après votre revue devra vous "
                                                   "être représentée pour signature.")], [
                field("accord", "Sur le contenu examiné", "choice",
                      o=["D'accord", "D'accord après corrections", "Pas d'accord"]),
                field("limites", "Limites de votre validation (maladies, âges…)", "long"),
                field("revoir", "Puis-je vous recontacter pour la version finale ? Comment ?"),
                field("date", "Date")])]},
    ]
    must = ["vous", "ouvertes", "Posologies", "Trous de posologie", "Contre-indications", "matrice",
            "Signes de danger", "maladies", "fin"]
    for section in sections:
        section["essential"] = section["id"] in must
    sections.sort(key=lambda s: must.index(s["id"]) if s["essential"] else len(must))
    asks = {"Posologies": "Cette dose est-elle correcte ?", 
            "Signes de danger": "Cet avertissement est-il correct ?", "maladies": "Tout est-il correct pour cette maladie ?",
            "Médicaments": "Ce médicament est-il correct ?", "Remèdes": "Ce conseil est-il correct ?"}
    for section in sections:
        for c in section["cards"]:
            for f in c["fields"]:
                if f.get("o") == DECISIONS:
                    f["l"] = asks.get(section["id"], "Est-ce correct ?")
    data = json.dumps({"version": version, "sections": sections}, ensure_ascii=False).replace("<", "\\u003c")
    page = (ROOT / "scripts" / "review_form.html").read_text(encoding="utf-8")
    OUT.write_text(page.replace("__DATA__", data), encoding="utf-8")
    bundle = re.search(r"demo\w+|v\d\w*", version).group(0)
    total = sum(len(c["fields"]) for s in sections for c in s["cards"])
    print(f"{OUT.name}: {bundle}, {len(sections)} sections, {sum(len(s['cards']) for s in sections)} cards, "
          f"{total} fields")


if __name__ == "__main__":
    build()
