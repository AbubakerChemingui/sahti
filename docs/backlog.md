# Product backlog

**Method:** Kanban, one person ([why](submission/proposal.md#6-methodology-kanban)). The live board is on GitHub: [issues](https://github.com/AbubakerChemingui/sahti/issues) are the cards, [milestones](https://github.com/AbubakerChemingui/sahti/milestones) group them, and a pull request closes its card when it is merged. The issues were opened on 2026-12-27, for the work that remained on that day; the work before that is in the [pull requests](https://github.com/AbubakerChemingui/sahti/pulls?q=is%3Apr+is%3Aclosed) and the [changelog](CHANGELOG.md).

- [1. What is next](#1-what-is-next): the prioritised list.
- [2. User stories](#2-user-stories): what is built, and where it is checked.
- [Requirements and their tests](traceability.md): the same for all 91 requirements.

## 1. What is next

In order inside each milestone. **Priority** is MoSCoW. **Size:** S = 1 day or less, M = 2 to 4 days, L = 1 to 2 weeks, XL = more. 👤 = only Abubaker can do it.

| # | Card | Priority | Size | Requirements |
|------|----------------------------------------|-----------|--------|----------------------|
| | **[M4 Final submission](https://github.com/AbubakerChemingui/sahti/milestone/1)** | | | |
| [#46](https://github.com/AbubakerChemingui/sahti/issues/46) | Check the UML diagrams against the code | Must | S | — |
| [#42](https://github.com/AbubakerChemingui/sahti/issues/42) | Measure speed, data use and 100 consultations at once | Should | S | NFR-01 – NFR-03, NFR-05 |
| [#43](https://github.com/AbubakerChemingui/sahti/issues/43) | Measure fairness: French and Arabic, age bands, women and men | Should | S | AI-11 |
| [#44](https://github.com/AbubakerChemingui/sahti/issues/44) | Model card, data sheet and responsible AI checklist | Should | S | AI-17 |
| [#45](https://github.com/AbubakerChemingui/sahti/issues/45) | Split `main.py` into one module per group of endpoints | Should | M | — |
| [#47](https://github.com/AbubakerChemingui/sahti/issues/47) | 👤 Slides: new numbers, then export to PDF | Must | S | — |
| [#48](https://github.com/AbubakerChemingui/sahti/issues/48) | 👤 Ethics reflection, proposal and honesty statement in my own words | Must | S | — |
| [#49](https://github.com/AbubakerChemingui/sahti/issues/49) | 👤 Try the app on a real phone; Arabic read by a native speaker | Must | S | NFR-13, FR-38 |
| [#50](https://github.com/AbubakerChemingui/sahti/issues/50) | 👤 Rehearse the defence and record the demo | Must | S | — |
| | **[M5 Data reviewed by a pharmacist](https://github.com/AbubakerChemingui/sahti/milestone/2)** | | | |
| [#51](https://github.com/AbubakerChemingui/sahti/issues/51) | 👤 Review session with the pharmacist | Must | L | NFR-23, OQ-01 – OQ-05 |
| [#52](https://github.com/AbubakerChemingui/sahti/issues/52) | Decide the substance-use question | Should | S | FR-44, OQ-17 |
| [#53](https://github.com/AbubakerChemingui/sahti/issues/53) | One "see a doctor after" duration per illness | Should | S | SRS §8.7 |
| | **[M6 Trained models](https://github.com/AbubakerChemingui/sahti/milestone/3)** | | | |
| [#54](https://github.com/AbubakerChemingui/sahti/issues/54) | Collect 1,000 reviewed descriptions in French and Arabic | Must | XL | AI-12, AI-20 |
| [#55](https://github.com/AbubakerChemingui/sahti/issues/55) | Fine-tune the text reader | Must | L | AI-19, AI-20 |
| [#56](https://github.com/AbubakerChemingui/sahti/issues/56) | Train and calibrate the illness classifier | Must | L | AI-05 – AI-07 |
| | **[M7 Android pilot](https://github.com/AbubakerChemingui/sahti/milestone/4)** | | | |
| [#57](https://github.com/AbubakerChemingui/sahti/issues/57) | Flutter app for Android | Must | XL | NFR-20 |
| [#61](https://github.com/AbubakerChemingui/sahti/issues/61) | 👤 Legal check before any public release | Must | M | NFR-22, OQ-12 |
| [#58](https://github.com/AbubakerChemingui/sahti/issues/58) | 👤 Usability test with five people aged 40 or more | Should | M | NFR-11, NFR-12 |
| [#59](https://github.com/AbubakerChemingui/sahti/issues/59) | Hosting, 30-day logs and alerts | Should | M | NFR-04, OQ-08 |
| [#60](https://github.com/AbubakerChemingui/sahti/issues/60) | Confirm the email address at sign-up | Should | S | FR-01 |

## 2. User stories

The user stories come from the [Requirements Elicitation document §9](reference/RE.md). Their acceptance criteria are written as Given/When/Then; the matching FR/NFR requirements are in the [SRS](reference/SRS.md). The course demo of 2026-11-04 ran the first version of them; see [ADR 0004](decisions/0004-mvp-web-client-and-technical-choices.md) for what is simplified.

| Story | Priority | Status | Where it is checked |
|------------------|-----------|----------------------------------------|----------------------------------|
| **US-01 Account**: sign-up with 18+, consent and disclaimer; under 18 refused | Must | ✅ Done. Language choice at the bottom of the sign-up screen; login and logout; a forgotten password changed with a code sent by email (I11-Q13); account deletion (`DELETE /me`, API-09). The address itself is not confirmed yet: [#60](https://github.com/AbubakerChemingui/sahti/issues/60) | `test_api.py::test_register_validation_and_login`, `test_profile_needs_consent`, `test_api09_delete_me_erases_every_trace_of_the_user` |
| **US-02 My profile**: allergies, conditions, medicines; free text allowed | Must | ✅ Done. 1,020 names recognised, with brands and Arabic names, suggested while typing (I11-Q1). An unknown medicine, allergy or illness blocks all medicines (I6-Q2, I8-Q1). An older form cannot erase what another device added (I10-Q3) | `test_profile_validation`, `test_i11q1_a_typed_name_is_recognised`, `test_uncoded_medication_blocks_every_medicine_but_keeps_remedies`, `test_i10q3_an_outdated_form_cannot_erase_an_allergy` |
| **US-03 Child profile**: weight required; under 2 → doctor | Must | ✅ Done. "Are you sure of this weight?" → lower dose band (I7-Q1); under 2 years → `REFERRAL_AGE` without questions | `test_uncertain_child_weight_uses_the_lower_band`, `test_baby_profile_is_referred_and_acknowledged` |
| **US-04 Guided questions**: one at a time, adaptive, stop when confident, resume | Must | ✅ Done. The question that tells the most comes next; stop at 85 % for an illness, at 70 % for "outside the list" (I11-Q7); nothing is asked that an answer already settles (I11-Q9); back button (RV-35); resume from Home or History; expiry after 24 h with a one-time message (RV-32) | `test_each_demo_illness_is_reached…`, `test_i11q7_the_main_symptom_alone_is_enough`, `test_fr13_starting_again_returns_the_unfinished_consultation`, `test_expired_consultation_is_reported_once` |
| **US-05 Danger signs**: dangerous → notice with 190 / 198, kept on every screen | Must | ✅ Done. URGENT = "see a doctor"; EMERGENCY = 190 and 198. Thirteen signs that can be fatal end the consultation with nothing to take (I10-Q6, I11-Q6); any other one lets it continue (I7-Q4). The notice names the sign and is never removed, not even by undo | `test_i10q6_a_fatal_sign_ends_it_with_no_illness_no_medicine_no_remedy`, `test_urgent_notice_persists_and_consultation_continues`, `test_undo_keeps_the_danger_notice`, `test_fr18_the_notice_says_which_sign_was_found` |
| **US-06 Likely illness** with confidence and reasons; below 60 % → uncertain | Must | ✅ Done. The answers that weighed most, strongest first; what the result does not explain is named (I11-Q8); UNCERTAIN keeps only what suits every illness still likely; out of scope → referral | `test_fr21_the_reasons_are_the_strongest_answers_first_and_at_most_four`, `test_uncertain_result_only_gives_items_common…`, `test_no_symptom_matches_gives_out_of_scope…` |
| **US-07 Safe medicine, dose and timing** | Must | ✅ Done (DRAFT data). 134 contraindication rules; same ingredient not doubled; exact dose band, moments, spacing and maximum days, and when to see a doctor | `test_allergy_blocks…`, `test_pregnancy_yes_or_not_sure…`, `test_child_gets_the_exact_syrup_band`, `test_what_the_patient_reads.py`; one generated case per rule and per dose-band edge in `test_safety_per_item.py` |
| **US-08 Natural remedies**, shown first, with their own safety rules | Must | ✅ Done. Remedies come before medicines (FR-45); steam and gargle blocked under 6 years; honey withheld from a diabetic | `test_fr45_remedies_come_before_medicines…`, `test_steam_is_blocked_for_young_children`, `test_i11q2_honey_is_withheld_from_a_diabetic_and_from_an_allergic_person` |
| **US-09 History** with date and result | Should | ✅ Done. Newest first, 20 at a time; a past result stays as it was shown | `test_fr36_the_history_shows_the_newest_consultation_first`, `test_fr35_fr37_a_past_result_stays_as_it_was_shown` |
| **US-10 Language**: FR and MSA, RTL, digits 0–9 | Must | ✅ Done (web). Switch on sign-up and in Settings, also during a consultation. The Arabic waits for a native reader: [#49](https://github.com/AbubakerChemingui/sahti/issues/49) | `test_fr38_the_next_question_is_in_the_new_language`, `test_missing_arabic_text_is_refused` |
| **US-11 My own words**: converted answers confirmed; danger words confirmed first | Must | ✅ Done with a keyword reader; the fine-tuned one is [#55](https://github.com/AbubakerChemingui/sahti/issues/55). Illnesses, allergies and medicines written in the text count too (I11-Q10). Names, emails and phones are removed first | `test_own_words_are_only_used_after_confirmation`, `test_danger_words_are_confirmed_before_any_conversion`, `test_what_is_written_withholds_the_medicines_that_the_profile_would_withhold` |
| **US-12 Prescription needed** | Should | ✅ Done. The questions of a pattern that can still match are asked before the result; message at the top; no prescription medicine named | `test_prescription_pattern_sets_the_flag`, `test_safety_gaps.py` |

### Behind the stories

| Item | Priority | Status | Where it is checked |
|------------------|-----------|----------------------------------------------|----------------------------|
| Clinical data import and activation (UC-06, FR-39, FR-40) | Must | ✅ Done. API-22 – API-25 with per-row errors, the FR-39 gate (DRAFT, coverage, model, suite at 100 %), an atomic switch with its audit event, ADMIN role and command-line tool (ADR 0005). §8.7 rule 10 is [#53](https://github.com/AbubakerChemingui/sahti/issues/53) | `test_admin_api.py`, `test_admin_cli.py`, `test_safety_suite_runtime.py`, `test_clinical_data.py` |
| API hardening (SEC-01, SEC-02, SEC-07 – SEC-09, SEC-12, SEC-13, §9.1, §14.3) | Must | ✅ Done. 15-minute access token and rotating 30-day refresh token with reuse detection; lockout; rate limits shared by every server process; 1 MB body limit; browser protections on every reply; hashed ids in the security log; weak secrets refused in a public deployment; strict schemas; `Idempotency-Key` (ADR 0006) | `test_auth_hardening.py`, `test_request_contract.py`, `test_hardening.py` |
| Stored data and password reset (NFR-06, NFR-07, SEC-06, SEC-07, API-04, API-31) | Must | ✅ Done. Emails and health records sealed, each in its own place; no hash that can be guessed; deleted data overwritten; keys made at the first start; common passwords refused; reset by a code of 8 digits that says nothing about who has an account (ADR 0014) | `test_data_at_rest.py`, `test_password_reset.py`, `password-reset.spec.js` |
| Audit events and disclaimer versions (SEC-14, FR-04, FR-05, API-08, AC-04) | Must | ✅ Done. Consent, disclaimer and account deletion are audited under a pseudonym that dies with the account. Every danger notice is audited with its sign codes only. A new disclaimer version blocks the app until it is acknowledged (ADR 0007) | `test_audit_and_disclaimer.py`, `disclaimer.spec.js` |
| Logs and metrics (NFR-OBS-01, NFR-OBS-02, §15) | Must | 🟡 Partly. One structured event per request and step, without personal data; the §15.2 metrics and alerts come from the log (ADR 0010). Where logs are kept 30 days and how alerts reach someone wait for the host: [#59](https://github.com/AbubakerChemingui/sahti/issues/59) | `test_observability.py` |
| API contract (NFR-19a, §9, §14) | Must | ✅ Done. `docs/api/openapi.json` is generated from the code, CI fails when it is out of date, and a scenario through every endpoint checks each reply against it (ADR 0008) | `test_openapi_contract.py` |
| Trained classifier and fine-tuned text reader (§10) | Must | 🟡 Bake-off run (`ml/text_reader/`, 300 draft descriptions, frozen test set): mmBERT-base proposed in [ADR 0012](decisions/0012-text-reader-base-model.md). It finds less than the keyword reader, so the app keeps that one. Next: [#54](https://github.com/AbubakerChemingui/sahti/issues/54) – [#56](https://github.com/AbubakerChemingui/sahti/issues/56) | `test_text_reader_bakeoff.py` |
| 20 illnesses with pharmacist-reviewed data | Must | 🟡 All 20 are covered by DRAFT data (`demo_v2`, [ADR 0013](decisions/0013-twenty-illnesses-draft-data.md)); none is reviewed. Next: [#51](https://github.com/AbubakerChemingui/sahti/issues/51) | `test_twenty_illnesses.py`, `test_review_pack.py` |
| Flutter Android app (design ADR-10) | Must | ⏳ Not started. The web client stands in (ADR 0004): [#57](https://github.com/AbubakerChemingui/sahti/issues/57) | — |
