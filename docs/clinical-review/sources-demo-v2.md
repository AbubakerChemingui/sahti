# Sources of the 15 illnesses added in `demo_v2`

**DRAFT. Not validated by a pharmacist, not for real use.** An AI (Claude) drafted these rows on 2026-12-22 from the public pages below, in its own words. The reviewer must check every row and replace each source by one he accepts (OQ-02 – OQ-05).

| Illness | Pages | Medicines offered (already in the app) |
|---|---|---|
| Grippe (`FLU`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/grippe/que-faire-quand-consulter) · [ameli.fr: reconnaitre-grippe](https://www.ameli.fr/assure/sante/themes/grippe/reconnaitre-grippe) · [ameli.fr: traitement-grippe](https://www.ameli.fr/assure/sante/themes/grippe/traitement-grippe) | `MED_PARA_500`, `MED_PARA_SYRUP` |
| Allergie saisonnière (rhinite allergique) (`ALLERGIC_RHINITIS`) | [ameli.fr: rhinite-allergique-et-rhume-des-foins-symptomes-et-causes](https://www.ameli.fr/assure/sante/themes/rhinite-allergique-et-rhume-des-foins/rhinite-allergique-et-rhume-des-foins-symptomes-et-causes) | none: remedies and "ask a pharmacist" |
| Toux aiguë (`COUGH`) | [ameli.fr: calmer-toux-cas-faut-consulter](https://www.ameli.fr/assure/sante/themes/toux/calmer-toux-cas-faut-consulter) | none: remedies and "ask a pharmacist" |
| Constipation (`CONSTIPATION`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/constipation-adulte/que-faire-quand-consulter) | none: remedies and "ask a pharmacist" |
| Douleur musculaire ou du dos, petite entorse (`MUSCLE_PAIN`) | [nhs.uk: back-pain](https://www.nhs.uk/conditions/back-pain/) · [nhs.uk: sprains-and-strains](https://www.nhs.uk/conditions/sprains-and-strains/) · [ameli.fr: utiliser-antalgiques](https://www.ameli.fr/assure/sante/medicaments/utiliser-recycler-medicaments/utiliser-antalgiques) | `MED_PARA_500`, `MED_IBU_200` |
| Règles douloureuses (`PERIOD_PAIN`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/regles-douloureuses/que-faire-quand-consulter) · [ameli.fr: informations-conseils-regles](https://www.ameli.fr/assure/sante/themes/puberte/informations-conseils-regles) | `MED_IBU_200`, `MED_PARA_500` |
| Sinusite aiguë (`SINUSITIS`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/sinusite/que-faire-quand-consulter) · [ameli.fr: reconnaitre-sinusite-aigue](https://www.ameli.fr/assure/sante/themes/sinusite/reconnaitre-sinusite-aigue) | `MED_PARA_500`, `MED_PARA_SYRUP`, `MED_SALINE` |
| Yeux irrités par une allergie (conjonctivite allergique) (`ALLERGIC_EYES`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/conjonctivite/que-faire-quand-consulter) · [ameli.fr: reconnaitre-conjonctivite](https://www.ameli.fr/assure/sante/themes/conjonctivite/reconnaitre-conjonctivite) | none: remedies and "ask a pharmacist" |
| Mal des transports (`MOTION_SICKNESS`) | [nhs.uk: motion-sickness](https://www.nhs.uk/conditions/motion-sickness/) | none: remedies and "ask a pharmacist" |
| Aphte (`MOUTH_ULCER`) | [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/aphte/que-faire-quand-consulter) | `MED_PARA_500`, `MED_PARA_SYRUP` |
| Piqûre d'insecte (`INSECT_BITE`) | [ameli.fr: piqures-guepes-abeilles-frelons-bourdons](https://www.ameli.fr/assure/sante/urgence/morsures-griffures-piqures/piqures-guepes-abeilles-frelons-bourdons) · [ameli.fr: morsures-et-piqures-les-bons-reflexes-face-aux-petits-maux-de-l-ete](https://www.ameli.fr/assure/actualites/morsures-et-piqures-les-bons-reflexes-face-aux-petits-maux-de-l-ete) | none: remedies and "ask a pharmacist" |
| Coup de soleil ou petite brûlure (`SUNBURN`) | [ameli.fr: bons-reflexes-consultation-medicale](https://www.ameli.fr/assure/sante/themes/coup-soleil/bons-reflexes-consultation-medicale) · [ameli.fr: que-faire-quand-consulter](https://www.ameli.fr/assure/sante/themes/ampoules-cloques/que-faire-quand-consulter) · [ameli.fr: utiliser-antalgiques](https://www.ameli.fr/assure/sante/medicaments/utiliser-recycler-medicaments/utiliser-antalgiques) | `MED_PARA_500`, `MED_PARA_SYRUP` |
| Pied d'athlète ou mycose de la peau (`SKIN_FUNGUS`) | [111.wales.nhs.uk: athletesfoot](https://111.wales.nhs.uk/encyclopaedia/a/article/athletesfoot) · [nhs.uk: ringworm](https://www.nhs.uk/conditions/ringworm/) | none: remedies and "ask a pharmacist" |
| Acné légère (`ACNE`) | [ameli.fr: bons-reflexes-bons-gestes](https://www.ameli.fr/assure/sante/themes/acne/bons-reflexes-bons-gestes) | none: remedies and "ask a pharmacist" |
| Pellicules (`DANDRUFF`) | [nhs.uk: dandruff](https://www.nhs.uk/conditions/dandruff/) | none: remedies and "ask a pharmacist" |

## Added on 2026-12-26

- **Vomiting blood** (`DS_BLOOD_VOMIT`, EMERGENCY): [nhs.uk: vomiting-blood](https://www.nhs.uk/conditions/vomiting-blood/). The page always asks for medical help, and for 999 or A&E with other symptoms. The reviewer confirms the level.
- **Four signs that only the patient's own words can reveal** (EMERGENCY, `I11-Q6`). No illness asks these questions; they come only when the text mentions them:
  - one side of the body weak, or trouble speaking (`DS_STROKE`): [nhs.uk: stroke symptoms](https://www.nhs.uk/conditions/stroke/symptoms/);
  - convulsions (`DS_SEIZURE`): [msdmanuals.com: convulsions chez l'enfant](https://www.msdmanuals.com/fr/accueil/problèmes-de-santé-infantiles/troubles-neurologiques-chez-l-enfant/convulsions-chez-l-enfant), which asks for an ambulance at a first one;
  - a dangerous product or too much medicine (`DS_POISONING`): [ordre.pharmacien.fr: paracétamol](https://www.ordre.pharmacien.fr/les-communications/focus-sur/les-actualites/paracetamol-attention-aux-intoxications-volontaires-par-des-enfants-et-des-adolescents);
  - thoughts of dying or self-harm (`DS_SELF_HARM`): [nhs.uk: help for suicidal thoughts](https://www.nhs.uk/conditions/suicide/).
- **385 danger entries** (196 phrases and 189 word groups) in French, Arabic and Tunisian (also in Latin letters), and 68 keywords of the text reader: written by the AI, with no source. An entry never decides: it only makes the app ask the sign's question first.

## The lists of the profile (2026-12-26, `I11-Q1`, `I11-Q2`)

`terms.csv` holds 136 illnesses, 62 allergies and 822 medicines (active ingredients, combinations and six everyday group names such as « anti-inflammatoire »), with 3,391 other names: brands, abbreviations, Arabic names.

| What | Where it comes from |
|---|---|
| Brands sold in Tunisia and their active ingredients | [ballouchi/medoc](https://github.com/ballouchi/medoc) ("Pharma Tunisie"), an open compilation of the CNAM, Pharmacie Centrale and DPM lists. Only the brand ↔ ingredient facts were used. It is not an official source and has gaps and old entries |
| Illnesses, allergies, other medicines, abbreviations, Arabic names | Written by the AI, no source. The 14 food allergens are those of [EU regulation 1169/2011, annex II](https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32011R1169) |

**The rules.** 134 contraindications and 21 remedy rules (11 and 2 before). Each row says where it comes from:

- **81 rows from an official leaflet.** Whatever its section names (contraindication, warning, interaction), the medicine is withheld: [ibuprofen 200 mg](https://base-donnees-publique.medicaments.gouv.fr/medicament/68337369/extrait), [paracetamol 500 mg](https://base-donnees-publique.medicaments.gouv.fr/medicament/63734096/extrait), [aluminium and magnesium hydroxides](https://base-donnees-publique.medicaments.gouv.fr/medicament/62245483/extrait), [oral rehydration salts](https://www.medicines.org.uk/emc/product/2770/smpc). They are French and British leaflets, not Tunisian ones.
- **6 rows deduced:** a medicine taken for an illness that the leaflet names (a diabetes medicine withholds ibuprofen, because diabetes does).
- **55 rows added as a caution,** with no leaflet behind them.

**Recognised is not "safe".** 46 illnesses, 10 allergies and 285 medicines have `checked = false`: the app knows the name and withholds every medicine, as it does for an unknown text. They are the serious illnesses (cancer, transplant, HIV, dialysis, haemophilia…), the allergens that can be an excipient (peanut, soya, wheat, milk, sesame, sulphites, colourings) and every medicine that was not classified.

## What has a source and what does not

- **From the pages:** main symptoms, danger signs, home care, and which pain relief is advised or advised against.
- **No new medicine or dose.** `medicines.csv` is identical to `demo_v1`. `dose_rules.csv` differs by one number: ibuprofen 200 mg is spaced by **6 hours**, as in [its official leaflet, section 4.2](https://base-donnees-publique.medicaments.gouv.fr/medicament/68337369/extrait), not 8 (`I11-Q12`). The leaflet also allows 1 to 2 tablets and up to 6 a day for an adult; Sahti keeps 1 tablet 3 times a day. The list that links an illness to its medicines grew, and since 2026-12-26 the contraindications too (see below).
- **A fever that needs a doctor** (`prescription_patterns.csv`, `I11-Q7`): with [constipation](https://www.sante.fr/constipation-de-ladulte), [back pain](https://www.nhs.uk/conditions/back-pain/), [period pain](https://www.msdmanuals.com/fr/accueil/problèmes-de-santé-de-la-femme/troubles-menstruels-et-saignements-utérins-anormaux/crampes-menstruelles), [mouth ulcers](https://www.sante.fr/aphtes) (the page says a high fever) and [insect bites](https://111.wales.nhs.uk/insectbitesandstings/).
- **Fever limits** (`settings.csv`): a fever from 38 °C, a high fever above 39 °C, the limit that the question of the high fever already names. They are used only to understand a temperature that the patient writes. To confirm.
- **No source, estimates only:** the symptom probabilities (`symptom_likelihoods.csv`), some age limits and follow-up days, and the level (emergency or urgent) where a page gives several.
- **The Arabic texts** were written by the AI and need a native reader (DQ-03).

## Points to settle with the reviewer

- **The leaflet rule is strict on purpose.** Someone with diabetes, high cholesterol or a statin gets no ibuprofen, and someone on an anticoagulant gets no paracetamol, although it is often the first choice there. The reviewer can remove a row.
- **Named in the leaflets, but not a rule yet:** older people, tobacco, an adult under 50 kg.

- **Ibuprofen:** ameli.fr advises against it for colds, flu and sinusitis, so it is not offered there. It is still offered for sore throat, as in `demo_v1`.
- **Back pain:** the NHS does not recommend paracetamol alone; ameli.fr puts it first. Both medicines are offered for now.
- **Long-lasting problems:** the only duration rule is "more than 7 days → see a doctor", for every illness. Acne, dandruff and skin fungus often last longer, so their result nearly always shows that notice. SRS §8.7 rule 10 asks for one duration per illness.
