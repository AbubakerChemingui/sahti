# Responsible AI

What the AI of Sahti may do, how good it is, on whom it was tried, what is still missing, and who answers for it. The structure follows the course lecture *Ethics and Responsible AI in Software Engineering*: a model card, a data sheet and a checklist. The author's personal reflection is a separate page: [ethics-ai-reflection.md](ethics-ai-reflection.md).

- [1. Model card](#1-model-card)
- [2. Measurements](#2-measurements)
- [3. Data sheet](#3-data-sheet)
- [4. Checklist](#4-checklist)
- [5. Questions of law](#5-questions-of-law)

**Responsible person:** Abubaker, the only developer. He answers for what the app does, and he can withdraw a version of the clinical data or stop the service. **Sahti is a course project with DRAFT data: it must not be used for real care.**

## 1. Model card

| | Text reader | Illness classifier |
|---|---|---|
| **Job** | Turns a sentence in French or Arabic into answers to yes/no questions | Estimates which of 20 common minor illnesses fits, and chooses the next question |
| **Model today** | `keyword-reader-1`: a list of words and rules for negation | `naive-bayes-demo-1`: Bayes' rule on a table of probabilities |
| **Model planned** | A fine-tuned language model ([ADR 0012](decisions/0012-text-reader-base-model.md), [#55](https://github.com/AbubakerChemingui/sahti/issues/55)) | A trained and calibrated classifier ([#56](https://github.com/AbubakerChemingui/sahti/issues/56)) |
| **Input** | The sentence, without the phone numbers, the emails and the names it knows | The answers, plus age and sex to leave out illnesses that do not apply |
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
| Right illness | 83.3 % | 76.0 % | — |
| **Macro-F1** (95 % interval) | 0.883 (0.879 – 0.887) | 0.826 (0.821 – 0.831) | 0.80 (AI-05) ✅ |
| Macro-F1 of a simple rule, for comparison | 0.870 | 0.812 | to report (AI-06) |
| « Not sure »: advice that is safe for every likely illness | 5.5 % | 6.9 % | — |
| « See a doctor » | 5.9 % | 9.3 % | — |
| Another of the twenty illnesses | 5.3 % | 7.7 % | — |
| Average error of the confidence (ECE) | 0.057 | 0.033 | 0.10 (AI-07) ✅ |
| **Illness outside the list: sent to a doctor** | 83.4 % | 80.9 % | 90 % (FR-19) ❌ |
| Illness outside the list: a medicine is shown | 7.6 % | 8.2 % | — |
| Questions asked: mean, and 95 % ask fewer than | 13.5, 22 | 14.1, 23 | — |

| The four hardest illnesses | Right | Not sure | See a doctor | Another illness |
| --- | --- | --- | --- | --- |
| Cold | 43.7 % | 21.0 % | 6.5 % | 28.8 % |
| Cough | 70.2 % | 13.0 % | 7.9 % | 8.9 % |
| Sinusitis | 73.7 % | 12.1 % | 5.0 % | 9.2 % |
| Flu | 77.3 % | 7.5 % | 8.0 % | 7.2 % |

| Group | People | Right illness | Macro-F1 | Macro-F1, estimates wrong | Got some advice |
| --- | --- | --- | --- | --- | --- |
| Women and girls, 12 and over | 7500 | 83.1 % | 0.880 | 0.816 | 92.8 % |
| Men and boys, 12 and over | 7500 | 83.9 % | 0.882 | 0.826 | 93.4 % |
| **Gap, women and men** |  | 0.8 points | 0.2 points | 1.0 points | 0.6 points |
| 2–11 years | 2600 | 81.9 % | 0.872 | 0.830 | 91.4 % |
| 12–17 years | 2600 | 83.3 % | 0.882 | 0.822 | 94.0 % |
| 18–39 years | 2600 | 82.7 % | 0.876 | 0.812 | 93.8 % |
| 40–64 years | 2600 | 82.3 % | 0.874 | 0.822 | 93.7 % |
| 65–85 years | 2600 | 82.0 % | 0.873 | 0.821 | 93.6 % |
| **Gap, ages** |  | 1.4 points | 1.0 points | 1.8 points | 2.6 points |
| Described in French | 130 | 72.3 % | 0.832 | 0.854 | 90.8 % |
| Described in Arabic | 130 | 72.3 % | 0.832 | 0.859 | 90.8 % |
| **Gap, languages** |  | 0.0 points | 0.0 points | 0.5 points | 0.0 points |

| Text reader | Texts | What it proposes is right | Share of what was written that it finds |
| --- | --- | --- | --- |
| French | 150 | 98.9 % | 72.0 % |
| Arabic | 150 | 98.5 % | 66.9 % |
<!-- RESULTS:END -->

**What this says**

- **Fair on what was measured.** Women and men, five age groups, French and Arabic: the largest gap in macro-F1 is 2 points (limit for the languages: 5). This is expected, because the classifier does not weigh sex or age. It does not prove that the app is fair: real symptoms change with age, and everybody has the same ones here.
- **Arabic texts give the reader less.** It finds 67 % of the answers in them and 72 % in French, so an Arabic speaker presses a few more buttons. Tunisian dialect is not understood at all.
- **A cold is the weak point.** It looks like an allergy, a sinusitis or a cough. Fewer than half of the simulated colds are recognised.
- **The confidence is careful.** When it says 75 %, the result is right 87 times out of 100.
- **The most serious limit: an illness that is not among the twenty.** One person out of seven is told one of the twenty instead of "see a doctor". It was one out of four before the settings were changed (`I11-Q14`), at the price of 2 points on the illnesses that the app knows. The danger signs, the "see a doctor after … days" of each illness and the pharmacist limit the harm. They do not remove it. A trained classifier must reach 90 % before any pilot.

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
| **A human decides** | The user confirms what the reader understood. A pharmacist validates the data. The owner decides what is safe enough, such as the signs that end a consultation (`I10-Q6`) | API-28, FR-39, [interview log](reference/interview-log.md) | 🟡 no validation yet |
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
