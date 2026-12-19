# Detecting potential cues in digit sequences before filming

[simulation plan](../experiments/number-design-protocol.md) · [Generator](../m2m/number_design.py) · [simulated code](../experiments/number_design.py) · [Statistics and summary generation](number-design.json) · [Sampling operation](../docs/field.md)

**When stratified sampling ensures 8 development pairs and 24 test pairs are checked per location, constraints may also yield new clues. In the first version, exactly one side of the replaced question contains repeated digits. Observers knowing the correct digit on one side only guess the repeated position, achieving a 39.58% expected hit rate. With a control that preserves repeated positions, this drops to 29.19%. When combined with learning of zero-position relationships, another simulation still reaches 32.54%.**

There is neither filming nor reading here. The simulation only uses the excluded items from the publicly available number-listing database. When guessing positions, it is known that this task involves unit substitution and one number has already been read out; thus, knowledge of the other side is unnecessary. This is used to check sampling bias in answers and cannot be regarded as the model's ability to answer from silent video.

## Comparison baseline

Each scheme generated 1,024 plans, with no failures in final generation. Each subset cross-structured digit count and variation patterns into four layers. Each number was assigned 3 modalities and 2 new participants, with each entry counted only once.

| occurrence conditions, all denominators are 1,024 planned portions | original plan | Initial layering | layered split |
| --- | ---: | ---: | ---: |
| development split covers positions 1 to 4 | 0 | 1,024 | 1,024 |
| development split without leading zeros | 266 | 0 | 0 |
| develop two lengths with leading zeros | 247 | 1,024 | 1,024 |
| development split with adjacent and spaced repetition | 8 | 1,024 | 1,024 |
| test four layers include adjacent repetition and spaced repetition | 306 | 1,024 | 1,024 |
| development and test split have identical three-digit sequences | 763 | 0 | 0 |
| development split and public reporting match identical three-digit sequence | 199 | 0 | 0 |
| test and public reporting match identical three-digit sequence | 474 | 0 | 0 |

The original scheme rotates starting from the first position within each layer. With only two development pairs available, the third and fourth positions cannot be reached. In the new scheme, within each layer, positions are distributed as evenly as possible, without ensuring that every layer covers all positions during development. When dividing into layers, consecutive triples matching public counting sequences or cross-content pairs are excluded. Overlap within a pair is allowed, for example, modifying only the fourth position while retaining the first three. The two-fragment segments can still be reused.

- **Number frequency deviation** calculated as the difference between maximum and minimum occurrences among digits 0 to 9. Original scheme development and test splits had average deviations of 9.630 and 16.636, respectively. Both versions had stratification level of 1. In development split, among 56 digit positions, each digit appeared 5 or 6 times. In test split, among 168 digit positions, each digit appeared 16 or 17 times.
- **Number of adjacent pair differences** in original scheme development and test averages are 29.124, 63.939. Initial stratified: 29.984, 67.501. Revised stratified: 29.984, 67.558. This metric does not decrease with stratification, and thus cannot be used to infer coverage of all lip-phoneme transitions.
- **Increased difficulty ratio artificially introduced** is identical across the two versions of stratification. In the development set of 16 items, 3 have leading zeros, 8 contain repetitions, among which 4 have adjacent repetitions. The corresponding test set of 48 items has 9, 24, and 12. Leading zeros can appear on both sides of a pair or only on one side. These ratios are suitable for stress testing and do not reflect the natural distribution of numbers.

## Why set controls for repeated positions?

Look only at test replacement questions. Pick any one. If a number appears multiple times, randomly select one of the repeated positions. If no repetition, uniformly guess among all positions. Compute expected hit rate. Total 24,576 samples, split evenly between two lengths: 12,288 each.

| Rules | three | four | total |
| --- | ---: | ---: | ---: |
| guess uniformly at all positions | 33.33% | 25.00% | 29.17% |
| Original plan: prioritize guessing repeated positions | 33.31% | 25.08% | 29.19% |
| Initial layering, prioritize guessing repeated positions | 41.67% | 37.50% | 39.58% |
| refine stratification, prioritize guessing repeated positions | 33.33% | 25.05% | 29.19% |

In the initial layered version, each pair of substitutions changes from no repeats to having two positions equal, or vice versa. The side with repeats must alter one of these two positions. For example, 112 and 312: examining only 112 eliminates the third position. The advantage at this stage cannot be attributed to actions in the video.

During revision, each set of 6 pairs of test clips is augmented with two types of controls. One type retains the same repeated positions while modifying other positions; the other type has no repetitions on either side. One additional pair is added for each three-digit code, and one or two additional pairs for each four-digit code. Within each layer, the number of repeated messages and the number of adjacent repeated messages remain unchanged. The development team retains the original concentrated pressure condition. The difference between development accuracy and test accuracy cannot be directly interpreted as the effect of new participants.

## A more flexible guesser

Train on first 512, evaluate on next 512. Group by length, equal-position combinations, or equal-position plus zero positions. Select the most frequent change position within each group. Tie-breaking by highest average score; for unseen groups, guess uniformly. 12,288 samples per scheme. The first entry in the table contains the original generator's position preferences.

| Solution | only by length | add equal positions | add zero position | last three | last four |
| --- | ---: | ---: | ---: | ---: | ---: |
| original plan | 33.33% | 33.83% | 33.59% | 34.24% | 32.95% |
| Initial layering | 29.30% | 45.40% | 46.84% | 48.02% | 45.66% |
| layered split | 29.02% | 31.13% | 32.54% | 36.69% | 28.39% |

In the revision of layered analysis, the aggregated rules in the final column yield a 3.52 percentage point increase over the length-based approach alone. The rule prioritizing guessing repeated positions has already approached uniform guessing, and further structural information may reveal variations in position. It is not valid to assume identical gains from the same rule for three- and four-digit cases. Development and testing are separated, with each evaluation examining only the specified simulated distributions, and no independent human replication is conducted. None of the three groups can claim to have eliminated all shortcuts.

## Use and recalculate

Use `number-plan --balanced` in new directory for stratified balancing. Original plan unchanged; original generation method remains default. First define research objective, document protocol, and securely retain initial generation summary. Do not modify or merge the database based on trial performance. First zeros and repeated digits are intentionally introduced as stress conditions. Each case must be on-site verified and independently blind-read.

```bash
.venv/bin/python -m experiments.number_design
```

Read-only public directory and simulation scheme, recompute three generated sequences and statistics. Each simulation's deterministic random stream is for recomputation only. Real plan uses system random source; simulation does not preserve distributable number lists.
