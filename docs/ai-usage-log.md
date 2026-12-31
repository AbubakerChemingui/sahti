# AI usage log

Sahti is built AI-first: an AI assistant (Claude) did most of the drafting and the coding. The product owner, Abubaker, made or accepted every product, scope and safety decision, and tried the app himself. This log says what the AI did in each phase, what the human decided, and where the detailed records are.

| Phase | What the AI did | What the human did | Detailed record |
|---|---|---|---|
| Requirements (Lab 3) | Acted as business analyst: asked questions in rounds and drafted the RE and SRS documents. Also found conflicts and turned vague statements into measurable requirements | Answered every question; decided the scope, the users, the outputs and the safety rules | [Interview log](reference/interview-log.md): every decision has an ID (`I1-Q1` … `I7-Q7`) that the requirements cite |
| Design (Labs 4–5) | Drafted the SDD, the 32 ADRs and the UML diagrams (components, domain, sequences, ER, screens) | Chose between the alternatives in each round | [SDD](reference/SDD.md), [decisions](reference/decisions-and-quality-scenarios.md), [diagrams](diagrams/) |
| Independent evaluation | A separate AI review (EV1) checked the design against the requirements and found contradictions and safety gaps; all were fixed | Approved the 10 resulting proposals (`I6-Q1` – `I6-Q10`) | SDD review log; interview log round 6 |
| Owner review | Ran a walk-through prompt that explained each finding in plain words | Changed several decisions himself in round 7. Example: a danger sign now gives a persistent notice and the consultation **continues** (`I7-Q4`). He made this choice against the analyst's advice; it is recorded with its risk | Interview log round 7; design ADR-31 |
| AI-first coding exercises (Lab 4) | Generated the code, the tests and the refactoring steps from logged prompts. At the owner's request it also wrote the "own words" parts, which are marked ✍️ | Asked for each exercise, chose the functions and approved the prompts | [Lab 4 folder](assignments/lab4-ai-first-coding/) and its [prompt log](assignments/lab4-ai-first-coding/prompt_log.md) |
| Repository setup (Lab 6) | Filled `AI_CONTEXT.md`, `CLAUDE.md`, CI and the ADRs, and opened the first PRs | Created the GitHub repo, granted access, and checked the merged PR and the green CI | [Setup report](setup-report.md) |
| MVP (Phase 1) | Wrote the backend, the web client, the DRAFT demo data and the tests, following `AI_CONTEXT.md` and the SRS. It ran the tests and a browser run-through before claiming anything worked | Chose a web client for the MVP, the 5 demo illnesses and the DRAFT labelling | [ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md), [backlog](backlog.md), PR history |
| Final submission (Dec 2026) | From the course grading spec, audited the repo against the rubric. Drew the use-case and deployment diagrams and extracted every diagram source. Refactored the five most complex functions with equivalence proofs, made question selection 2× faster, tightened lint and wrote the report. Drafted the user guide (with screenshots it took), the developer guide, this log's prompt table, the ethics reflection draft, the proposal and the slides | Asked for a complete final submission; chose PRs as the delivery, Claude Slides, and "AI drafts, I edit and sign" for the personal documents. Tried the app himself and reported what was wrong. Decided which signs end a consultation, the 20 illnesses, and the time between two doses, and asked for the merges into `main`. He read and approved the ethics reflection, wrote its section 4, checked the estimates of the proposal, and signs the honesty statement | PRs #18 – #74, [refactor report](refactor-optimization-report.md), [interview log](reference/interview-log.md) rounds 8 to 11 |

## Tools used

| Tool | Kind | Used for |
|---|---|---|
| **Claude** (Anthropic), in chat and as a coding agent with repository access | Generative AI | Requirements interviews, design documents, diagrams, code, tests, refactors, documentation drafts (every phase above) |
| GitHub Actions | CI, not AI | Lint, tests, coverage gates, browser tests on every PR |
| ruff, radon, coverage.py, cProfile | Analysis, not AI | Lint, complexity and coverage numbers, profiling (the report's measurements) |
| PlantUML, Playwright | Rendering, not AI | Diagram PNGs from their source; user-guide screenshots from the running app |

`AI_CONTEXT.md` also configures GitHub Copilot and Cursor (`.github/copilot-instructions.md`, `.cursor/rules/`), so the same rules apply if they are used. The work logged here was done with Claude.

## Prompt log

Earlier phases keep their prompts where they happened:
- the requirements interview, question by question, with every answer ID: [interview log](reference/interview-log.md);
- every Lab 4 prompt, verbatim, with the AI's answer and what was checked: [Lab 4 prompt log](assignments/lab4-ai-first-coding/prompt_log.md);
- what the AI did in each pull request: its "AI assistance used" section.

The final-submission prompts are below. **Flag:** 🤖 = AI output used as it is, with no rewrite by the author; ✏️ = AI output that the author must edit; ✅ = checked by a tool or a test, numbers reproduced.

| # | Prompt (verbatim, from Abubaker) | What the AI did | Output and flag |
|---|---|---|---|
| F1 | *(attached the course grading spec, no text)* | Read the spec and the project memory, mapped each rubric line to what the repo already had, and listed the gaps | Gap list in chat 🤖 |
| F2 | "i want this project which is weghing 70 of my final to get 100 percent a flawless complete job" | Cloned the repo; ran the tests (392 pass), coverage (94 %) and lint (clean); audited the docs against the submission checklist; asked 4 questions (deadline, delivery, slides format, personal documents) | Audit 🤖 |
| F3 | *(answers: "Branch + PRs", "Claude Slides", "I draft, you edit + sign")* | Use-case and deployment diagrams; Mermaid sources for all 11 diagrams; render script | PR #18 🤖 ✅ (rendered and checked by eye) |
| F4 | *(same request)* | Profiled and measured; 5 refactors, each compared with the old code on 300 – 20 000 random inputs; classifier speed-up; stricter lint; benchmarks; report | PR #19 🤖 ✅ (397 tests, equivalence harnesses, benchmarks) |
| F5 | *(same request)* | User guide with 14 screenshots taken from the running app; developer guide; README documentation map; this table | PR #20 🤖 ✅ (screenshots from a real run) |
| F6 | *(same request)* | Ethics & AI reflection, written as a draft from the project's records | `docs/ethics-ai-reflection.md` ✏️ (read and approved by the author; section 4 in his own words) |
| F7 | *(same request)* | Proposal (user stories, acceptance criteria, Kanban rationale) and its PDF; honesty-statement template; submission index | `docs/submission/` ✏️ (proposal §6 and §7 checked by the author; he signs the statement) |
| F8 | *(same request)* | Final presentation slides from the repo's facts and screenshots | Claude Slides deck ✏️ (author rehearses and adjusts) |
| F9 | "no its the written final exam and i want to enhance the slides it looks ai slooped" | Rebuilt the slides in the app's own visual identity | Claude Slides deck ✏️ |
| F10 | "i dont lnow lets focus on the app wahts remaining now is it complete ?make a full review on what remaining,what needs to be verified,and what are the inconsistencies and and features that can be added" | Reviewed the code, the spec, the unmerged branches and the running app | Review in chat 🤖 |
| F11 | "fix the four red problems and combine the unmerged work into one new PR for you to review" | Fixed the four safety gaps test-first; merged the text-reader bake-off and the other unmerged fixes | PR #21 🤖 ✅ (480 tests) |
| F12 | "i dont want the app to cover only 5 illnesses" | Drafted 15 more illnesses from ameli.fr and NHS pages as `demo_v2`; found and fixed two engine gaps that only a longer list shows; 72 more tests | PR #22, ADR 0013 🤖 (medical content waiting for the pharmacist) |
| F13 | "make a full code review and give me a complete report", "Recheck and do not mark anything as assumption", "Yes fix it" | Full review with every finding replayed on the running app; four safety gaps and the visible bugs fixed, tests first; pharmacist questionnaire | PR #23 🤖 ✅ (tests, browser runs) |
| F14 | "It looks ambigious lika i want it like a step to step so he doesnt feel that its long", "Remove the infos for the pharmavist only his name keep" | Rebuilt the pharmacist's questionnaire: one question per screen, a way back, works on an Android phone without a network | [`clinical-review/`](clinical-review/README.md) 🤖 ✅ (tried on a phone-sized screen; not filled in yet) |
| F15 | "not every case like that for vomiting blood do not continue like only fatal signs" | **The author's decision**, against the AI's first version: nine signs, chosen by him from a list, end the consultation with 190 / 198 and no medicine (`I10-Q6`) | PR #23 🤖 ✅ (tests written first) |
| F16 | "and add every possible maladie reconnus and so the allergies and medicines", "like even after typing it to the text the system recognize it" | 1,020 names recognised in the profile and in the description; rules taken from the official leaflets | PRs #25, #35 🤖 ✅ (medical content is DRAFT) |
| F17 | "[…] youre going into loop of reviewing the app and its features in all devices and fixing them accordingly […]" | Review on 13 screen sizes and three browser engines, French and Arabic; emergencies recognised however they are written | PR #38 🤖 ✅ (tests, screenshots looked at) |
| F18 | "review the github rep and see if something missing not working and pay attention to the scrum board and the tests" | Broke the app on purpose to see whether the tests notice; ordered backlog, one issue per card; every requirement linked to its tests | PR #62 🤖 ✅ |
| F19 | "and make sure the data of the users is protected emails passwords medical records all of them and the user could reset his password after getting a verification by his email" | Attacked a copy of the database, then sealed what it gave away; password reset with a code by email | PR #63, ADR 0014 🤖 ✅ (attack repeated: nothing) |
| F20 | "[…] check the whole app using the final report that you did later by 11 am i want the to be at its best." | Speed and load measured; `main.py` in modules; model card, accuracy and fairness; diagrams drawn from the code; typed weights | PRs #64 – #67, #69 🤖 ✅ (tests, measurements) |
| F21 | "i want to submmit the work check everything before tou give it and make sure everything is on github and running perfectly without problems" | Installed a fresh copy as the README says, on Linux and on Windows; corrected outdated sentences; one PDF for the submission. The author accepted #68, which sends more people with an unknown illness to a doctor | PR #70 🤖 ✅ (CI on both systems) |
| F22 | "Please verify everything." (spoken) | One wrong number found, on slide 4. The author accepted nine choices of the AI that still waited for him | PRs #72, #73 🤖 ✅ (tests, load test) |
| F23 | "[…] i want my work to be the best so make sure everything that concerns the professors is totally correct and fine" | Read the submission PDF page by page, as a professor would. Drew every UML diagram again, larger; added the list of the API requests and the deployment steps; corrected sentences that had aged or that nobody could check. Then read the specification line by line against the code: four of its details were not built, and are now | PRs #74, #75 🤖 ✅ (tests; every step of the deployment was run) |

Prompts the AI wrote to itself (searches, test commands, scripts) are not prompts from the author and are not listed. Their results are in the commits and the report.

## Rules the AI had to follow

These come from [`AI_CONTEXT.md`](../AI_CONTEXT.md) §5:
- the AI inside the product never chooses a medicine, a dose or a remedy;
- AI-written code that touches safety is covered by tests that run with the AI stubbed;
- the AI never invents clinical data. The demo data is labelled DRAFT and refused in a public deployment;
- AI-written text that a course asks to be "in my own words" is labelled as AI-written.

## What the AI got wrong (and how it was caught)

- **Design phase.** The evaluation run found contradictions between the SRS and the SDD: danger confirmation versus conversion order, and the screening gate. These were fixed before coding.
- **Lab 4.** A wrong merge count in the hand trace was corrected to 4 merges and 8 comparisons.
- **MVP: out-of-scope answers.** The first version of the demo likelihoods classified "no to every symptom" as an illness instead of out of scope. The safety suite caught it, and the out-of-scope likelihood was corrected.
- **MVP: negation.** The keyword reader read "je ne tousse pas" as cough = yes. The browser run-through caught it. French "ne … pas" negation was added, with tests.
- **Final phase: a latent bug pattern.** Two retry loops passed a `lambda` that captured loop variables to the event writer (bugbear B023). It was harmless only because the lambda ran at once. The stricter lint caught it, and the arguments are now passed explicitly.
- **Final phase: its own first draft of the user guide** said that any unknown profile item blocks all medicines. The code (`rules.py`) blocks only on an unknown *allergy or medicine*. The sentence was corrected against the code before committing. Two days later the owner chose the stricter rule (I8-Q1), so the code now blocks on an unknown illness too.
- **Final phase: four safety gaps** that 397 passing tests did not show. A review of the running app found that ibuprofen was offered with high blood pressure, that the prescription message was almost never reached, that « douleur à la poitrine » was not a danger word, and that an illness typed by hand was not checked. The rule behind the message was tested, but not the path to it. All four were fixed test-first (`test_safety_gaps.py`).
- **Final phase: four more safety gaps and a dozen bugs** that 552 passing tests did not show, found by a full review that replayed each suspicion on the running app. Example: « j'ai mal à la gorge et je vomis du sang » gave a sore-throat result with no warning. While fixing them, a browser test caught an endless loop in the AI's own new code (a local function named like a global one).
- **Final phase: invented process detail.** The AI wrote in the proposal that the board had a "WIP limit of 2". No such limit existed; it was removed.
- **Final phase: tests that did not look at the right thing.** Parts of the app were broken on purpose: 15 of 21 changes went unnoticed, such as a hidden dose. All are caught now (PR #62).
- **Final phase: its own security design.** A copy of the database, attacked without the key, gave every email and 10 of 10 medical answers. An installation without a `.env` file even used a key written in the public code. It now gives nothing (ADR 0014).
- **Final phase: 100 logins at the same moment** took 5 GB of memory and stopped everybody else. Only a load test could show it (PR #64).
- **Final phase: a weight typed « 18,5 » became 185** in a browser set to English, and the weight chooses a child's dose. The tests filled the field without the keyboard, which hid the fault (PR #69).
- **Final phase: the screen pressed first came back.** On a slow network, the first of two buttons pressed quickly could win. A test failed on a slower computer, and the fault was in the app (PR #70).
- **Final phase: documents that had aged.** The README still said 5 illnesses instead of 20, and ten tests had never run on Windows, where they failed. Found by following the README on a fresh copy (PR #70).
- **Final phase: pictures that nobody could read, and sentences that nobody could check.** On the A4 pages of the submission PDF, the words of most diagrams were 2 to 5 points high. The documents also said that the author reviewed each pull request "after a break" and measured the numbers again on his own computer, which the AI could not know. Found by reading the PDF page by page (PR #74).
- **Final phase: requirements marked "done" with a detail missing.** Found by reading the specification line by line against the code (PR #75):
  - the author had approved a list of common first names to take out of the own words (`I6-Q4`). The code only took out the names of the profiles, and the user guide said that Sahti removes names "anyway";
  - an answer that could not be sent gave "connection lost" without the emergency numbers (SRS §14.3), although nobody had checked the answer;
  - an unfinished consultation was never deleted (SRS §8.6);
  - the text was 16 or 17 pixels high, for a promise of 18 (NFR-13). The table said "sizes are tested", but only the buttons were, with 44 instead of 48.
