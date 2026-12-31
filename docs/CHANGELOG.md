# Changelog

All notable changes to this project. Newest at the top. Based on [Keep a Changelog](https://keepachangelog.com).

Categories: **Added**, **Changed**, **Fixed**, **Removed**.

## [Unreleased]

### The hand-in read as a professor would read it (2026-12-31)

- **Changed: every UML diagram was drawn again**, in PlantUML. On an A4 page the words of most of them were 2 to 5 points high; now they are 6 to 9. The class diagram of the services and the one drawn from the code are each cut in two (`d3b_rules_data`, `d14_engine_built`). The design and the code did not change. The documents show the same pictures, so there is no second copy to keep up to date. Packages have the standard UML shape.
- **Corrected in the component diagram drawn from the code:** the consultation and the safety suite were drawn inside "Domain core: no AI", with arrows to the AI. They belong to the application layer, as in the design. A new test checks that the domain core imports nothing of the AI, and that the AI does not import the rules engine.
- **Added:** [every request of the API on one page](api/README.md), with an example to run. A test compares it with the contract and with the IDs of the SRS.
- **Added:** [deployment](deployment.md), the steps for a public server, with backup, update and going back. Every step was run.
- **Changed in the submission PDF:** the two pages above, larger pictures, wider columns for the names of the tests, room for the signature.
- **Corrected:** sentences that had aged (the architecture page still said that there was no medical data), and sentences about the author that nobody can check (reviews "after a break", numbers measured again on his own computer).
- **Added: common first names are taken out of the own words** before the reader sees them (`backend/app/first_names.txt`, about 1,000 Tunisian, Arabic and French names). The owner had approved it in November (`I6-Q4`), but the code only knew the names of the profiles, and the table of requirements said "done". A name that is also a word of a complaint is not in the list: « عمر » (age), « Claire » (clear urine). The danger words are still looked for in the whole sentence, and the measurements give the same numbers.
- **Added: 190 and 198 when an answer cannot be sent.** If the network is lost, or if the server cannot save, nobody has checked the answer, and it may be "I cannot breathe". The error used to say only "try again"; now it adds « Si c'est urgent, n'attendez pas, appelez : 190, 198 », in both languages.
- **Changed: larger text and buttons** (NFR-13). The specification promises text of 18 for people over 40; the app had 16 on a phone and 17 on a computer, and hints of 14. Now all that must be read has 18 or more, and what is tapped has 48 (44 before). A test checks each screen on a phone of 320 pixels, in both languages, with [axe](https://github.com/dequelabs/axe-core) for the contrast and the screen reader. The pictures of the user guide are new.
- **Fixed: a speed test that depended on the computer.** Twenty people at once had to be served within 5 seconds, and on 31 December a slow Windows machine of GitHub needed 5.0 and 6.0 seconds. The test now compares with the same machine: nobody may wait three times longer than in a queue of twenty (measured: 1 to 1.3 times, also with a slow disk). NFR-02a itself (800 ms) is still checked on Linux.
- **Added: an unfinished consultation is deleted** 30 days after it expired (SRS §8.6), at the start of the server and at each sign-in. It stayed in the database until its owner deleted the account.
- **Added: every test run looks for keys, tokens and private files** in the repository, which is public (SEC-07). There are none, today or in its history.
- **Added to the logs:** how many reasons a result showed (FR-21).
- **Corrected in the RE, SRS, SDD and design decisions:** sentences written before there was any code ("no component has been built"), decisions of November still marked "Proposed", the list of data files, one missing error code, and what happens in some exceptions (a profile of somebody else, a step that cannot be saved). No functional requirement and no decision changed.
- **On GitHub:** 25 older pull requests did not say how AI had helped. The section was added to them, with today's date.

### Everything checked again (2026-12-31)

- **Corrected on the slides:** slide 4 gave 86 % for the sore throat; the app and slide 3 give 88 %. Slide 12 and the refactoring report say on which day the complexity was measured, and what it is today.
- **Corrected in the design decisions:** the four signs of `I11-Q6` were accepted on 27 December, but ADR-31 still said "owner to confirm".
- **Changed:** the six pictures of the user guide with a date or a last button come from the final version.
- **By the author (2026-12-31):** he accepted the nine choices of the AI that still waited for him (`I9-Q2`, `I9-Q3`, `I10-Q3`, `I10-Q5`, `I11-Q1`, `I11-Q3`, `I11-Q8`, `I11-Q9`, `I11-Q11`), and chose mmBERT-base as the text reader to train later (`I11-Q15`, [ADR 0012](decisions/0012-text-reader-base-model.md)). The honesty statement, the ethics page, the AI log and slide 13 say that he "made or accepted" the decisions, because the AI proposed some of them.

### Final check before the submission (2026-12-29)

- **Fixed on Windows:** seven Python tests and three browser tests failed there, never the app. Line endings are now the same on every computer (`.gitattributes`). CI also starts the app with the README's commands and runs every test on Windows.
- **Fixed on the first page:** on a 1920-pixel screen the title broke into five lines; the round stamp covered a word of the box; its text could not be seen in Arabic; the dots of the Arabic name covered the last line of the page.
- **Fixed on a slow network:** when two buttons were pressed quickly, the screen of the first could be drawn over the second, under the wrong address. The last one pressed wins now; the reply to an answer is always shown, because it can hold a danger sign. Five new browser tests (`quick-taps.spec.js`).
- **Fixed without a network:** four buttons (« Modifier », « Historique », « Ajouter un enfant », « J'ai compris ») said nothing when the network stayed lost. They now say so and offer to try again. A profile deleted on another device no longer shows « Pas de connexion ».
- **Added:** the slides as `docs/submission/slides.pdf`, and `Sahti_submission.pdf`, every document of the course's list in one file (`scripts/build_submission_pdf.py`).
- **Changed:** the use-case diagram is drawn with PlantUML, in the standard notation. The other design diagrams are twice as sharp.
- **By the author (2026-12-30):** section 4 of the ethics reflection, "What I learned", in his own words; the rest of it read and approved; the way of working and the estimates of the proposal checked.
- **Corrected in the documents:** the README named 5 illnesses instead of 20, and the defence notes nine fatal signs instead of thirteen. The RE, SRS, SDD and decisions carry their real version and date, and their links open on GitHub.

### Safer when the illness is not in the list (2026-12-30, `I11-Q14`, accepted by the owner)

- **83 % of the simulated people with another illness are now sent to a doctor** (71 % before, target 90 %), and a third fewer see a medicine. Two settings of `demo_v2` changed: `outOfScopePrior` 0.30 (0.10 before) and `outOfScopeStop` 90 (70 before).
- **The price:** the known illnesses are named 2 points less often (83.3 % and 85.0 %); these people get "see a doctor". Eyes that itch without being red are sent to a doctor.
- Everything was measured again ([responsible AI](responsible-ai.md#2-measurements)).

### Whole app checked again (2026-12-27)

- **Fixed:** a decimal dose is written with a comma, « 7,5 ml », as on French and Tunisian leaflets. It was « 7.5 ml ».
- **Fixed: a weight typed « 18,5 » became 185** in a Chrome set to English, without a word, and Arabic digits were dropped. The child's weight chooses the dose. The app now reads the number itself: 18,5, 18.5 and ١٨٫٥ are the same weight. Anything else is refused with what is accepted, for the weight, the height and the number of days. 11 browser tests press the keys one by one; the older tests filled the field without the keyboard, which hid the fault.
- **Fixed: French words on the Arabic screens.** « jours » and « kg » stood next to the number fields, and a screen reader said « accueil » and « Menu ». `questions.csv` has a new optional column, `unitAr`. A browser test reads every Arabic screen before the result, and what a screen reader says there.

### UML diagrams that match the code (2026-12-27, [#46](https://github.com/AbubakerChemingui/sahti/issues/46))

- **Three diagrams drawn from the code** by `scripts/uml_from_code.py`: components, classes and database ([index](diagrams/README.md)). A test fails when they are out of date.
- [Design and code](diagrams/README.md#design-and-code): where each class of the design ended up, and the three differences. The table of [architecture §3](architecture.md#3-key-modules) names the real files.
- The use-case diagram has the forgotten password.

### Responsible AI, measured (2026-12-27, [#43](https://github.com/AbubakerChemingui/sahti/issues/43), [#44](https://github.com/AbubakerChemingui/sahti/issues/44))

- **[Responsible AI](responsible-ai.md):** model card, measurements, data sheet, the checklist of the course lecture and the questions of law. [Licences](third-party-licences.md) of every library, font and list.
- **Measured on 18,000 simulated people** (`python -m ml.evaluation.run`): macro-F1 0.885 (target 0.80), 0.848 for a simple rule; the confidence is wrong by 0.03 on average (limit 0.10); about 1 point between French and Arabic, women and men, and age groups.
- **A limit found, and written down:** 71 % of the people with an illness outside the list are sent to a doctor; the target is 90 %. It is now part of [#56](https://github.com/AbubakerChemingui/sahti/issues/56).
- A test fails when the clinical data changes and the measurements are not made again.

### `main.py` in modules (2026-12-27, [#45](https://github.com/AbubakerChemingui/sahti/issues/45))

- **One function of 1,000 lines is now 15 modules** ([report §9](refactor-optimization-report.md#9-one-function-of-1000-lines-becomes-15-modules-27-december-2026)): endpoints by group in `backend/app/routes/`, and who may call, errors, storage, audit and events each in their own file. Nothing changes for a user: same contract byte for byte, same replies in 401 random visits.
- `scripts/compare_versions.py` gives that proof for any later refactor. The complexity rule has no exception left in the app.

### Speed on 3G and 100 people at once (2026-12-27, [#42](https://github.com/AbubakerChemingui/sahti/issues/42))

- **Measured for the first time** ([report §8](refactor-optimization-report.md#8-speed-on-a-slow-network-and-under-load-27-december-2026)): on 3G the next question comes in 0.4 s and the result in 0.7 s (limits: 3 and 5), for at most 22 KB (limit: 500). 100 people for 10 minutes: 21,113 requests, no error.
- **Fixed:** 100 logins at the same moment took 5 GB of memory, enough to stop a small server, and made everybody else wait 12 seconds. They now take 0.3 GB, and the others wait 0.1 second: a few password hashes at a time, the rest in a queue.
- Added: `scripts/perf/load_test.py`, `scripts/perf/slow_network.js`, and small versions of both in CI (`test_many_at_once.py`, `slow-network.spec.js`).

### User data and forgotten passwords (2026-12-27, [#40](https://github.com/AbubakerChemingui/sahti/issues/40), [#41](https://github.com/AbubakerChemingui/sahti/issues/41), [ADR 0014](decisions/0014-data-in-a-stolen-database-and-password-reset.md))

A copy of the database was attacked without its key. It gave every email, the type of each result, the illness of a person when combined with the log, and 10 of 10 medical answers. It now gives none of them.

- **Emails are encrypted**, and an account is found by a hash that needs the key. So are the type of a result and everything that can be guessed by trying.
- A record opens only in its own place: copied to another account, it gives an error.
- **Deleted data is overwritten** in the file (FR-04), and only the computer account that runs the server can open it.
- **Each installation makes its own keys** at its first start (`sahti.key`). Before, one without a `.env` used the key written in the public code. An older database is sealed again at the first start; the server refuses a key that does not open its data.
- **Forgotten password** (API-04, API-31, `I11-Q13`): a code by email, then a new password, from the login screen or the settings, in French and Arabic. The answers do not tell whether an email has an account. Real emails need the `SAHTI_SMTP_*` settings; without them the message goes to the folder `outbox/`.
- Passwords that everyone tries first are refused (`E-VAL-004`), and older password hashes are made stronger at the next login.
- The sign-up form points out a slip in the email (« gmial.com »): that mailbox would receive the codes.

**Fixed**
- A wrong password on the Arabic login screen gave its message in French.
- « J'ai déjà un compte » and a change of language at the bottom of the form went back to the top of the page and lost the email.

**To do once after this update:** everyone logs in again. A public deployment needs keys of 32 characters or more and a mailbox.

### Tests of what the patient reads (2026-12-27, [#39](https://github.com/AbubakerChemingui/sahti/issues/39))

- **Ibuprofen is spaced by 6 hours, not 8** (`I11-Q12`): "morning, midday, evening" with 8 hours between two doses cannot be followed, and the official leaflet says 6. DRAFT, for the pharmacist to confirm. A test now refuses a schedule that nobody can follow.
- **New tests** (`test_what_the_patient_reads.py`, `result-screen.spec.js`): the dose label word by word, the follow-up, the order of the reasons and of the history, a prescription medicine that got into the data, and the result screen compared with what the server decided, in French and Arabic. Parts of the app were broken on purpose first: 15 of 21 such changes went unnoticed; now none does.
- **No test depends on the date:** the children of the tests are born "8 years ago". The whole suite passes on dates up to 2037.
- **[Requirements and their tests](traceability.md):** all 91 requirements with their tests, or the issue that says what is missing. A test keeps the page right.
- **[Backlog](backlog.md):** an ordered list, one GitHub issue per card, four milestones. The proposal and its PDF follow.

### Added (profile lists, decisions `I11-Q1` – `I11-Q3`, `test_recognised_lists.py`)
- **Illnesses, allergies and medicines are recognised when they are typed** (FR-11): « Doliprane 500 mg », « HTA », « allergique aux œufs », « السكري ». The lists of `demo_v2` grow from 10 names to 1,020 (136 illnesses, 62 allergies, 822 medicines) with 3,391 other names, among them the brands sold in Tunisia. A misspelt name is proposed (« Vouliez-vous dire »), never chosen. A text saved before is recognised the next time the profile is read.
- The profile form has a search field with suggestions, usable with the keyboard and a screen reader, and says when an item is unknown or not checked yet.
- **Recognised does not mean safe:** 341 names (serious illnesses, unclassified medicines, allergens that can be an excipient) withhold every medicine until a pharmacist classifies them. The safety suite has one case for each (group `UNCHECKED`).
- 123 contraindications and 19 remedy rules, mostly from the official leaflets of the app's own medicines ([sources](clinical-review/sources-demo-v2.md)). DRAFT: a pharmacist must confirm them.
- API-30 `POST /reference/terms/search`. `GET /reference/terms` no longer takes `q`: an illness must not be in an address, which servers write in their logs (NFR-09).
- `terms.csv` has two new required columns, `checked` and `quickPick`, and `medicineClass` can hold several classes. A data version imported before must be imported again with them.

### Safety
- **Six warning signs had no word in the own-words scan** (FR-42, `I11-Q11`, `test_warning_words.py`): « un mal de ventre insupportable », « je n'arrive plus à marcher », « très soif », « des cloques », « une grande brûlure », « la rougeur s'étend ». Of the 300 bake-off descriptions, 10 describe dehydration and none was noticed. Also « تقيؤ بالدم », « تنميل بالوجه », « ثقل بالكلام » and « ضعف مفاجئ بالذراع ». DRAFT: a pharmacist must confirm them.
- **A fact written after another one was lost** (`I11-Q10`): « allergique à la pénicilline et asthmatique » kept the allergy only, and ibuprofen was offered. The same with the Arabic small words that are joined to the name (« السكري والربو », « بالسكري », « للبنسلين »), a list (« allergique aux fraises, à la pénicilline ») and « et je prends… ». « لا أعاني من الربو » no longer counts as asthma. 32 Arabic spellings of common brands added (« دوليبران »). Also read now, some in the profile fields too: a plural (« 2 dolipranes »), « ulcère à l'estomac », « malade du cœur », an exception (« aucune allergie sauf la pénicilline »), and six group names with the class of their group (« anti-inflammatoires », « antidépresseurs », « diurétique »…).
- **A confusion, a sudden headache or a stiff neck written in one's own words was often missed** (FR-42, `I11-Q4`): « je suis confus » led to a sore throat result with ibuprofen. 81 phrases added in French and Arabic. DRAFT: a pharmacist must confirm them.
- With an item that cannot be checked, a remedy that has a rule on allergies, medicines or illnesses is withheld too (FR-11, `I6-Q2`). No remedy had such a rule before, so nothing was shown wrongly.

### Security (`test_hardening.py`, `page-policy.spec.js`, [ADR 0006](decisions/0006-api-hardening.md))
- The page may run only its own scripts (Content-Security-Policy with a hash for each inline script). Every reply forbids framing, type guessing and referrers, and no API reply is kept by a browser or a proxy (`Cache-Control: no-store`).
- Guessing the password to delete an account is locked after 5 tries, like the login (SEC-02).
- `cryptography` 46.0.3 → 51.0.1: the old version had seven published advisories.

### Fixed
- « حرقة عند التبول » (burning when passing urine) and « brûlure après un coup de soleil » were read as heartburn; « ألم بالرأس », « قيء » and « حكة بالعينين » were not read, like 9 other common phrases (« mal au front », « مغص », « je ne vais pas à la selle »). « في » and « بـ » now count as the same word (FR-41, `test_arabic_reader.py`).
- Two sign-ups with the same email at the same moment: the second one got an error 500, now 409. Two saves of one's own profile at the same moment made two profiles, now one.
- A weight of 14.95 kg fell between two dose bands (14.9 and 15 kg), so no dose was shown. Weights are kept to 100 g and rounded down.
- The emergency numbers in the red banner and the greyed times of day on a dose label were too pale to read easily (WCAG AA).
- The profile form writes the age under the date of birth, and for a child under 2 that Sahti will send to a doctor. A wrong year is now visible at once.
- Arabic numbers follow the grammar: « قرصان (2) », « 7 سنوات », « بعد يومين » instead of « 2 أقراص », « 7 سنة », « بعد 2 أيام ». A dose always keeps its digit.

### Fixed (every screen reviewed on 13 sizes, in Chromium, Firefox and WebKit, in French and Arabic, `device-review.spec.js`)
- On a 320 px phone, "Se connecter" was partly off the first screen. In Safari's engine, a screen that slides in made the page wider for a moment.
- The emergency numbers in the red banner, the logo and the language buttons were smaller than a finger (44 px).
- First page: with animations turned off, a box covered the second card; on a phone held sideways the three cards were cut.
- Arabic: the two lines of a long title touched each other, and the "back" arrow pointed the wrong way.
- French: a "?", a ":" or a "«" could stand alone at the start or the end of a line. Dates are written 26/12/2026, with the hour in the history.
- Reloading the page on "Décrivez ce que vous ressentez" jumped to the first question.
- Buttons kept their dark "pressed" colour after a tap on a touch screen.
- Screen readers: each screen has one main heading, and the own-words box has a name.
- Signing up without ticking "J'ai compris" repeated the whole warning instead of saying what to do.

### Changed (sign-up on a phone)
- « Créer mon compte » goes to the form itself. On a phone it stopped at a list of facts, with the form under the edge of the screen. `e2e/tests/what-you-wrote.spec.js` also checks the notes of a result and the name of a danger sign.

### Documentation
- User guide: the new notes of a result, the signs that only the text reveals, the 14 screenshots taken again. Test numbers brought up to date.

### Added (what the text says about the patient, `I11-Q10`, `test_facts_in_own_words.py`)
- **« Je suis diabétique et j'ai mal à la gorge » now withholds ibuprofen,** as the profile would. The illnesses, allergies and medicines written in the description are recognised with the same lists, count for this result, and are named on it (« Vous avez aussi écrit : Diabète »). The profile is not changed.

### Fixed (questions that were already answered, `I11-Q9`)
- « Votre fièvre dépasse-t-elle 39 °C ? » is no longer asked after « Avez-vous de la fièvre ? Non », nor « le problème touche-t-il la gorge ? » after « mal à la gorge ». Two optional columns of `questions.csv` say which answer settles which question. The history still shows only what the user said, and a danger question that can be fatal is never skipped.

### Added (two problems at once, `I11-Q8`)
- **A result names the symptoms it does not explain** (`unexplained`): with a sore throat and diarrhoea, « Ce résultat n'explique pas : Selles liquides. » and what to do. Before, the second problem was silently left out.

### Fixed (questions and results, `I11-Q7`, `test_questions_and_results.py`)
- **The main symptom alone is enough.** A runny nose, a sore throat or a pressure in the face, with nothing else, ended with "see a doctor" after 20 to 35 questions. They now give the cold, the sore throat, the sinusitis.
- **Someone outside the 20 illnesses is told so sooner:** at most 30 questions instead of 53. Four danger questions are asked first (chest pain, confusion, fainting, severe belly pain), so an emergency gets 190 and 198 and not only "see a doctor".
- **No illness that a sign contradicts:** no motion sickness without a journey, no tension headache with a fever.
- **A fever is asked, and sends to the doctor,** with constipation, muscle or back pain, period pain, a mouth ulcer or an insect bite. Constipation with cramps and a fever ended as an ordinary constipation.
- **A skin problem that is none of the five** (all their signs answered "no") gave « Pied d'athlète · Acné · Pellicules ». It now gives "see a doctor".
- The 50 changed probabilities are estimates, like the others: DRAFT, for the clinical reviewer.

### Changed (review loop, second part)
- **Saved on a phone's home screen, the app has its name and its icon** (`manifest.json`, icons of 180, 192 and 512 px) and opens without the browser's bars.
- The titles of the danger notice no longer repeat its sentence: « Danger » and « Attention ».

### Safety (emergencies in the user's own words, `I11-Q6`, `test_danger_words.py`)
- **An emergency is recognised however it is written.** Of 364 ordinary ways of describing a danger sign (French, Arabic, Tunisian), the phrases alone found 66: « mon visage est gonflé » or « قلبي يوجع فيا » asked nothing. 163 word groups find the words in any order. On 46 sentences written after the groups, 37 were found (6 before); those are now covered too, so the real rate for a new sentence is about 8 in 10. The screening questions of each illness still catch the rest.
- **Four signs that only the text can reveal:** signs of a stroke, convulsions, a dangerous product or too much medicine, thoughts of dying or self-harm. Nobody is asked these questions unless the text mentions them. A yes, or "I don't know", ends the consultation with 190 and 198. *Owner to confirm.*
- **The danger notice says which sign was found** (« Nuque raide. »), on the notice and on the result (`dangerNotice.signMessages`). These texts were in the clinical data but were never shown.
- **Tunisian typed with Latin letters** (« sadri youja3 fia », « nheb nmout ») is recognised for danger signs, as PD-20 asks: 83 of 83 sentences written for the test, 8 of the first 49 before. Spellings vary a lot: of 34 written afterwards, only 13 were found before they were added.
- 59 ordinary complaints ask no danger question, so the scan stays quiet when nothing is wrong.
- A badly written word group is refused when the clinical data is imported.

### Fixed (own words, `I11-Q5`)
- 67 more ways of saying a symptom are read (« enrhumé », « tordu la cheville », « كرشي جارية »…). For 80 sentences of ordinary patients with the 20 illnesses, the reader now finds something in 78 (59 before). DRAFT, like the other keywords.
- Nothing is proposed from a vaccine (« vacciné contre la grippe »), from last month, or from a fever that is gone; an illness name alone (« j'ai la grippe ») proposes nothing, because it is not a symptom.
- **« Depuis plus d'une semaine » is read as 8 days, not 7:** with 7, the rule "more than 7 days → see a doctor" stayed silent. Hours, « ce matin » and Tunisian durations are read too.
- **A temperature is read** (« j'ai 39,5 », « حرارتي ٤٠ »), as FR-41 step 3b asks: it proposes the fever and the high fever, with limits that are clinical data (`feverFrom`, `highFeverAbove`). « 37,2 de température » no longer proposes a fever.
- An Arabic word that begins with « و » was cut in two, because « و » also means "and": « حبوب في وجهي » was never read.
- « œ » and « oe » are the same letter: « mal au coeur », « oeil rouge ». « Mal au cœur » asks the chest question first.

### Fixed (hostile situations, `hostile.spec.js`)
- Without a network, a tapped button stayed silent for 7 seconds. The screen now says at once that it tries again.
- A question already answered in another tab was refused with "Vérifiez ce champ" for ever; the screen now moves on.
- The danger window did not take the keyboard focus, and the page behind it could still be used with the keyboard.
- A refused value is explained under its field (« Entre 30 et 300 kg. ») and the field gets the focus.
- A child's weight out of range before starting led to a screen with no way out; it is now asked again.
- The "OK" key of a phone keyboard sends a number.
- A very long word left the screen, and with large text the hidden "skip to content" link covered the logo.
- An automatic dark theme no longer changes the colours: red keeps meaning danger.

### Added (screens promised by SRS §13 that were missing)
- **Delete one profile** from its form, asked twice (API-15). Before, only the whole account could be deleted.
- Settings show the consent for health data, and give it if it is missing (SCR-11).
- A password can be shown while it is typed (SCR-03).
- For a child, each question says whose answers are needed (« Répondez pour Yassine »), because the questions say « vous ».

### Changed
- The pharmacist's questionnaire asks about the long lists by group: 15 cards for the 134 rules, 4 for the names that wait for his decision. The workbook's grid has one row per situation.

### Safety (review of 2026-12-26, `test_review_fixes.py`, decisions `I10-Q1` – `I10-Q4`, `I10-Q6`)
- **Danger signs typed in free text were missed** (FR-42): « je vomis du sang », « mes lèvres ont gonflé », « je me suis évanoui », « du sang dans mes selles », « je n'arrive plus à respirer », « ضيق تنفس » and others. 49 phrases and a new EMERGENCY sign for vomiting blood (from nhs.uk) added to `demo_v2`. DRAFT: a pharmacist must confirm them.
- **Nine danger signs that can be fatal now end the consultation** (FR-18, owner's decision `I10-Q6`): 190 / 198, no illness, no remedy, no medicine (`REFERRAL_DANGER`), and no way back. Before, someone vomiting blood could still be shown ibuprofen. The signs are data: a new required column, `stopsConsultation`, in `danger_signs.csv` (a data version imported before must be imported again with it). Every other sign keeps its notice and the consultation continues (`I7-Q4`).
- **Allergies, illnesses and medicines could be left blank**, and medicines were still offered. A list now needs an item or an explicit "none" (§6.2). A profile saved before with a blank list gets no medicine until it is completed.
- **An outdated form could erase an allergy** added on another device. A profile update now carries the version it was filled from (API-14 `version`, required); an older one gets 409 `E-CONS-007`.
- **A girl's profile saved before she was 12 was never asked about pregnancy.** A missing answer at 12 – 55 now counts as "not sure" (FR-12), and the app asks for it before the consultation.

### Fixed (same review)
- Starting again returns the profile's unfinished consultation instead of creating a second one (FR-13), with the profile as it is now. Home shows "Resume".
- An unfinished consultation expires after 24 hours whatever opens it, not only Home or History (FR-23).
- The history shows its status instead of "rtnull" for an unfinished consultation, and every entry, 20 at a time.
- A lost reply on the own-words screen no longer blocks the consultation: the app reads where it really is.
- On phones 421 – 550 px wide, the logout button was off the screen. The top bar now shows icons only up to 600 px.
- Logging out while a screen was still loading could show the home screen, with the family's names, over the login page. A reply that arrives after logging out is now dropped.
- Opening the app offline keeps the sign-in and offers to try again, instead of showing the sign-up page.
- A language changed during a consultation applies from the next question (FR-38).
- The profile of a child who has turned 18 can still be edited, with the adult ranges (`I10-Q5`).
- A woman aged 55 and some months could not save her profile: the form hid the pregnancy question that the server required.
- The text reader reads weeks, months, numbers in words, « منذ الأمس » and « القرجومة » (the app's own Arabic example).

### Added
- Pharmacist questionnaire (`scripts/build_review_form.py`): an offline page with only what needs a pharmacist (clinical data for the 20 illnesses), short steps, one question per screen, with autosave, resume and an answers file. Note screenshots retaken with `demo_v2`.
- **The app covers the 20 illnesses of RE §1.1** instead of 5 (`I9-Q1`, [ADR 0013](decisions/0013-twenty-illnesses-draft-data.md)): new DRAFT data version `demo_v2`, now the default. The 15 new illnesses are drafted from ameli.fr and NHS pages ([sources](clinical-review/sources-demo-v2.md)) and are **not validated**. No new medicine, dose or contraindication.
- The review workbook covers `demo_v2`, with three new questions for the pharmacist.

### Changed
- "Still likely" illnesses (PD-18) cover 90 % of the probability the illnesses hold together, without "out of scope" (`I9-Q2`). Before, one uncertain answer could make every illness "likely", with all its danger questions.
- When nothing was excluded, the result says "Sahti has no medicine to suggest here" instead of "no safe medicine for this profile", which wrongly blamed the profile.
- A question that only concerns the other sex is not asked (`I9-Q3`): a man is not asked about period pain.

### Safety (review of 2026-12-22, `test_safety_gaps.py`)
- **Ibuprofen was offered with high blood pressure and while breastfeeding** (US-07, FR-26, `I8-Q2`). Two DEMO rules, CR10 and CR11, now withhold it. A pharmacist must confirm them.
- **"A prescription may be needed" was almost never reached** (US-12, FR-43, FR-16, `I8-Q3`). The stop rule ended the consultation before the pattern's questions were asked. They are now asked first. In 4,000 simulated consultations the message appeared 425 times instead of 17, for 0.4 more questions on average (1.8 for a sore throat).
- **Common words for chest pain and trouble breathing raised no danger question** (FR-42, `I8-Q4`), such as « douleur à la poitrine ». Eleven phrases added to the DEMO list, French and Arabic.
- **An illness typed as free text did not withhold medicines** (FR-11, `I8-Q1`), although the profile screen said it did. It now does, like an unknown medicine or allergy.

### Added
- **Final-submission documentation:**
  - [user guide](user-guide.md) with 14 screenshots taken from the running app (`scripts/capture_user_guide.js`);
  - [developer guide](developer-guide.md): architecture, setup, style, tests, the CI steps, contributing;
  - ethics & AI reflection (draft for the author to rewrite); tools and prompt table in the AI usage log;
  - `docs/submission/`: rubric index, proposal with Kanban rationale and estimates (`proposal.pdf`, built by `scripts/build_proposal_pdf.py`), honesty-statement template, demo script and defense questions.
  The README gains a system diagram, a documentation map and demo credentials; it no longer says the repo is private.
- **UML sources and two new diagrams** (course checklist: images + source text): every diagram now has its Mermaid source in `docs/diagrams/src/`, rendered by `scripts/render_diagrams.sh`; index in `docs/diagrams/README.md`. New: the **use-case diagram** (`d0_use_cases`, RE §10) and the **deployment view** (`d10_deployment`, SDD §2.4). All PNGs were re-rendered from their sources, so image and text match.
- **Refactor & optimization report** ([docs/refactor-optimization-report.md](refactor-optimization-report.md)) with before/after metrics, and two benchmark scripts: `scripts/perf/bench_classifier.py` (question selection at demo and v1 size) and `scripts/perf/bench_api.py` (per-endpoint p50/p95 and peak memory over full consultations). CI runs the classifier benchmark and a 90 % coverage gate on the whole backend.
- **Stricter lint** ([ADR 0011](decisions/0011-stricter-lint-and-complexity-limit.md)): ruff now also checks B, C4, SIM, UP, PIE, RET and C901 (max 15); the 45 findings are fixed.
- **Text reader bake-off kit** (OQ-07, SRS §10.0, AI-12; `ml/text_reader/`, plan in the model-selection note §5). Nothing in the app changes:
  - 300 labelled descriptions (150 French, 150 MSA, 30 MSA with French words, 20 with typos), written as pairs of the same scenario, with a labelling guide. They are SYNTHETIC drafts that need a native-speaker review (DQ-03);
  - a split by pair (160 train, 40 validation, 100 test). The test set was frozen before any training, and its hash is checked by the tests;
  - precision and recall per question and per language, the FR–MSA gap, thresholds raised from 0.70 until validation precision reaches 0.90, and the decision rule;
  - the app's keyword reader as a baseline on the same test set: precision 0.953 French, 0.890 MSA (gap 6.3 points), recall 0.625;
  - `bakeoff.ipynb`, a self-contained notebook that fine-tunes mmBERT-base and XLM-R-base on a free Colab or Kaggle GPU and applies the decision rule;
  - **the bake-off result** (CPU run, mean of 3 seeds, frozen test set): mmBERT-base precision 0.922 French and 0.925 MSA (gap 0.33 points), recall 0.547; XLM-R-base 0.819 and 0.839, recall 0.507. By the rule, mmBERT-base is chosen; [ADR 0012](decisions/0012-text-reader-base-model.md) proposes it, for the owner to confirm. No reader meets the recall target of 0.70 yet;
  - `rethreshold.py` re-scores the saved probabilities with higher threshold floors (exploratory).
- **Exclusions per reason code** (§15.2): each item the rules withhold now carries an internal code for the metrics: the rule's own code (`CR1`, `RR1`…), `SAME_INGREDIENT` or `UNCODED_ITEM`. The result event lists the codes, and `scripts/metrics_report.py` counts them (`exclusionsPerReason`). The API reply is unchanged: it keeps the reason text only.
- **Logs and metrics** (SRS §15.1, §15.2, §15.8, NFR-OBS-01, NFR-OBS-02; [ADR 0010](decisions/0010-logs-and-metrics.md)):
  - every request and every consultation step now writes a structured event with its `traceId`: start, own words, confirm, answer, undo, acknowledge, the result, expiry, and the failure guidance (E-SYS-003);
  - an event holds only listed fields (codes, counts, hashes, versions): never a user id or its hash, an email, a name, an answer or free text; a request replayed from its Idempotency-Key writes none;
  - `SAHTI_LOG_FORMAT=json` writes one JSON object per line, and is the default in a public deployment;
  - `scripts/metrics_report.py` counts the §15.2 metrics from such a log: results shown under a danger notice per level (R-17), results with the screening set incomplete (must stay 0), result types, questions and stop reasons, undo, own words, danger words, danger signs, languages, login failures, 429s, latency. It exits with code 1 when an "any occurrence" alert of §15.8 is present.
- **Security, adversarial and reliability tests** (SRS §16): `test_security_suite.py`.
  - TC-SEC-01: passwords of 8 to 128 characters, a salt of their own, never returned.
  - TC-SEC-02: HSTS from a public deployment.
  - TC-SEC-03: no health data, names or free text readable in a raw copy of the database.
  - TC-SEC-04: every endpoint that takes a profile or consultation id answers 404 to another user and changes nothing. The list of endpoints comes from the API contract, so a new one is checked without anyone adding it.
  - TC-SEC-05: values seeded into a whole session never reach the logs.
  - TC-SEC-06: a whole session opens no outside connection.
  - TC-ADV-01 – 03 and 06: a danger answer taken back stays on the result; skipped or out-of-order calls are refused and change nothing; forged ids are never found and never break the server; names, phone numbers and emails are removed before the text reader.
  - TC-REL-01: a storage failure in the middle of a step leaves nothing of it, and the same request sent again is applied once.
  - TC-REL-02: a server killed mid-consultation loses nothing, and the consultation resumes after the restart.
- **HSTS** (SEC-06, NFR-07): in a public deployment every reply carries `Strict-Transport-Security: max-age=31536000; includeSubDomains`. Ending TLS and refusing plain HTTP is the host's job; whether the app should also refuse HTTP is an open question.
- **Safety suite at its SRS minimums** (§16.2): `test_safety_fixed_groups.py` adds the groups that do not grow with the clinical data, and CI runs it with the other safety tests. A fixed stub stands in for the model, as §16.2 asks, while the screening gate, stop rule and still-likely set run as in production.
  - TC-SAFE-AGE (4): 1 y 11 m is referred with no question; exactly 2 y starts; an unsure weight counts 3 kg less at 17 y and not at 18 y.
  - TC-SAFE-OOS (10): an out-of-scope classification gives no medicine and no remedy, whatever the symptoms, the profile, the own words or a danger notice.
  - TC-SAFE-UNCERTAIN (8): the threshold is 60 % (59 / 60 / 61). Sets of 2 and 3 illnesses get only what they all share, still checked against the profile; a child gets the band of its weight.
  - TC-SAFE-FAIL (5 + 2): a failure in the model, the rules engine, the danger check (after an answer, in the own-words scan, during a danger confirmation) or the clinical data ends with the failure guidance; so does a result that cannot be assembled (API-19), which keeps its danger notice.
  - TC-SAFE-UNCODED (3) and the two extra TC-SAFE-SCREEN cases: a model sure of itself right after the own words still waits for screening, and a danger answer to screening shows the notice before the result.
- **TC-SAFE-DUP at activation** (FR-39, §16.2: 1 per medicine): the suite generated from each clinical data version now checks, for every medicine a result can show, that it is withheld, with a reason, from a patient already taking one of its active ingredients. Where no listed medication shares the ingredient, the case uses a test-only one, so the check is proved before a reviewer adds such a medication. A medicine with no active ingredient listed is a coverage gap, so activation is refused. The demo bundle now has 238 cases (DUP: 6).
- **Browser test** `own-words.spec.js`: a result returned for the own-words text opens the result screen.
- **Browser tests in CI** ([ADR 0009](decisions/0009-browser-tests-and-lint.md)): `e2e/` drives the web client in Chromium against a live server on a throwaway database, and CI runs it in a `browser` job of its own. Breaking the key, the gate or the logout call in the client on purpose made the tests fail. Its 9 tests cover:
  - the `Idempotency-Key` on answers, confirmations and undo, a lost reply sent again with the same key, and the requests that are never retried;
  - the profile form's bodies;
  - the disclaimer gate (deep link, logout, login, Arabic, sign-up);
  - token renewal and logout.
- **Lint** ([ADR 0009](decisions/0009-browser-tests-and-lint.md)): `ruff check .` runs in CI, with the rules named in `ruff.toml` (pyflakes and the pycodestyle errors that are not about layout). Two unused imports were removed.
- **API contract** (SRS NFR-19a, §9; [ADR 0008](decisions/0008-openapi-contract.md)): `docs/api/openapi.json` (OpenAPI 3.1) describes every endpoint, request and reply. `python scripts/export_openapi.py` generates it from the code.
  - Each endpoint names its reply model (`app/responses.py`). The models are documentation only, so no reply is filtered or changed.
  - Every error is the `default` reply, with the §9.1 body.
  - The Idempotency-Key header (required on API-18, optional on API-28 and API-29) and the bundle upload of API-22 are described.
  - `test_openapi_contract.py` fails when the committed file differs from the code, and names the command that refreshes it.
  - The same test runs one scenario through every endpoint. It checks each reply against its model in strict mode: no extra field, no wrong type, ISO 8601 dates, and times with their UTC offset. Every documented field must be seen with a value.
- **Audit events** (SRS SEC-14, §8.1, FR-04; [ADR 0007](decisions/0007-audit-events-and-disclaimer-versions.md)):
  - recorded with actorType USER and an actorHash: consent granted (at sign-up and on API-07), disclaimer acknowledgement (at sign-up and on API-08), consent withdrawal and account deletion (API-09). The actorHash is an HMAC of the account id with the account's own audit key, which is deleted with the account;
  - every danger notice is recorded by the system with its sign codes, its level and the data version only. It holds no answers, and nothing that points to a person or a consultation. It is written once, by the step that raises the sign, and never for a reply replayed through an Idempotency-Key;
  - each event is written in the same transaction as the change it records. If it cannot be written, the change is rolled back.
- **Disclaimer acknowledgement, API-08** (FR-05, AC-04):
  - `POST /api/v1/me/disclaimer-ack {"version"}` → 201 `{"ackId"}`. A version other than the current one → 400 E-VAL-002;
  - the account stores the version it acknowledged. A new version blocks the app with E-CONS-002 until it is acknowledged;
  - the web client then shows the disclaimer with "J'ai compris", in French or Arabic, before any other screen.
- **Request contract** (SRS SEC-08, §9.1, §9.3, TC-SEC-09; [ADR 0006](decisions/0006-api-hardening.md) §9): every JSON body is checked against its schema (`app/schemas.py`) before the endpoint runs. These are refused with 400 E-VAL-001 and a `details` list `[{"field", "issue"}]` that names each field without echoing its value:
  - unknown fields, including inside lists;
  - wrong JSON types: `"62"` is not a number and `"true"` is not a boolean;
  - NaN and Infinity;
  - text that is not valid Unicode;
  - a body that is not a JSON object.

  These keep their own codes: a missing or unsupported `language` (E-VAL-003), the adult box (E-AUTH-005), the disclaimer version (E-CONS-002) and ranges (E-VAL-002). The body is checked after the §9.1 gates (signed in, role, disclaimer, consent), so a refused request reveals nothing.
- **Idempotency-Key** (API-18 required; API-28 and API-29 accepted; FR-23, §14.3): a request sent again with the same key gets the reply stored the first time instead of being applied twice, even if the consultation has finished in between. Two copies in flight at once are applied once. A key reused for a different request → 400 E-VAL-001. Keys are UUIDs, unique per consultation. A key is kept 24 hours; older keys are deleted at the next keyed write. The stored reply is encrypted like the consultation and is deleted with its profile or the account.
- **Web client retries** (§14.3):
  - every answer, undo and confirmation carries a key, and the same request sent again carries the same key;
  - GET requests and keyed requests are retried up to 3 times, after 1, 2 and 4 seconds, when the network fails or the server answers with a 5xx; other requests are never repeated;
  - when the connection is lost, the E-NET-001 message is shown instead of the browser's error.
- **Substance use** (FR-44): `["NONE"]` or `["PREFER_NOT_TO_SAY"]` is stored encrypted with the profile and returned by API-13; `null` when not answered. Substance codes wait for the list (OQ-17), and the rules engine does not use the answer yet.
- **Sign-in tokens with refresh** (SRS SEC-01, API-02, API-03): login and sign-up return a 15-minute access token (JWT, HS256, signed with `SAHTI_JWT_SECRET`) and a 30-day refresh token, stored only as a hash. `POST /api/v1/auth/refresh` returns a new pair and uses up the old refresh token. If a used refresh token comes back, the whole sign-in is revoked. Logout and account deletion end the sign-in at once; logout also accepts the refresh token alone. The web client refreshes on its own, and the admin tool's token now lasts 15 minutes.
- **Brute-force lockout** (SEC-02, TC-SEC-07): after 5 failed logins for an email within 15 minutes, logins for that email wait 15 minutes (429 E-SYS-002 with `Retry-After`). Unknown emails are treated the same way, and a login takes as long whether the account exists or not.
- **Rate limits** (§9.1 [Proposed], SEC-12): 60 requests per minute per user; 10 per minute per IP address on register, login and refresh; 10 consultation starts per hour per user. Over a limit → 429 E-SYS-002 with `Retry-After`. The counters live in the database, so every server process shares them. The limits can be changed with `SAHTI_USER_REQUESTS_PER_MINUTE`, `SAHTI_AUTH_REQUESTS_PER_MINUTE` and `SAHTI_CONSULTATIONS_PER_HOUR`.
- **Request size limit** (SEC-09, TC-SEC-09): request bodies over 1 MB are refused with 400 E-VAL-001, and imports over 10 MB with E-DATA-001 (down from 16 MB). Chunked bodies are refused. No CORS header is sent (tested).
- **Security log** (SEC-13): the `sahti.security` logger records register, login success, failure and lockout, token refresh and reuse, logout, consent, account deletion, clinical import and activation, and every 401/403/429. Each line carries hashed ids only.

- **Clinical data import and activation for the administrator** (SRS API-22 – API-25, FR-39, FR-40, NFR-15, AC-18; [ADR 0005](decisions/0005-clinical-data-import-and-activation.md)):
  - `POST /api/v1/admin/clinical-data/imports` takes a bundle (one file per CSV plus the manifest) and stores it as a new version. The version is VALID, or INVALID with every error listed by file, row and column;
  - `GET …/imports/{importId}` gives that report and what changed per file compared with the active version;
  - `POST …/imports/{importId}/activate` runs the FR-39 gate in order: in a public deployment, anything not VALIDATED is refused; then safety-case coverage, model compatibility, and the safety suite at 100 %. Any failure → 409 E-DATA-003 naming the failed check, and nothing changes. Otherwise the switch and its audit event are committed together. New consultations use the new version; consultations in progress keep theirs;
  - `GET /api/v1/admin/audit-log?from=&to=&action=&page=` lists the audit events, which hold no personal data;
  - the safety suite run at activation is generated from the version itself: 232 cases on the demo bundle, covering danger signs, danger words, screening questions, dose bands, contraindication and remedy rules, and prescription patterns. An item with no cases blocks activation;
  - every server process follows the version the database marks ACTIVE. Imports are limited to 5 per hour per admin, counted from the audit log; over the limit → 429 E-SYS-002 with `Retry-After`. Uploads must declare their size;
  - a command-line tool replaces the admin screen (I5-Q7): `python -m app.admin_cli promote | login | import | report | activate | audit`.
- **Roles** (SEC-03): accounts are USER or ADMIN. Admin endpoints refuse USER tokens, and patient endpoints refuse ADMIN tokens (403 E-AUTH-002, TC-SEC-08). ADMIN is granted only by direct provisioning (`admin_cli promote`), never through the API.
- New dependency `python-multipart`, which FastAPI needs to read the upload.
- **Clinical review pack for the pharmacist** (`docs/clinical-review/`, OQ-01, NFR-23):
  - `Sahti_note_pharmacien.pdf`, a 4-page briefing in French with screenshots of the real app;
  - `Sahti_revue_donnees_cliniques.xlsx`, generated from the bundle by `scripts/build_review_pack.py`. Every row is in plain words, with decision, correction and source cells for the reviewer, a check for age × weight dose-band gaps, a contraindication matrix, the open questions and a sheet for each of the 15 illnesses without data;
  - `requirements-dev.txt` (openpyxl, coverage) and `scripts/print_review_note.js`.
- The generator found dose-band gaps in `demo_v1` for the reviewer to decide on. Example: no paracetamol for 12–17-year-olds under 40 kg.
- **Data-driven safety cases** (`test_safety_per_item.py`, SRS §16.2), generated from the bundle so they grow with the data:
  - every contraindication rule × every medicine it names × every illness that offers it, with a control case without the trigger;
  - every remedy rule at its age edge;
  - every dose band at its four corners and just outside each edge;
  - every rule target type the engine supports, including those not used in the demo data yet (breastfeeding, smoking).
- **`X-Trace-Id` on every response** (SRS §9.1, NFR-OBS-01). The same id is in the error body and the request log line; it used to be a new random id in the error body only.

### Fixed
- Browser test of the profile form: it now waits for the home screen after each save. On a slow machine it typed into the previous form and failed.
- **Error messages showed English in a French or Arabic app** (US-10, §14.2). After a refused field, the web client added the server's technical detail in brackets, for example « Vérifiez ce champ. (weightKg: Input should be a valid number) ». It now names the field in the user's language: « Vérifiez ce champ. (Poids (kg)) », or in Arabic « يرجى التحقق من هذا الحقل. (الوزن (كغ)) ». A field the user does not fill in is left out.
- **The README folder tree** was out of date, and `scripts/update-structure.sh` would have added ignored local files (`.coverage`, caches, `node_modules`, a local database). The script now lists the files git tracks, and the tree is current.
- **Own-words reader: wrong yes/no proposals around negations** (FR-41, AI-CAP-00; `backend/app/engine/reader.py`). Every proposal is confirmed by the user, so when the reader is unsure it now proposes nothing instead of the opposite answer.
  - « ليست » and « لست » are negations, like « ليس »: « ليست لدي حمى » now gives fever NO (it gave YES).
  - A negation *after* the keyword (« avaler ne me fait pas mal », « البلع لا يؤلمني », « j'avale sans problème ») gives no proposal; it gave YES. It is not turned into NO, because what is negated is not always the symptom (« une toux qui ne passe pas »).
  - "Can't stop" means yes: « je n'arrête pas d'éternuer », « لا أتوقف عن العطس », « la diarrhée ne s'arrête pas », « الإسهال لا يتوقف » give YES (the first two gave NO).
  - "Can hardly / can no longer": « لا أكاد أستطيع البلع », « je n'arrive presque plus à avaler », « je ne peux pas avaler » give no proposal (they gave NO). Being unable to swallow does not say whether swallowing hurts.
  - « لكن » ("but") ends a clause, like « mais », so « ليس لدي حمى لكن حلقي يؤلمني » no longer gives sore throat NO.
  - On the 300 bake-off descriptions (`ml/text_reader`): 29 → 6 wrong proposals; one correct proposal is lost (a headache followed by an unrelated « لم » with no punctuation). Keyword reader on the frozen test set: precision FR 0.953 → 0.976, MSA 0.890 → 0.975, recall 0.625 → 0.653.
- **A danger sign could be stored without its notice** (FR-18, TC-SAFE-FAIL). If the danger check found a sign but could not compute its level, the failure guidance was saved with the sign and no level, so no notice and no 190/198 were shown. The codes and the level are now stored together. A sign found whose level cannot be computed is kept as EMERGENCY, the most protective notice.
- **Writing a log event could fail a step that was already saved** (NFR-OBS-01). The step then answered 500, and own words or an acknowledgement could not be sent again. An error while writing an event is now logged (type and place only) and the reply goes out.
- **Metrics:** a failed danger check was counted as a denied danger word. In an UNCERTAIN result, a prescription message was counted under the most likely illness instead of the illness whose pattern matched.
- **HSTS was missing on the last-resort error reply** of a public deployment, which is sent outside the request middleware (SEC-06).
- **Tests on Windows:** one test put a temporary path into Python code, where `C:\Users\…` reads as an escape; the settings now go in the environment. The kill-and-restart test (TC-REL-02) tries another port when its port is taken meanwhile. The browser tests accept a Python path with spaces (`SAHTI_E2E_PYTHON`).
- **A result that could not be assembled logged the exception's message** (NFR-09), which can hold a value from the request. Its log line now holds the error type and where it was raised, as for other unexpected errors.
- **A failure of the danger check could end in an error instead of the failure guidance** (NFR-17, TC-SAFE-FAIL). If the danger-sign check failed after an answer, during a danger confirmation, or while scanning the own-words text, the request ended in 500 E-SYS-001. The consultation now ends with the REFERRAL_FAILURE guidance ("consult a pharmacist or a doctor"), with no medicine and no further question; the signs found before stay on the notice. The model, the rules engine and the result were already protected this way.
- **The web client crashed when the reply to the own-words text was already a result**, which happens when a part of the service fails at that moment. It now opens the result screen.
- **An unexpected error broke the log rule** (NFR-09, §14.4). Its log line held the raw path, with a consultation, profile or import id in clear, and its traceback ended with the exception's message, which can hold a value from the request. uvicorn logged that traceback a second time. The error is now caught in the app and logged once: E-SYS-001, the path with ids hashed, the error type, the app code it went through (file, line and function) and the trace id, never the message. The usual request line follows, with status 500 and the latency. The reply is unchanged (500 E-SYS-001).
- **The OpenAPI document did not describe the API** (NFR-19a). It described no reply body (only `/health` had a schema, an object with any fields), and 25 of the 29 operations listed a 422 reply that the API never sends: an invalid request gets 400 with the §9.1 body. `DELETE /api/v1/me` was listed as 200 instead of 204, and the Idempotency-Key header and the upload body were missing.
- **uvicorn's access log broke the log rule** (NFR-09, §14.4): each request line held the client's IP address and the raw ids in the path, such as a consultation id. That log is now off whatever way uvicorn is started (checked with plain, `--reload`, `--workers` and `--factory` runs). The app's own request log replaces it: method, path with ids hashed, status, time and trace id.
- A lone surrogate (`\ud800`) in a profile's free text crashed the save with 500, because it cannot be encrypted. It is now refused by the schema.
- NaN, Infinity or an integer too large for a float passed the answer type check; they are now refused (400 E-VAL-001).
- A body the JSON reader gives up on (an integer of more than 4,300 digits) got FastAPI's own `{"detail"}` reply; it now gets the §9.1 error body.
- **CI could never fail on a failing test.** The step was `pytest || echo …`, so a red test still gave a green build. CI now runs:
  - the safety suite as its own step;
  - all tests with branch coverage;
  - a gate of at least 95 % branch coverage on the rules engine and the danger checker (NFR-16a). Today: 98 % and 100 %.
- **Clinical data rules that could never fire were accepted at import.** The loader now refuses them (E-DATA-001, §8.7 rules 2, 6, 7) instead of loading a rule that silently never blocks:
  - a contraindication or remedy rule with an unknown or unsupported target type (for example a typo such as `PREGANT`, or `MEDICINE`/`SUBSTANCE`, whose meaning the SRS has not fixed yet);
  - a rule whose subject, condition, allergy group or medicine class does not exist in the bundle;
  - a danger sign with an unknown level or operator, an invalid answer value, or `GT` on a yes/no question;
  - a prescription pattern naming an unknown illness or question;
  - a rule, remedy or danger sign without a `source`. `danger_signs.csv` gained a `source` column.
- 5 of the 9 demo contraindication rules (the chronic-condition rules CR3, CR4, CR6, CR7 and CR9) had no test. They are now covered by the generated cases.

### Changed
- **Question selection is 2× faster at v1 size** (FR-16): likelihood logarithms are computed once per clinical snapshot and the current posterior once per step. Results are bit-for-bit identical (`test_classifier_speedup.py`).
- **Refactored without behaviour change:** `observability.summarize` (complexity 60 → max 9 per function), `profiles.validate` (31 → 9), `clinical.load_files` (34 → ordered per-file stages), `rules.recommend` (33 → 10). Each was compared with the old code on thousands of random inputs (report §2).
- `events_safely` takes the event function and its arguments instead of a lambda, so a retry loop can never write another attempt's values (bugbear B023).
- `GET /me` reports the version acknowledged in `disclaimerVersionAcknowledged`. It used to report the current version whenever any acknowledgement existed. Existing accounts get `d-1`, the only version there has been, at start-up.
- API-07's `consentId` is the id under which the consent is audited. It used to be a random id stored nowhere.
- Sign-up writes the account, its audit events and its first sign-in in one transaction.
- `DELETE_ACCOUNT` audit events now carry the account's actorHash, like the other account events. The key is deleted in the same transaction, so the hash cannot be linked to anyone.
- `POST /consultations/{id}/answers` needs an `Idempotency-Key` header (API-18); without one → 400 E-VAL-001.
- `POST /auth/register` needs every field of API-01, `consent` included. A missing field → 400 E-VAL-001, or E-VAL-003 for `language`.
- `POST /auth/refresh` with no token, or a token that is not a string → 400 E-VAL-001 (was 401). An unknown token is still 401 E-AUTH-001.
- The weight re-confirmed before a consultation (SCR-15) gets the profile's range check (E-VAL-002), because it chooses the dose band.
- API-28: every item sent, confirmed or rejected, must come from the conversion result, and only once (E-VAL-001). Before, only confirmed items were checked.
- API-14: the relation cannot be changed (400 E-VAL-001 on `relation`) and may be left out.
- API-10 `kind` must be ALLERGY, CONDITION or MEDICATION, and `q` has at most 100 characters. Pages of API-21 and API-25 start at 1. API-25 `action` has at most 40 characters.
- A public deployment refuses to start with the demo or placeholder `SAHTI_JWT_SECRET` or `SAHTI_FIELD_ENCRYPTION_KEY` (SEC-07).
- The old 12-hour session tokens (the `sessions` table) are removed, so everyone signs in again once.
- **The clinical data loader reports every problem**, each with its file, row and column, instead of stopping at the first one. It now also refuses spreadsheet-formula cells (TC-ADV-04), files that are not UTF-8, missing or unexpected files or columns, rows with the wrong number of values, duplicate codes, and missing or out-of-range settings. Bundles load from file contents, so a version stored in the database works like the shipped folder. The text reader takes its keywords from the loaded version instead of reading the folder.
- Existing databases get the new `users.role` and audit columns automatically at start-up.
- **Account deletion is `DELETE /api/v1/me`** with `{"password"}`, as in SRS API-09. The MVP's `POST /me/delete` is removed and the web client uses the new call. Tests cover AC-03: no user, profile, consultation or session row is left.

### Fixed
- **Run port:** the documented run command now passes `--port 8001` and every local URL points to `http://127.0.0.1:8001/`. Port 8000 is often already taken on Windows, which stopped the README steps with `[Errno 10048]`.
- **Layout shift on slow first loads:** the display font (Archivo) now uses `font-display: optional`. The hero no longer reflows when it arrives late: CLS was 0.116 and is now 0.012, measured on mobile with Lighthouse DevTools throttling.

### Added
- `scripts/perf/leak_check.js`, a Playwright check that navigates between screens 10 times. With it, DOM nodes, listeners, GSAP tweens and ScrollTriggers stay flat.

### Changed
- **Hero visible without JavaScript:** the French landing hero is pre-rendered in `index.html` and adopted by the app.
  - Critical first-viewport CSS is inlined, generated by `scripts/critical_css.py` and checked by a test; the full stylesheet loads without blocking.
  - The hero entrance is CSS-only, using transforms with `fill-mode: both`, so the first paint is already opaque.
  - GSAP takes over the 3D box only after that entrance ends.
- **Fonts:** Archivo is cut to a 42 KB display instance (it was 90 KB). A 9 KB Arabic subset covers the Arabic words in the French first viewport, so the full Arabic fonts are not requested before first paint.
- **Language switch:** instant, with at most a 150 ms crossfade; it no longer replays the page entrance.
- **Back/forward:** the scroll position is saved continuously, so it is restored reliably.
- **Frame meter** (`/?fps=1`): now shows, for the hero and the notice sections, the longest frame and the number of dropped frames.

### Added
- **Optional production build** (`python scripts/build_web.py` → `backend/web/dist/`), using esbuild: minified, hashed file names, cached for a year.
  - It is served only with `SAHTI_WEB_DIST=1`.
  - The server falls back to the un-built source if `dist/` is missing or older than the source.

### Removed
- SplitText (no longer used) and the full Archivo variable font.

### Added
- **Screen transitions** (`render()`):
  - **Ghost copy:** a copy of the old screen is drawn in a `#transition-layer` portal above `<main>`.
  - **GSAP Flip shared elements:** the profile card name becomes the history heading, and the history row becomes the result headline.
  - **Other screens:** a desktop wipe of 520 ms, a short mobile fade of 220 ms, and a forward slide between consultation steps.
  - **No transition** on the first load, on browser back/forward (the scroll position is restored), or with reduced motion (instant swap).
- **Hash routes** (`#/`, `#/history/<id>`, `#/result/<id>`, `#/consult/<id>`, `#/profile/…`, `#/settings`): deep links and hard refresh now work.
- **Custom cursor** (fine pointers only; the native cursor stays over text fields).
- **Magnetic primary buttons** (16 px maximum), off on touch and with reduced motion.
- **Consistent states:** every control has hover, focus-visible, active and disabled states.
- **Dev-only frame meter** at `/?fps=1`.

### Changed
- **Server:** gzip for text responses; long-lived cache headers for the versioned `vendor/` and `fonts/` files, and revalidation for app code.
- **Page head:** a meta description and a favicon.
- **Loading:** the two critical fonts are preloaded; Lenis CSS is inlined; `app.js` now loads before the animation libraries.
- **Hero text** is never hidden by its entrance animation.
- **Readability and contrast:** the mono labels are at least 12 px, and the green side of the box uses `#007A3C` for AA contrast.

### Removed
- Unused CSS (`.welcome`, `.promise`, `.stack`) and unused strings.

### Changed
- **New art direction, "La boîte et la notice"** (`design-system/MASTER.md`):
  - cool leaflet paper; the pharmacy-cross green as the only meaningful accent; a night-green chapter and a signal-red chapter;
  - Archivo (condensed variable) for display, IBM Plex Sans Arabic for text, IBM Plex Mono for metadata;
  - sharp edges, hairline rules, 4 % paper grain.
- **Landing rebuilt around the signature moment:** a CSS-3D medicine box opens and its notice unfolds panel by panel, pinned and scrubbed with GSAP and Lenis. It unpins below 768 px and is static with reduced motion.
- **App screens restyled** onto the same tokens. Behaviour and API are unchanged.

### Removed
- three.js and the floating-pill hero. The 3D is now DOM/CSS 3D with no WebGL, per the effects budget.

### Added
- **Landing page** for logged-out visitors, before sign-up or login:
  - **3D hero:** floating capsules and tablets that follow the pointer and spread out on scroll (three.js r180).
  - **Pinned "three steps" story:** a phone mock-up types a Tunisian sentence, answers a question, then shows a result (GSAP ScrollTrigger).
  - **Dose-label showcase:** the day strip lights up slot by slot.
  - **Safety section:** an example of the danger notice with the 190 and 198 numbers.
  - **Join section:** the sign-up or login form.
  - **Behaviour:** smooth scrolling (Lenis) on this page only, and language buttons in the top bar.
  - **Fallbacks:** reduced motion gives a still 3D frame and no scroll effects; without WebGL the hero is a plain gradient.
- Vendored (served locally, so the demo works offline): three.js 0.180.0 (MIT), Lenis 1.3.27 (MIT), and GSAP ScrollTrigger and SplitText 3.15.0 (GreenSock standard no-charge license).

### Changed
- **Web client redesign.** New visual system: Sidi Bou Said blue on whitewash; green only for remedies and safe medicines; red only for danger. One typeface for French and Arabic (IBM Plex Sans Arabic).
  - Welcome screen with sign-up side by side.
  - People cards on the home screen.
  - Large answer buttons with a progress bar.
  - A result headline with a confidence bar.
  - Each medicine is shown as a **dose label** with a morning/midday/evening/night strip.
  - Inline SVG icons instead of emoji.
  - Buttons show progress while a request runs.
  - One short animation on the result (GSAP), skipped when the user asks for reduced motion.
- Fonts and GSAP are served from `backend/web/` (no internet needed for the demo): IBM Plex Sans Arabic under the SIL Open Font License (`fonts/OFL-LICENSE.txt`), GSAP 3.15.0 under GreenSock's standard no-charge license.

### Changed
- README run steps: a separate Windows block that calls `.venv\Scripts\python` directly, so the steps work in PowerShell and in cmd without activating the virtual environment; `.env` and the git-hook setup moved to an optional section.

## [0.1.0] — 2026-11-03 — MVP for the course demo

### Added
- **Web client** (`backend/web/`), served at `http://127.0.0.1:8000/`, in French and Arabic (RTL). Screens: sign-up with the language choice at the bottom, login, home, profile editor, "Before we start", own words, confirmation of converted answers, questions with undo, danger notice, result, history and settings ([ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md)).
- **API** (SRS §9): auth (register, login, logout), `/me` (language, consent, delete account), reference terms, profiles (CRUD, encrypted), consultations (start, own words, confirmations, answers, undo, result, acknowledgement) and history. Errors use the SRS §14 format and codes.
- **Consultation engine:**
  - general screening first, then the screening of each still-likely illness before any result (FR-47);
  - danger signs give a persistent notice and the consultation continues (FR-17, FR-18, `I7-Q4`); danger words are confirmed before any conversion (FR-42);
  - converted answers are used only after confirmation (FR-41);
  - referrals for under 2 years, out of scope, age limits and component failure (FR-14, FR-46, NFR-17).
- **Stand-in AI** with the planned interfaces: a naive Bayes classifier with expected-information-gain question choice and leave-one-out reasons, and a keyword text reader with French/Arabic negation and a number reader.
- **Rules engine:**
  - contraindications, duplicate active ingredients and exact dose bands, with the lower band for an uncertain child weight (`I7-Q1`);
  - an uncoded medication or allergy blocks all medicines (`I6-Q2`);
  - remedies first, with their own rules (FR-45);
  - prescription-need patterns (FR-43); follow-up advice.
- **DRAFT demo clinical data** (`backend/clinical_data/demo_v1`, 5 illnesses), validated at start-up (§8.7) and refused when `SAHTI_PUBLIC_DEPLOYMENT=true`.
- **Security:** scrypt password hashing, hashed session tokens, AES-256-GCM for health data, and logs without personal data.
- **Tests:** a safety suite (`test_safety_engine.py`), bundle validation tests and end-to-end API tests (67 tests).
- **Docs:** [backlog with MVP status](backlog.md), [AI usage log](ai-usage-log.md), [course assignments](assignments/) (including Lab 4), ADR 0004, and README "What the MVP covers" and "Try it".

### Changed
- `requirements.txt`: added `cryptography`.
- `GET /api/v1/health` now reports the active data version, its review status and the model version.

### Added
- Project scaffold from the CS 488 starter template (Lab 6).
- `AI_CONTEXT.md` filled in for Sahti, with the safety rules every AI assistant must follow.
- Backend skeleton: FastAPI app with `GET /api/v1/health` (SRS API-26), settings from environment variables, 4 tests.
- Architecture summary with diagrams; ADR 0002 (Python + FastAPI, Flutter) and ADR 0003 (design-phase decisions); full requirements and design documents in `docs/reference/`.
