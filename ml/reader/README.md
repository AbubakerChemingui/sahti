# Own-words text reader — data, baseline and bake-off

This folder holds the work for the fine-tuned text reader (SRS §10.0 AI-CAP-00, open question OQ-07).
It follows the plan in [model selection](../../docs/reference/model-selection-text-reader.md) §5.
The app still uses the keyword reader (`backend/app/engine/reader.py`) until a model passes the acceptance checks.

| File | What it is |
|---|---|
| `common.py` | Shared helpers: label set (from the clinical bundle), JSONL read/write, row validation, test-set hash |
| `generate_train.py` | Writes the **SYNTHETIC** training and validation sets from phrase banks (FR + MSA, negations, typos, French words inside Arabic) |
| `data/train.jsonl`, `data/val.jsonl` | 1,600 and 300 generated descriptions, 50 % MSA |
| `data/test.jsonl` | **Frozen** hand-written test set: 60 FR, 58 MSA (incl. 10 with French words), and 10 Tunisian dialect (reported apart, risk MS-1) |
| `data/test.sha256` | Hash of the frozen test set (SRS AI-12); `freeze_test.py` writes it |
| `data/labels.json` | The label order the notebook uses |
| `evaluate.py` | Scores a reader on the test set: precision and recall per language and question, FR–MSA gap, the SRS §10.0 checks |
| `train_reader.ipynb` | Colab/Kaggle notebook: fine-tunes mmBERT-base and XLM-R-base, tunes one threshold per question on validation, writes test predictions |
| `results/` | Evaluation reports (`keyword-reader-1.md` is the baseline) |

## Data format

One JSON object per line:

```json
{"id": "te-fr-006", "origin": "SYNTHETIC", "language": "fr", "text": "Mal de tête qui serre comme un bandeau, pas de fièvre.",
 "labels": {"Q_HEADACHE": "YES", "Q_HEAD_BAND": "YES", "Q_FEVER": "NO"}, "durationDays": null, "tags": []}
```

- A question missing from `labels` is **NOT_MENTIONED**.
- Labels say only what the text states.
- The reader labels the bank's YES/NO questions **except danger-sign questions**: those are found by the danger lexicon and confirmed first (FR-42). `Q_DURATION_DAYS` comes from the number reader.
- Tags: `typo`, `mixed` (French words in Arabic), `dialect`, `latin` (Arabic written in Latin letters).

## How to run

```bash
python ml/reader/generate_train.py                 # rebuild train/val (deterministic)
python ml/reader/evaluate.py --reader keyword      # baseline → results/keyword-reader-1.md
```

Then train on a free GPU:
1. Open `train_reader.ipynb` in Google Colab and choose *Runtime → T4 GPU*.
2. Upload the four files of `data/`.
3. Run all cells (about 10–20 min for both models; this is an estimate, it has not been timed on a GPU yet).
4. Download `sahti_reader_results.zip` and put the `*_test_predictions.jsonl` files in `results/`. Then score each one:

```bash
python ml/reader/evaluate.py --predictions ml/reader/results/mmbert-base_test_predictions.jsonl --name mmbert-base
python ml/reader/evaluate.py --predictions ml/reader/results/xlmr-base_test_predictions.jsonl --name xlmr-base
```

The `export/` folders in the zip are the trained readers (about 1.1–1.2 GB each in 32-bit). Keep them out of git (`.gitignore`).

**Decision rule (§5).** Pick the reader that:
1. has precision ≥ 0.90 in **both** languages, and
2. has an FR–MSA gap ≤ 5 points, and
3. among those, has the highest recall.

If no reader meets 1 and 2, raise the thresholds before you switch model. Record the winner in ADR-04 and close OQ-07.

## Baseline to beat (keyword reader, 2026-12-12)

| | Precision | Recall |
|---|---|---|
| French | 0.96 | 0.70 |
| MSA | 0.89 | 0.65 |

The baseline fails all three checks: MSA precision is below 0.90, MSA recall is below 0.70, and the gap is 7 points. Full report: [`results/keyword-reader-1.md`](results/keyword-reader-1.md).

## Limits (state these in the report)

- **Who wrote the data:** all data is SYNTHETIC and AI-written, including the test set. The owner must review the test labels. A native MSA speaker should check the Arabic (DQ-03). Ideally, add descriptions written by other people. The scores are an upper bound on real performance (R-10).
- **Size:** 128 test descriptions, and some questions have fewer than 10 gold items. SRS §10.4 asks for ≥ 1,000 training descriptions and per-illness coverage of all 20 illnesses, so grow the data illness by illness.
- **Re-freezing:** add new test descriptions only on purpose (new illnesses), re-freeze with `freeze_test.py`, and note it in the CHANGELOG. Never edit the test set after looking at a model's errors on it.
