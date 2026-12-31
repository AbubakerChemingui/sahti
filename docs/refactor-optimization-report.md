# Refactor & optimization report

**Project:** Sahti — CS 488 AI-First Software Engineering, MUST University · **Author:** Abubaker (product owner and developer), with Claude as AI assistant<br>
**Scope:** the Python backend (`backend/app/`) at the start of the final-submission phase, 2026-12-20.<br>
**Where the changes are:** one commit for each refactor, with its before and after numbers, merged with [#21](https://github.com/AbubakerChemingui/sahti/pull/21). The later work is in [#64](https://github.com/AbubakerChemingui/sahti/pull/64) (section 8) and [#65](https://github.com/AbubakerChemingui/sahti/pull/65) (section 9).

---

## 1. Summary

| Metric | Before | After | Change |
|---|---|---|---|
| Functions with cyclomatic complexity ≥ 31 (radon E–F) | 4 (`summarize` 60, `load_files` 34, `recommend` 33, `validate` 31) | **0** | −4 |
| Highest complexity of any function in `backend/app` | 60 (F) | **26** (D) | −57 % |
| Average complexity per block (radon) | 3.84 | **3.54** | −8 % |
| Blocks ranked A or B | 264 of 280 (94.3 %) | **314 of 327 (96.0 %)** | +1.7 pts |
| Lint findings, final rule set (§4) | 45 | **0** | −45 fixed |
| Likely bugs among them (B023 closure in loop, B905, RET503) | 14 | **0** | −14 |
| Question selection at v1 size (20 illnesses × 80 questions), median | 4.62 ms | **2.28 ms** | **2.0× faster** |
| Leave-one-out reasons at v1 size, median | 0.156 ms | **0.104 ms** | 1.5× faster |
| API `POST /answers` server time, p50 / p95 | 13.57 / 15.73 ms | **12.90 / 14.72 ms** | −5 % / −6 % (near noise) |
| Peak Python memory, 50 full consultations | 3.41 MB | 3.43 MB | +0.02 MB (log cache) |
| Tests | 392 | **397** | +5 |
| Line + branch coverage of `backend/app` | 93.72 % | **93.83 %** | +0.11 pt |
| Safety-module coverage gate (NFR-16a, ≥ 95 %) | 97 % | **97 %** | kept |

The course asks for ≥ 60 % coverage; the backend stays above 93 % (95 % today), and CI now enforces 90 % on the whole backend as well as 95 % on the safety modules.

"After" is the day of the change, 20 December. Features added since then brought the most complex piece of each of the four functions to 11 or 12 on 31 December: `_safety_metrics` 11, `_manifest` 11, `_medicine_exclusion` 12, `_health_list` 11 (radon). CI still refuses a function above 15 (ruff `C901`).

## 2. Method

- **Same machine, same day, back to back.** "Before" is `main` at commit `21e6e33`, checked out in a separate worktree. "After" is the refactor branch. Python 3.13, 2 CPU cores, no GPU. Absolute times differ between machines, so only the ratios are meant to carry over.
- **Complexity:** radon 6 (`radon cc backend/app -a -s`, `radon mi`), plus ruff's `C901` check.
- **Lint:** ruff 0.17.7 with the final `ruff.toml` run on both trees. For a fair count, the "before" tree got the new `ruff.toml` too.
- **Coverage:** `coverage run --branch -m pytest`, then `coverage report --include='backend/app/*'`.
- **Performance:** two scripts added to the repo, which anyone can run again:
  - `scripts/perf/bench_classifier.py` times `next_step` and `reasons`:
    - on the demo bundle;
    - on a synthetic bundle the size of v1 (fixed seed), because the 5-illness demo is too small to show how question selection grows.
  - `scripts/perf/bench_api.py` runs 50 complete consultations in-process: register, profile, start, own words, confirm, answers, result, history. It gives p50/p95 server time per endpoint and the peak memory measured by tracemalloc. Logs stay on, so their cost is counted.
- **Proof of no behaviour change.** "The tests still pass" is not enough for safety code. Each structural refactor was checked against a copy of the old function, on random inputs:

| Refactor | Old vs new compared on | Result |
|---|---|---|
| R1 classifier | 60 answer sets × 2 bundles, every candidate question; kept as `backend/tests/test_classifier_speedup.py` | probabilities and gains bit-for-bit equal |
| R2 `summarize` | 300 random event logs | identical JSON, key order included |
| R3 `validate` | 5 000 random bodies + 5 000 mutated valid bodies (2 465 valid) | same cleaned profile or same first error |
| R4 `load_files` | 3 000 randomly broken bundles (deleted, duplicated, corrupted rows, missing files) | same snapshot or same error list |
| R5 `recommend` | 20 000 random profiles × illness groups × languages (3 954 with medicines) | identical result dicts |

## 3. Refactors

### R1 — Question selection: logarithms once per snapshot, posterior once per step (performance)

- **Problem.** `classifier.next_step` chooses the next question by expected information gain (FR-16). For every candidate question, `expected_gain` called `probabilities` three times. Each call recomputed `math.log` for every answer × class, including the posterior of the *current* answers, which is the same for every candidate. Cost grows with questions × answers × classes. The demo hides this; v1 (20 illnesses) does not.
- **Change.**
  - The log-likelihood tables are built once per clinical snapshot (`_log_tables`, invalidated if the question bank changes).
  - `next_step` passes the current posterior into `expected_gain`.
  - The same `math.log` values are added in the same order, so results are **bit-for-bit identical**: question choice cannot change. `test_classifier_speedup.py` keeps the old code as a reference and checks this on every CI run.
- **Result.**

| `next_step` median | Before | After |
|---|---|---|
| demo (5 illnesses) | 0.127 ms | 0.089 ms (1.4×) |
| v1 size (20 × 80) | 4.619 ms | **2.278 ms (2.0×)** |

  The cache costs 7.8 KiB (demo) and 159 KiB (v1). End to end, `POST /answers` gains about 5 %. Server time is dominated by the framework and SQLite: 13 ms against the 800 ms budget of NFR-02a. The gain matters for v1's larger bank and for NFR-05 (100 concurrent consultations), not for today's demo.

### R2 — `observability.summarize`: one function per metric group

- **Before:** complexity 60 (F), one function computing all 20 §15.2 metrics and the §15.8 alerts.
- **After:** `_Buckets` sorts the events once. `_request_metrics`, `_flow_metrics`, `_own_words_metrics`, `_safety_metrics`, `_traffic_metrics` and `_alerts` are each ≤ 9 (B). Adding a metric now touches one small function.

### R3 — `profiles.validate`: one function per field group

- **Before:** complexity 31 (E). Name, date of birth, weight, height, lifestyle, pregnancy and three health lists were all in one body.
- **After:** `_full_name`, `_date_of_birth`, `_weight`, `_height`, `_list_item` and `_health_list` (max 9). Fields are still checked in the same fixed order, so the first error a client sees is unchanged. That order is now documented in the docstring.

### R4 — `clinical.load_files`: ordered per-file stages

- **Before:** complexity 34 (radon) / 58 (ruff, which counts nested functions). It had 17 nested closures in one function: the import gate of every clinical bundle (FR-39).
- **After:** each CSV file has a module-level row loader. `_STAGES` lists them in dependency order, with a comment saying why the order matters. `load_files` is now 16 lines. The overlap check of dose bands (§8.7 rule 5) has its own predicate, `_bands_overlap`.

### R5 — `rules.recommend`: medicines, remedies, dose weight and follow-up

- **Before:** complexity 33 (E), in the deterministic rules engine that chooses medicines and doses.
- **After:**
  - `_dose_weight` (I7-Q1 margin);
  - `_medicines`, `_medicine_exclusion`, `_medicine_with_dose` (exact band lookup, FR-28);
  - `_remedies`, `_shared` and `_follow_up`.
  - Max complexity is 10; the bilingual messages are named constants.
- **Safety:** the safety suite and the 95 % coverage gate still pass, and 20 000 random cases give identical results. No rule, dose or threshold was touched: they remain data (AI_CONTEXT §5).

### R6 — Lint: stricter rules, every finding fixed

See §4. Two fixes are worth noting:
- **`events_safely` (main.py).** Two retry loops passed it a `lambda` that captured `state`, `snap`, `row` and `raised` from the loop (B023). Today the lambda runs at once, so the values were right. A later change that delayed the call would have written the events of the wrong attempt without any test failing. The arguments are now passed explicitly.
- **`fail()`.** It is typed `NoReturn`, so tools and readers know that the code after it never runs.

## 4. Lint issues fixed

Rule set added in `ruff.toml` (ADR 0011): B, C4, SIM, UP, PIE, RET, C901 (max 15), on top of E4/E7/E9/F.

| Rule | What it means | Before | After |
|---|---|---|---|
| UP045 | `Optional[X]` → `X \| None` | 14 | 0 |
| **B023** | closure captures a loop variable (likely bug) | **8** | 0 |
| UP037 | quoted annotation not needed | 4 | 0 |
| **RET503** | implicit `return None` in a function that returns values | **3** | 0 |
| **B905** | `zip()` silently truncates unequal lengths | **3** | 0 |
| C901 | function too complex (> 15) | 2 | 0 |
| UP035 | deprecated import (`typing.Callable`) | 2 | 0 |
| B007 | unused loop variable | 2 | 0 |
| SIM300 | "yoda" comparison | 2 | 0 |
| UP031, SIM105, RET504, C408, C402 | smaller simplifications | 5 | 0 |
| **Total** | | **45** | **0** |

Not enabled, with the reason: E501 (line length) and formatting. The project chose not to enforce layout ([`ruff.toml`](../ruff.toml)); 83 lines exceed 120 characters, most of them in the review-pack generator and in test data.

## 5. What is left (technical debt, in priority order)

1. ~~**`main.create_app`**: every endpoint inside one function~~: done on 27 December, [section 9](#9-one-function-of-1000-lines-becomes-15-modules-27-december-2026).
2. **`safety_suite._contra_cases`** (26, D). It generates test cases for every contraindication rule. It is readable as a table of cases, but it should be split per target type.
3. **`clinical.py` maintainability index** (radon MI 11, rank B). The module is long (≈ 700 lines) because it holds the whole bundle schema. Splitting it into `clinical/schema.py`, `clinical/loader.py` and `clinical/checks.py` would raise the MI. The MI of the touched modules fell by 2–4 points, because radon's MI counts the added functions and docstrings as volume. Complexity, the measure this report targets, went down everywhere.

## 6. How AI was used here, and how it was checked

| Step | What the AI (Claude) did | How it was checked |
|---|---|---|
| Finding the hotspots | Ran radon, ruff and the profiler, and proposed the five targets | Anyone gets the same numbers with the commands of section 7 |
| Writing the refactors | Wrote each change as its own commit | Every test and the safety suite passed on GitHub before the merge |
| Proving that nothing changed | Wrote the programs that compare the old code with the new one on random inputs, and the benchmarks | Same results everywhere (section 2). Changes planted on purpose were noticed (section 9) |
| Writing this report | Drafted it from the measured numbers | On 31 December the complexity was measured again on the code of before and after: the same numbers |

Abubaker asked for this work; his prompts are in the [AI usage log](ai-usage-log.md).

## 7. Reproduce

```bash
pip install -r requirements-dev.txt radon
ruff check .                                    # 0 findings
radon cc backend/app -a -s -n C                 # no E or F block
coverage run --branch -m pytest && coverage report --include='backend/app/*'
python scripts/perf/bench_classifier.py         # next_step at demo and v1 size
python scripts/perf/bench_api.py --runs 50      # per-endpoint p50/p95 and peak memory
python scripts/compare_versions.py ../before .  # section 9: same visits, two versions
python scripts/perf/load_test.py                # section 8: 100 people, 10 minutes
node scripts/perf/slow_network.js 30            # section 8: waits and data on 3G
```

The numbers of sections 1 to 6 are those of the refactor itself. Later changes added tests.

## 8. Speed on a slow network and under load (27 December 2026)

The limits of the SRS, measured for the first time ([#42](https://github.com/AbubakerChemingui/sahti/issues/42)). One laptop-class machine (2 cores at 2.3 GHz, 8 GB) runs the server and the people at the same time, so a real server has more room.

| Requirement | Limit | Measured | Test |
|---|---|---|---|
| NFR-01: next question, 3G | 3,000 ms for 95 % | **395 ms** (180 answers, longest 406 ms) | TC-PERF-01 |
| NFR-02: result, 3G | 5,000 ms for 95 % | **711 ms** (30 results, longest 712 ms) | TC-PERF-02 |
| NFR-02b: own words understood, 3G | 5,000 ms for 95 % | **385 ms** (30 texts) | TC-PERF-06 |
| NFR-03: data of one consultation | 500 KB | **22 KB** at most (7 questions in the median, 12 at most) | TC-PERF-03 |
| NFR-02a: time in the server | 800 ms for 95 % | **11 ms** for an answer, 8 ms for the result, with 100 people | TC-PERF-04 |
| NFR-05: 100 people for 10 minutes | less than 1 % of errors | **0 errors** in 21,113 requests, 3,221 consultations finished | TC-PERF-05 |

- **3G** is the profile of NFR-01: 1 Mbit/s down, 300 kbit/s up, 300 ms of latency, applied by Chrome. Each wait runs from the tap until the next screen is shown. Almost all of it is the network. The first opening of the app takes 2.3 s on this network; the phone then keeps the files.
- **Under load,** each person thinks for 3 to 8 seconds before an answer: 31 requests a second. The server used 71 MB. The same test on the final version, on 31 December: 20,830 requests, no error.
- **Not measured:** a real phone network, a hosted server, PostgreSQL. The text reader is a keyword stand-in: a fine-tuned model will need more time and memory, and these tests must be run again with it.

### What the load test found: 100 logins at once took 5 GB and stopped everybody else

A password hash takes 128 MB on purpose, so that guessing the passwords of a stolen database is expensive (scrypt, N = 2¹⁷). FastAPI works on up to 40 requests at the same moment, and nothing limited the hashes: 40 × 128 MB. A small server would have been stopped by its system. The logins also held all 40 threads, so a person in the middle of a consultation waited 12 seconds for the next question.

Now as many passwords are hashed at once as there are processors, four at most, and the other logins wait their turn without holding a thread (`password_slot` in `security.py`).

| 100 people log in at the same moment, 5 others answer questions | Before | After |
|---|---|---|
| Memory of the server, highest | 4,744 MB | **328 MB** |
| Longest wait of the others | 12.3 s | **0.13 s** |
| Wait of a login, median | 10.8 s | 8.0 s |
| Everyone is logged in after | 17 s | 16 s |

One login alone still takes half a second: that is the price of the protection, not a fault. Ten at once take 0.9 s in the median.

Small versions of these tests run in CI: `test_many_at_once.py` (20 people at once get the same results as one after the other), `test_hardening.py` (no password is hashed without a turn) and `slow-network.spec.js` (one consultation on 3G).

## 9. One function of 1,000 lines becomes 15 modules (27 December 2026)

`main.py` had grown to 1,312 lines, and its function `create_app` held every endpoint, check and helper as an inner function ([#45](https://github.com/AbubakerChemingui/sahti/issues/45)). Nothing could be read, tested or changed alone, and the complexity rule had an exception for it.

| | Before | After |
|---|---|---|
| Longest file with endpoints | `main.py`, 1,312 lines | `routes/account.py`, 302 lines |
| Complexity of `create_app` (ruff) | 209 | **2** |
| Highest complexity in `backend/app` (ruff, limit 15) | 209, by exception | **14**, no exception left |
| Maintainability of `main.py` (radon, 100 = best) | 26 | **89**; the 14 new modules: 40 to 100 |
| Highest complexity by radon | 30 (`terms.mentioned`) | 27 (`safety_suite._contra_cases`) |

- **Each module has one job.** `routes/` holds the endpoints by group. `gates.py` decides who may call. `store.py` reads a record with its owner checked and saves it with its version checked. `errors.py` turns errors into replies. `state.py` holds what the server needs while it runs, and an endpoint receives it as a parameter. The [developer guide](developer-guide.md#1-architecture-in-one-page) lists them.
- **Nothing changed for a user, and this was proved:**
  - the generated API contract is the same file, byte for byte;
  - all 1,836 tests pass. Tests that replaced a function of `main.py` now replace it in its new module; no expected result changed;
  - `scripts/compare_versions.py` replayed the same 401 random visits on both versions: 14,317 requests to every endpoint, with mistakes, retries, expired sign-ins and the administrator. Every status, header and reply was the same. Changes planted on purpose in the new version were noticed.
- **Cost:** at most 1 ms more for an answer (19 to 20 ms before and after, with memory tracing on; limit: 800 ms) and 0.4 MB of memory.
- `terms.mentioned`, which finds the medicines and illnesses named in a sentence, was cut in two as well. Old and new gave the same result on 40,000 random sentences.
