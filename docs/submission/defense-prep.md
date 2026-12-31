# Demo and oral defense — preparation

> Prepared by Claude (AI) from the repository's facts. Rehearse the answers in your own words: the jury checks that **you** understand the project.

## Demo script (5 minutes)

**Setup, before the defense:**
1. With the server stopped, delete `sahti.db` and `sahti.key` for a clean start.
2. In the `sahti` folder, start the app. Windows: `.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8001`. macOS and Linux: the same with `.venv/bin/python`.
3. Open http://127.0.0.1:8001/ in a phone-size browser window (DevTools → device toolbar, 412 px wide).
4. Have the [refactor report](../refactor-optimization-report.md) and a green CI run open in other tabs, and the code in your editor.

| Time | Show | Say (one line) |
|---|---|---|
| 0:00 | The landing page, the DRAFT banner | "Sahti helps adults in Tunisia treat common minor illnesses safely. The medical data is a draft that no pharmacist has checked, and every screen says so." |
| 0:30 | Sign up: 18+, consent, disclaimer, FR / عربي | "Adults only; a parent answers for a child. Consent comes before any health data is stored." |
| 1:00 | Create a profile: no allergy, no condition | "Every medicine will be checked against this profile." |
| 1:30 | **I feel sick** → type *« J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas »* → confirm | "The AI reads my words, but nothing is used until I confirm it. Note that 'je ne tousse pas' is read as a no." |
| 2:15 | Answer the danger questions → result | "Danger questions always come first. The result is a sore throat, with the confidence and the reasons. Remedies come first, then OTC medicines with the exact dose. The AI didn't choose these: the rules engine did, from data." Answer **Oui** to « Avez-vous mal en avalant ? » to also show the "a doctor may need to prescribe" message. |
| 3:15 | New consultation → answer **Oui** to "Avez-vous du mal à respirer ?" | "This sign can be fatal, so Sahti stops: 190 and 198, no illness, no medicine. 'Back' can't undo it. After a less serious sign, the consultation continues under a red notice." |
| 4:00 | Settings → العربية → open the home screen | "Fully right-to-left Arabic." |
| 4:30 | CI page or the report | "More than 1,800 tests, 95 % coverage, a safety suite that gates every data activation, and the refactors measured before and after." |

**If something fails live:** stay calm, open the [user guide](../user-guide.md), which has screenshots of every step, and continue from it.

## If they ask to see the code

Read these functions once before the defense. All are in `backend/app/`; search for the name in the file.

| They ask | Open | Say |
|---|---|---|
| Where are the danger signs checked? | `engine/danger.py`, `check_answers` | One line: it keeps the signs whose rule matches the answers. The rules are rows of `danger_signs.csv`. It runs after every answer, before anything else (`_danger_checked` in `engine/consultation.py`). |
| What stops the consultation? | `engine/consultation.py`, `_danger_checked` | A sign marked as fatal in the data ends it with a referral and no medicine. If the check itself fails, it ends too: nobody could say that there is no danger. |
| Which question comes next? | `engine/classifier.py`, `next_step` | First the danger questions for everyone. Then the question that tells the most (`expected_gain`), until 85 % or until no question helps. Then the danger questions of the illnesses still likely. |
| How is the illness estimated? | `engine/classifier.py`, `probabilities` | Naive Bayes. Every illness starts with the same chance, and each yes or no makes it more or less likely. The code adds logarithms instead of multiplying small numbers. |
| Where is the medicine chosen? | `engine/rules.py`, `recommend` | No AI. It takes the medicines of the illness, removes those the profile forbids (`_medicine_exclusion`), and reads the dose in the one band that fits the age and the weight (`_medicine_with_dose`). No band: the medicine is not shown. |
| And something the app does not know? | `engine/rules.py`, `_medicine_exclusion` | Its first lines: an unknown or unchecked item in the profile blocks every medicine. |
| How are own words read? | `engine/reader.py`, `convert` | The danger words are looked for before (`scan_text` in `engine/danger.py`). Then phone numbers, emails and the names it knows are removed (`redact`), and it looks for key words in each part of the sentence, with a negation around them (`_label`). The user confirms each answer. |
| How is the data protected? | `vault.py`, `seal` | AES-256-GCM, with a new random number for each record. The place of the record is sealed with it, so a record copied to another account does not open. The key is not in the database. |
| And the passwords? | `security.py`, `hash_password` | scrypt, slow on purpose, with a different salt for each password. |
| Can I read the profile of somebody else? | `store.py`, `load_profile_version` | The query asks for the profile **and** its owner. Otherwise the answer is 404. |
| How is the safety tested? | `engine/safety_suite.py`, `coverage` and `run` | The cases are made from the medical data: each rule, and each dose band at its edges. New data that fails one case, or that has an item without cases, cannot be activated. |

## Likely defense questions

**Architecture and AI**

- **Why doesn't the AI choose the medicine?**
  A wrong dose can hurt someone, and an AI can produce a plausible but wrong answer. The AI only returns question codes and illness probabilities. A deterministic rules engine picks medicines from exact dose bands by age and weight, from data a pharmacist validates. This holds in the code (`classifier.py` cannot output a medicine) and in the tests (the safety suite runs with the AI stubbed).
- **What AI is in the demo?**
  Two stand-ins with the same interfaces as the planned models:
  - a keyword reader with French negation, for own words;
  - a naive-Bayes classifier that picks the next question by expected information gain, and stops at 85 % confidence or when no question helps.
  Two encoders, mmBERT-base and XLM-R-base, were fine-tuned and compared on a frozen test set of draft descriptions. mmBERT-base won (precision 0.92 in French and in Arabic, recall 0.55), but the keyword reader still finds more (recall 0.65). So the app keeps the keyword reader until there are at least 1,000 descriptions to train on (ADR 0012). The trained classifier comes after the pharmacist-reviewed data exists.
- **Why a modular monolith, not microservices?**
  One developer, zero budget, 100 concurrent users: microservices add deployment and monitoring cost for no benefit (SDD §2.1). The layers are still separated, so the domain core can be tested alone.
- **What happens below 60 % confidence?**
  The UNCERTAIN path. Sahti takes the smallest set of illnesses that adds up to 90 % probability, and gives only remedies and medicines safe for *all* of them.

**Safety**

- **What happens when there is a danger sign?**
  Thirteen signs that can be fatal, such as trouble breathing, vomiting blood or the signs of a stroke, end the consultation: 190 and 198, no medicine (`I10-Q6`, `I11-Q6`). After any other sign, a red notice stays on every screen and the consultation continues (`I7-Q4`), so the person isn't left with nothing.
- **Why did you change that rule?**
  First I let every consultation continue, against the analyst's advice. Then the code review showed ibuprofen still listed for someone vomiting blood, so I limited "continue" to signs that are not fatal. The list is data, so the pharmacist can change it without code. The remaining risk is recorded (R-17), and the logs count every result shown under a notice.
- **How do you know a refactor didn't break safety?**
  The tests pass, but I also compared the old and new functions on random inputs. For example, `recommend` was compared on 20 000 random profiles, with identical output (report §2). CI also enforces ≥ 95 % branch coverage on the safety modules.
- **How can it cover 20 illnesses without a pharmacist?**
  All 20 are drafts, and every screen says so. The 15 added last come from ameli.fr and NHS pages, row by row, and I added no medicine and no dose. On 18,000 simulated people who only press the buttons, the app finds the right illness 83 % of the time, after 13 to 14 questions on average. Someone who starts with their own words answers fewer. That simulation is optimistic, because it uses the same estimates as the classifier. The cold is the hardest, because it looks like an allergy, a sinusitis or a cough.
- **What if the user types an allergy, an illness or a medicine the app doesn't know?**
  It's saved, but because Sahti can't check it, no medicine is suggested at all; only safe remedies. Fail closed.
- **And if the network is lost in the middle?**
  The answers are on the server, so the consultation continues where it was. An answer that could not be sent was checked by nobody, so the app says so and shows 190 and 198. If the AI or the rules engine fails, the result is "see a doctor", without any medicine.
- **A child's weight is uncertain?**
  The band for weight − 3 kg is used, so the dose can never be too high.

**Process and quality**

- **Why Kanban and not Scrum?**
  I'm a team of one. Scrum's roles and ceremonies assume a team. Priorities changed after each review, and the course deadlines were fixed milestones. Small PRs with CI gates give the control a team review would (proposal §6).
- **How did you use AI to build it, and how did you check it?**
  - Claude was the analyst, the designer and the main coder. I made or accepted every decision. Each has an ID in the interview log, which says which ones the AI proposed.
  - It was checked by tests first; the safety suite gates data activation.
  - Each PR passes CI, and I tried it in a real browser. That browser run-through caught a real bug: the keyword reader read "je ne tousse pas" as "cough: yes".
  - Everything is in the [AI usage log](../ai-usage-log.md).
- **Does it work on another computer?**
  Yes. On every change, GitHub installs it on a clean Windows computer with the README's commands, starts it, and runs every test there. The same tests run on Linux. The first time, ten tests failed on Windows, and the fault was in the tests, not in the app.
- **Did a test ever find something you had not seen?**
  Yes, in the last days. A browser test failed on a slower computer. The app was at fault: on a slow network, the screen of the button pressed first could come back over the one pressed after it. Now the last one pressed wins. To check it, a script pressed buttons at random and compared the screen with its address: 13 wrong screens in 47 checks before, none in 209 after.
- **What's your biggest technical debt?**
  It was `main.py`: 1,312 lines, with every endpoint inside one function. It is now 15 modules (report §9). The generated OpenAPI file stayed identical byte for byte, and 401 random visits (14,317 requests) gave the same replies before and after. What is left is `clinical.py`: about 700 lines that hold the whole bundle format (report §5).
- **What did the optimization actually gain?**
  Question selection is 2× faster at v1 size (20 illnesses × 80 questions), with bit-for-bit identical results. End to end, a request takes about 13 ms against an 800 ms budget, so the gain is about headroom for v1. I'm not claiming the demo was slow. Under load, 100 people for 10 minutes gave no error, and the test found a real problem: 100 logins at once took 5 GB of memory and made everybody else wait 12 seconds. Now it is 0.3 GB and 0.1 second (report §8).

- **How is it made for people over 40?**
  Text of 18 pixels or more, buttons of at least 48, strong contrast, one question at a time, and few words. A test checks this on each screen of a small phone, in French and in Arabic, with axe, a tool for accessibility. What is left is a test with five real people (#58): only they can say if it is easy.

**Ethics and privacy**

- **Where is health data, and who can read it?**
  In the database, sealed: emails, profiles, own words, answers and results are encrypted (AES-256-GCM), with a key kept outside the database. Logs hold only hashed ids and codes, never names, emails or answers. No text goes to an outside AI. A user can delete everything, and a consultation that nobody finished is deleted 30 days after it expired.
- **What would a thief find in a stolen database?**
  Nothing that can be read or guessed without the key: no name, email, illness, answer or result. A password is kept only as a scrypt hash with its own salt, so each guess is slow. This was tried on a copy of the file, before and after the change ([ADR 0014](../decisions/0014-data-in-a-stolen-database-and-password-reset.md)).
- **How does a forgotten password work?**
  The app sends a code of 8 digits to the account's email. It is valid 15 minutes, once, for 5 tries. The new password logs out every device, and a second email warns the owner. The reply is the same for an unknown email, so nobody can find out who has an account. Without a mailbox, the demo writes the message in the folder `outbox/`.
- **How good is the AI, and is it fair?**
  On 18,000 simulated people it finds the right illness 83 times out of 100 (macro-F1 0.883, target 0.80), better than a simple rule (0.870). French and Arabic, women and men, and five age groups differ by 2 points at most. These are not patients: the people are drawn from the same estimates that the classifier uses, so this is its best case. Its weakest point is an illness outside the twenty: 8 out of 10 are sent to a doctor, and the target is 9 ([responsible AI §2](../responsible-ai.md#2-measurements)).
- **Is Sahti a medical device?**
  It is described everywhere as an information tool that does not replace a doctor (NFR-21). Before a real launch, the legal status with Tunisia's Ministry of Health has to be settled; that's in the ethics reflection §5.
