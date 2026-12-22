# Text reader bake-off (OQ-07)

This folder chooses the base model of the own-words **text reader** (SRS §10.0, AI-CAP-00): **mmBERT-base** or
**XLM-R-base**. It follows the plan in [the model-selection note §5](../../docs/reference/model-selection-text-reader.md).
None of it runs in the app. The app keeps its keyword reader until a trained reader passes the acceptance
thresholds and is deployed (ADR-04).

## Status

| Step (§5) | State |
|---|---|
| 1. Data: 300 labelled descriptions | ✅ Drafted: 150 French and 150 MSA, including 30 MSA descriptions with French words and 20 with typos. **Drafts: they need a native-speaker review** (below) |
| 2. Split, test set frozen (AI-12) | ✅ Frozen on 2026-12-13, before any training. Test SHA-256 `8e616f9bdd96d7f9a01b75251d0abad251921cb5817260167f79fe11862472f2` |
| Baseline | ✅ The app's keyword reader, measured on the same test set (below) |
| 3–5. Train both candidates and measure them | ✅ Run on 2026-12-13 on a 4-core CPU (results below; `results/`). [`bakeoff.ipynb`](bakeoff.ipynb) repeats it on a free GPU |
| 6–7. Decision; ADR-04; close OQ-07 | 🟡 By the rule, **mmBERT-base**. Proposed in [ADR 0012](../../docs/decisions/0012-text-reader-base-model.md), waiting for the owner's confirmation |

## Files

| File | What it is |
|---|---|
| `data/descriptions.jsonl` | The labelled descriptions, one JSON object per line |
| `data/split.json` | The frozen split: train, validation and test ids, and the test set's hash |
| `labels.py` | The 19 yes/no questions of the bank (a test checks they still match the bank) |
| `data.py` | Loads and checks the descriptions; makes, freezes and checks the split |
| `metrics.py` | Precision and recall per question and per language, threshold tuning, the decision rule |
| `baseline.py` | Scores the app's keyword reader (needs the backend) → `results/keyword_reader.json` |
| `train.py` | Fine-tunes one candidate and scores it on the test set → `results/<candidate>.json` |
| `compare.py` | Puts the results side by side and applies the decision rule |
| `build_notebook.py` | Builds `bakeoff.ipynb`, which carries the code and data above |
| `requirements.txt` | torch and transformers, for training only |

## The descriptions

Each line looks like this:

```json
{"id": "fr-002", "pair": 2, "lang": "fr", "group": "cold", "variant": "plain", "origin": "SYNTHETIC",
 "review": "DRAFT", "text": "Depuis deux jours j'ai le nez bouché, je tousse un peu mais je n'ai pas de fièvre.",
 "labels": {"Q_FEVER": "NO", "Q_RUNNY_NOSE": "YES", "Q_COUGH": "YES"}}
```

- **Labels** give the answer each question gets from the text alone: `YES` or `NO`. A question that is not in
  `labels` is `NOT_MENTIONED`, and the reader must not propose it.
- **Pairs.** `fr-n` and `ar-n` describe the same scenario. The split keeps both in the same set, so a model is
  never trained on the translation of a test description.
- **Groups**: `cold` 30 pairs, `throat` 25, `headache` 25, `diarrhoea` 25, `heartburn` 25, and `mixed` 20 (danger
  signs and several symptoms together). They cover the symptoms of the bank's first illnesses (§5 step 1).
- **Variants**: `plain`; `typo` (10 pairs, typos in both languages); `loanword` (30 MSA descriptions with French
  words such as « nez qui coule », « fièvre », « angine »).
- **Origin and review.** Every description is `SYNTHETIC` (SRS §10.4) and `DRAFT`: the project's AI assistant
  wrote and labelled them from the question bank. No real patient wrote any of them, and none contains personal
  data. Before the numbers count as evidence, a native French reader and a native MSA reader should check the
  wording (DQ-03), and someone other than the author should check the labels against the guide below. Changing a
  test description after training means a new split and a new run (see *Changing the data*).

### Labelling guide

A label states what the text says; it is not a clinical judgement.

1. `YES` only if the text says the symptom is present now. `NO` only if the text denies it (« pas de fièvre »,
   « ليست لدي حمى », « avaler ne me fait pas mal »). Anything vague, hedged or not mentioned is not labelled.
2. A disease name alone is not a symptom: « rhume », « زكام », « angine », « migraine » label nothing by
   themselves. Their symptoms must be stated. « Je me mouche sans arrêt » or « أمسح أنفي طوال الوقت » does
   state a runny nose.
3. **Fever.** A stated temperature of 37.8 or more, or the word fever, is `Q_FEVER` YES. `Q_HIGH_FEVER` (above
   39 °C) is YES only for a stated temperature above 39 (39.4, 40…), and NO for a stated temperature of 39 or
   below. « Forte fièvre » without a number leaves `Q_HIGH_FEVER` unlabelled.
4. **Throat.** « Mal à la gorge », « gorge irritée », « la gorge me brûle », « حلقي يؤلمني » are `Q_SORE_THROAT`.
   A dry throat alone is not, nor is a burning that rises towards the throat after meals (that is heartburn).
   Pain when swallowing is `Q_PAIN_SWALLOWING`; « douleur dans la gorge quand j'avale » is both.
5. **Headache.** Pressure « comme un bandeau / un étau / un casque », or pressing all around the head or on the
   temples and forehead, is `Q_HEAD_BAND`, and also `Q_HEADACHE` (« ma tête serre comme dans un étau »). « Brutal », « d'un coup », « coup de tonnerre », « فجأة » is
   `Q_SUDDEN_SEVERE_HEADACHE` YES; « petit à petit », « progressivement », « تدريجيًا » is NO.
6. **Stomach.** « Crampes », « spasmes », « coliques », « تقلصات », « مغص » are `Q_STOMACH_CRAMPS`; a general
   « mal au ventre » or « بطني يؤلمني » is not. « Diarrhée », « selles liquides », « إسهال » are
   `Q_LOOSE_STOOLS`; « je n'ai plus de diarrhée » is NO.
7. **Heartburn.** A burning behind the breastbone, in the chest or in the stomach (« brûlures d'estomac »,
   « aigreurs », « حرقة ») is `Q_BURNING_AFTER_MEALS`. A sour or acid taste, « remontées acides », « renvois
   acides » are `Q_SOUR_TASTE`; « reflux » alone is not.
8. **Breathing.** « Du mal à respirer », « essoufflé », « j'étouffe », « ضيق في التنفس » are
   `Q_BREATHING_DIFFICULTY` YES; « je respire bien / normalement » is NO. A blocked nose is not.
9. **Dehydration** needs strong thirst and very little urine, or the word itself (« déshydraté », « الجفاف »).
   Normal urine, or « je ne suis pas déshydraté », is NO. Thirst alone is not labelled.
10. **Stiff neck.** « Nuque raide », « je ne peux pas pencher la tête en avant » are YES; « je peux baisser la
    tête sans problème » is NO; neck pain alone is not labelled.
11. **Chest pain on effort**: YES when chest pain comes with effort (stairs, walking fast, running). « Pas de
    douleur dans la poitrine » is NO, and so is a burning that comes after meals but « pas pendant l'effort ».

## The split (AI-12)

- The unit is the pair. Pairs are sorted by stratum (group, and variant: typo, loanword or plain), then by a
  salted hash of the pair number. Every third pair goes to **test**, then every fifth remaining pair to
  **validation**: 80 pairs train (160 descriptions), 20 validation (40), 50 test (100). Each set holds as many
  French as MSA descriptions.
- `python -m ml.text_reader.data --freeze` writes `data/split.json` once, and refuses to replace it.
  `testSha256` covers the id, language, text and labels of every test description, but not the review status:
  marking descriptions REVIEWED keeps the freeze; changing a test text or label breaks it, and the tests fail.

## Metrics and decision rule

- For each description and question, the reader proposes YES or NO, or nothing. **Precision** = correct
  proposals / proposals; **recall** = correct proposals / gold YES-or-NO answers. A wrong value, or a proposal for
  an unmentioned question, counts against precision.
- Per language, the precision and recall cover every (description, question) item. The mean over questions
  (macro) is reported next to them, and so is every question's own score. The **FR–MSA gap** is the difference
  between the French and MSA precisions, in points.
- **Thresholds** (§10.0): for each question, start at 0.70 and raise it (0.75 … 0.99) until precision on
  validation reaches 0.90. A question still below 0.90 at 0.99 is switched off, so it is never proposed.
- **Training** (`train.py`): mean of the token vectors, then one linear layer giving three probabilities per
  question. 25 epochs, batch 16, learning rates 3e-5 and 6e-5 (the encoder; the new layer uses 1e-3), 3 seeds.
  The learning rate with the lower validation loss is kept, and the result is the mean over its 3 seeds. The
  test set is not used for any choice.
- **Decision** (§5 step 6): eligible if precision ≥ 0.90 in **both** languages and the gap is ≤ 5 points. The
  winner is the eligible model with the highest recall; on a tie, the smaller one. If no model is eligible, the
  plan says to raise the per-question thresholds and measure again before switching model. Recall ≥ 0.70 is an
  acceptance target (§10.0), reported next to the decision.
- `TODO(abubaker)`: SRS §10.0 lists "macro precision" among the metrics but does not say whether the 0.90 gate
  uses the per-item (micro) or per-question (macro) precision. This kit gates on the per-item precision of each
  language and shows the macro value next to it. Please confirm.

## How to run

### On Google Colab (free GPU)

1. Open [colab.research.google.com](https://colab.research.google.com) → *File → Upload notebook* →
   `ml/text_reader/bakeoff.ipynb` (download it from GitHub first). After this branch is merged you can also use
   *File → Open notebook → GitHub* with the repository.
2. *Runtime → Change runtime type → T4 GPU*, then *Runtime → Run all*.
3. After about 15–30 minutes the browser downloads `bakeoff_results.zip`. Unzip it into `results/` here (or send
   it to whoever records the decision), then run `python -m ml.text_reader.compare`.

### Anywhere else with internet access

```bash
pip install -r ml/text_reader/requirements.txt
python -m ml.text_reader.data                       # check the data and the frozen split
python -m ml.text_reader.train --candidate xlmr-base
python -m ml.text_reader.train --candidate mmbert-base
python -m ml.text_reader.compare
```

A GPU is used when there is one. On a CPU it works but is much slower: [ESTIMATE] a few hours for both
candidates on 4 cores. `--learning-rates 3e-5 --seeds 1,2` halves that, but it is then a smaller search.

### Changing the data

- Run `python -m ml.text_reader.data` after any edit: it lists every problem.
- Train and validation descriptions can be added or corrected freely. Correcting a **test** description means
  deleting `data/split.json` on purpose, freezing again before any training, saying why in `docs/CHANGELOG.md`,
  and training again.
- Then run `python -m ml.text_reader.baseline` and `python -m ml.text_reader.build_notebook`. The tests fail
  until the baseline result and the notebook match the data.

## Results (test set, mean of 3 seeds)

| Candidate | Precision FR | Precision MSA | Gap (points) | Recall | Size (MB, 32-bit) | CPU ms / description |
|---|---|---|---|---|---|---|
| **mmBERT-base** (learning rate 6e-5) | **0.922** | **0.925** | **0.33** | 0.547 | 1,228 | 37.8 |
| XLM-R-base (learning rate 3e-5) | 0.819 | 0.839 | 2.03 | 0.507 | 1,112 | 26.0 |
| keyword reader (app today, for comparison) | 0.976 | 0.975 | 0.12 | 0.653 | 0 | 0.1 |

- **Decision rule:** only mmBERT-base is eligible (precision ≥ 0.90 in both languages, gap ≤ 5 points), so it is the
  winner. It does **not** meet the recall target of 0.70, and neither does any other reader here.
- Per seed, mmBERT-base scored 0.931 / 0.905, 0.902 / 0.925 and 0.932 / 0.944 (FR / MSA), so every seed passed.
  XLM-R-base was below 0.90 in every seed.
- CPU time: 4 threads, median of 100 test descriptions, tokenising included. Both are far below the 3 s timeout.
- `python -m ml.text_reader.rethreshold` re-scores the saved probabilities with higher threshold floors. Raising
  the floor buys precision with recall: for mmBERT-base, 0.95 gives 0.970 / 0.980 at recall 0.415. This is
  exploratory, because it reads the test set at several floors (`results/rethreshold.json`).
- **Reading:** with 160 training descriptions, the fine-tuned reader is less precise than today's keyword reader
  and recalls less. Recall should grow with the ≥ 1,000 descriptions of §10.4. These numbers choose the base
  model; they do not show the reader is ready.

## Keyword reader on the test set (baseline)

| Candidate | Precision FR | Precision MSA | Gap (points) | Recall | Recall FR | Recall MSA |
|---|---|---|---|---|---|---|
| keyword reader (app today) | 0.976 | 0.975 | 0.12 | 0.653 | 0.669 | 0.637 |
| keyword reader (before the negation fixes) | 0.953 | 0.890 | 6.32 | 0.625 | 0.661 | 0.589 |

At the time of the bake-off the keyword reader would not have passed the gate, mostly because of missed MSA
negations such as « ليست لدي حمى » (« I have no fever ») read as fever. Those are fixed. **Read the new numbers with
care:** the fixes were written after looking at the errors on these same 300 descriptions, test set included, so the
new score is optimistic. The trained models never saw the test set.

## Limitations (to state in the report; SRS §10.4, R-10)

- One author wrote the descriptions from templates, and the French and MSA texts of a pair are close
  translations. Real users write more varied text, so scores here are an upper bound.
- The test set is small: some questions rest on a few items (for example 2 test descriptions with a stiff neck).
  Read per-question numbers with care. The validation set (40) is also small, so thresholds move between seeds.
- No Tunisian dialect yet. Risk MS-1 suggests 30 dialect descriptions in the test set only, to measure the
  drop. They need a native speaker.
- The production reader needs at least 1,000 descriptions written from the case set (§10.4). These 300 are
  only for choosing the base model.
- The optional Qwen3-1.7B challenger (§5 step 3) is not included.
