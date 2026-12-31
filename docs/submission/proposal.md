---
title: "Sahti — Project proposal"
subtitle: "CS 488 AI-First Software Engineering · MUST University"
author: "Abubaker Chemingui — solo project (product owner and developer)"
date: "December 2026"
---

# Sahti — Project proposal

**Course:** CS 488 AI-First Software Engineering, MUST University · **Team:** Abubaker Chemingui (solo: product owner and developer) · **Repository:** <https://github.com/AbubakerChemingui/sahti>

> This proposal brings together, in one place, the requirements work done in Lab 3 and the process followed since. Full sources:
>
> - [RE](../reference/RE.md) for the needs, stories and use cases;
> - [SRS](../reference/SRS.md) for the detailed requirements;
> - [interview log](../reference/interview-log.md) for every decision and its ID;
> - [backlog](../backlog.md) for the status.

## 1. Problem and goal

**The problem.** In Tunisia, many adults deal with a minor illness by picking a medicine themselves, from the pharmacy shelf or from memory. They often don't check it against their allergies, their chronic illnesses or the medicines they already take. A parent giving a syrup to a child also has to work out the right dose for the child's weight.

**The goal.** Sahti is planned as an Android app; the course version runs in a web browser (§3). An adult describes how they feel, for themselves or for a child of 2–17. Sahti:

- asks a few questions;
- suggests the likely illness among the **20 most common minor illnesses**;
- shows **natural remedies first**, then **over-the-counter medicines with the exact dose** for that patient's profile;
- tells the user to **see a doctor** whenever something is serious, unclear or out of scope.

**The AI-first part:**

- a fine-tuned multilingual encoder reads the user's own words;
- a trained classifier chooses the questions and estimates the illness.

A **deterministic rules engine**, never the AI, chooses every medicine and dose, from data validated by a pharmacist.

**Constraints:**

- one developer;
- a zero budget;
- French and Modern Standard Arabic;
- weak 3G internet;
- users aged 40+ who are often not technical.

## 2. Users and stakeholders

| Stakeholder | Role | Interest |
|------------------------|--------------------|----------------------------------------------|
| Adult user (18+, emphasis 40+) | Primary user | Safe self-care advice for minor illnesses, in French or Arabic |
| Parent | Primary user, for a child aged 2–17 | The right dose for the child's weight; a clear "see a doctor" |
| Administrator | Secondary user | Updates the clinical data without a code change |
| Clinical reviewer (pharmacist) | External | Validates every medicine, dose, rule and danger sign before release |
| Product owner (Abubaker) | Decides scope and safety rules | A product that can grow into a real service |
| Course instructor | Evaluator | An AI-first engineering process, documented and defended |

## 3. Scope

**In v1:**

- accounts with consent;
- profiles for adults and children;
- consultations by buttons or in the user's own words;
- danger signs (URGENT / EMERGENCY);
- likely illness with confidence and reasons;
- remedies, and OTC medicines with exact doses;
- history;
- French and Modern Standard Arabic, right-to-left;
- an administrator import of clinical data, gated by a safety test suite.

**Out of v1** (recorded as future work):

- voice, offline mode, photos, Darija and English;
- prescription medicines: only a "see a doctor" message;
- babies under 2: always referred to a doctor.

**Course MVP** (what the demo runs, [ADR 0004](../decisions/0004-mvp-web-client-and-technical-choices.md)):

- a web client served by the FastAPI backend;
- DRAFT demo data for the 20 illnesses in scope;
- simple stand-ins for the two models, with the same interfaces.

## 4. User stories and acceptance criteria

Priorities use **MoSCoW**. The acceptance criteria are Given / When / Then. Each story traces to SRS requirements, and to tests in the [backlog](../backlog.md).

| ID | User story | Acceptance criteria | MoSCoW |
|----------------|----------------------------|------------------------------------------|-------------|
| US-01 Account | As an adult user, I want to create an account, so that my family's health information is kept for next time. | Given I confirm I am 18+, accept the consent and acknowledge the disclaimer, then my account is created. Given I say I am under 18, then registration is refused. | Must |
| US-02 My profile | As a patient, I want to record my allergies, chronic illnesses and current medicines, so that I am never advised something unsafe for me. | Given I enter a penicillin allergy and save, when I open my profile, then the allergy is shown. Given my allergy is not in the list, when I type it as free text, then it is saved. | Must |
| US-03 Child profile | As a parent, I want to add my child with their age and weight, so that advice is adapted to them. | Given a child aged 5 without a weight, when I save, then the app asks for the weight. Given a child aged 1, when I start a consultation, then the app says it cannot advise under 2 years and suggests a doctor. | Must |
| US-04 Guided questions | As a sick user, I want simple questions one at a time, so that I can describe my symptoms easily. | The next question depends on my answer; the app stops when confident enough; after a lost connection I continue from the same question. | Must |
| US-05 Danger signs | As a user, I want to be told immediately when I need a doctor. | Given I report difficulty breathing, then a "this situation is dangerous" notice with 190 and 198 appears and the consultation ends, with no medicine (`I10-Q6`). For a less serious sign, a "see a doctor" notice stays on every screen until my result (`I7-Q4`). | Must |
| US-06 Likely illness | As a user, I want to see the likely illness, how sure the app is, and why. | I see one covered illness, a percentage and the main reasons. Below 60 % confidence I am told the result is uncertain, and I see only what is safe for every illness still likely. | Must |
| US-07 Safe medicine, dose and timing | As a user, I want to know which medicine to take, how much and when. | No medicine contraindicated for my conditions appears. Each medicine shows the dose, times per day, moment relative to meals and number of days. A child of 18 kg gets the dose of that weight band. | Must |
| US-08 Natural remedies | As a user, I want natural remedies, so that I can feel better without relying only on medicine. | For a cold, approved remedies appear first. A remedy unsafe in pregnancy does not appear for a pregnant patient. | Must |
| US-09 History | As a user, I want to see past consultations. | A finished consultation appears in the history with its date and result. | Should |
| US-10 Language | As an Arabic-speaking user, I want the whole app in Modern Standard Arabic, right-to-left. | All text is Arabic, the layout is right-to-left, and doses use 0–9 digits. | Must |
| US-11 My own words | As a user who finds forms hard, I want to say how I feel in my own words. | "Sore throat and fever since yesterday" is shown as "Sore throat: yes · Fever: yes · Since: 1 day" for me to confirm. "I can't breathe properly" asks me to confirm a danger sign first. | Must |
| US-12 Prescription needed | As a user, I want to know when my problem may need a prescription. | When my answers match a bacterial sore throat, I see "this may need a treatment only a doctor can prescribe" and no prescription medicine is named. | Should |

## 5. Main non-functional requirements

| ID | Requirement | MoSCoW |
|------------------|------------------------------------------------------------|-------------|
| NFR-01 / 02 | Next question within 3 s, result within 5 s, for 95 % of requests on 3G. Server time ≤ 800 ms (NFR-02a). | Must |
| NFR-07 / 09 / 10 | Health data encrypted in transit and at rest; no personal data in logs; nothing identifying sent to an external AI service. | Must |
| NFR-13 / 14 | Text ≥ 18 sp, contrast ≥ 4.5:1, touch targets ≥ 48 dp; Arabic fully right-to-left with digits 0–9. | Must |
| NFR-16 | Every business rule has an automated test; the full safety suite passes before any release. | Must |
| NFR-17 | Any AI or component failure gives a referral and no medicine, never an invented result. | Must |
| NFR-23 | A licensed pharmacist validates all clinical data before any public release. | Must |
| NFR-11 | Users 40+ reach SUS ≥ 75 (test with ≥ 5 people). | Should |
| NFR-24 | Zero monthly cost for the course version. | Must |

All 24 NFRs are in [RE §7](../reference/RE.md), and how each is tested in [SRS §7](../reference/SRS.md).

## 6. Methodology: Kanban

> ✍️ *Drafted by AI (Claude) from the repository's history, checked by the author on 30 December 2026.*

**Choice: Kanban, with milestones set by the course deadlines.**

| Factor | Sahti | What it points to |
|----------------|----------------------------------|--------------------------------------------|
| **Team size** | One person, product owner and developer | Scrum's roles (PO, Scrum Master, team), sprint planning and the daily stand-up assume 3–9 people. Alone, they are ceremony without a purpose |
| **Deadlines** | Fixed course dates: labs due 2026-11-04, then Phase 1 and the final submission | Kanban has no fixed sprint length; work is pulled toward each deadline as a milestone |
| **Changing priorities** | Reviews keep changing the plan: the independent AI evaluation (round 6), the owner review (round 7), the pharmacist review | Kanban lets a new top item enter at once, without waiting for a sprint to end |
| **Risk** | Safety-critical logic (medicines, doses, danger signs) | Small items, each merged only through a PR with green CI and the safety suite |

**Scrum was considered and rejected for now.** The course recommends Scrum with 2-week sprints *for small teams*; Sahti is a team of one. If teammates join (pilot phase), Sahti moves to Scrum with 2-week sprints, with the backlog below as the product backlog.

**How it was applied:**

- **The board:** the [backlog](../backlog.md) is the ordered list. Since 2026-12-27 each remaining item is a [GitHub issue](https://github.com/AbubakerChemingui/sahti/issues), grouped in [milestones](https://github.com/AbubakerChemingui/sahti/milestones). Before that, the backlog page and the pull requests played that part; no card was added afterwards for past work.
- **Columns:** Backlog → In progress → In review (PR open, CI running) → Done (merged, documented).
- **Definition of done:**
  - tests written (test-first for safety code) and CI green: lint, safety suite, coverage gates, browser tests;
  - `CHANGELOG` updated, and an ADR for a notable decision;
  - AI assistance stated in the PR.
- **Milestones:**

| Milestone | Dates | Delivered (merged PRs) |
|--------------------------|------------------|--------------------------------------------------|
| M1 Requirements and design (Labs 3–5) | → 2026-11-03 | RE, SRS, SDD, 32 design decisions, UML; repo set up (PRs #1 – #3) |
| M2 Course demo MVP | 2026-11-03 → 11-06 | Runnable web MVP, web redesign, performance (PRs #4 – #12) |
| M3 Phase 1: data and hardening | 2026-12-12 → 12-13 | Clinical data import and activation, review pack, API hardening, audit, safety suite at SRS minimums, logs and metrics (PRs #14 – #17) |
| M4 Final submission | 2026-12-20 → | UML sources and use-case diagram, refactoring and optimization, documentation, submission package (PRs #18 – #21); the 20 illnesses (#22); full review and safety fixes (#23, #38); protection of the data and password reset, speed and AI measured, UML from the code (#62 – #70). What is left: [milestone 1](https://github.com/AbubakerChemingui/sahti/milestone/1) |

## 7. Remaining backlog and estimates

T-shirt sizes: **S** ≤ 1 day · **M** 2–4 days · **L** 1–2 weeks · **XL** > 2 weeks. The full list, in order, is in the [backlog](../backlog.md); these are the items that decide the dates.

> ✍️ *Sizes proposed by AI (Claude), checked by the author on 30 December 2026.*

| Milestone | Item | Priority | Size | Depends on |
|--------------|----------------------------------------|-----------|--------|--------------------------|
| M5 | Pharmacist review of the 20-illness data ([#51](https://github.com/AbubakerChemingui/sahti/issues/51)) | Must | L | Reviewer's availability |
| M6 | 1,000 reviewed descriptions ([#54](https://github.com/AbubakerChemingui/sahti/issues/54)) | Must | XL | People who write and check them |
| M6 | Fine-tune the text reader ([#55](https://github.com/AbubakerChemingui/sahti/issues/55)) | Must | L | The descriptions, a free GPU |
| M6 | Train the illness classifier ([#56](https://github.com/AbubakerChemingui/sahti/issues/56)) | Must | L | Reviewed data |
| M7 | Flutter Android app ([#57](https://github.com/AbubakerChemingui/sahti/issues/57)) | Must | XL | Stable API (done) |
| M7 | Usability test with 5 users aged 40+ ([#58](https://github.com/AbubakerChemingui/sahti/issues/58)) | Should | M | The app on a phone |
| M7 | Hosting, log retention and alerting ([#59](https://github.com/AbubakerChemingui/sahti/issues/59)) | Should | M | Host choice |

## 8. Main risks

| Risk | Mitigation |
|----------------------------------------|------------------------------------------------------|
| Clinical data not validated in time | DRAFT label everywhere; DRAFT is refused in a public deployment; review pack ready |
| A model is too weak or too large for free hosting | Stand-ins with the same interfaces; base model compared in a bake-off (ADR 0012); size budget of 2 GB (ADR AR-2) |
| A danger sign under a continued consultation (R-17, owner decision `I7-Q4`) | The signs that can be fatal end the consultation (`I10-Q6`); persistent notice for the others; results under a notice are counted in the metrics; to be reviewed with the pharmacist |
| Solo developer: a single point of failure | Everything documented (ADRs, AI_CONTEXT, developer guide); CI gates instead of a second reviewer |

## 9. How AI was used for the requirements

The requirements were elicited in an **AI-as-business-analyst interview**:

- Claude asked questions in rounds: seven before the design was frozen (`I1-Q1` … `I7-Q7`), then four during the reviews of the app (`I8-Q1` … `I11-Q15`);
- it turned vague answers into measurable requirements and flagged conflicts;
- an independent AI review then checked the design against the requirements.

Every answer is in the [interview log](../reference/interview-log.md). Every requirement says where it comes from: an answer, a kickoff statement, or an assumption of the analyst that the owner approved. In the first seven rounds the product owner answered every question himself (`AI_CONTEXT.md` §5: "Don't invent requirements"); four times he left the choice to the AI, and the log says so. From round 8 on, some answers are choices of the AI, taken on the safe side while the owner was away; the log marks each one and whether the owner has accepted it. This is the course's prompt template ("Act as a product analyst…"), done as a conversation; see the [AI usage log](../ai-usage-log.md).
