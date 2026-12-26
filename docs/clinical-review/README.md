# Clinical data review pack (for the pharmacist)

This folder is what you bring to the clinical reviewer (OQ-01, NFR-23). Everything the pharmacist
sees is generated from the active clinical data bundle, so after you apply his corrections you
regenerate it and he reviews exactly what the app will use.

| File | What it is | Who reads it |
|---|---|---|
| `Sahti_note_pharmacien.pdf` | 4-page briefing in French: what Sahti is, how the data is used, what is asked of him, the decisions that need his judgement, his role and the sign-off. Includes screenshots of the real app. | Give it to him **first**, before the meeting. |
| `Sahti_revue_donnees_cliniques.xlsx` | The review workbook, in French: every row of `demo_v2` in plain words, with yellow cells for his decision, correction, source and comment. | Work through it with him. |
| `Sahti_questionnaire_pharmacien.html` | The clinical questions only, short steps, one question per screen: one offline page, saves as he types, can be closed and resumed, and he sends back an answers file. Works on a computer or an Android phone with Chrome; a web link is safer on a phone than a file attachment (checked in a simulated phone only). | Send it with the PDF. |
| `note/note_pharmacien.html` | Source of the PDF (edit this, then reprint). | You |

## The workbook

| Tab | Contents |
|---|---|
| Lisez-moi | How to fill in the workbook (yellow cells only), with an example row |
| Maladies | The 20 illnesses in scope, plus his estimates of frequency order (OQ-16), age limits and follow-up days |
| Médicaments, Posologies | Every medicine and every age × weight dose band. Blue cells give mg per dose, per day and per kg, to help him check (the app never uses them) |
| Trous de posologie | Ages and weights with no dose band, so the medicine is not offered there. Orange means the patient gets no form of that active ingredient at all |
| Contre-indications, Matrice CI | Each blocking rule, then a situation × medicine grid: red = already blocked, yellow = he decides |
| Remèdes, Signes de danger, Mots de danger, Questions, Probabilités, Ordonnance, Profil — listes, Réglages | The rest of the bundle |
| Questions ouvertes | 22 questions only a professional can answer (OQ-02 – OQ-17, R-17, I7-Q1, I6-Q2, …) |
| Maladies à compléter | One blank line per illness without data. Not generated for `demo_v2`, which covers all 20 |

### Gaps the generator already found in the demo data (worth raising first)

- **Paracetamol for 12–17-year-olds under 40 kg:** no band. The syrup stops at 11 years and the tablet starts at 40 kg. The same holds for 2–11-year-olds weighing 40 kg or more, or under 10 kg.
- **Adults of 30–39.9 kg:** no band for paracetamol, ibuprofen or the antacid (only ORS and the saline spray cover them).
- **Duration rule:** only one URGENT rule, "more than 7 days", for every illness. SRS §8.7 rule 10 requires one per illness, with N set by the reviewer.
- **Contraindications:** many empty cells in the matrix. Ibuprofen has demo rules for hypertension (CR10) and breastfeeding (CR11), added on 2026-12-22 as a precaution. Ask whether each should block, warn or allow.

## Reading his answers

Open `Sahti_questionnaire_pharmacien.html`, choose "Ouvrir un fichier de réponses", pick the JSON file he sent, then
"Voir toutes les réponses". Keep the file he sends: it is the record of what he said.

## Suggested meeting plan

1. Send the PDF a few days before.
2. **First session:** go through Posologies, Trous de posologie, Contre-indications and Matrice CI, then Signes de danger, then the "Questions ouvertes" tab.
3. Ask him which **sources** to cite (DPM list, SmPC/notices sold in Tunisia). Every row needs a real `source` before a bundle can be VALIDATED (§8.7 rule 7).
4. Go through the 15 illnesses added on 2026-12-22. They are drafts taken from the pages listed in [sources-demo-v2.md](sources-demo-v2.md); he checks each one and replaces the source by one he accepts. The probabilities have no source at all: they are estimates that make the demo work.

## After he returns the workbook

1. Copy `backend/clinical_data/demo_v2` to a new bundle (for example `v1_0`) and apply each "À corriger" / "À supprimer" row in the CSVs, with his source in the `source` column.
2. Add or adjust the TC-SAFE cases for every changed band, rule or danger sign *before* activating (NFR-16).
3. Run `pytest`, then regenerate the pack for the new bundle:
   ```bash
   pip install -r requirements-dev.txt
   python scripts/build_review_pack.py backend/clinical_data/v1_0 docs/clinical-review/Sahti_revue_v1_0.xlsx
   ```
   Send it back with a list of the changes. Repeat until he agrees.
4. Sign-off: when he agrees with the content, set `reviewStatus=VALIDATED` and `reviewerName` (his name, title and CNOPT number) in the bundle's `manifest.csv`, regenerate the pack, and have him sign **that** SHA-256. The manifest is part of the hash, so it must be final before he signs. The same hash appears as `contentHash` in the import report and in the activation audit event, which proves that the activated data is the signed data.
5. The Arabic texts also need a native MSA reader (DQ-03) before VALIDATED.
6. Import and activate the signed bundle with the admin tool. No code change is needed (AC-18). The steps are in [the README](../../README.md#administration-clinical-data):
   ```bash
   python -m app.admin_cli import backend/clinical_data/v1_0     # per-row errors, or VALID + what changed
   python -m app.admin_cli activate <importId>                    # refused unless the safety suite passes 100 %
   ```

## Regenerating

```bash
pip install -r requirements-dev.txt                 # openpyxl
python scripts/build_review_pack.py                 # → Sahti_revue_donnees_cliniques.xlsx (demo_v2)
python scripts/build_review_form.py                 # → Sahti_questionnaire_pharmacien.html (from the workbook)
node scripts/print_review_note.js                   # → Sahti_note_pharmacien.pdf (needs Playwright + Chromium)
```

The screenshots in `note/` were taken from the running app with `demo_v2`. Retake them when the
result screen or the data changes.
