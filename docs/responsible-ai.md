# Responsible AI

What the AI of Sahti may do, how good it is, on whom it was tried, what is still missing, and who answers for it. The structure follows the course lecture *Ethics and Responsible AI in Software Engineering*: a model card, a data sheet and a checklist. The author's personal reflection is a separate page: [ethics-ai-reflection.md](ethics-ai-reflection.md).

- [1. Model card](#1-model-card)
- [2. Measurements](#2-measurements)
- [3. Data sheet](#3-data-sheet)
- [4. Checklist](#4-checklist)
- [5. Questions of law](#5-questions-of-law)

**Responsible person:** Abubaker, the only developer. He can withdraw a version of the clinical data or stop the service, and he signs every release. **Sahti is a course project with DRAFT data: it must not be used for real care.**

## 1. Model card

| | Text reader | Illness classifier |
|---|---|---|
| **Job** | Turns a sentence in French or Arabic into answers to yes/no questions | Estimates which of 20 common minor illnesses fits, and chooses the next question |
| **Model today** | `keyword-reader-1`: a list of words and rules for negation | `naive-bayes-demo-1`: Bayes' rule on a table of probabilities |
| **Model planned** | A fine-tuned language model ([ADR 0012](decisions/0012-text-reader-base-model.md), [#55](https://github.com/AbubakerChemingui/sahti/issues/55)) | A trained and calibrated classifier ([#56](https://github.com/AbubakerChemingui/sahti/issues/56)) |
| **Input** | The sentence, once names, phone numbers and emails are removed | The answers, plus age and sex to leave out illnesses that do not apply |
| **Output** | Question codes with yes or no. **The user confirms each one** | A probability for each illness, and the four answers that count most |
| **Never** | Invents an answer; sends the text to another company | Names a medicine, a dose or a remedy. Decides about danger signs |
| **When it fails** | The app asks its questions with buttons | The result is "see a doctor", without any medicine |

- **Made for:** adults in Tunisia, for themselves or for their child of 2 years or more, with a common minor illness.
- **Not made for:** emergencies, children under 2, chronic illnesses, a diagnosis, prescription medicines.
- **Who decides about medicines:** the rules engine (`backend/app/engine/rules.py`), from data that a pharmacist must validate. The danger signs are rules too. Neither uses AI.
- **What a user sees:** "likely cause" and never "diagnosis", the confidence, the reasons, and what was said that the result does not explain.

## 2. Measurements

**These are simulated people, not patients.** Each has one illness, and each symptom with the probability that the clinical data gives it. The classifier works with the same table, so the first column is the best that it can do. In the second, every probability was changed at random first: it shows what happens if the estimates are wrong. Real patients can only be studied after the pharmacist's review ([#51](https://github.com/AbubakerChemingui/sahti/issues/51)), with their agreement.

<!-- RESULTS:START (written by ml/evaluation/run.py) -->
|  | Symptoms as the data expects | Estimates wrong | Target |
| --- | --- | --- | --- |
| Right illness | 85.0 % | 78.3 % | — |
| **Macro-F1** (95 % interval) | 0.885 (0.881 – 0.889) | 0.827 (0.821 – 0.833) | 0.80 (AI-05) ✅ |
| Macro-F1 of a simple rule, for comparison | 0.848 | 0.790 | to report (AI-06) |
| « Not sure »: advice that is safe for every likely illness | 4.6 % | 5.8 % | — |
| « See a doctor » | 3.4 % | 5.3 % | — |
| Another of the twenty illnesses | 7.0 % | 10.6 % | — |
| Average error of the confidence (ECE) | 0.029 | 0.018 | 0.10 (AI-07) ✅ |
| **Illness outside the list: sent to a doctor** | 70.6 % | 62.8 % | 90 % (FR-19) ❌ |
| Questions asked: mean, and 95 % ask fewer than | 12.8, 22 | 13.3, 23 | — |

| The four hardest illnesses | Right | Not sure | See a doctor | Another illness |
| --- | --- | --- | --- | --- |
| Cold | 46.8 % | 19.7 % | 5.3 % | 28.2 % |
| Sinusitis | 76.2 % | 11.0 % | 2.6 % | 10.3 % |
| Cough | 76.4 % | 10.5 % | 4.5 % | 8.6 % |
| Flu | 77.7 % | 6.8 % | 5.2 % | 10.3 % |

| Group | People | Right illness | Macro-F1 | Macro-F1, estimates wrong | Got some advice |
| --- | --- | --- | --- | --- | --- |
| Women and girls, 12 and over | 7500 | 84.9 % | 0.882 | 0.819 | 95.8 % |
| Men and boys, 12 and over | 7500 | 85.2 % | 0.882 | 0.827 | 96.1 % |
| **Gap, women and men** |  | 0.3 points | 0.0 points | 0.8 points | 0.3 points |
| 2–11 years | 2600 | 84.2 % | 0.881 | 0.835 | 93.6 % |
| 12–17 years | 2600 | 85.2 % | 0.889 | 0.830 | 96.1 % |
| 18–39 years | 2600 | 84.1 % | 0.880 | 0.825 | 95.8 % |
| 40–64 years | 2600 | 84.3 % | 0.880 | 0.825 | 96.4 % |
| 65–85 years | 2600 | 84.1 % | 0.882 | 0.829 | 96.3 % |
| **Gap, ages** |  | 1.1 points | 0.9 points | 1.0 points | 2.8 points |
| Described in French | 130 | 76.9 % | 0.858 | 0.860 | 94.6 % |
| Described in Arabic | 130 | 76.2 % | 0.853 | 0.864 | 94.6 % |
| **Gap, languages** |  | 0.7 points | 0.5 points | 0.4 points | 0.0 points |

| Text reader | Texts | What it proposes is right | Share of what was written that it finds |
| --- | --- | --- | --- |
| French | 150 | 98.9 % | 72.0 % |
| Arabic | 150 | 98.5 % | 66.9 % |
<!-- RESULTS:END -->

**What this says**

- **Fair on what was measured.** Women and men, five age groups, French and Arabic: the largest gap in macro-F1 is about 1 point (limit for the languages: 5). This is expected, because the classifier does not weigh sex or age. It does not prove that the app is fair: real symptoms change with age, and everybody has the same ones here.
- **Arabic texts give the reader less.** It finds 5 % fewer of the answers in them, so an Arabic speaker presses a few more buttons. Tunisian dialect is not understood at all.
- **A cold is the weak point.** It looks like an allergy, a sinusitis or a cough. Fewer than half of the simulated colds are recognised.
- **The most serious limit: an illness that is not among the twenty.** One person out of four is told one of the twenty instead of "see a doctor", and one out of nine sees a medicine. The danger signs, the "see a doctor after … days" of each illness and the pharmacist limit the harm. They do not remove it. A trained classifier must reach 90 % before any pilot.

To make the numbers again: `python -m ml.evaluation.run` (one minute). A test fails when the clinical data has changed since.

## 3. Data sheet

| | Clinical data `demo_v2` | 300 descriptions |
|---|---|---|
| **Holds** | 20 illnesses, 71 questions, 29 danger signs, 6 medicines with their doses, 31 remedies, 134 contraindications, 1,020 names of illnesses, allergies and medicines | 150 sentences in French and the same 150 in Arabic, with the answers they contain |
| **Used by** | The classifier (its table of probabilities), the rules, the word lists of the reader | The choice of the future text reader, and the measurements above. Not used by the app |
| **Made by** | Claude, from public pages: ameli.fr, nhs.uk, the MSD manual and official leaflets ([sources](clinical-review/sources-demo-v2.md)). The table of probabilities has no source: it is an estimate | Claude, from the list of questions ([how](../ml/text_reader/README.md)) |
| **Checked by** | Nobody yet: a pharmacist must ([questionnaire](clinical-review/)) | Nobody yet: a native speaker must |
| **Personal data** | None | None: no real person wrote them |
| **Known bias** | No Tunisian patient was counted. Usual symptoms are over-represented, rare forms are missing | One author, careful grammar, standard Arabic, adults who write well. No dialect, few mistakes. The results are better than with real users |
| **Must not be used for** | Real care: the server refuses DRAFT data in a public deployment | Showing that the reader is ready |
| **Changes** | Versions with a hash. A new one is active only if 100 % of the safety cases pass | The test sentences are frozen by a hash |

## 4. Checklist

✅ done and checked · 🟡 partly · ⏳ to do

| Principle | In Sahti | Where to see it | |
|---|---|---|---|
| **Fairness** | Results per language, sex and age group. Two languages of the same quality, large text, right-to-left | Section 2, `ml/evaluation/` | 🟡 simulated people only, no dialect |
| **Safety** | Danger questions first. Thirteen signs that can be fatal end the consultation. Every rule and dose limit has a test. A failure gives "see a doctor" | `test_safety_*.py`, [ADR 0013](decisions/0013-twenty-illnesses-draft-data.md) | 🟡 the data waits for the pharmacist |
| **Transparency** | "Likely", confidence, reasons, what is not explained, DRAFT banner, disclaimer | Result screen, [user guide](user-guide.md) | ✅ |
| **Explainability** | For each reason: how much the confidence falls without that answer | `classifier.reasons` | ✅ |
| **Privacy** | Emails and health data encrypted, no personal data in the logs, no text sent to another company, everything deleted on request | [ADR 0014](decisions/0014-data-in-a-stolen-database-and-password-reset.md), `test_data_at_rest.py` | ✅ |
| **Security** | Tests of attacks: another person's data, guessed passwords, instructions hidden in a text | `test_security_suite.py` | ✅ |
| **Accountability** | One responsible person. Each decision has an ID, each result keeps the version of its data and of its model, each danger notice is recorded | [Interview log](reference/interview-log.md), audit log | ✅ |
| **A human decides** | The user confirms what the reader understood. A pharmacist validates the data. The owner approves each change of the code | API-28, FR-39, pull requests | 🟡 no validation yet |
| **Can be stopped** | An older version of the data can be activated again. Data that fails one safety case cannot be activated | [Developer guide](developer-guide.md#6-common-tasks) | ✅ |
| **Watched after release** | Counts without personal data: danger notices, "not sure" results, failures, with alerts | [ADR 0010](decisions/0010-logs-and-metrics.md), `scripts/metrics_report.py` | 🟡 no server yet ([#59](https://github.com/AbubakerChemingui/sahti/issues/59)) |
| **Intellectual property** | Every library, font and list with its licence. No leaflet was copied | [Licences](third-party-licences.md) | ✅ |
| **Code written with AI** | Each pull request says what the AI did. It is tested, checked by planted faults and by comparison with the old version, and the owner must be able to explain it | [AI usage log](ai-usage-log.md), [report](refactor-optimization-report.md) | 🟡 the owner's reading is his to do |

**Risks of building with an AI assistant, from the lecture, and what was done**

| Risk | What was done |
|---|---|
| Nobody answers for the code | One owner. The box "I understand every line" of a pull request is his alone to tick |
| Code that only seems to work | More than 1,800 tests, 95 % coverage. Faults are planted to check that the tests see them |
| Insecure code | A review found the weak points T1 – T6 and an attack on a copy of the database: both fixed, each with a test |
| Invented facts | The medical data was checked against its sources, stays DRAFT, and lists what could not be confirmed |
| Growing disorder | A limit on complexity in CI, decisions written down, `main.py` cut into modules |

## 5. Questions of law

Notes to prepare the legal check ([#61](https://github.com/AbubakerChemingui/sahti/issues/61)). **This is not legal advice.** A lawyer and the authorities must answer before anyone uses Sahti for real care.

| Text | What it may ask of Sahti | Today |
|---|---|---|
| Tunisia, organic law 2004-63 on personal data | A declaration to the INPDP before starting (art. 7) | ⏳ |
| | Health data handled only by doctors or people bound to secrecy (art. 63), with the INPDP's authorisation and [an approved host in Tunisia](https://www.inpdp.tn/bos.pdf) | ⏳ May need a health professional as partner |
| | A child's data: the guardian's consent **and** the family judge's authorisation (art. 28, [explained here](https://businessnews.com.tn/2026/10/01/photos-et-videos-denfants-sur-internet-jusqua-deux-ans-de-prison-et-10-000-dinars-damende/1421030/)) | ⏳ Child profiles could be closed at first |
| | An authorisation before data leaves the country (art. 52) | ✅ Nothing leaves the server |
| | Consent, access, correction, deletion | ✅ Built (FR-03, FR-04) |
| Tunisia, medical devices | Whether an app that suggests medicines is a medical device | ⏳ Ask the Ministry of Health |
| European Union, AI Act | Only if Sahti is offered there. An AI in a medical device is "high-risk": risk management, documentation, human control. The date moved to [2 August 2028](https://sequencemedtech.com/news/eu-ai-act-medical-devices-2026/) | ⏳ Not planned |
