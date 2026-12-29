# Ethics & AI usage reflection

> ✍️ **DRAFT, written by Claude (AI) from the project's records, at the author's request.** The course asks for this reflection in the student's own words. Abubaker: rewrite it in your voice, keep only what you agree with, then delete this box. The facts and links are checked; the opinions must be yours.

**Project:** Sahti — an app that helps adults in Tunisia handle common minor illnesses · **Author:** Abubaker · **Course:** CS 488 AI-First Software Engineering

## 1. Where AI was used

AI was used in two different places, and they need different ethics.

**Building the software.** An AI assistant (Claude) did most of the drafting:
- the requirements interviews (as a business analyst asking me questions);
- the SRS and SDD;
- the UML diagrams, the code, the tests, the refactors and most of the documentation.

I made every product and safety decision, and I reviewed the results. Every decision is recorded with an ID in the [interview log](reference/interview-log.md), and the [AI usage log](ai-usage-log.md) says, phase by phase, what the AI produced and what I decided. Every PR has an "AI assistance used" section.

**Inside the product.** Sahti's AI only does two jobs:
- it reads the user's own words into yes/no answers, which the user must confirm;
- it estimates which illness is likely and picks the next question.

**It never chooses a medicine, a dose or a remedy.** A deterministic rules engine does that, from data that a pharmacist must validate. In the demo, both AI parts are simple stand-ins (a keyword reader and a naive-Bayes classifier) with the same interfaces as the planned trained models.

## 2. Risks I considered, and what the design does about them

| Risk | Why it matters | What Sahti does |
|---|---|---|
| **Harm from a wrong medicine or dose** | A wrong dose for a child, or a medicine that clashes with an allergy or a current treatment, can hurt someone | Doses are looked up from exact bands by age and weight, never calculated. Every medicine is checked against allergies, conditions, pregnancy and current medicines. If any profile item can't be checked (free text), no medicine is shown. Activation is refused unless 100 % of the safety tests pass |
| **AI "hallucination" of medical facts** | An AI can invent a plausible but false dose | The AI is never the source of clinical data. The demo data is labelled **DRAFT** on every screen and refused in a public deployment; real data needs a pharmacist's review ([review pack](clinical-review/)) |
| **Missing an emergency** | Self-care advice could delay care | Danger questions come first, and a danger notice (with 190 / 198 for emergencies) stays on every screen. At first, my decision `I7-Q4` let every consultation continue under the notice, against the analyst's advice. After the code review showed ibuprofen still listed for someone vomiting blood, I changed it (`I10-Q6`): the signs that can be fatal, thirteen today, now end the consultation, with 190 / 198 and no medicine. The others still continue, so the risk stays recorded (RE R-17), measured in the logs, and will be reviewed with the clinical reviewer |
| **Over-trust in the app** | Users may treat a confidence score as a diagnosis | The result says "likely cause", shows its confidence and reasons, gives "see a doctor" for anything uncertain or out of scope, and every screen carries the disclaimer |
| **Privacy of health data** | Health information is sensitive, and a leak can harm people | Emails and health fields are encrypted (AES-256-GCM) and nothing in a stolen copy of the database can be guessed ([ADR 0014](decisions/0014-data-in-a-stolen-database-and-password-reset.md)); logs and metrics never contain names, emails or answers; no text goes to an outside AI service; users can delete everything |
| **Fairness and language** | Many users are 40+, not technical, and speak Arabic dialects | French and Modern Standard Arabic, right-to-left, large touch targets. On simulated people, the results differ by 2 points at most between French and Arabic, women and men, and age groups ([measurements](responsible-ai.md#2-measurements)). The Arabic text still needs a native review (DQ-03). Darija is not supported yet, which leaves out some users: I state this limit instead of hiding it |
| **An illness the app does not know** | It knows 20 illnesses. Something else can look like one of them | "See a doctor" when nothing fits. On simulated people this works 8 times out of 10 (7 before `I11-Q14`), and the target is 9: this is the weakest point of the AI today ([measurements](responsible-ai.md#2-measurements)) |
| **Children** | A child can't describe symptoms and is more fragile | Only an adult (18+) can use the app. A child's weight is required, an uncertain weight gives the lower dose, and under 2 years the only answer is "see a doctor" |

## 3. Licences and intellectual property

- **Sahti's code** is under the MIT licence ([LICENSE](../LICENSE)).
- **Libraries:**
  - FastAPI, Pydantic, Uvicorn, httpx, cryptography and pytest are open source;
  - the web client uses Lenis (MIT) and GSAP;
  - GSAP is not open source: it is free, also for commercial use, under Webflow's "Standard No Charge" licence, which forbids using it to build a competing no-code animation tool.
- **Fonts** (IBM Plex, Archivo) are under the SIL Open Font License, with the licence files in `backend/web/fonts/`.
- The full list, with versions, is in [third-party-licences.md](third-party-licences.md).
- **AI-generated code and text:** I treat them as my responsibility. I reviewed them and can explain them, and they are labelled as AI-assisted. Where the course asked for my own words, AI-written text is marked ✍️, as it is in this draft.
- **Clinical content:** no copyrighted drug leaflet was copied. Dose tables will come from the pharmacist reviewer's validated sources, recorded in a `source` column for every row.

## 4. What I learned

AI saved me a lot of time on the first drafts of the documents and the code. It was also wrong more often than I expected, and it sounded sure every time. Once it read « je ne tousse pas » as "I have a cough", and I only noticed because a test failed. After that, I checked everything with tests instead of trusting it. I would never let it choose a medicine, because in Sahti it only guesses the illness and fixed rules decide the treatment.

## 5. Before a real launch

1. A pharmacist validates every dose, rule and danger sign, and the bundle is switched from DRAFT to VALIDATED.
2. The licence question with Tunisia's Ministry of Health is settled: whether Sahti counts as a medical device, and what a legal path for any future prescription support would be.
3. The trained models are evaluated on a held-out case set; their precision must reach the SRS targets before they replace the stand-ins.
4. The Arabic text gets a native-speaker review, and the app is tested with real users aged 40+.
