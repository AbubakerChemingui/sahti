# Final submission — index

**Course:** CS 488 AI-First Software Engineering, MUST University · **Project:** Sahti (solo) · **Repository:** <https://github.com/AbubakerChemingui/sahti> (public, full commit and PR history)

This page maps every item of the course's submission checklist and grading rubric to where it is in the repository.

**Everything in one file:** [Sahti_submission.pdf](Sahti_submission.pdf) holds the proposal, the backlog, the requirements with their tests, the design with every diagram, the refactoring report, the guides, the AI and ethics documents and the honesty statement. It is built from the Markdown files by `python scripts/build_submission_pdf.py`.

## 1. Submission checklist

| # | Required | Where | Status |
|---|---|---|---|
| 1 | Git repo URL with commit/PR history | <https://github.com/AbubakerChemingui/sahti> · [pull requests](https://github.com/AbubakerChemingui/sahti/pulls?q=is%3Apr) | ✅ |
| 2 | Project proposal PDF + backlog | [proposal.pdf](proposal.pdf) (source: [proposal.md](proposal.md)): stories, acceptance criteria, MoSCoW, NFRs, methodology, estimates · [backlog.md](../backlog.md) (live status per story, with the tests that check it) | ✅ |
| 3 | UML diagrams: images + PlantUML/Mermaid files | [diagrams/README.md](../diagrams/README.md): use-case, component, deployment, 4 class, 3 sequence, ER, screen flow, and four drawn from the code (components, 2 class, database); PNG and PlantUML source for each; [design and code](../diagrams/README.md#design-and-code) compared, checked by a test | ✅ |
| 4 | Working code with tests & CI passing | `backend/` (FastAPI) + `backend/web/` (client) · more than 1,800 pytest tests + 77 Playwright browser tests, on Linux and on Windows · [CI workflow](../../.github/workflows/ci.yml) · run it: [README](../../README.md#getting-started) | ✅ |
| 5 | Refactor & optimization report with metrics | [refactor-optimization-report.md](../refactor-optimization-report.md) | ✅ |
| 6 | Documentation (README, API, developer) | [README](../../README.md) · [API, every request](../api/README.md) with its [OpenAPI 3.1 contract](../api/openapi.json) · [developer guide](../developer-guide.md) · [deployment](../deployment.md) · [user guide](../user-guide.md) · [architecture](../architecture.md) · [setup](../setup.md) · [ADRs](../decisions/) | ✅ |
| 7 | AI usage log (tools, prompts, direct outputs flagged) | [ai-usage-log.md](../ai-usage-log.md) · [Lab 4 prompt log](../assignments/lab4-ai-first-coding/prompt_log.md) · [interview log](../reference/interview-log.md) | ✅ |
| 8 | Final presentation slides and recorded demo (if remote) | [slides.pdf](slides.pdf) (14 slides) · Demo: [demo script](defense-prep.md#demo-script-5-minutes) | ✅ slides · the defense is in person: the demo is shown live |
| 9 | Signed academic honesty statement | [academic-honesty-statement.md](academic-honesty-statement.md) | ⏳ author signs |
| — | Ethics & AI usage reflection (1–2 pages) | [ethics-ai-reflection.md](../ethics-ai-reflection.md) · with the facts in [responsible-ai.md](../responsible-ai.md): model card, fairness measurements, data sheet, checklist | ✅ drafted by AI, read and approved by the author; section 4 in his own words |

## 2. Grading rubric → evidence

| Rubric item (points) | Strongest evidence |
|---|---|
| **Requirements completeness & traceability (15)** | 12 user stories with Given/When/Then criteria and MoSCoW · 47 FRs, 24 NFRs and 20 AI requirements with IDs · 7 use cases. Every requirement says where it comes from: an interview answer (`I1-Q1` …) or an assumption that the owner approved. Traceability matrices in [RE §16](../reference/RE.md) and [SRS §18](../reference/SRS.md). [Requirements and their tests](../traceability.md): one table for all 91, checked by a test. The [backlog](../backlog.md) is ordered, with an issue per card |
| **UML & architecture (21)** | All required UML types, with sources ([index](../diagrams/README.md)); four are drawn from the code, and a table says where each class of the design ended up · [SDD](../reference/SDD.md): methodology and style, SOLID check, design patterns, alternatives · [architecture.md](../architecture.md) · 14 ADRs + 32 design decisions |
| **Code correctness + tests (30)** | More than 1,800 backend tests, line + branch coverage 95 % (course minimum: 60 %). The safety suite is generated from the clinical data and run with the AI stubbed; rules engine and danger checker ≥ 95 % branch coverage, enforced in CI. Security, adversarial and reliability tests (TC-SEC, TC-ADV, TC-REL); 77 Playwright browser tests, with an accessibility check of each screen; all of these also run on Windows. The OpenAPI contract is checked against the code |
| **Refactoring & performance (15)** | [Report](../refactor-optimization-report.md): 4 functions of complexity ≥ 31 → 0; max complexity 60 → 26; `main.py` cut into 15 modules ([§9](../refactor-optimization-report.md#9-one-function-of-1000-lines-becomes-15-modules-27-december-2026)); 45 lint findings → 0 (14 likely bugs); question selection 2.0× faster. Every refactor was compared with the old code on 300 – 20 000 random inputs. Speed on 3G and 100 people at once were measured ([§8](../refactor-optimization-report.md#8-speed-on-a-slow-network-and-under-load-27-december-2026)): no error in 21,113 requests, and 100 logins at once take 0.3 GB instead of 5 GB and no longer make the others wait |
| **Documentation & ethics (10)** | README with a documentation map and demo credentials · user guide with 15 real screenshots (FR + AR) · developer guide · [every API request](../api/README.md), with a contract that the tests check · [deployment steps](../deployment.md) that were tried · [AI usage log](../ai-usage-log.md) · [responsible AI](../responsible-ai.md): model card, accuracy and fairness measured, data sheet, checklist of the lecture · [ethics reflection](../ethics-ai-reflection.md) · [licences](../third-party-licences.md) |
| **Demo + defense (9)** | [Demo script and likely questions](defense-prep.md) · [slides](slides.pdf) |

## 3. Before you submit (author's checklist)

- [x] [ADR 0012](../decisions/0012-text-reader-base-model.md) confirmed: mmBERT-base is the model to train as text reader (31 December).
- [x] [Ethics reflection](../ethics-ai-reflection.md) read and approved, §4 *What I learned* written (30 December).
- [x] Proposal §6 (methodology) and §7 (estimates) checked (30 December).
- [ ] Sign the [academic honesty statement](academic-honesty-statement.md); scan it or sign it as a PDF.
- [ ] Rehearse the [live demo](defense-prep.md#demo-script-5-minutes) and the [defense questions](defense-prep.md#likely-defense-questions).
