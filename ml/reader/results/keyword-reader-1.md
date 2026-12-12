# Text reader evaluation — keyword-reader-1

Test set: `ml/reader/data/test.jsonl`, sha256 `27cbc19dfd69107b…`, 128 descriptions (118 scored, 10 dialect reported apart).

## Headline

| Language | Precision | Recall | Proposed | Gold items |
|---|---|---|---|---|
| French | 0.96 | 0.70 | 77 | 105 |
| MSA (incl. French words) | 0.89 | 0.65 | 75 | 103 |

FR–MSA precision gap: 0.07

| Acceptance check (SRS §10.0) | Result |
|---|---|
| Precision ≥ 0.90 in both languages | ❌ fail |
| Recall ≥ 0.70 in both languages | ❌ fail |
| FR–MSA precision gap ≤ 5 points | ❌ fail |

## By question (French + MSA)

| Question | Precision | Recall | Proposed | Gold |
|---|---|---|---|---|
| Q_FEVER | 0.96 | 0.88 | 23 | 25 |
| Q_RUNNY_NOSE | 0.92 | 0.52 | 12 | 21 |
| Q_SNEEZING | 1.00 | 1.00 | 13 | 13 |
| Q_SORE_THROAT | 0.87 | 0.91 | 23 | 22 |
| Q_PAIN_SWALLOWING | 0.56 | 0.50 | 9 | 10 |
| Q_COUGH | 1.00 | 0.80 | 20 | 25 |
| Q_HEADACHE | 0.93 | 0.65 | 14 | 20 |
| Q_HEAD_BAND | 1.00 | 0.25 | 2 | 8 |
| Q_LOOSE_STOOLS | 1.00 | 0.61 | 11 | 18 |
| Q_STOMACH_CRAMPS | 0.86 | 0.32 | 7 | 19 |
| Q_BURNING_AFTER_MEALS | 1.00 | 0.64 | 9 | 14 |
| Q_SOUR_TASTE | 1.00 | 0.69 | 9 | 13 |

## By kind of text

| Kind | Precision | Recall | Gold items |
|---|---|---|---|
| typo | 1.00 | 0.74 | 19 |
| mixed | 0.92 | 0.75 | 16 |
| dialect | 0.86 | 0.38 | 16 |
| latin | – | 0.00 | 4 |

Duration (number reader, FR-41 step 3b): 14/25 read correctly, 0 read wrong, 11 missed.
