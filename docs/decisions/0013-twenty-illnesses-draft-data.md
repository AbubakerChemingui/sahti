# 13. Cover the 20 illnesses with a second DRAFT data version

- **Status:** Accepted for the scope (`I9-Q1`). Two engine choices wait for the owner's confirmation (`I9-Q2`, `I9-Q3`).
- **Date:** 2026-12-22

## Context

- RE §1.1 lists 20 illnesses, accepted by the owner (`I3-Q9`). The demo data covered 5.
- Clinical data must not be invented or presented as validated (AI_CONTEXT §5, NFR-23), and no pharmacist has reviewed anything yet.
- Illnesses are data, not code (PD-16), so a longer list should not need new code.

## Decision

1. **A new version, `demo_v2`, DRAFT, is the default.** `demo_v1` stays: past consultations and the text-reader bake-off refer to it.
2. **The 15 new illnesses are drafted from public health pages** (ameli.fr, NHS), listed in [sources-demo-v2.md](../clinical-review/sources-demo-v2.md).
3. **No new medicine, dose or contraindication.** An illness is linked to a medicine already in the app only if a page supports it. Nine of the 15 have none and show remedies and "ask a pharmacist".
4. **Three questions about the area** (skin, nose and throat, belly) are added, so that the interview stays short.
5. **Two engine rules** that 5 illnesses did not make visible:
   - the still-likely set covers 90 % of what the illnesses hold together, without "out of scope" (`I9-Q2`);
   - a question that concerns only the other sex is not asked (`I9-Q3`).
6. `epsilon` is 0.05 instead of 0.01 in `demo_v2`: a question that would hardly change the result is not asked.

## Consequences

Simulated consultations of adults, with answers drawn from the data's own probabilities (100 – 200 per illness):

| | `demo_v1` (5) | `demo_v2` (20) |
|---|---|---|
| Right illness | 91 % | 84 % |
| Another illness | 4 % | 8 % |
| Uncertain or referred | 5 % | 9 % |
| Questions: median / 95th percentile | 9 / 16 | 11 / 23 |

- **These figures are optimistic**: the simulation uses the same estimates as the classifier. They say nothing about real patients.
- The common cold is the weakest (46 % right). It shares its symptoms with flu, allergy, cough and sinusitis.
- Before `I9-Q2`, 5 % of the consultations took more than 50 questions.
- The generated safety suite grows with the data: 524 cases, all passing (2,350 since 2026-12-26: more danger words, contraindications and unchecked names).
- The reviewer's work grows too: 20 illnesses to check instead of 5.

## Alternatives considered

- **Wait for the pharmacist, stay at 5.** Safest, but the owner wants the full scope in the demo, and a reviewer corrects a draft faster than he fills in a blank form.
- **Add the usual medicines of each illness** (antihistamines, antifungals, laxatives). Rejected: it needs new doses and contraindications, which only a pharmacist can supply.
