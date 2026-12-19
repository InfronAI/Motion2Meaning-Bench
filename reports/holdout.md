# Testing the same ten-character classifiers on new participants

[Prespecified protocol](../experiments/holdout-protocol.md) · [Sample index](../data/holdout/index.jsonl) · [Candidate scores](holdout-scores.jsonl) · [Results by participant, character and configuration](holdout.json) · [Inspect individual clips](http://127.0.0.1:8765/#/data/newwords?phase=holdout&mode=lip&word=撸&method=balanced)

**On new participants, equal-size mixed training improved average performance in both modalities, yet fewer characters were correct in both.** With lip reading held at equal-size mixing, switching signing to equal-size mixing improved its mean by 2.458/20 but reduced joint hits from 4.344/80 to 2.979/80. Excluding lu from scoring reversed the comparison. We examined joint results after seeing the separate modality scores.

## Which participants and models were used?

The [first ten-character study](newwords.md) held out one participant per fold and trained on the rest. Here we use four additional speakers (Fdx, Fhy, Mccy and Mdyf) and four Chinese National Sign Language signers (01–04). None of the eight took part in fitting these ten-character models. They appeared in earlier studies, and their original crop settings remain in use. They are new to these fits only. We did not recruit anyone.

We checked paths against the [official asset index](../data/scenes/assets.json). The original tasks used normal speech clips of men, liu, li and rou from these speakers and wo from these signers. We removed each reused character from both conditions in its modality. That left 6 lip-reading and 9 sign characters, or 48 + 72 = 120 clips across participants and conditions. All [120 originals](../experiments/holdout-sources.jsonl) matched the vocabulary. Neither originals nor rendered clips shared a SHA-256 hash with official tasks, earlier transfer studies or the first ten-character study. The prespecified analysis used the 80 clips for the five shared characters ye, nen, lu, er and e.

Retain training materials, training assignment, parameters, and candidate lists from the first set of recognizers. Each model is refitted from pixels: first validated per candidate score on a leave-one-speaker's samples, then scored by another group of four. The leave-one-speaker remains excluded from training in this refitting. Two test conditions use the same recognizer, applied only to the current subset, without revealing the signer, condition, or which characters are tested. Lip movements: normal speech and whispering; sign language: front and left views. The latter two may capture the same action.

## Can it recognize correctly under both conditions?

One person, one character per trial. Each trial requires the same model to uniquely and correctly predict under two conditions. Each method equally weights saved training personnel and condition allocation. Decimal values represent expected hits. For lip-reading, the original condition uses 4 speakers with normal speech per fold; an equal mixture randomly selects 2 of them to speak in whispers, yielding 6 combinations per fold. For sign language, 5 signers are used per fold, with 2 or 3 of them switching to left-hand signing, resulting in 20 combinations. Training volume remains unchanged for both.

| Recognizer and scoring range | Modality | First batch original training → Equal mixture | Another original training → Equal-weight mixture | another change in percentage points | another set of configuration variation ranges |
| --- | --- | ---: | ---: | ---: | ---: |
| Ten classes, five shared characters | Lip reading | 2 → 4.833 / 25 | 1.4 → 2.7 / 20 | +6.5 | −10 to +25 |
| Ten classes, five shared characters | Sign language | 10 → 10.2 / 30 | 5.5 → 7.958 / 20 | +12.292 | −10 to +35 |
| Ten classes, exclude e4 at scoring only | Lip reading | 2 → 4 / 20 | 1.4 → 2.433 / 16 | +6.458 | −12.5 to +25 |
| Ten classes, exclude e4 at scoring only | Sign language | 6 → 5.95 / 24 | 2.833 → 4.583 / 16 | +10.938 | −18.75 to +37.5 |
| Nine classes, four shared characters after retraining | Lip reading | 6 → 4.8 / 24 | 1 → 2.6 / 16 | +10 | −12.5 to +37.5 |
| Nine classes, four shared characters after retraining | Sign language | 6 → 7.15 / 24 | 4.667 → 5.517 / 16 | +5.313 | −18.75 to +37.5 |
| Ten classes, all available characters in this modality | Lip reading | 5 → 7.333 / 30 | 1.4 → 2.867 / 24 | +6.111 | −8.333 to +20.833 |
| Ten classes, all available characters in this modality | Sign language | 12 → 12 / 54 | 6.667 → 9.908 / 36 | +9.005 | −8.333 to +25 |

The nine-model approach retains the handling of initial annotation inconsistencies. After removing "starving," all six training candidate speakers are preserved, with five speakers used per lip-reading segment. Removing "starving" also alters the candidates the classifier must distinguish. For the ten-model, modifying only one line of scoring range can help clarify these two steps. The initial nine-model lip-reading results show a 5-point drop on the common four-character set, while the other group shows a 10-point increase. In all four pre-specified comparisons, the latter group shows improvement, though directional differences between groups remain.

| ten categories of common characters | Original hits | after change | Both correct | wrong twice | vs original training retained / added / lost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lip reading · Original | 5.2 | 7.2 | 1.4 | 9 | 1.4 / 0 / 0 |
| Lip reading · Balanced mix | 5.9 | 5.767 | 2.7 | 11.033 | 0.5 / 2.2 / 0.9 |
| Lip reading · Original twice | 5.4 | 7.4 | 1.4 | 8.6 | 1.2 / 0.2 / 0.2 |
| Lip reading · Full mix | 8.4 | 7.2 | 3.6 | 8 | 0.6 / 3 / 0.8 |
| Lip reading · Changed only | 6.4 | 5.6 | 3.6 | 11.6 | 0.4 / 3.2 / 1 |
| Sign language · Original | 15.167 | 5.833 | 5.5 | 4.5 | 5.5 / 0 / 0 |
| Sign language · Balanced mix | 14.783 | 9.967 | 7.958 | 3.208 | 2.983 / 4.975 / 2.517 |
| Sign language · Original twice | 15 | 5.5 | 4.833 | 4.333 | 4.667 / 0.167 / 0.833 |
| Sign language · Full mix | 16.167 | 11.833 | 11.167 | 3.167 | 3.333 / 7.833 / 2.167 |
| Sign language · Changed only | 5.167 | 12.333 | 3.833 | 6.333 | 0.167 / 3.667 / 5.333 |

Each row has a denominator of 20. Equal-size mixing increased both double hits and double misses for lip reading, while whisper accuracy fell. Of 30 configurations, 21 improved, 3 tied and 6 declined. All four speakers improved on average. For signing, 105 of 120 configurations improved, 9 tied and 6 declined. Mean changes by signer were +29.333, +1.167, −0.5 and +19.167 percentage points. Full mixing doubles the training set. The ranges reflect training choices and are not confidence intervals.

## Can two speakers correctly identify the same character?

[Post hoc analysis plan](../experiments/holdout-overlap.md) · [Per-character contribution and column reordering](holdout-overlap.json)

Assign one speaker and one signer per character; all four inputs must be correct. Five characters, 4×4 = 16 speaker-signer pairs per character. For two-character sequences, use the same speaker and signer pair and identical models, evaluate all 8 unordered two-character combinations. No synthesized pen. Repeating original pairings does not introduce new speakers or enable independent observation. Reorder references preserves each speaker and model's two judgments per character, only randomizes the mapping between lip and hand gestures, yielding 120 permutations.

| lip training | Sign language training | all four correct / 80 | mean pooling | “Lü” contributes | scoring removes "lǚ" / 64 | two-character eight-item correct / 160 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Original | Original | 0.433 | 1.54 | 0.433 | 0 | 0 |
| Original | Balanced mix | 1.44 | 2.228 | 0.16 | 1.28 | 0 |
| Balanced mix | Original | 4.344 | 2.97 | 3.611 | 0.733 | 0.1 |
| Balanced mix | Balanced mix | 2.979 | 4.298 | 1.333 | 1.646 | 0.154 |

Both two-modalities are mixed, with the original conditions increased by 2.546 groups. After randomizing the character correspondences, the average increase is also 2.758 groups. If only considering the incremental change in sign language, after mixing with fixed lip-reading, the change is −1.366 groups. The character "lǚ" itself decreases by 2.278 groups, while the other four characters collectively increase by 0.912 groups. Among the nine categories of models, the scores on four shared characters drop from 5.333/64 to 2.595/64; removing "lǚ" results in a shift from 0.422/48 to 0.984/48. These omitted characters only affect the statistics and no re-fitting was performed. When examining two characters together, the direction differs, and absolute matches are extremely rare, so no system can be selected based on this.

These results suggest that the report should **simultaneously include double matches per modality, specific lexical item co-occurrences, and paired clip outcomes**. Individual words can alter the direction of comparison. Prior to the next round of word substitution, common endings and character analysis should be fixed, and word meanings should be reviewed using independent materials and proficient signers. Inference of the specific semantic content of "lǚ" cannot be drawn from a single syllable, nor can hand gesture semantic competence be inferred solely from differences between two camera views.

## How to recalculate

At the project root directory, use a locked environment, FFmpeg, and ffprobe. First, verify the source and predictions. Second, perform pixel-level fitting 482 times, and for each category, cross-check the previous 9,064 individual predictions against the current batch of 27,744 predictions. Third, enumerate the intersection of two paths using word count products and personnel combinations; the number of times represents computational load.

```bash
.venv/bin/python -m experiments.holdout
.venv/bin/python -m experiments.holdout --refit
.venv/bin/python -m experiments.holdout_overlap
```

This batch, together with [the first batch](../docs/newwords.md#source-attribution-and-optional-reconstruction), is derived from the same two publicly available corpora. The materials are derived from Jian Zhou's [An Audio-Visual Whisper Database in Chinese v2](https://zenodo.org/records/17424107) and Siyuan Jing's [NationalCSL-DP v3](https://figshare.com/articles/media/NationalCSL-DP/27261843/3), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Lip reading retains each frame, using each individual's fixed cropping region and removing audio tracks. Sign language is generated from Pics' front and left photographs in sequence to produce video clips. Both modalities are encoded as silent H.264. The eight ZIP files from upstream only extract necessary components and verify them, without full validation of the remote compressed packages. If the original files are already available, the following command can be used to reconstruct them separately, preserving the original clips.

```bash
.venv/bin/python scripts/transfer_sources.py --holdout build/other-people --archives build/archives
.venv/bin/python -m experiments.holdout_data build/other-people --output build/other-videos
diff -qr data/holdout build/other-videos
```
