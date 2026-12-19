# Is the gain from changing training conditions still present with a new vocabulary list?

[Main Analysis Table](../reports/newwords.md) · [Experiment protocol and scoring revisions](../experiments/newwords-protocol.md) · [View character by character](http://127.0.0.1:8765/#/data/newwords) · [Previous 16-char experiment](transfer.md)

**Can the classifier recognize the same character from the same participant under both conditions?** With one training clip per person and character, double hits rose from 9/50 to a mean of 13.167/50 for lip reading and from 13/60 to 14.95/60 for signing. Under another exclusion rule consistent with the annotations, lip reading fell from 16/54 to 15.65/54. Together with the participant substitutions and matched-frame checks below, these results do not establish a consistent gain across conditions.

The [replication](../reports/holdout.md) reuses 482 lip-reading and sign configurations on 120 clips from 8 people excluded from all training folds. We report the initial 358 clips separately below.

## What observations are new

- The ten characters are ye3, nen4, wo3, lu1, li3, liu3, er3, rou4, men2 and e4. None appears in the earlier 16-word study. The syllable task used men2, liu3, li3 and rou4. Sparse Chinese National Sign Language and Taiwan Sign Language tasks used wo3. Writing reuses stroke data for wo3 and men2. Training participants demonstrate all test characters in each fold, so this measures closed-vocabulary recognition across people. Lip reading has homophone ambiguities. The catalog uses li3 as a surname and lu1 for rolling up a sleeve. Choosing from the list does not establish understanding of meaning.
- [Source Table](../experiments/newwords-sources.jsonl) contains 240 rows, including 120 Mandarin video clips with annotations and 120 sets of sign language photographs. Compared to the 528 source summaries of the official task and previous studies involving new participants, no identical original sources are shared. Compared to 720 tasks and previous four batches of studies, no identical clips are shared. Comparison based on summaries cannot rule out the possibility of different camera angles, different post-production versions, or variations due to the same performer.
- The 81st entry in the Mandarin directory for "è" is marked as e4; the Fwml whispered speech is annotated as e2. Retain two original records and exclude the speaker's two segments for this character, without modifying the annotations or using them in any training. For Flrm standard pronunciation, the 55th entry for "ròu" has rou4 followed by a line break; only the leading and trailing whitespaces are stripped during comparison. All other entries are verified according to the directory. [Deployment index](../data/newwords/index.jsonl) contains 118 lip-reading segments, 120 segments of Chinese National Sign Language, and 120 synthetic pen segments.
- Main analysis uses 5 speakers, 6 signers, and 6 renderings, 10 characters each with two conditions, totaling 340 segments. Sensitivity analysis removes "è" from all three modalities, retains 6 speakers, re-trains nine characters, totaling 324 segments. Both analyses share most inputs. Participants appear in prior studies. Each fold holds out all characters and both conditions for the evaluator, with training and testing participants separated only within that fold.
- The original pen sequence for lu1 contains 182 time points. Before scoring we standardized both conditions to 240 frames while retaining every original time point. Local speed changes alternately slow the first and last sections. The tip has no contact indicator. Generation and recognition share a family of stroke centerlines, limiting generalization to real inkless writing.

## Review record on page

Select main analysis or jiuzi sensitivity analysis, then choose expression and method. Above shows expected counts for all held-out splits. Below select specific held-out persons, characters, and training assignments to view two video clips, predictions, per-category scores, training personnel, and summary. The training assignment dropdown lists trainers provided only with new conditions. The two clips are synchronized by relative progress; aligning frames does not imply actions occurred simultaneously. Sign language displays 0.4 seconds per frame; original action speed is unknown.

Original condition training uses ordinary speech or positive sign language. Equal mixing assigns each trainer half ordinary and half whispered, positive or left-hand, exhaustively covering all combinations. 4 trainers have 6 variants, 5 have 20. Each variant is scored independently, then averaged. Both segments must come from the same fit. Duplicate original conditions reuse identical data, full mixing reveals each trainer's two conditions. Lip movements use local features with dynamic time warping bandwidth 4; sign language uses unordered motion features. Both use the legacy regularized fitting. Pen shaft templates are extracted from original condition clips of other parameters. No matches or missing matches are scored as correct.

For each character, multiply the counts of correct responses across the three modalities. With full mixed training, all three modalities were correct on both takes in 222/1,800 combinations. Two characters (“I” and “ear”) accounted for 144 of those hits. For all 45 unordered pairs, keep the participant, condition and fit fixed within each modality and require all 12 predictions to be correct. Full mixing yielded 120/8,100 and equal-size mixing yielded an expected 47.55/8,100. These are not minimal semantic pairs. Repeated participants and characters mean that 8,100 is not a sample size. An independent implementation enumerates intersections across folds with bit masks to check the product calculation.

## Three post-hoc checks

Does the intersection of three modalities concentrate on specific characters? [Scheme](../experiments/word-overlap.md) and [Precise Reordering Results](../reports/word-overlap.json) retain per-modality, per-person, per-training session, and per condition hit records, altering only how hand gesture characters and other modality characters correspond. The performance of each hand gesture character is shifted across the entire column. Each character has been correctly identified by all six pen types, with pen contributions fixed at 6 under both conditions. Thus, the per-character average equals the total number of lip-reading double hits multiplied by the total number of hand gesture double hits, multiplied by 6, divided by the number of characters. For pairs of characters, the joint hit rate is observed within the same person and same training session. After reordering, any two characters are equally likely to map to any unordered pair, so the number of characters in the previous expression is replaced by the combination number, and the average is obtained by using the total number of two-character joint hits per modality.

| Character set and training | character observation value | mean pooling | 5th to 95th percentile | statistic exclude me, ear behind, observation / mean | two-observation value / mean |
| --- | ---: | ---: | --- | --- | --- |
| cross original condition | 66 | 70.2 | 18 to 132 | 30 / 33.75 | 12 / 12 |
| cross-equivalent blending | 142.05 | 118.105 | 76 to 161.2 | 55.8 / 56.25 | 47.55 / 35.444 |
| cross-complete mixed | 222 | 172.8 | 108 to 234 | 78 / 75 | 120 / 92.4 |
| nine-character original condition | 120 | 106.667 | 60 to 156 | 36 / 46.286 | 12 / 22.167 |
| nine-character equal-weight mixture | 177.615 | 134.59 | 90.315 to 181.35 | 52.575 / 51.163 | 53.745 / 32.743 |
| nine-character complete mixed | 228 | 180 | 108 to 252 | 84 / 72 | 84 / 58.333 |

For single-character subsets, retain permutation frequencies using recursive subsetting; cross-character: 3,628,800 combinations, nine-character: 362,880. Method comparison uses pairwise subtraction of identical permutations. Cross-character equal-mix pairs add 76.05 to original training, and average 47.905 when scrambling character mappings—differing by 28.145. Excluding "I" and "ear" columns was a sensitivity check post-analysis; no retraining performed. Cross-analysis denominators drop from 1,800 to 1,440, and from 1,944 to 1,512 for nine-character analysis. Term difficulty may be related; full column swaps provide only descriptive reference, not evidence of shared linguistic ability. Percentiles in the table are not confidence intervals.

**Exclusion Methods and Training Personnel.** [Scheme](../experiments/word-diagnosis.md) and [Stepwise Computation](../reports/word-diagnosis.json) use the same 45 reserved character combinations, sequentially varying scoring ranges, candidate characters, and fitted vocabulary lists. The lip-reading deviation for the nine-character retraining is +4.074 percentage points. With training personnel kept constant, one participant is rotated in to serve as a fully annotated Fwml; on average, the four substitutions yield −0.556 percentage points. The direction of change varies with the selected training participant. This decomposition depends on the sequence of steps and cannot be attributed to the capability of any individual.

**Only consider frame count and uniform sampling.** For lip reading, there are 58/59 groups and for Chinese National Sign Language, there are 38/60 groups with different frame counts under the two conditions. [Baseline scheme](../experiments/frame-budget.md) reuses the same training allocation, first selecting the training clip with the closest frame count for each character. Then, during both training and testing, only the midpoint of evenly divided frames is selected: 16 frames for lip reading and 8 frames for sign language, without requiring repeated frames. Static segments are no longer removed from lip reading. Finally, the retrained model is fixed, and only the order of test features is randomized. [Summary](../reports/frame-budget.json) and [Complete per-category scores](../reports/frame-budget-scores.jsonl) are saved separately.

The following table lists the number of correct responses for each category. The column for equal division assumes that each segment is independently and uniformly selected from the top-ranked category; all other columns award only the highest score for the uniquely correct response.

| character set | Channels and training | number of groups | Original analysis | only frame count | frames per second (fps) equalized average | frame-level retraining | out-of-order testing with equal-frame delay |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cross | Lip reading · Original | 50 | 9 | 1 | 1.750 | 10 | 2 |
| cross | Lip reading · Balanced mix | 50 | 13.167 | 0.500 | 1.208 | 11.167 | 3.167 |
| cross | Sign language · Original | 60 | 13 | 0 | 1.160 | 9 | 9 |
| cross | Sign language · Balanced mix | 60 | 14.950 | 0.050 | 1.067 | 13.900 | 13.900 |
| nine characters | Lip reading · Original | 54 | 16 | 0 | 1.333 | 11 | 2 |
| nine characters | Lip reading · Balanced mix | 54 | 15.650 | 0.350 | 0.972 | 13.250 | 4.050 |
| nine characters | Sign language · Original | 54 | 10 | 0 | 1.190 | 9 | 9 |
| nine characters | Sign language · Balanced mix | 54 | 12.900 | 0.050 | 1.045 | 12.400 | 12.400 |

Under original-condition training on ten characters, frame counts produced ties on 118 of 120 sign clips. For 31 groups both top sets contained the correct character, yet strict double hits remained at 0. Frame counts alone did not reproduce the full classifier. After matching frame counts, shuffling lost 9 of the 10 lip-reading double hits and added 1 new hit. The order-independent sign features gave unchanged class scores by design. Matching affects sampling density and lip preprocessing. Shuffling may introduce unfamiliar inputs. Other speed cues remain possible, so the results cannot establish an understanding of natural order.

## Offline recalculation

```bash
.venv/bin/python scripts/verify_newwords.py
.venv/bin/python scripts/verify_newwords.py --refit
.venv/bin/python -m m2m offline build/ten-words.html --family tasks-words --open-newwords
```

Use Python 3.12, locked dependencies, FFmpeg, and ffprobe. Verify the source list, all clips, training assignments, predictions, aggregation, and master table. Add `--refit` from pixel reconstruction of 506 main analysis and sensitivity fitting runs, 490 annotation and human diagnosis fitting runs, and 413 matched frames fitting runs, with individual score comparisons. The main analysis and sensitivity fitting together involve 9,520 per-clip predictions, with 7,756 per-order matched frames. Multiple scoring instances for the same clip are included, representing the total replication workload.

## Source, Attribution, and Optional Reconstruction

- Lip reading uses Jian Zhou's [An Audio-Visual Whisper Database in Chinese v2](https://zenodo.org/records/17424107). Single syllables are extracted from normal and whisper conditions of Flrm, Fpxj, Fwml, Mlt, Mpc, and Mwq, using a fixed cropping box, retaining each frame, and converted to silent H.264 with resolution 480 × 320.
- For Chinese National Sign Language, we used Siyuan Jing’s [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3). We converted front and left image sequences from Participant_05 through Participant_10 into silent H.264 clips in frame order. Both sources are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with modifications noted. See the [source checks](transfer.md#optional-per-source-verification) for archive identifiers and licenses.
- [Save midline](../data/newwords-medians.json) extracted on December 18, 2026, from the same upstream package [Hanzi Writer Data 2.0.1](../data/strokes/README.md), retaining only the original medians of ten characters without modifying stroke order coordinates, provided under [Wen Ding Public License](../data/strokes/ARPHICPL.TXT).

Release package includes generated videos. Source files must be reconstructed from `build/archives` with [source list](../experiments/transfer_sources.json) Above 12 ZIP files and `corpus.docx`, `gloss.csv`. Select Sign Language as Pics. If files are already extracted per the list, skip the first command. Rebuild requires new output directory.

```bash
.venv/bin/python scripts/transfer_sources.py --newwords build/ten --archives build/archives
.venv/bin/python scripts/transfer_sources.py --newwords build/ten
.venv/bin/python -m experiments.newwords_data build/ten --output build/ten-rebuilt
diff -qr data/newwords build/ten-rebuilt
```

This round verifies ZIP target members without claiming full upstream archive downloads and checksums. Original validation includes an isolated pair, retaining original annotations and summaries. Encoding uses FFmpeg 9.0.2 with libx264; other builds may alter bitstream. Strict replay classification experiments can directly use provided bitstreams.
