# Do gains in sign recognition carry over to joint accuracy for new participants?

2026-12-18 · Motion2Meaning v0.5 Independent Recomputation Appendix · [Item-by-item Results](results.json) · [Score Recomputation](check.py) · [SQL Cross-Check](sql_check.py)

**Sensitivity to character and signer changes. Lip training unchanged; sign language shifted from single-condition to mixed-condition with same volume, increasing single-stream accuracy by 12.29 pp, but decreasing two-stream accuracy by 1.71 pp. Removing one signer boosts accuracy by 0.15 pp. After removing "lǚ", removing one speaker or one signer individually increases all 16 combinations.**

This is a sensitivity check added after reading the main package `reports/holdout.md`. It reuses publicly available video materials derived from four ordinary Chinese-speaking speakers and four speakers of Chinese National Sign Language, along with the frozen output of the classifier. Only the scoring phase is modified by changing the participants andentry; the training, candidate set, and prediction remain unchanged. No new participants are added, no reselection of training methods is performed, and no modifications to the leaderboard are made. The term "excluded" used below refers to temporarily removing both numerator and denominator.

## Look at five characters from the same group

Ten-models are scored on the shared "also, nuan, lü, er, eu" across two modalities. For each character, only when both the lip-reading (ordinary speech), whispering (ear speech), and Chinese National Sign Language (front and side views) are uniquely correct is it considered a common hit. Each modality independently uses the same training configuration for both input types. The training configurations from both modalities are iterated through and averaged equally, so hit counts may appear as decimals. There are a total of 5 × 4 × 4 = 80 combinations, with lip-reading maintained as an equal mixture, and sign language adjusted to 4.344/80 and 2.979/80 respectively. The values in the table are calculated based on unrounded expected values, in units of percentage points.

| Score without penalty | each remaining pair | hand signed single-stream variation | change in joint hit rate | number of drops in common hit rate |
| --- | ---: | ---: | ---: | ---: |
| None | 80 | +12.292 | −1.707 | 1/1 |
| a speaker | 60 | +12.292 | −2.076 to −0.964 | 4/4 |
| Signer 01 | 60 | +6.611 | −4.581 | 1/1 |
| signer 02 | 60 | +16.000 | −0.814 | 1/1 |
| signer 03 | 60 | +16.556 | +0.148 | 0/1 |
| signer 04 | 60 | +10.000 | −1.581 | 1/1 |
| two speakers, one per stream | 45 | +6.611 to +16.556 | −5.237 to +0.630 | 14/16 |

"Sign language single-stream" requires the model to correctly recognize the same sign from two camera views of the same signer; denominator is character count multiplied by retained signer count. After excluding 03, sign language single-stream still improves, cross-stream success rises from 2.678/60 to 2.766/60, a small increase. Participant IDs follow upstream directory. This comparison cannot evaluate signer performance.

**A different starting point changes the question.** When both routes start from equal-mix conditions, overall hit rate increases by 3.182 percentage points. Even when one person per province is involved, all 16/16 cases show improvement. It reflects the effect of jointly adjusting both routes, but cannot replace comparison of adjusting sign language after fixing lip movements.

## Remove each character one by one

Fixed lip motion mixed training, only adjusted sign language. When omitting one character from five, 64 combinations remain with full personnel; after removing one per route, 36 remain. The last two columns of the table summarize all 16 personnel arrangements.

| omitted character | retain all personnel changes | range of variation per province per speaker | number of drops in common hit rate |
| --- | ---: | ---: | ---: |
| also | −2.769 | −7.127 to −0.244 | 16/16 |
| yean | −2.577 | −7.279 to +0.031 | 15/16 |
| lǚ | +1.425 | +0.438 to +2.165 | 0/16 |
| ear | −2.185 | −6.628 to +0.787 | 14/16 |
| hun | −2.429 | −6.779 to +0.701 | 14/16 |

Sign accuracy improved for all five character exclusions and all 16 participant combinations. The main package also includes a nine-class model retrained without the character for “hungry”. On the remaining four characters, omitting one participant per modality reduced joint accuracy in every case, while sign accuracy rose in only 12/16 cases. When the character lu was also excluded, joint accuracy rose in 16/16 cases.

Participants and terms repeatedly appear across rows. These ranges indicate extreme values after removing specified objects and should not be interpreted as confidence intervals, nor should the 14/16 ratio be understood as the probability of a new sample exhibiting reversal. Two camera setups for sign language may record the same action. Subsequently, after obtaining permission, unused participants, recording sessions, and content should be selected, with prior specification of four training combinations, a common hit standard, and a person-word reduction analysis, and the actual expressions should be verified by experienced sign language readers.

## Recalculate this appendix

Appendix provided separately from v0.5 main package. Uses Python 3.12 standard library. Place both scripts and `results.json` in the same directory. Navigate to this directory; the following command assumes the main package is in the parent directory. Alternatively, replace the last argument with the actual ZIP path or the extracted project root directory.

```bash
python3 -B -S check.py ../Motion2Meaning-Bench-v0.5.zip
python3 -B -S sql_check.py ../Motion2Meaning-Bench-v0.5.zip
```

- Verify the full package SHA-256 when directly reading ZIP: `a0f109623d6c90720839af187869163a11b9899ae3ff31d57f3ccdb61ef86e71`. Both entry points check four input fingerprints. Directory entry only validates these four files. Script does not download weights, decompress, or access the collection directory.
- First script re-ranks each input candidate score. Cross-checks two conditions per configuration, then computes common hits as success count divided by total configurations. Validates against official package counts and current appendix per-item results. Pass `--json` to output full JSON upon validation.
- Second script reuses fingerprint verification and score retrieval. It selects the highest score from raw candidates, concatenates successful paths in memory, and counts directly. Validates 2,000 values: joint hits, score differences, path changes, and sign-specific differences.
- The three ranges are respectively defined as: five common characters across ten-models, four characters from ten-models excluding "hun" (starved), and four common characters across nine-models. Each range is verified for all entries and individually for each omitted character. Each group includes three scenarios: full participation, one participant omitted, and two modalities each with one participant omitted, totaling 25 cases per group. The total is (6 + 5 + 5) × 25 = 400 entries. There are overlapping ranges here. Replication of 27,744 prior predictions across 482 training configurations is performed without retraining; no re-fitting is conducted. The pixel-level retraining method is detailed in the main package `reports/holdout.md`.
- This appendix's code is licensed under the MIT license. Attribution, sourcing, and cropping details for original materials are specified in the main package `reports/holdout.md` and `docs/newwords.md`. Video files in this appendix are not distributed.
