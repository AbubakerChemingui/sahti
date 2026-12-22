# 12. Base model of the text reader: mmBERT-base

- **Status:** Proposed. The owner must confirm it; then SDD ADR-04 and SRS OQ-07 are updated.
- **Date:** 2026-12-13

## Context

- OQ-07 asks which multilingual encoder to fine-tune as the own-words text reader (SRS §10.0, PD-06). The
  candidates are mmBERT-base and XLM-R-base.
- The model-selection note §5 sets the method. Train both on the same labelled descriptions and score them on a
  test set frozen before training. Eligible: precision ≥ 0.90 in French and in MSA, and an FR–MSA gap of at most
  5 points. Winner: the highest recall; on a tie, the smaller model.
- The kit is in `ml/text_reader/`: 300 SYNTHETIC draft descriptions, 160 train, 40 validation and 100 test. The
  test set's SHA-256 is `8e616f9b…`. The kit also holds the metrics and the training script.

## Decision

Fine-tune **mmBERT-base** (`jhu-clsp/mmBERT-base`, MIT licence) as the text reader.

Test set, mean of 3 seeds, CPU run on 2026-12-13:

| Candidate | Precision FR | Precision MSA | Gap | Recall | Size (32-bit) | CPU / description |
|---|---|---|---|---|---|---|
| mmBERT-base | 0.922 | 0.925 | 0.33 points | 0.547 | 1.23 GB | 38 ms |
| XLM-R-base | 0.819 | 0.839 | 2.03 points | 0.507 | 1.11 GB | 26 ms |
| keyword reader (at the bake-off) | 0.953 | 0.890 | 6.32 points | 0.625 | – | 0.1 ms |
| keyword reader (after the negation fixes) | 0.976 | 0.975 | 0.12 points | 0.653 | – | 0.1 ms |

The negation fixes were written after looking at the errors on these descriptions, so the last row is optimistic.

Only mmBERT-base is eligible, and it passed in each of the 3 seeds. XLM-R-base failed precision in every seed.

## Consequences

- The app keeps the keyword reader for now. mmBERT-base recalls less than the keyword reader and misses the
  recall target (0.70), so a trained reader is deployed only after training on the ≥ 1,000 descriptions of
  §10.4 and passing every §10.0 threshold.
- 38 ms per description on a 4-core CPU leaves a wide margin under the 3 s timeout. The model is about 1.2 GB in
  32-bit weights (0.6 GB in 16-bit), which matches the model-selection note's estimate.
- mmBERT-base ships its weights as `pytorch_model.bin`. Recent transformers loads them with restricted
  unpickling, but a safetensors copy should be made once the model is fine-tuned.
- Limits of the evidence:
  - one author wrote the drafts, which are not yet reviewed by native speakers (DQ-03);
  - the test set has 100 descriptions;
  - there is no dialect test (MS-1).
  A review that changes the test set means a new freeze and a new run.
- Open: `TODO(abubaker)` in `ml/text_reader/README.md`, whether the 0.90 gate uses per-item or per-question
  precision. The choice is the same either way: mmBERT-base's macro precision is 0.900 (French) and 0.912 (MSA),
  against 0.740 and 0.736 for XLM-R-base. But the French figure sits exactly on the line.
