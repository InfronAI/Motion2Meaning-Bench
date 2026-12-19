# Does training across conditions help with ten new characters?

[Protocol and amendments](../experiments/newwords-protocol.md) · [Recalculation and Source](../docs/newwords.md) · [All scores](newwords-scores.jsonl) · [Summary](newwords.json) · [Post-hoc investigation](word-diagnosis.json)

Each clip contains one character. Training includes every character but excludes every recording by the test participant. We check whether the same person and character are recognized under both conditions. Each fold fits a separate model. Folds reuse observations, so combinations, training assignments and predictions are dependent.

The original conditions are normal speech, frontal signs and uniform sampling. The changed conditions are whispers, left-side views and locally varied speed. The six pen renderings count as participants. Each pen model trains only on other renderings under the original condition. Signs represent single-character entries, while speech can have homophones. Results apply only to this closed vocabulary.

The duplicate baseline repeats the same examples. The full mix adds the other condition for each training participant. The balanced mix uses one condition per participant with as even a split as possible. Each assignment is scored separately, then averaged. Fractional counts are expectations rounded to three decimal places. Ties and missing matches count predictions. Other columns count person-character combinations.

## Main analysis, remove speakers with incomplete annotations

10 A character, Lip reading 5 groups, Sign language 6 groups, Synthetic pen 6 groups, Total 340 Segment. each has a development split, a test split, pair accuracy, signer, speaker, character, pen shaft, frame, blind reading, reference answer, contact sheet 6 Lip reading, 20 Equal-quantity training allocation for sign language.

| Modality | Training or reference | Subject × character | Original hits | New hits | Both correct | Both wrong | Ties | No match |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lip reading | Original | 50 | 17 | 22 | 9 | 20 | 0 | 0 |
| Lip reading | Balanced mix | 50 | 18.333 | 23.667 | 13.167 | 21.167 | 0 | 0 |
| Lip reading | Original twice | 50 | 18 | 22 | 10 | 20 | 0 | 0 |
| Lip reading | Full mix | 50 | 21 | 24 | 16 | 21 | 0 | 0 |
| Lip reading | Changed only | 50 | 15 | 20 | 10 | 25 | 0 | 0 |
| Sign language | Original | 60 | 43 | 15 | 13 | 15 | 0 | 0 |
| Sign language | Balanced mix | 60 | 34.2 | 24.75 | 14.95 | 16 | 0 | 0 |
| Sign language | Original twice | 60 | 44 | 13 | 12 | 15 | 0 | 0 |
| Sign language | Full mix | 60 | 37 | 29 | 18 | 12 | 0 | 0 |
| Sign language | Changed only | 60 | 9 | 30 | 4 | 25 | 0 | 0 |
| Synthetic pen | Equal arc length | 60 | 60 | 60 | 60 | 0 | 0 | 0 |
| Synthetic pen | Stroke count only | 60 | 24 | 24 | 24 | 36 | 72 | 0 |

### Changes in recognition under both conditions relative to original training

Ranges show changes in rates when one participant or character is removed at a time with predictions fixed. These are sensitivity checks, not confidence intervals.

| Modality | Vs. original training | Retain | Gained | Lost | Change (pp) | Omit one person | Omit one character |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lip reading | Balanced mix | 7 | 6.167 | 2 | 8.333 | 5.833 to 11.667 | 6.296 to 10.37 |
| Lip reading | Full mix | 8 | 8 | 1 | 14 | 7.5 to 17.5 | 11.111 to 17.778 |
| Sign language | Balanced mix | 6.8 | 8.15 | 6.2 | 3.25 | -1.2 to 6.4 | 0 to 6.204 |
| Sign language | Full mix | 8 | 10 | 5 | 8.333 | 4 to 14 | 3.704 to 12.963 |

### Maintain three-way intersection

The two-character analysis includes every unordered pair. Both characters must be correct for the same participant and training allocation in each modality. Both characters across both conditions and all three modalities require 12 correct predictions. These pairs were not designed as semantic minimal pairs.

| Lip and Sign Language Training | Character combinations | Original three-way pair | Three-path pair | Two times three routes pair | Two-character combination | Two chars, two times, three modalities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 1800 | 564 | 210 | 66 | 8100 | 12 |
| Balanced mix | 1800 | 433.35 | 364.65 | 142.05 | 8100 | 47.55 |
| Original twice | 1800 | 570 | 174 | 78 | 8100 | 6 |
| Full mix | 1800 | 552 | 438 | 222 | 8100 | 120 |
| Changed only | 1800 | 84 | 390 | 12 | 8100 | 0 |

## Sensitivity analysis retaining every participant and excluding e4 from all three modalities

9 A character, Lip reading 6 groups, Sign language 6 groups, Synthetic pen 6 groups, Total 324 Segment. each has a development split, a test split, pair accuracy, signer, speaker, character, pen shaft, frame, blind reading, reference answer, contact sheet 20 Lip reading, 20 Equal-quantity training allocation for sign language.

| Modality | Training or reference | Subject × character | Original hits | New hits | Both correct | Both wrong | Ties | No match |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Lip reading | Original | 54 | 21 | 27 | 16 | 22 | 0 | 0 |
| Lip reading | Balanced mix | 54 | 22.15 | 26.45 | 15.65 | 21.05 | 0 | 0 |
| Lip reading | Original twice | 54 | 22 | 28 | 16 | 20 | 0 | 0 |
| Lip reading | Full mix | 54 | 26 | 27 | 18 | 19 | 0 | 0 |
| Lip reading | Changed only | 54 | 22 | 29 | 14 | 17 | 0 | 0 |
| Sign language | Original | 54 | 39 | 13 | 10 | 12 | 0 | 0 |
| Sign language | Balanced mix | 54 | 30.6 | 20.95 | 12.9 | 15.35 | 0 | 0 |
| Sign language | Original twice | 54 | 39 | 12 | 10 | 13 | 0 | 0 |
| Sign language | Full mix | 54 | 35 | 24 | 15 | 10 | 0 | 0 |
| Sign language | Changed only | 54 | 9 | 30 | 6 | 21 | 0 | 0 |
| Synthetic pen | Equal arc length | 54 | 54 | 54 | 54 | 0 | 0 | 0 |
| Synthetic pen | Stroke count only | 54 | 18 | 18 | 18 | 36 | 72 | 0 |

### Changes in recognition under both conditions relative to original training

Ranges show changes in rates when one participant or character is removed at a time with predictions fixed. These are sensitivity checks, not confidence intervals.

| Modality | Vs. original training | Retain | Gained | Lost | Change (pp) | Omit one person | Omit one character |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lip reading | Balanced mix | 11.6 | 4.05 | 4.4 | -0.648 | -2.111 to 0.778 | -4.167 to 0.729 |
| Lip reading | Full mix | 15 | 3 | 1 | 3.704 | 2.222 to 4.444 | 2.083 to 6.25 |
| Sign language | Balanced mix | 4.65 | 8.25 | 5.35 | 5.37 | 1.222 to 8.222 | 2.917 to 8.333 |
| Sign language | Full mix | 5 | 10 | 5 | 9.259 | 2.222 to 13.333 | 6.25 to 14.583 |

### Maintain three-way intersection

The two-character analysis includes every unordered pair. Both characters must be correct for the same participant and training allocation in each modality. Both characters across both conditions and all three modalities require 12 correct predictions. These pairs were not designed as semantic minimal pairs.

| Lip and Sign Language Training | Character combinations | Original three-way pair | Three-path pair | Two times three routes pair | Two-character combination | Two chars, two times, three modalities |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 1944 | 642 | 240 | 120 | 7776 | 12 |
| Balanced mix | 1944 | 515.25 | 415.71 | 177.615 | 7776 | 53.745 |
| Original twice | 1944 | 642 | 252 | 132 | 7776 | 12 |
| Full mix | 1944 | 714 | 480 | 228 | 7776 | 84 |
| Changed only | 1944 | 114 | 648 | 30 | 7776 | 0 |

## Which characters benefit from the full mix?

| characters | Lip reading correct twice | Sign correct twice | Pen correct twice | Joint hits |
| --- | ---: | ---: | ---: | ---: |
| 也 | 1 | 0 | 6 | 0 |
| 嫩 | 0 | 1 | 6 | 0 |
| 我 | 3 | 4 | 6 | 72 |
| 撸 | 2 | 3 | 6 | 36 |
| 李 | 2 | 0 | 6 | 0 |
| 柳 | 0 | 0 | 6 | 0 |
| 耳 | 3 | 4 | 6 | 72 |
| 肉 | 2 | 1 | 6 | 12 |
| 门 | 2 | 0 | 6 | 0 |
| 饿 | 1 | 5 | 6 | 30 |

Two-character co-occurrence pairs and their frequencies“我、撸” 12、“我、耳” 36、“我、饿” 24、“撸、耳” 12、“撸、肉” 12、“撸、饿” 12、“耳、肉” 6、“肉、饿” 6.All others zero.

## Why do equal-mix variations of lip movements lack stability?

This [follow-up](../experiments/word-diagnosis.md) was designed after inspecting both sets of results. The first five participants are unchanged. Fwml is new. The analysis first restricts scoring, then varies candidates, training vocabulary and training participants. The last three steps replace participants in nine-character retraining, add a training participant and include the new participant in held-out testing. Changes cannot establish any individual’s ability.

| Configuration | Test combination | Original training, both correct | Balanced training, both correct | Change (pp) |
| --- | ---: | ---: | ---: | ---: |
| Five participants, ten characters | 50 | 9 | 13.167 | 8.333 |
| Exclude e4 from scoring | 45 | 9 | 12.333 | 7.407 |
| Also mask the e4 score | 45 | 10 | 13.5 | 7.778 |
| Retrain with 9-character input | 45 | 12 | 13.833 | 4.074 |
| 4-person training, rotate one participant | 45 | 12.5 | 12.25 | -0.556 |
| Add a fifth training participant | 45 | 13 | 13.35 | 0.778 |
| Include the sixth held-out participant | 54 | 16 | 15.65 | -0.648 |

### Remove one character from training and evaluation split, then retrain

| Remove | Test combination | Original training, both correct | Balanced training, both correct | Change (pp) |
| --- | ---: | ---: | ---: | ---: |
| 也 | 45 | 9 | 12.5 | 7.778 |
| 嫩 | 45 | 11 | 14.167 | 7.037 |
| 我 | 45 | 8 | 10.833 | 6.296 |
| 撸 | 45 | 10 | 12.833 | 6.296 |
| 李 | 45 | 7 | 11.833 | 10.741 |
| 柳 | 45 | 9 | 15 | 13.333 |
| 耳 | 45 | 8 | 11.833 | 8.519 |
| 肉 | 45 | 9 | 12.667 | 8.148 |
| 门 | 45 | 7 | 10.5 | 7.778 |
| 饿 | 45 | 12 | 13.833 | 4.074 |

The [follow-up results](word-diagnosis.json) give denominators for all 36 combinations per replacement. The [raw scores](word-diagnosis-scores.jsonl) include each candidate score used in the comparison.
