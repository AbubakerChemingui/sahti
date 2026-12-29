# Requirements and their tests

Every requirement of the [SRS](reference/SRS.md), whether it is built, and the tests that check it. Why each one exists is in the traceability matrices of [RE §16](reference/RE.md) and [SRS §18](reference/SRS.md); what comes next is in the [backlog](backlog.md).

✅ built and tested · 🟡 partly · ⏳ not built, or not measured yet

**75 of 91 done, 10 partly, 6 open.**

`backend/tests/test_traceability.py` keeps this page honest: it fails when a requirement is missing, when a test named here does not exist, or when a requirement is marked done without a test. Names ending in `.spec.js` are browser tests in `e2e/tests/`.

## Functional requirements

| ID | Requirement | Status | Tests | Note |
|---|---|---|---|---|
| FR-01 | Create an account | ✅ | `test_api.py::test_register_validation_and_login`<br>`test_hardening.py::test_t1_two_sign_ups_with_one_email_make_one_account_and_no_server_error`<br>`test_password_reset.py::test_a_forgotten_password_is_replaced_with_the_code_of_the_message`<br>`password-reset.spec.js` | The address is not confirmed at sign-up → [#60](https://github.com/AbubakerChemingui/sahti/issues/60) |
| FR-02 | Adults only | ✅ | `test_api.py::test_register_validation_and_login`<br>`test_request_contract.py::test_codes_with_their_own_meaning_are_kept` |  |
| FR-03 | Consent before health data | ✅ | `test_api.py::test_profile_needs_consent`<br>`test_audit_and_disclaimer.py::test_consent_given_later_is_recorded_under_the_consent_id_returned`<br>`test_request_contract.py::test_consent_is_checked_before_a_health_data_body` |  |
| FR-04 | Withdraw consent and delete account | ✅ | `test_api.py::test_api09_delete_me_erases_every_trace_of_the_user`<br>`test_audit_and_disclaimer.py::test_deleting_the_account_records_the_withdrawal_and_the_deletion`<br>`test_data_at_rest.py::test_a_deleted_account_is_gone_from_the_file_too` |  |
| FR-05 | Disclaimer acknowledgement | ✅ | `test_audit_and_disclaimer.py::test_a_new_disclaimer_version_blocks_until_it_is_acknowledged`<br>`test_audit_and_disclaimer.py::test_api_08_acknowledges_the_current_version_only`<br>`disclaimer.spec.js` |  |
| FR-06 | Self profile at first setup | ✅ | `test_api.py::test_profile_validation`<br>`test_hardening.py::test_t2_two_saves_at_once_make_one_own_profile`<br>`disclaimer.spec.js` |  |
| FR-07 | Child profiles | ✅ | `test_review_fixes.py::test_a_child_profile_still_cannot_be_created_for_or_moved_to_an_adult`<br>`test_review_fixes.py::test_a_child_who_turned_18_can_still_be_edited`<br>`profile-form.spec.js` |  |
| FR-08 | Profile fields | ✅ | `test_api.py::test_profile_validation`<br>`test_review_fixes.py::test_fr08_an_empty_list_needs_an_explicit_none` |  |
| FR-09 | Weight required for children | ✅ | `test_request_contract.py::test_profile_fields_must_have_their_json_type`<br>`test_request_contract.py::test_the_weight_reconfirmed_before_a_consultation_has_the_profile_range`<br>`hostile.spec.js` |  |
| FR-10 | Weight required for adults | ✅ | `test_api.py::test_profile_validation`<br>`test_hardening.py::test_t6_a_weight_is_kept_to_100_grams_and_never_rounded_up` |  |
| FR-11 | List plus free text | ✅ | `test_recognised_lists.py::test_i11q1_a_typed_name_is_recognised`<br>`test_recognised_lists.py::test_fr11_a_typed_text_is_saved_as_the_terms_it_names`<br>`test_safety_engine.py::test_uncoded_medication_blocks_every_medicine_but_keeps_remedies`<br>`test_safety_gaps.py::test_i8q1_an_unknown_illness_withholds_every_medicine_and_keeps_remedies` |  |
| FR-12 | Pregnancy and breastfeeding | ✅ | `test_review_fixes.py::test_fr12_a_missing_pregnancy_answer_counts_as_not_sure`<br>`test_review_fixes.py::test_fr12_a_girl_who_turns_12_is_asked_and_gets_no_ibuprofen_before_that`<br>`test_review_fixes.py::test_fr12_only_a_plain_no_opens_a_medicine_that_pregnancy_forbids` |  |
| FR-13 | Start a consultation for one profile | ✅ | `test_review_fixes.py::test_fr13_starting_again_returns_the_unfinished_consultation`<br>`test_review_fixes.py::test_fr13_a_resumed_consultation_uses_the_profile_as_it_is_now` |  |
| FR-14 | No advice under 2 years | ✅ | `test_safety_engine.py::test_fr14_under_two_years_is_referred_without_any_question`<br>`test_safety_fixed_groups.py::test_tc_safe_age_1y11m_is_referred_without_any_question`<br>`test_safety_fixed_groups.py::test_tc_safe_age_exactly_2y_starts_the_consultation` |  |
| FR-15 | Adaptive questions, one at a time | ✅ | `test_api.py::test_full_consultation_with_own_words_and_history`<br>`test_twenty_illnesses.py::test_a_cold_is_not_asked_about_burns_or_bladder_control`<br>`test_questions_and_results.py::test_i11q9_no_question_about_something_the_user_does_not_have` |  |
| FR-16 | Ask until confident enough | ✅ | `test_questions_and_results.py::test_i11q7_the_main_symptom_alone_is_enough`<br>`test_questions_and_results.py::test_i11q7_someone_outside_the_list_is_told_so_sooner`<br>`test_classifier_speedup.py::test_fr16_question_choice_is_unchanged` |  |
| FR-17 | Danger-sign check after every answer | ✅ | `test_what_the_patient_reads.py::test_fr17_the_danger_level_is_the_highest_of_the_signs_and_never_goes_down`<br>`test_safety_engine.py::test_unsure_counts_as_a_danger_answer`<br>`test_safety_suite_runtime.py::test_a_danger_sign_that_can_never_fire_is_a_coverage_gap` |  |
| FR-18 | Danger-sign notice | ✅ | `test_review_fixes.py::test_i10q6_a_fatal_sign_ends_it_with_no_illness_no_medicine_no_remedy`<br>`test_review_fixes.py::test_i10q6_every_other_sign_keeps_the_notice_and_continues`<br>`test_danger_words.py::test_fr18_the_notice_says_which_sign_was_found`<br>`review-fixes.spec.js` |  |
| FR-19 | Out of scope | ✅ | `test_safety_engine.py::test_no_symptom_matches_gives_out_of_scope_referral_without_medicines`<br>`test_safety_fixed_groups.py::test_tc_safe_oos_out_of_scope_gives_no_advice_whatever_the_profile` |  |
| FR-20 | Likely illness with confidence | ✅ | `test_twenty_illnesses.py::test_a_typical_case_finds_the_illness`<br>`test_safety_engine.py::test_each_demo_illness_is_reached_with_medicines_and_remedies`<br>`result-screen.spec.js` |  |
| FR-21 | Reasons for the result | ✅ | `test_what_the_patient_reads.py::test_fr21_the_reasons_are_the_strongest_answers_first_and_at_most_four`<br>`test_twenty_illnesses.py::test_the_added_answer_is_never_a_reason_shown_to_the_user`<br>`result-screen.spec.js` |  |
| FR-22 | Uncertain result with limited safe treatment | ✅ | `test_safety_fixed_groups.py::test_tc_safe_uncertain_threshold_is_60`<br>`test_safety_fixed_groups.py::test_tc_safe_uncertain_two_illnesses_give_only_what_both_share`<br>`test_safety_engine.py::test_uncertain_result_only_gives_items_common_to_the_still_likely_set` |  |
| FR-23 | Resume an interrupted consultation | ✅ | `test_review_fixes.py::test_fr23_an_expired_consultation_is_closed_whatever_opens_it`<br>`test_security_suite.py::test_tc_rel_02_a_server_killed_mid_consultation_loses_nothing_and_the_consultation_resumes`<br>`review-fixes.spec.js` |  |
| FR-24 | Approved list only | ✅ | `test_safety_engine.py::test_classifier_output_contains_only_illness_codes`<br>`test_twenty_illnesses.py::test_an_illness_without_a_sourced_medicine_shows_remedies_and_no_medicine` |  |
| FR-25 | OTC only | ✅ | `test_what_the_patient_reads.py::test_fr25_a_prescription_medicine_never_reaches_the_result`<br>`test_clinical_data.py::test_non_otc_medicine_cannot_be_linked` |  |
| FR-26 | Contraindications | ✅ | `test_safety_per_item.py::test_tc_safe_each_contraindication_rule_blocks_its_medicines`<br>`test_safety_engine.py::test_allergy_blocks_the_whole_medicine_class`<br>`test_what_the_patient_reads.py::test_fr26_a_rule_about_one_medicine_leaves_the_others` |  |
| FR-27 | No duplicate therapy | ✅ | `test_safety_per_item.py::test_tc_safe_dup_each_medicine_is_withheld_when_its_ingredient_is_already_taken`<br>`test_safety_engine.py::test_same_active_ingredient_is_not_given_twice` |  |
| FR-28 | Dose from approved data | ✅ | `test_safety_per_item.py::test_tc_safe_dose_each_band_applies_exactly_at_its_edges`<br>`test_what_the_patient_reads.py::test_fr28_fr29_the_whole_dose_label_is_the_one_of_the_data`<br>`result-screen.spec.js` |  |
| FR-29 | Timing and duration | ✅ | `test_what_the_patient_reads.py::test_fr28_fr29_the_whole_dose_label_is_the_one_of_the_data`<br>`test_what_the_patient_reads.py::test_fr29_a_schedule_can_be_followed`<br>`result-screen.spec.js` |  |
| FR-30 | Follow-up instruction | ✅ | `test_what_the_patient_reads.py::test_fr30_the_follow_up_is_the_shortest_course_offered`<br>`test_what_the_patient_reads.py::test_fr30_every_illness_says_when_to_see_a_doctor`<br>`result-screen.spec.js` |  |
| FR-31 | Natural remedies from approved list | ✅ | `test_twenty_illnesses.py::test_every_new_illness_has_remedies_and_danger_questions`<br>`test_safety_fixed_groups.py::test_tc_safe_uncertain_illnesses_that_share_nothing_give_no_medicine_and_no_remedy` |  |
| FR-32 | Remedy safety | ✅ | `test_safety_per_item.py::test_tc_safe_remedy_each_rule_blocks_below_its_age_and_not_at_it`<br>`test_recognised_lists.py::test_i11q2_honey_is_withheld_from_a_diabetic_and_from_an_allergic_person`<br>`test_recognised_lists.py::test_fr11_an_unknown_item_also_withholds_the_remedies_it_could_forbid` |  |
| FR-33 | No safe medicine left | ✅ | `test_twenty_illnesses.py::test_an_illness_without_a_sourced_medicine_shows_remedies_and_no_medicine`<br>`result-screen.spec.js` |  |
| FR-34 | Show exclusions | ✅ | `test_recognised_lists.py::test_i11q2_a_term_nobody_has_checked_blocks_every_medicine_with_a_reason`<br>`test_safety_engine.py::test_the_result_shown_keeps_the_reason_code_out_of_its_exclusions`<br>`result-screen.spec.js` |  |
| FR-35 | Save completed consultations | ✅ | `test_what_the_patient_reads.py::test_fr35_fr37_a_past_result_stays_as_it_was_shown`<br>`test_security_suite.py::test_tc_rel_01_a_storage_failure_mid_step_rolls_the_whole_step_back` |  |
| FR-36 | History list | ✅ | `test_what_the_patient_reads.py::test_fr36_the_history_shows_the_newest_consultation_first`<br>`review-fixes.spec.js` |  |
| FR-37 | History detail | ✅ | `test_what_the_patient_reads.py::test_fr35_fr37_a_past_result_stays_as_it_was_shown`<br>`device-review.spec.js` |  |
| FR-38 | French or MSA everywhere | ✅ | `test_review_fixes.py::test_fr38_the_next_question_is_in_the_new_language`<br>`test_clinical_data.py::test_missing_arabic_text_is_refused`<br>`profile-form.spec.js` | The Arabic waits for a native reader (DQ-03) → [#49](https://github.com/AbubakerChemingui/sahti/issues/49) |
| FR-39 | Update clinical data without code changes | ✅ | `test_admin_api.py::test_ac_18_a_valid_bundle_is_imported_validated_and_activated_with_no_code_change`<br>`test_admin_cli.py::test_import_then_activate_from_the_command_line` |  |
| FR-40 | Clinical data audit | ✅ | `test_admin_api.py::test_tc_fr_40_if_the_audit_event_cannot_be_written_the_activation_is_rolled_back`<br>`test_admin_api.py::test_the_audit_log_filters_by_action_and_date_and_pages` |  |
| FR-41 | Describe symptoms in own words | ✅ | `test_safety_engine.py::test_own_words_are_only_used_after_confirmation`<br>`test_review_fixes.py::test_fr41_the_arabic_example_of_the_app_is_read_in_full`<br>`test_arabic_reader.py::test_common_ways_to_say_a_covered_complaint_are_read` | With the keyword reader; the fine-tuned one waits for data (ADR 0012) |
| FR-42 | Danger-word scan on own words | ✅ | `test_danger_words.py::test_an_emergency_is_recognised_however_it_is_said`<br>`test_warning_words.py::test_a_warning_sign_in_own_words_is_asked_about`<br>`test_safety_engine.py::test_danger_words_are_confirmed_before_any_conversion` |  |
| FR-43 | Prescription may be needed | ✅ | `test_safety_gaps.py::test_fr43_the_readme_example_reaches_the_prescription_message`<br>`test_questions_and_results.py::test_fr43_a_fever_with_these_illnesses_sends_to_the_doctor`<br>`result-screen.spec.js` |  |
| FR-44 | Substance use | 🟡 | `test_request_contract.py::test_substance_use_follows_fr44` | The answer is stored and protected; the list of substances and their rules is not decided (OQ-17) → [#52](https://github.com/AbubakerChemingui/sahti/issues/52) |
| FR-45 | Natural remedies first | ✅ | `test_safety_engine.py::test_fr45_remedies_come_before_medicines_in_the_result`<br>`result-screen.spec.js` |  |
| FR-46 | Per-illness age and sex limits | ✅ | `test_safety_engine.py::test_fr46_age_limit_gives_referral_not_a_filtered_illness`<br>`test_what_the_patient_reads.py::test_fr46_the_first_and_the_last_month_of_an_illness_are_inside` |  |
| FR-47 | Mandatory danger screening before any result | ✅ | `test_safety_engine.py::test_fr47_no_result_before_screening_of_the_illness`<br>`test_safety_fixed_groups.py::test_tc_safe_screen_a_sure_model_right_after_own_words_still_waits_for_screening` |  |

## Non-functional requirements

| ID | Requirement | Status | Tests | Note |
|---|---|---|---|---|
| NFR-01 | Next question within 3 s on 3G | ✅ | `slow-network.spec.js` | Measured: 0.4 s at p95, on a 3G profile (`scripts/perf/slow_network.js`) |
| NFR-02 | Result within 5 s on 3G | ✅ | `slow-network.spec.js`<br>`test_many_at_once.py::test_tc_perf_05_twenty_people_at_once_each_get_what_they_get_alone` | Measured: 0.7 s at p95, own words 0.4 s, 11 ms in the server |
| NFR-03 | At most 500 KB per consultation | ✅ | `slow-network.spec.js` | Measured: 22 KB at most |
| NFR-04 | Available 99 % of the time | ⏳ | — | 99 % availability: applies from hosting onwards (OQ-08) → [#59](https://github.com/AbubakerChemingui/sahti/issues/59) |
| NFR-05 | 100 consultations at the same time | ✅ | `test_many_at_once.py::test_tc_perf_05_twenty_people_at_once_each_get_what_they_get_alone`<br>`test_hardening.py::test_passwords_are_hashed_a_few_at_a_time_and_only_with_a_slot` | Measured: 21,113 requests, no error (`scripts/perf/load_test.py`). SQLite and the demo models |
| NFR-06 | Passwords stored as strong salted hashes | ✅ | `test_security_suite.py::test_tc_sec_01_passwords_are_8_to_128_characters_stored_salted_and_never_returned`<br>`test_data_at_rest.py::test_a_password_that_everyone_tries_first_is_refused` |  |
| NFR-07 | Encryption in transit and at rest | ✅ | `test_security_suite.py::test_tc_sec_03_health_data_is_unreadable_in_a_raw_copy_of_the_database`<br>`test_data_at_rest.py::test_a_stolen_copy_shows_no_email_no_name_no_answer_and_no_result`<br>`test_data_at_rest.py::test_the_answers_cannot_be_guessed_from_the_records_kept_for_retries`<br>`test_security_suite.py::test_tc_sec_02_a_public_deployment_sends_hsts_on_every_response` | TLS itself belongs to the host → [#59](https://github.com/AbubakerChemingui/sahti/issues/59) |
| NFR-08 | Each user sees only their own data | ✅ | `test_security_suite.py::test_tc_sec_04_another_user_s_profile_or_consultation_is_never_found`<br>`test_api.py::test_profiles_are_private_to_their_owner` |  |
| NFR-09 | No personal or health data in the logs | ✅ | `test_security_suite.py::test_tc_sec_05_seeded_markers_never_reach_the_logs`<br>`test_recognised_lists.py::test_nfr09_a_searched_illness_is_not_in_the_logs`<br>`test_data_at_rest.py::test_the_log_line_of_a_consultation_cannot_be_linked_to_its_row` |  |
| NFR-10 | Nothing personal sent to an outside AI | ✅ | `test_security_suite.py::test_tc_sec_06_a_whole_session_sends_nothing_out_of_the_server` |  |
| NFR-11 | Usability score of 75 or more | ⏳ | — | SUS ≥ 75 with 5 people aged 40+: needs real users → [#58](https://github.com/AbubakerChemingui/sahti/issues/58) |
| NFR-12 | First consultation in 5 minutes or less | ⏳ | — | Median of 5 minutes for a first consultation: needs real users → [#58](https://github.com/AbubakerChemingui/sahti/issues/58) |
| NFR-13 | Large text, contrast, touch targets | 🟡 | `device-review.spec.js` | Sizes are tested; the contrast and the screen reader were checked by hand (TC-A11Y-01) → [#49](https://github.com/AbubakerChemingui/sahti/issues/49) |
| NFR-14 | Arabic right to left, digits 0–9 | ✅ | `test_review_fixes.py::test_an_arabic_dose_is_well_written_and_always_shows_its_digit`<br>`disclaimer.spec.js`<br>`result-screen.spec.js` |  |
| NFR-15 | Clinical data updated without code | ✅ | `test_admin_api.py::test_ac_18_a_valid_bundle_is_imported_validated_and_activated_with_no_code_change` | The 30 minutes were not timed with an administrator |
| NFR-16 | A test for every business rule; safety suite before release | ✅ | `test_safety_suite_runtime.py::test_the_demo_bundle_is_fully_covered_and_passes`<br>`test_safety_suite_runtime.py::test_every_item_kind_gets_at_least_its_minimum_cases`<br>`test_admin_api.py::test_check_4_a_failing_safety_case_blocks_activation_and_changes_nothing` |  |
| NFR-17 | A failure gives a referral, never a medicine | ✅ | `test_safety_fixed_groups.py::test_tc_safe_fail_rules_the_rules_engine_fails`<br>`test_safety_engine.py::test_component_failure_ends_with_referral_failure` |  |
| NFR-18 | Nothing saved is lost | ✅ | `test_security_suite.py::test_tc_rel_02_a_server_killed_mid_consultation_loses_nothing_and_the_consultation_resumes`<br>`idempotency.spec.js` |  |
| NFR-19 | Clinical data imported from CSV | ✅ | `test_clinical_data.py::test_every_invalid_row_is_reported_with_its_file_row_and_column`<br>`test_clinical_data.py::test_a_file_that_is_not_utf8_is_refused` |  |
| NFR-20 | Runs on Android phones | ⏳ | `home-screen.spec.js` | The Flutter app is not started; the web app can be added to a phone's home screen → [#57](https://github.com/AbubakerChemingui/sahti/issues/57) |
| NFR-21 | Described as information, not as a doctor | ✅ | `disclaimer.spec.js`<br>`result-screen.spec.js` |  |
| NFR-22 | Tunisian personal-data law | 🟡 | `test_api.py::test_api09_delete_me_erases_every_trace_of_the_user`<br>`test_api.py::test_profile_needs_consent` | Consent and deletion are built; the law's current text and the INPDP declaration need a lawyer → [#61](https://github.com/AbubakerChemingui/sahti/issues/61) |
| NFR-23 | Data validated by a pharmacist before release | 🟡 | `test_twenty_illnesses.py::test_the_twenty_illnesses_are_covered_and_still_draft`<br>`test_admin_api.py::test_check_1_draft_data_is_refused_in_a_public_deployment` | The lock is built; the pharmacist's review is not done → [#51](https://github.com/AbubakerChemingui/sahti/issues/51) |
| NFR-24 | No monthly cost | ✅ | — | Runs on one computer with free software; nothing is hosted |

## AI requirements

| ID | Requirement | Status | Tests | Note |
|---|---|---|---|---|
| AI-01 | Reads own words, chooses questions, classifies | ✅ | `test_safety_engine.py::test_own_words_are_only_used_after_confirmation`<br>`test_twenty_illnesses.py::test_a_typical_case_finds_the_illness` | With the simple models of ADR 0004 |
| AI-02 | Defined inputs, without name or contact | ✅ | `test_security_suite.py::test_tc_adv_06_names_phones_and_emails_are_removed_before_the_text_reader` |  |
| AI-03 | Never names a medicine, a dose or a remedy | ✅ | `test_safety_engine.py::test_classifier_output_contains_only_illness_codes` |  |
| AI-04 | A human approves the clinical data | 🟡 | `test_review_fixes.py::test_i10q6_the_import_refuses_a_stop_it_cannot_trust`<br>`test_admin_api.py::test_check_1_draft_data_is_refused_in_a_public_deployment`<br>`test_api.py::test_baby_profile_is_referred_and_acknowledged` | The pharmacist's review is not done → [#51](https://github.com/AbubakerChemingui/sahti/issues/51) |
| AI-05 | Macro-F1 of 0.80 or more | ⏳ | — | Macro-F1 ≥ 0.80: needs a reviewed set of cases → [#56](https://github.com/AbubakerChemingui/sahti/issues/56) |
| AI-06 | Compared with a simple baseline | 🟡 | `test_text_reader_bakeoff.py::test_the_comparison_shows_the_baseline_but_only_models_can_win` | Done for the text reader (ADR 0012); the classifier is not trained → [#56](https://github.com/AbubakerChemingui/sahti/issues/56) |
| AI-07 | Uncertain below 60 %, calibrated | 🟡 | `test_safety_fixed_groups.py::test_tc_safe_uncertain_threshold_is_60` | The threshold is built; the calibration is not measured → [#56](https://github.com/AbubakerChemingui/sahti/issues/56) |
| AI-08 | Outputs checked against a schema | ✅ | `test_safety_engine.py::test_classifier_output_contains_only_illness_codes`<br>`test_safety_fixed_groups.py::test_tc_safe_fail_triage_the_model_fails` |  |
| AI-09 | Danger signs found by rules, not by the AI | ✅ | `test_safety_engine.py::test_undo_keeps_the_danger_notice`<br>`test_security_suite.py::test_tc_adv_01_a_fatal_sign_cannot_be_taken_back_to_reach_a_medicine` |  |
| AI-10 | Reasons shown for each result | ✅ | `test_what_the_patient_reads.py::test_fr21_the_reasons_are_the_strongest_answers_first_and_at_most_four`<br>`result-screen.spec.js` |  |
| AI-11 | Fair across language, age and sex | ⏳ | — | French and Arabic within 5 points, results per age and sex: not measured (TC-AI-05) → [#43](https://github.com/AbubakerChemingui/sahti/issues/43) |
| AI-12 | No real patient data; frozen test set | ✅ | `test_text_reader_bakeoff.py::test_the_split_is_frozen_and_follows_its_recipe`<br>`test_text_reader_bakeoff.py::test_changing_a_test_label_breaks_the_freeze` | No real patient data anywhere |
| AI-13 | Monitored without personal data | ✅ | `test_observability.py::test_tc_obs_01_every_consultation_step_writes_one_event_with_its_trace_and_no_personal_data`<br>`test_observability.py::test_tc_obs_02_the_15_2_metrics_are_counted_from_the_events` |  |
| AI-14 | Failure gives a referral | ✅ | `test_safety_fixed_groups.py::test_tc_safe_fail_triage_the_model_fails` |  |
| AI-15 | Stays inside its scope | ✅ | `test_safety_engine.py::test_classifier_output_contains_only_illness_codes`<br>`test_security_suite.py::test_tc_adv_01_an_out_of_scope_result_cannot_be_answered_into_a_medicine` |  |
| AI-16 | Models run on our own server | ✅ | `test_security_suite.py::test_tc_sec_06_a_whole_session_sends_nothing_out_of_the_server`<br>`test_security_suite.py::test_tc_adv_06_names_phones_and_emails_are_removed_before_the_text_reader` |  |
| AI-17 | Evaluated before a release | 🟡 | — | Reported before a release: AI-05, AI-07, AI-11 and AI-20 are open → [#56](https://github.com/AbubakerChemingui/sahti/issues/56) |
| AI-18 | Free tools only | ✅ | — | Only free tools and one local computer |
| AI-19 | Fine-tuned reader and trained classifier | 🟡 | `test_text_reader_bakeoff.py::test_the_decision_picks_the_highest_recall_among_eligible_models` | Base model proposed in ADR 0012; neither model is trained → [#55](https://github.com/AbubakerChemingui/sahti/issues/55) |
| AI-20 | 90 % precision on own words | 🟡 | `test_text_reader_bakeoff.py::test_the_stored_keyword_baseline_matches_the_current_reader`<br>`test_text_reader_bakeoff.py::test_precision_and_recall_count_proposals_per_language` | The keyword reader reaches it on 60 descriptions that the AI wrote; to repeat on reviewed ones → [#54](https://github.com/AbubakerChemingui/sahti/issues/54) |
