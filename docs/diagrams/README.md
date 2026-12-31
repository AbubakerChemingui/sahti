# UML diagrams

Every diagram has its **source text** in PlantUML in [`src/`](src/) and a **PNG** rendered from it in this folder. The PNGs are generated, never edited by hand: after changing a source, run `scripts/render_diagrams.sh` (needs Node.js, Java and Graphviz) and commit both files. The documents show these PNGs, so nothing is drawn twice.

| UML diagram (course requirement) | Image | Source | Described in |
|---|---|---|---|
| **Use-case diagram** — 4 actors, UC-01 – UC-07 with «include» / «extend» | [d0_use_cases.png](d0_use_cases.png) | [src/d0_use_cases.puml](src/d0_use_cases.puml) | [RE §10](../reference/RE.md) |
| **Component diagram** — modules of the backend and the client | [d1_components.png](d1_components.png) | [src/d1_components.puml](src/d1_components.puml) | [SDD §2.2](../reference/SDD.md), [architecture §2](../architecture.md) |
| **Deployment view** — course demo (as built) and v1 pilot target | [d10_deployment.png](d10_deployment.png) | [src/d10_deployment.puml](src/d10_deployment.puml) | [SDD §2.4](../reference/SDD.md), [architecture §2](../architecture.md) |
| **Class diagram** — domain model | [d2_domain.png](d2_domain.png) | [src/d2_domain.puml](src/d2_domain.puml) | [SDD §3.1](../reference/SDD.md) |
| **Class diagram** — consultation services and the AI | [d3_services.png](d3_services.png) | [src/d3_services.puml](src/d3_services.puml) | [SDD §3.1](../reference/SDD.md) |
| **Class diagram** — rules engine and clinical data service | [d3b_rules_data.png](d3b_rules_data.png) | [src/d3b_rules_data.puml](src/d3b_rules_data.puml) | [SDD §3.1](../reference/SDD.md) |
| **Class diagram** — clinical data | [d4_clinical.png](d4_clinical.png) | [src/d4_clinical.puml](src/d4_clinical.puml) | [SDD §3.1](../reference/SDD.md) |
| **Sequence diagram SD-01** — consultation with button answers (critical flow 1) | [d5_seq_consult.png](d5_seq_consult.png) | [src/d5_seq_consult.puml](src/d5_seq_consult.puml) | [SDD §6.1](../reference/SDD.md) |
| **Sequence diagram SD-02** — own words with a danger notice (critical flow 2) | [d6_seq_ownwords.png](d6_seq_ownwords.png) | [src/d6_seq_ownwords.puml](src/d6_seq_ownwords.puml) | [SDD §6.2](../reference/SDD.md) |
| **Sequence diagram SD-03** — import and activate clinical data (critical flow 3) | [d7_seq_data.png](d7_seq_data.png) | [src/d7_seq_data.puml](src/d7_seq_data.puml) | [SDD §6.3](../reference/SDD.md) |
| ER diagram — database schema | [d8_er.png](d8_er.png) | [src/d8_er.puml](src/d8_er.puml) | [SDD §4.1](../reference/SDD.md) |
| Screen flow | [d9_screens.png](d9_screens.png) | [src/d9_screens.puml](src/d9_screens.puml) | [SDD §5.1](../reference/SDD.md) |

**As built, drawn from the code** by `python scripts/uml_from_code.py`. A test fails when they no longer match it.

| UML diagram | Image | Source |
|---|---|---|
| **Component diagram** — every module of the backend and what it imports. Not drawn: the arrows to errors, schemas, responses and clock, which nearly every module uses | [d11_components_built.png](d11_components_built.png) | [src/d11_components_built.puml](src/d11_components_built.puml) |
| **Class diagram** — the classes of the server and of the clinical data, with their fields | [d12_classes_built.png](d12_classes_built.png) | [src/d12_classes_built.puml](src/d12_classes_built.puml) |
| **Class diagram** — the engine: its modules of functions | [d14_engine_built.png](d14_engine_built.png) | [src/d14_engine_built.puml](src/d14_engine_built.puml) |
| **Database** — the tables that the app creates, with what is sealed or hashed | [d13_database_built.png](d13_database_built.png) | [src/d13_database_built.puml](src/d13_database_built.puml) |

## Design and code

The diagrams d0 to d10 show the design of version 1: an Android app and trained models. The code keeps its roles, with three differences:

- **The engine is written as functions and not as classes.** A consultation is a dictionary that goes in and comes out; nothing is kept between two calls. So a role of the design is a function here, and an interface with one implementation is not written.
- **The two AI parts are simple stand-ins** with the same inputs and outputs ([ADR 0004](../decisions/0004-mvp-web-client-and-technical-choices.md)).
- **The database stores a consultation as one sealed record** and not as one row for each answer ([ADR 0014](../decisions/0014-data-in-a-stolen-database-and-password-reset.md)).

`backend/tests/test_uml_diagrams.py` checks that every file and function of the table below exists, that the domain core imports nothing of the AI, and that the sequence diagrams only call endpoints of the API.

| In the design | In the code (`backend/app/`) | |
|---|---|---|
| API layer | `routes/account.py`, `routes/profiles.py`, `routes/consultations.py`, `routes/admin.py`, `gates.py`, `middleware.py`, `errors.py` | Same role |
| Auth & consent service | `routes/account.py` (`register`, `login`, `give_consent`, `delete_me`), `security.py` (`hash_password`) | Same role |
| Profile service | `profiles.py` (`validate`, `for_engine`), `routes/profiles.py` (`create_profile`) | Same role |
| ConsultationOrchestrator | `engine/consultation.py` (`start`, `describe`, `confirm_converted`, `answer`, `undo`) | Functions, no class |
| ConsultationRepository | `store.py` (`load_consultation`, `commit`) | Functions, no class |
| DangerSignChecker | `engine/danger.py` (`check_answers`, `scan_text`) | Functions, no class |
| RedactionService, TextConverter, FineTunedConverter, NumberReader | `engine/reader.py` (`redact`, `convert`, `read_numbers`, `read_temperature`) | Stand-in with keywords; the trained one is [#55](https://github.com/AbubakerChemingui/sahti/issues/55). The list of first names is a file of the app |
| TriageService, QuestionSelector, StopPolicy, ScreeningGate | `engine/classifier.py` (`next_step`, `expected_gain`, `missing_screening`) | One module |
| IllnessClassifier, TrainedClassifier, Calibrator | `engine/classifier.py` (`probabilities`, `classify`) | Stand-in (Bayes); the trained one is [#56](https://github.com/AbubakerChemingui/sahti/issues/56) |
| ReasonExplainer, UncertainPathSelector | `engine/classifier.py` (`reasons`, `still_likely`, `result_group`) | One module |
| RuleBasedBaseline | `ml/evaluation/run.py` (`simple_rule`) | For the evaluation only |
| OutputValidator | — | The stand-ins can only return codes of the data (tested). To write with the trained models |
| ModelRegistry | `engine/model_registry.py` (`is_compatible`) | One version of the models today |
| RulesEngine, SafetyFilter and its six filters, DoseBandResolver | `engine/rules.py` (`recommend`, `_rule_blocks`, `_medicine_exclusion`, `_medicine_with_dose`) | The filters are rows of data, applied by one function |
| ResultAssembler | `engine/consultation.py` (`step_view`, `result_view`) | Functions, no class |
| Clinical data service | `clinical_service.py` (`ClinicalDataService`) | Same |
| BundleValidator, RuleFactory | `clinical.py` (`load_files`) | Same role |
| ClinicalDataSnapshot, Illness, Question, DangerSign, Medicine, DoseRule | `clinical.py` (`Snapshot`, `Illness`, `Question`, `DangerSign`, `Medicine`, `DoseRule`) | Same |
| SafetyRule, ContraindicationRule, RemedyRule, NaturalRemedy | `clinical.py` (`Rule`, `Remedy`) | One class for both kinds of rules |
| SafetySuiteRunner | `engine/safety_suite.py` (`coverage`, `run`) | Same role |
| SnapshotProvider | `clinical_service.py` (`ClinicalDataService`), `state.py` (`Api`) | Inside the service |
| Repositories + field encryption | `db.py` (`Database`), `vault.py` (`Vault`) | Same role |
| Audit log, logs and metrics | `audit.py` (`write_audit`), `events.py` (`step_event`), `observability.py` (`emit`, `summarize`) | Same role |
| Scheduled jobs | `store.py` (`expire_old`, `housekeeping`) | At the start of the server, at each sign-in and when the data is read: the demo has no scheduler |
| Email service | `mailer.py` (`Mailer`) | Same role |
| Android screens, view models, API client | `backend/web/app.js` | Web client first; the Flutter app is [#57](https://github.com/AbubakerChemingui/sahti/issues/57) |
