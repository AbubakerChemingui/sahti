---
tags: [projects/sahti, sahti/requirements]
created: 2026-11-02
---
# RE — Interview Log

Elicitation interview held in chat. Claude acts as business analyst; Abubaker is the product owner and, for now, the **only stakeholder source**. Every requirement in [RE](RE.md) cites an answer ID from this log (e.g. `I1-Q2`), a lab, or a marked assumption.

## Kickoff statements — 2026-11-02
- **K1:** Sahti is an AI-first engineering course project; the goal is to scale it into a real product later.
- **K2:** Rebuild from scratch; only the idea and scope carry over (see *Decision — Rebuild from scratch*).
- **K3 (scope, presented and not corrected):** adults with emphasis on 40+; the AI interviews the user and suggests the likely illness; a deterministic rules engine (no AI) has the final say on every medicine.

## Round 1 — 2026-11-02

| ID | Question | Answer (stakeholder statement) |
|---|---|---|
| I1-Q1 | Who holds the phone: the sick person, a family member helping them, or both? Can it be used for a child with a parent answering? | **Both.** Yes, a parent can answer for a child. |
| I1-Q2 | What does the user get at the end? (a) likely illness (b) + advice (c) + safe medicine names (d) + exact doses | **(a) and (d):** the likely illness **and** exact doses, **plus when to take them** (e.g. 3 times a day: morning after breakfast, afternoon after lunch, night after dinner), **plus natural remedies** to get better. |
| I1-Q3 | Has anyone besides you given input (pharmacist, doctor, family, teacher)? | **No — I am the only source for now.** |
| I1-Q4 | How young can a child be, and would you ask for the child's weight? | **The person using the app must be 18+.** For anyone under 18, a **parent** uses the app on their behalf. *(Minimum child age and weight not yet answered — follow-up I1-Q7.)* |
| I1-Q5 | Where do doses, timing and natural remedies come from? | **No source yet.** Asked for guidance on where to find a reliable one. |
| I1-Q6 | Phone app, website, or both? Must it work on weak or no internet? | **Phone app.** Must work on **weak** internet; **no offline** mode required. |
| I1-Q7 | When a parent uses the app for a child: minimum age? Ask for the child's weight? | **Yes, there must be a minimum age**, because babies are too fragile to handle like older children. **Yes, the app must ask for the child's weight.** *(Exact minimum age not given — follow-up I1-Q10 → 2 years.)* |
| I1-Q8 | Accounts with saved health info and past consultations, or one-off use? | **Accounts, yes.** Save health info (**allergies, chronic illnesses, current medicines**) and **past consultations**. |
| I1-Q9 | Voice (speak to the app, hear answers) in the first version? | **Later** — not in the first version. |
| I1-Q10 | Exact minimum age? Proposed: under 2 years → see a doctor, no medicine. | **Yes, 2 years works.** (To be confirmed by a pharmacist.) |
| I1-Q11 | Confirm scope: only rhume, grippe, angine, allergie; anything else or any danger sign → see a doctor, no medicine; French and Modern Standard Arabic only. | **Yes** to all three. *(Danger-sign part changed by I7-Q4: notice + consultation continues; illness scope changed by I3-Q1.)* |
| I1-Q12 | Does the course require a specific AI technique? Budget? | **No specific requirement**, but wants to make a real effort on the AI part. **Budget: 0** for now; maybe later. |
| I1-Q13 | Deadline and document language? | **English.** All the labs sent must be done by **Wednesday (2026-11-04)**. |

### Analyst notes on round 1 (to resolve, not requirements yet)
- **Exact doses for children** are weight- and age-dependent and are the highest-risk output of the system. Needs a validated dosing source and a decision on a minimum age.
- **Dose timing** ("after breakfast" etc.) differs per medicine; it must come from the medicine's data, not one generic schedule.
- **Natural remedies** need a source too; some are unsafe for certain groups (e.g. infants, pregnancy, some conditions).
- **"Everything is on the internet"** — not reliably. Doses must come from official medicine information (product leaflet / SmPC) and the official Tunisian list of authorised medicines, then be checked by a pharmacist. Random websites are not acceptable for doses. Candidate sources noted in *Sahti — Open Questions*.
- **18+ operator rule** implies the app needs a way to state who the patient is (self vs. child) and the child's age/weight when a parent answers.
- **Single stakeholder** → every clinical rule needs later validation by a pharmacist or doctor; recorded as a risk.

## Round 2 — Approvals — 2026-11-02

Approval of the assumptions and proposed decisions listed in [SRS](SRS.md) §19.7.

| ID | Item | Answer | Status |
|---|---|---|---|
| I2-Q1 | ASM-16 — OTC only, never prescription medicines or antibiotics | First answer: **No** — prescription medicines including antibiotics "only when needed". **Revised (2026-11-03): accepts the alternative** — the app never names or doses a prescription medicine; when one may be needed (e.g. signs of bacterial angine) it says "this may need a treatment only a doctor can prescribe — see a doctor". **Future goal:** find a legal path to prescriptions when scaling (e.g. licence / Ministry of Health). | ✅ Approved (alternative) · future item F-01 |
| I2-Q2 | ASM-14 — confidence < 60 % → no medicine | First answer: **No** (< 60 % → remedies + OTC; ≥ 60 % → also prescription). **Revised (2026-11-03): accepts the alternative** — < 60 %: natural remedies + only OTC medicines safe and suitable for **all** illnesses still likely + "ask a pharmacist"; ≥ 60 %: OTC medicines + natural remedies, "in order" (display order not yet specified). | ✅ Approved (alternative) · order open |
| I2-Q3 | ASM-12 — pregnancy/breastfeeding asked for F 12–55; "not sure" = yes | **Yes.** | ✅ Approved |
| I2-Q4 | ASM-07 — consent before health data; full deletion | **Yes.** | ✅ Approved |
| I2-Q5 | PD-05 — fixed questions, button answers | Will implement a **fine-tuned model**. Chose **option B: buttons plus own words** — the user may describe symptoms in their own words; the fine-tuned model turns them into structured answers; the user confirms with buttons. | ✅ Decided — replaces PD-05 |
| I2-Q6 | PD-06 — main AI and comparison | Main AI = **his fine-tuned model** (option B). It is compared against a simple rule-based baseline (AI-06). | ✅ Decided — replaces PD-06 |
| I2-Q7 | PD-12 — doses from age/weight bands copied from official leaflets, never calculated | **Yes.** | ✅ Approved |
| I2-Q8 | ASM-30 — baby (< 2) profile can be saved, no consultation | **Yes, with a message:** the app must say "you must see a doctor — do not rely on this app for your baby's health". | ✅ Approved (with message) |
| I2-Q9 | Remaining assumptions | Go through them one by one. | ⏳ In progress |
| I2-Q10 | ASM-08 — disclaimer accepted on first use, shown on results | **Yes**, with his wording: "For now, this app doesn't replace a doctor." | ✅ Approved (wording to review) |
| I2-Q11 | ASM-17 — "if not better after N days or worse, see a doctor" | **Yes.** | ✅ Approved |
| I2-Q12 | ASM-18 — all medicines unsafe → "ask a pharmacist", still show safe remedies | **Yes.** | ✅ Approved |
| I2-Q13 | ASM-19 — show excluded medicines and why | **Yes** — so the user sees the impact of the app and the difference it makes. Raises FR-34 from Could to Must. | ✅ Approved · FR-34 → M |
| I2-Q14 | ASM-15 — show main reasons | **Yes.** | ✅ Approved |
| I2-Q15 | ASM-13 — max 10 questions | **Change:** keep asking until the confidence is strong enough — **confidence-based, not a fixed number**. | ✅ Direction approved · cap value pending |
| I2-Q16 | ASM-04 — call button for 190 (SAMU) on emergency signs | **Yes.** | ✅ Approved |
| I2-Q17 | ASM-09/10 — sex and weight for adults | **Yes, broader:** at install, everyone fills a profile: **full name, age, sex, weight, height** — "every metric the app can use". | ✅ Approved · exact field list pending (data minimisation) |
| I2-Q17b | Addition to the profile | Add a section asking whether the person **uses recreational or misused substances** (examples given: THC, pregabalin, LSD). | ✅ Requested · handling of this sensitive data pending |
| I2-Q18 | ASM-02 — admin updates medicine data by uploading files, no new app version | **Yes.** | ✅ Approved |
| I2-Q19 | ASM-03 — clinical reviewer checks data offline, no login in v1 | Did not understand. | ⏳ Re-asked in plain words |
| I2-Q20 | ASM-11 — list + "other" free text for allergies, illnesses, medicines | **Yes.** | ✅ Approved |
| I2-Q21 | ASM-20 — weak internet = 3G level | Keep data use to what the app needs; **3G is OK**. | ✅ Approved |
| I2-Q22 | ASM-22 — doses always in digits 0–9, also in Arabic | Answered "no", then stated: **"even in Arabic use the digits 0 to 9 for doses"** — same as the assumption. | ✅ Approved (answer matches the assumption) |
| I2-Q23 | ASM-24 — Android first, iPhone later | **Yes.** | ✅ Approved |
| I2-Q24 | ASM-26 — AI target ~8/10 across the four illnesses | Did not understand the target. **Scope statement:** "I'm not working for 4 illnesses only — all possible illnesses a human can have, except fatal ones like cancer or Alzheimer." | ⚠️ **Contradicts I1-Q11** (confirmed four illnesses only) — decision needed |
| I2-Q25 | ASM-27 — Arabic at most 10 points worse than French | **No.** | ⏳ Clarifying: no gap at all, or a smaller gap? |

## Round 3 — 2026-11-03

| ID | Item | Answer | Status |
|---|---|---|---|
| I3-Q1 | Scope (resolves CF-07 between I1-Q11 and I2-Q24) | **20 illnesses**, the **most common** ones, chosen and ordered by how common they are. Not 8–10, not "all". | ✅ Decided · list proposed in chat, pending confirmation |
| I3-Q2 | Recreational/misused substances section — handling | **Approved:** optional, "prefer not to say" allowed, encrypted, used only for safety checks; "prefer not to say" → avoid risky medicines. | ✅ Approved |
| I3-Q3 | Who checks the medical data (ASM-03) | "The model I'm going to use." Later: scale to **doctors who cannot afford their own practice working inside the app**. | ⚠️ Misunderstanding — an AI model cannot validate medical data; re-explained in chat · future item F-02 |
| I3-Q4 | Arabic vs French (ASM-27) | **Arabic must work as well as French.** Target accepted: difference ≤ 5 points. | ✅ Approved (≤ 5 points) |
| I3-Q5 | Question limit (ASM-13) | When unsure, the app **keeps asking until the confidence is optimal** — no fixed number. | ✅ Approved · stop rule proposed in chat |
| I3-Q6 | Name field | **Full name.** | ✅ Approved |
| I3-Q7 | Disclaimer wording | Asked for suggestions that fit his vision. | ⏳ Options proposed in chat |
| I3-Q8 | Display order | **Natural remedies first**, then medicines. | ✅ Approved |
| I3-Q9 | The 20-illness list proposed in chat | **Accepted.** | ✅ Approved |
| I3-Q10 | Data validation by a pharmacist/doctor, not by the model; course data = DRAFT | **OK.** | ✅ Approved |
| I3-Q11 | Stop rule: stop when confident enough, or when no remaining question can raise confidence | **"It's confident enough."** | ✅ Approved |
| I3-Q12 | Disclaimer wording | **Option C:** "Your first step to feeling better, not a replacement for your doctor. When Sahti says *see a doctor*, please do." | ✅ Approved |
| I3-Q13 | ASM-01 — the self-medication problem is real (to be proven with numbers later) | **Yes.** | ✅ Approved |
| I3-Q14 | ASM-05 — pilot: ≥ 6 in 10 testers would use Sahti instead of an unnecessary visit | **Yes.** | ✅ Approved |
| I3-Q15 | ASM-06 — SUS ≥ 75 with ≥ 5 testers aged 40+; consultation ≤ 5 min | **Yes** — and easy for **non-technical users, including people who struggle to create a Facebook account on their own.** | ✅ Approved (strengthened) |
| I3-Q16 | ASM-26 — right illness ≥ 80 of 100 test cases, not much worse on any one illness | **Yes.** | ✅ Approved |
| I3-Q17 | ASM-28 — learn from labelled example cases from official guides; test on unseen cases | **Yes.** | ✅ Approved |
| I3-Q18 | ASM-25 — AI never receives name or contact; names removed from typed text | **Yes.** | ✅ Approved |
| I3-Q19 | ASM-23 — safety tests pass 100 % before every version | **Yes.** | ✅ Approved |
| I3-Q20 | ASM-21 — once hosted: 99 % availability, 100 simultaneous users | **Yes.** | ✅ Approved |
| I3-Q21 | ASM-29 — performance monitoring without personal data | **Yes.** | ✅ Approved |
| I3-Q22 | ASM-31 — own-words conversion precision ≥ 90 % (wrong answers worse than missed ones) | **Yes, I want it like that.** | ✅ Approved |

### Analyst notes on round 2
- **I2-Q1/Q2 conflict with:** Tunisian rules on prescription-only medicines (prescribing requires a doctor); antibiotic resistance; the product's own safety principle (`K3`, BR-06). For the four illnesses, antibiotics are only relevant for **bacterial** angine, which cannot be told apart from viral angine reliably from symptoms alone (doctors use a rapid throat test). A 60 % threshold also means up to 40 % of those results could be wrong. Alternatives proposed in chat; decision pending.
- **Future item F-01 (scaling):** Tunisia legalised telemedicine in 2022, with implementing texts on telemedicine acts in 2024. A realistic path to prescriptions is a **licensed doctor in the loop** (teleconsultation through the app), not the app prescribing by itself. To investigate with the Ministry of Health before scaling.
- **I2-Q5:** a fine-tuned model is compatible with button answers; a hybrid (user may describe symptoms in their own words, the fine-tuned model turns them into the structured answers, user confirms with buttons) is also possible. Decision pending.
- **I2-Q24 vs I1-Q11 (conflict CF-07):** on 2026-11-02 the stakeholder confirmed scope = four illnesses; on 2026-11-03 he stated scope = all non-fatal illnesses. Options presented in chat; decision pending.
- **I2-Q17b:** use of illegal substances is highly sensitive (legal risk to the user if leaked). Proposed handling in chat: optional, "prefer not to say" allowed, encrypted, used only for safety checks.

### Analyst notes on round 3
- **Future item F-02:** doctors without the budget for their own practice work through the app (pairs with F-01 telemedicine).
- **I3-Q3:** the AI model is what the clinical data is meant to *constrain*; it cannot be its validator. For the course, data prepared from official sources and labelled DRAFT; for real use, a licensed pharmacist or doctor must validate it (NFR-23).
- **I3-Q1 candidate list** drawn from NHS self-care / pharmacy minor-ailment lists plus the original four; frequency ranking approximate until a Tunisian source or a pharmacist confirms it.

## Round 4 — Architecture decisions — 2026-11-03

From [Decisions and quality scenarios](decisions-and-quality-scenarios.md).

| ID | Decision | Answer | Status |
|---|---|---|---|
| I4-Q1 | ADR-03 — keep question selection fast | **(a)** a fast trained model picks the questions | ✅ Decided |
| I4-Q2 | ADR-04 — one model or two | **His fine-tuned model reads the text; a simpler classifier decides** | ✅ Decided |
| I4-Q3 | ADR-05 — where the model runs | **His own server** | ✅ Decided |
| I4-Q4 | ADR-10 — mobile technology | **"The best one for my project"** → Flutter recommended and recorded (switch to React Native if he knows React better) | ✅ Decided by delegation |
| I4-Q5 | C-2 — reasons from the deciding model | Asked for an explanation; resolved by I4-Q2 (the classifier that decides also gives the reasons) | ✅ Resolved |

## Round 5 — Consistency audit answers — 2026-11-03

From *SDD — Consistency Audit 1*.

| ID | Item | Answer | Status |
|---|---|---|---|
| I5-Q0 | Fixes CA-01 – CA-05 (classifier framing, number reader, two data fields, home note) | "Yes" to the text reader as a sorting task (previous message); fixes applied as consequences | ✅ Applied |
| I5-Q1 | SC-01 — diarrhoea in children | **Only adults (18+) use the app; for a child, the parent handles it** (the parent is the user). | ✅ Recorded — combined with I5-Q2: the minimum age for diarrhoea advice is set per illness in the clinical data by the reviewer |
| I5-Q2 | V-2 — age and sex limits per illness | **Yes.** | ✅ Approved |
| I5-Q3 | V-3 — database for the demo | **SQLite**, "but the choice is yours; if PostgreSQL is best, go with it". | ✅ Decided by delegation: SQLite for the course demo, PostgreSQL from the pilot (same data-access layer) |
| I5-Q4 | V-4 — sign-up | **Email + password.** | ✅ Approved (note: tension with I3-Q15, see analyst notes) |
| I5-Q5 | V-5 — natural remedies | **Herbal products plus home care** (rest, fluids, steam, gargles…). | ✅ Approved — resolves OQ-04 (definition) |
| I5-Q6 | V-6 — starting values | **Stop at 85 % confidence** (starting value). The 90 % "still likely" value was not commented. | ✅ 85 % approved · 90 % stays Proposed |
| I5-Q7 | V-7 — trim additions | **Keep if they optimise the project, otherwise remove.** | ✅ Decided by delegation: remove tracing and the admin web page; defer multi-worker support to the pilot |
| I5-Q8 | V-8 — skin and eye problems | First: use a photo feature with the questions. **Final (2026-11-03): option (a)** — questions only in v1; photos as a future feature. | ✅ Decided — future item F-06 |
| I5-Q9 | V-6 — "still likely" = 90 % for the uncertain path | **OK with 90 %.** | ✅ Approved |

### Analyst notes on round 5
- **I5-Q4 vs I3-Q15:** email sign-up may be hard for users who cannot create a social-media account alone. Mitigations without scope change: one-screen sign-up, no email verification step required to start [Proposed], help text in FR/MSA.
- **I5-Q8:** photos were never excluded by any document (the audit's citation of "SRS §2.2 no imaging" was an error and is corrected). Photos conflict with the 500 KB data budget per consultation (SRS NFR-03), add highly sensitive images (faces, eyes, skin), need a labelled image dataset and an image model, and fall outside the 2026-11-04 deadline.

## Round 6 — Independent design-phase evaluation — 2026-11-03

From *SDD — Evaluation Run 1* (EV1), produced in a fresh session with *Prompt — Architecture Evaluation (Design Phase)*.

| ID | Item | Answer | Status |
|---|---|---|---|
| I6-Q0 | EV1 findings (2 Critical, 17 contradictions, red-team P1 – P5) | **"fix it do not make any mistakes"** | ✅ Fixes adopted by delegation where EV1 names a specific fix (FR-47 screening gate, pending-confirmation state, activation gate, FR-46 referral kept, API-19 failure guidance, privacy fixes, contradictions X-01 – X-17). Where EV1 offers a choice or adds new behaviour (P2 duration red flags, P3 re-confirmation, P4 uncoded items, P5 dialect terms, name lexicon, structured doses, audit-key deletion, model pinning), the change was written as a proposal and then approved in I6-Q1 – I6-Q10 |

| I6-Q1 | P3 — re-confirm a child's weight and ask "any new medicines?" at each consultation start | **Yes, both.** | ✅ Approved |
| I6-Q2 | P4 — uncoded medication or allergy item | **No medicines shown** (remedies + "ask a pharmacist"); brand names as synonyms. | ✅ Approved — closes OQ-15 for v1 |
| I6-Q3 | Dose stored as number + unit, FR/AR text generated | **Yes.** | ✅ Approved (ADR-22) |
| I6-Q4 | First-name list for redaction | **Yes.** | ✅ Approved (ADR-25) |
| I6-Q5 | Audit entries unlinkable after account deletion (per-user key) | **Yes.** | ✅ Approved (ADR-26); legal check OQ-12 still open |
| I6-Q6 | Same model version for a whole consultation | **Yes.** | ✅ Approved (ADR-23) |
| I6-Q7 | Dialect / Arabizi danger phrases, detection only | **Yes, detection only.** | ✅ Approved |
| I6-Q8 | Age/sex limits checked for every still-likely illness on an uncertain result | **Yes.** | ✅ Approved (FR-46) |
| I6-Q9 | Own-words speed target | **95 % within 5 s** on the 3G profile. | ✅ Approved → SRS NFR-02b |
| I6-Q10 | "More than N days → see a doctor" rule per illness | **Yes** (N set by the clinical reviewer). | ✅ Approved (SRS §8.7 rule 10) |

### Analyst notes on round 6
- Every EV1 finding was checked against the documents before fixing (an evaluator can be wrong): all 17 contradictions and the F-findings were confirmed at their cited lines. Outcome per finding: *SDD — Evaluation Run 1* §3.
- EV1 came from the same model family that wrote the design, so it is not an independent human review (EV1's own disclosure).

## Round 7 — Product owner's own design review — 2026-11-03

Walk-throughs with *Prompt — Owner Review (Walk-through)* (first-time user, parent in Arabic, danger sign in own words, returning user). Findings logged in SDD §8.3 as RV-27 – RV-35.

| ID | Item | Answer | Status |
|---|---|---|---|
| I7-Q1 | Child's weight not known exactly (RV-27) | Children are most at risk: "a kid's weight is 10 but the user typed 7 or 6". After the weight is entered ask **"Are you sure?"**; if **no**, "always count for the least" so the dose does not harm him. Typical error **± 2–3 kg** ("not everyone weighs himself daily"). | ✅ Decided — clinical reviewer to confirm the lower-band rule per medicine |
| I7-Q2 | Screens before the first question (RV-28) | **Merge the language and sign-up screens**, language choice **at the bottom**; keep the profile steps; ~15 screens on first use is acceptable "for someone who installs the app because they feel sick right now". | ✅ Decided |
| I7-Q3 | Emergency numbers (RV-29) | **190 is SAMU; 198 is civil protection.** Nearest night pharmacy / nearest hospital emergency: **later** (option b). | ✅ Decided — both numbers on emergency notices; "nearest place" → future F-07 |
| I7-Q4 | Danger sign behaviour (RV-30) — **reopens I1-Q11 (danger → no medicine), BR-02, FR-18** | "When the situation is dangerous you can tell them to see a doctor but **continue** with them … give a notice so they know it requires a doctor but **do not stop the consultation**." Both levels continue, "remembering the danger of the situation": URGENT → red "see a doctor"; EMERGENCY → "the situation is dangerous" + numbers of SAMU and civil protection. The result "should not change". Analyst's recommendation (keep stopping) was given and declined. | ✅ Decided by the stakeholder against the analyst's recommendation — risk recorded (RE R-17). *(Changed by `I10-Q6` for the signs that can be fatal: they end the consultation.)* |
| I7-Q5 | Tunisian dialect in own words (RV-31) | Understanding dialect: **yes, but later**; keep v1 as it is. | ✅ Future F-08 |
| I7-Q6 | Expired consultation (RV-32) | After it expires, when he opens the app **it should tell him what happened**. History list and same-illness-again handling: fine as they are. | ✅ Decided |
| I7-Q7 | Facilitator observations (AI) | Accepted all three: Home target mismatch (RV-33), missing screens for danger confirmation and start checks (RV-34), undo a wrong tap (RV-35). | ✅ Accepted by the owner |

Answers judged fine as designed (no change): sign-up email (people in his family have one), question wording for a child ("هل لديك حمى؟" is fine), "I feel sick" label, creating a child profile first, result layout with Western digits, history list, connection-lost message.

## Round 8 — App review — 2026-12-22

Claude reviewed the running app and reported four safety gaps. The owner's answer: "fix the four red problems". The wording below is the analyst's.

| ID | Item | Answer | Status |
|---|---|---|---|
| I8-Q1 | A chronic illness typed as free text ("insuffisance cardiaque") did not withhold medicines, while an unknown medicine or allergy did (`I6-Q2`). The profile screen already said that any free-text item does | **Fix it:** no medicine while any profile item is uncoded, illnesses included. Remedies stay | ✅ Decided; extends `I6-Q2`. The clinical reviewer to confirm whether it is too strict |
| I8-Q2 | High blood pressure and breastfeeding had no rule, so ibuprofen was still offered (US-07) | **Fix it:** two DEMO rules withhold it (CR10, CR11) | ✅ Demo data only; the clinical reviewer decides the real rules |
| I8-Q3 | The stop rule could end a consultation before the questions of a prescription pattern were asked | **Fix it:** ask them first (FR-43, FR-16) | ✅ Decided |
| I8-Q4 | Common ways of writing chest pain and trouble breathing were not danger words | **Fix it:** phrases added to the DEMO list | ✅ Demo data only; the clinical reviewer completes the list (OQ-05) |

## Round 9 — 20 illnesses — 2026-12-22

The owner: "i dont want the app to cover only 5 illnesses". The list was already accepted (`I3-Q9`). The wording below is the analyst's.

| ID | Item | Answer | Status |
|---|---|---|---|
| I9-Q1 | Cover the 20 illnesses of RE §1.1 instead of 5 | **Yes.** New DRAFT data version `demo_v2`. Its 15 new illnesses are drafted from public health pages, with no new medicine, dose or contraindication | ✅ Decided. The content is unvalidated until the clinical reviewer signs it (NFR-23) |
| I9-Q2 | PD-18 does not say what happens when "out of scope" holds more than 10 %: the still-likely set can then never reach 90 %, so every illness was in it, with all its danger questions | *Analyst's choice:* 90 % of the probability **the illnesses hold together** | ✅ Accepted by the owner (2026-12-31) |
| I9-Q3 | A man was asked about period pain | *Analyst's choice:* a question that only concerns illnesses of the other sex is not asked and counts as "no". Age limits still never filter anything, so a girl under the limit is asked and referred (FR-46) | ✅ Accepted by the owner (2026-12-31) |

## Round 10 — Full code review — 2026-12-26

Claude reviewed the merged app and reported four safety gaps and the bugs users can see. The owner's answer: "Yes fix it". The wording below is the analyst's.

| ID | Item | Answer | Status |
|---|---|---|---|
| I10-Q1 | Common ways of writing a danger sign raised no question, and vomiting blood had no sign | **Fix it:** 49 phrases, and an EMERGENCY sign drafted from nhs.uk | ✅ Demo data only; the clinical reviewer confirms the sign, its level and the phrases (OQ-05) |
| I10-Q2 | Allergies, illnesses and medicines could be left blank | **Fix it:** an item or an explicit "none" (§6.2). A profile saved before with a blank list gets no medicine until it is completed | ✅ Decided |
| I10-Q3 | An older form could overwrite a newer profile | **Fix it.** *Analyst's choice:* `version` required in API-14, 409 with a new code, `E-CONS-007` | ✅ Accepted by the owner (2026-12-31) |
| I10-Q4 | A girl's profile saved before she was 12 had no pregnancy answer | **Fix it:** a missing answer at 12 – 55 counts as "not sure" (FR-12), and the app asks for it first | ✅ Decided |
| I10-Q5 | FR-07 says nothing about a child who turns 18 | *Analyst's choice:* the profile stays a child's profile and can be edited, with the adult ranges. It does not become an account of its own | ✅ Accepted by the owner (2026-12-31) |
| I10-Q6 | After a confirmed EMERGENCY sign, medicines are still listed under the notice (`I7-Q4`). Example: vomiting blood with a sore throat still lists ibuprofen | "Not every case like that; for vomiting blood **do not continue**, like **only fatal signs**." The owner then chose the signs from a list: trouble breathing; chest pain on effort; stiff neck; sudden very strong headache; confusion; swollen face, lips or tongue; rash all over the body or fainting; coughing up blood; vomiting blood. These **end the consultation**: 190 / 198, no illness, no remedy, no medicine. Every other sign keeps the notice and continues (`I7-Q4`) | ✅ Decided by the owner. Reverses `I7-Q4` for these nine signs. The list is DRAFT data; the clinical reviewer confirms it (OQ-05, R-17) |

## Round 11 — Longer lists, recognised when typed — 2026-12-26

After testing the app by hand, the owner asked for "every possible" recognised illness, allergy and medicine, and that "even after typing it to the text the system recognize it". The wording and the choices below are the analyst's. The owner accepted them on 27, 30 and 31 December, as the last column says; the medical content still waits for the clinical reviewer.

| ID | Item | Answer | Status |
|---|---|---|---|
| I11-Q1 | Which text is recognised? | *Analyst's reading:* the free-text field of the three profile lists (FR-11), not the description of the symptoms. The writing may differ (capitals, accents, article, strength and form of a medicine); a misspelt name is only proposed, never chosen for the user | ✅ Accepted by the owner (2026-12-31) |
| I11-Q2 | What may the app offer to someone with a newly listed item? | *Analyst's choice, on the safe side:* an item **named in the official leaflet** of a medicine of the app withholds that medicine. A serious illness, or a medicine the analyst could not classify, is recognised but **withholds every medicine** until a pharmacist decides (`checked = false`) | ✅ Accepted by the owner on 2026-12-27 (merge of #38): the strict leaflet rule, and no medicine for a name nobody has checked. DRAFT data; the clinical reviewer decides (OQ-02, OQ-05) |
| I11-Q4 | Someone who writes « je suis confus » or « un mal de tête soudain et très fort » was not asked the danger question first | *Completes `I10-Q1` ("Yes fix it"):* 81 phrases in French and Arabic. Every sign that ends the consultation now has phrases in both languages | 🟡 DRAFT data; the clinical reviewer confirms them (OQ-05) |
| I11-Q5 | Common ways of saying a symptom were not read, so the patient had to answer every question | *Analyst's choice, demo data:* 67 keywords in French, Arabic and Tunisian; nothing is read from the past, a vaccine or an illness name. Each reading is still confirmed by the user (FR-41) | 🟡 DRAFT data; replaced by the real text reader (OQ-07) |
| I11-Q6 | An emergency written in the user's own words was often missed: of 364 ways of describing a danger sign, the 196 phrases found 66 | *Analyst's choice, on the safe side:* 163 word groups (« visage|lèvre* + gonfl*|enfl* ») find the words in any order. Four signs are added for what only the text can reveal: signs of a stroke, convulsions, poisoning or overdose, thoughts of self-harm. They end the consultation like the nine of `I10-Q6` | ✅ The four signs that end the consultation are accepted by the owner (2026-12-27, merge of #38). DRAFT data; the clinical reviewer confirms the words (OQ-05) |
| I11-Q7 | A simulation showed four problems. A runny nose or a sore throat **alone** took over 20 questions and ended with "see a doctor". Someone outside the 20 illnesses answered up to 53 questions. Nausea and dizziness without a journey gave "motion sickness"; a fever with a headache gave "tension headache". A fever was not asked with constipation, back pain, period pain, a mouth ulcer or an insect bite | *Analyst's choice, demo data:* 50 probabilities corrected; the questions stop when "outside the list" reaches 70 %, after four danger questions; a fever with those five illnesses shows "see a doctor" (FR-43) | ✅ The stop at 70 % is accepted by the owner (2026-12-27, merge of #38). DRAFT data; the clinical reviewer confirms the values (OQ-05) |
| I11-Q8 | Someone with a sore throat **and** diarrhoea got a result about the throat, and nothing about the diarrhoea | *Analyst's choice:* the result names the symptoms it does not explain, and advises another consultation or a doctor. One illness per result stays the rule | ✅ Accepted by the owner (2026-12-31) |
| I11-Q9 | « Votre fièvre dépasse-t-elle 39 °C ? » was asked after « Avez-vous de la fièvre ? Non », and « le problème touche-t-il la gorge ? » after « mal à la gorge » | *Analyst's choice:* two optional columns of `questions.csv`, `implies` and `onlyIf`, settle such questions. The added answers are not stored, and a danger question that can be fatal is never skipped | ✅ Accepted by the owner (2026-12-31) |
| I11-Q10 | "like even after typing it to the text the system recognize it" (owner, see I11-Q1): « je suis diabétique et j'ai mal à la gorge » was read for the sore throat only, and ibuprofen was offered | *Analyst's choice, on the safe side:* the illnesses, allergies and medicines named in the description count for this result, exactly as if they were in the profile. The result names them and advises to add them; the profile is never changed. A name after "pas" or "sans", an everyday word (« ضغط ») and a food without "allergique" are left out. The everyday name of a group (« anti-inflammatoires ») counts as a medicine of that group; « antibiotiques » withholds every medicine until the name is known, as in the profile | ✅ Accepted by the owner (2026-12-27, merge of #38) |
| I11-Q11 | Ten warning signs that do not stop the consultation had no word at all: « j'ai la diarrhée et un mal de ventre insupportable » gave a result without "see a doctor" (found on 2026-12-26) | *Analyst's choice, on the safe side:* words in French, Arabic and Tunisian for six of them (very strong belly pain, unable to walk or move a limb, dehydration, burn with blisters, large burn, spreading redness). The sign's own question is asked at once; after "yes" or "I don't know" the warning is shown and the consultation goes on. High fever and duration are read as numbers. A very large mouth ulcer and a red scalp stay asked by their question only | ✅ Accepted by the owner (2026-12-31). DRAFT data; the clinical reviewer confirms the words (OQ-05) |
| I11-Q12 | Ibuprofen 200 mg was shown as "morning, midday, evening" **and** "at least 8 h between two doses", which nobody can follow (found on 2026-12-27) | **6 hours** (owner, 2026-12-27), the interval of the official leaflet. The dose stays 1 tablet, 3 times a day, 3 days at most. A test now refuses a schedule that cannot be followed | ✅ Demo data, still DRAFT; the pharmacist confirms |
| I11-Q13 | "make sure the data of the users is protected emails passwords medical records all of them and the user could reset his password after getting a verification by his email" (owner, 2026-12-27) | **Yes to both.** Emails are sealed too, and nothing in a stolen database can be guessed. A forgotten password is changed with a code sent by email. *Analyst's choices:* 8 digits, 15 minutes, 5 tries, 3 codes an hour; the most common passwords are refused; without a mailbox the message goes to a folder on the computer. See ADR 0014. This resolves the rest of OQ-13 | ✅ Implemented; the owner sets the real mailbox |
| I11-Q14 | Measured on simulated people (2026-12-27): when the illness is **not** one of the twenty, one person out of four was told one of them, and one out of nine saw a medicine | *Analyst's choice, on the safe side, for the owner to accept or refuse:* the app now starts from "3 people out of 10 have something else" (1 out of 10 before), and stops at 90 % for "outside the list" (70 % before, `I11-Q7`). 83 % of these people are now sent to a doctor (71 % before) and a third fewer see a medicine. The price: 2 points fewer of the known illnesses are named; they get "see a doctor" | ✅ Accepted by the owner on 2026-12-30 ("Yes, merge it"). DRAFT values; the clinical reviewer confirms them |
| I11-Q15 | Which model will be trained as text reader (OQ-07)? In the bake-off of 2026-12-13, 92 % of what mmBERT-base read was right, against 82 to 84 % for XLM-R-base | **mmBERT-base** (owner, 2026-12-31). Nothing changes in the app: the keyword reader stays until there are 1,000 reviewed descriptions to train on ([ADR 0012](../decisions/0012-text-reader-base-model.md)) | ✅ Decided by the owner |
| I11-Q3 | Searching while typing | *Analyst's choice:* a new request, API-30, with the text in its body and its own limit of 240 per minute | ✅ Accepted by the owner (2026-12-31) |
