# Two-system comparison under equal-frame input

[Study plan](../experiments/video-protocol.md) · [First-character analysis](../experiments/initial-protocol.md) · [Tie analysis](../experiments/video-checks.md) · [Recompute](../docs/video.md) · [Structured results](video-summary.json) · [Sequential log](video/)

Two four-bit models independently receive the same 16 frames or tool image. Constrained JSON decoding permits all 16 words or sequences of one to four digits. The study includes 1,440 independent recognition calls and 360 prefix probes. Only ordered test pairs form the primary comparison. All other comparisons are diagnostic. Development and test results remain separate and outside the leaderboard.

## Test

Original frame in order A/B Strictly correct, Qwen is **0/54**, Gemma is **0/54**.Gemma minus Qwen is +0.00 Percentage points.Both passed 0 Yes only Qwen over 0 pairs, Only Gemma over 0 pairs.

| Unit of mutual exchange between two systems | Number of groups | Non-zero difference group | Bilateral precision p |
| --- | ---: | ---: | ---: |
| Same content | 18 | 0 | No discriminative power |
| Integrate shared original clip content | 7 | 0 | No discriminative power |

Each content pair has three modalities. Permutation tests use groups. Merging shared sources accounts only for documented clip reuse. Dependencies between clips from one person remain. When the difference is zero, resampling gives a degenerate interval. We draw no significance conclusion or claim of equivalence.

### Free decoding and the first divergent decision

The first two columns use unassisted responses. Distinct outputs combine words and numbers. For the last four columns the analyst knows the candidate pair. When the candidates share a prefix, a separate probe forces that prefix. Assignment uses the difference between clip margins. Positive assignments include cases where both clips individually favor the correct character. These counts do not measure full recognition.

| System | Input | Item | A/B | Different answers | Correct assignment | Reversed | Tie | Both individually correct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 2/108 | 0/54 | 14 | 31 | 17 | 6 | 3 |
| Qwen3-VL-2B | Shuffled | 3/108 | 0/54 | 15 | 31 | 15 | 8 | 5 |
| Qwen3-VL-2B | White video | 3/108 | 0/54 | 4 | 0 | 0 | 54 | 0 |
| Qwen3-VL-2B | Tool image | 38/108 | 17/54 | 38 | 39 | 10 | 5 | 18 |
| Qwen3-VL-2B | White image | 3/108 | 0/54 | 6 | 6 | 6 | 42 | 0 |
| Gemma 4 E2B | Original order | 1/108 | 0/54 | 9 | 21 | 32 | 1 | 2 |
| Gemma 4 E2B | Shuffled | 3/108 | 0/54 | 8 | 25 | 26 | 3 | 2 |
| Gemma 4 E2B | White video | 3/108 | 0/54 | 4 | 0 | 0 | 54 | 0 |
| Gemma 4 E2B | Tool image | 25/108 | 7/54 | 36 | 35 | 13 | 6 | 16 |
| Gemma 4 E2B | White image | 3/108 | 0/54 | 4 | 5 | 6 | 43 | 0 |

### Individual and joint results

Three-way success requires the same side of a content pair to be strictly correct across modalities. Six-way success requires both sides. Speech is Mandarin and pen motion is synthetic. Words use Chinese National Sign Language and digits use Taiwan Sign Language. Longer sequences use concatenated recordings or synthetic motion.

| System | Input | Task type | Lip reading | Synthetic pen | Sign language | A/B | All three | All six |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | Words | 0/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Qwen3-VL-2B | Original order | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Qwen3-VL-2B | Shuffled | Words | 1/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Qwen3-VL-2B | Shuffled | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Qwen3-VL-2B | White video | Words | 1/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Qwen3-VL-2B | White video | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Qwen3-VL-2B | Tool image | Words | 1/12 | 12/12 | 1/12 | 6/18 | 0/12 | 0/6 |
| Qwen3-VL-2B | Tool image | Digits | 0/24 | 23/24 | 1/24 | 11/36 | 0/24 | 0/12 |
| Qwen3-VL-2B | White image | Words | 1/12 | 0/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Qwen3-VL-2B | White image | Digits | 0/24 | 0/24 | 1/24 | 0/36 | 0/24 | 0/12 |
| Gemma 4 E2B | Original order | Words | 0/12 | 1/12 | 0/12 | 0/18 | 0/12 | 0/6 |
| Gemma 4 E2B | Original order | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Gemma 4 E2B | Shuffled | Words | 1/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Gemma 4 E2B | Shuffled | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Gemma 4 E2B | White video | Words | 1/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Gemma 4 E2B | White video | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |
| Gemma 4 E2B | Tool image | Words | 1/12 | 10/12 | 1/12 | 4/18 | 0/12 | 0/6 |
| Gemma 4 E2B | Tool image | Digits | 0/24 | 13/24 | 0/24 | 3/36 | 0/24 | 0/12 |
| Gemma 4 E2B | White image | Words | 1/12 | 1/12 | 1/12 | 0/18 | 0/12 | 0/6 |
| Gemma 4 E2B | White image | Digits | 0/24 | 0/24 | 0/24 | 0/36 | 0/24 | 0/12 |

### Changing the input for the same task

| System | Change | Identical answers | Item retention | Lost | Gained | Keep the pair | Lost | Gained |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order → Shuffled | 65 | 2 | 0 | 1 | 0 | 0 | 0 |
| Qwen3-VL-2B | Original order → White video | 36 | 1 | 1 | 2 | 0 | 0 | 0 |
| Qwen3-VL-2B | Tool image → White image | 38 | 3 | 35 | 0 | 0 | 17 | 0 |
| Qwen3-VL-2B | Original order → Tool image | 16 | 1 | 1 | 37 | 0 | 0 | 17 |
| Gemma 4 E2B | Original order → Shuffled | 79 | 1 | 0 | 2 | 0 | 0 | 0 |
| Gemma 4 E2B | Original order → White video | 12 | 1 | 0 | 2 | 0 | 0 | 0 |
| Gemma 4 E2B | Tool image → White image | 72 | 2 | 23 | 1 | 0 | 7 | 0 |
| Gemma 4 E2B | Original order → Tool image | 12 | 0 | 1 | 25 | 0 | 0 | 7 |

### How ties affect accuracy

The three counts show correct answers without ties, observed correct answers and the upper bound if the correct path remained possible at the first error. Later decisions on alternative paths were not observed. The right side classifies free decoding errors by the first divergence.

| System | Input | Per-question lower / actual / upper | Lower bound / actual / upper bound | First character error | Subsequent character errors | End early | Too long |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 2 / 2 / 3 | 0 / 0 / 0 | 105 | 0 | 1 | 0 |
| Qwen3-VL-2B | Shuffled | 3 / 3 / 3 | 0 / 0 / 0 | 104 | 1 | 0 | 0 |
| Qwen3-VL-2B | White video | 3 / 3 / 3 | 0 / 0 / 0 | 105 | 0 | 0 | 0 |
| Qwen3-VL-2B | Tool image | 38 / 38 / 38 | 17 / 17 / 17 | 66 | 0 | 3 | 1 |
| Qwen3-VL-2B | White image | 2 / 3 / 5 | 0 / 0 / 0 | 98 | 3 | 3 | 1 |
| Gemma 4 E2B | Original order | 1 / 1 / 1 | 0 / 0 / 0 | 107 | 0 | 0 | 0 |
| Gemma 4 E2B | Shuffled | 3 / 3 / 3 | 0 / 0 / 0 | 105 | 0 | 0 | 0 |
| Gemma 4 E2B | White video | 3 / 3 / 3 | 0 / 0 / 0 | 105 | 0 | 0 | 0 |
| Gemma 4 E2B | Tool image | 25 / 25 / 25 | 7 / 7 / 7 | 75 | 6 | 1 | 1 |
| Gemma 4 E2B | White image | 3 / 3 / 3 | 0 / 0 / 0 | 105 | 0 | 0 | 0 |

### Call budget and verification

Decision and tie counts cover free decoding only. All three token totals include prefix probes. Visual tokens form part of the prompt. Different processors can require different computational budgets even for identical frame counts.

| System | Input | Free calls | Prefix probes | Tie | Decisions | Visual | Prompt | Output |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 108 | 24 | 14 | 277 | 178624 | 222928 | 1888 |
| Qwen3-VL-2B | Shuffled | 108 | 24 | 14 | 270 | 178624 | 222928 | 1880 |
| Qwen3-VL-2B | White video | 108 | 24 | 0 | 228 | 178624 | 222928 | 1780 |
| Qwen3-VL-2B | Tool image | 108 | 24 | 2 | 239 | 66281 | 109157 | 1798 |
| Qwen3-VL-2B | White image | 108 | 24 | 14 | 228 | 66281 | 109157 | 1784 |
| Gemma 4 E2B | Original order | 108 | 24 | 3 | 220 | 133248 | 188012 | 1748 |
| Gemma 4 E2B | Shuffled | 108 | 24 | 1 | 224 | 133248 | 188012 | 1746 |
| Gemma 4 E2B | White video | 108 | 24 | 0 | 300 | 133248 | 188012 | 2000 |
| Gemma 4 E2B | Tool image | 108 | 24 | 1 | 304 | 34965 | 77861 | 2038 |
| Gemma 4 E2B | White image | 108 | 24 | 0 | 324 | 34965 | 77861 | 2052 |

Group identical inputs by model, shape, RGB values, instructions and prefix. Compare each call with the first in its group. Prefix comparisons use only calls that independently reached the specified prefix and the subsequent branches from the separate probe.

| System | Verify | Number of comparisons | Different responses | Different candidate scores |
| --- | --- | ---: | ---: | ---: |
| Qwen3-VL-2B | Same input | 193 | 0 | 0 |
| Qwen3-VL-2B | Same prefix path | 16 | 0 | 0 |
| Gemma 4 E2B | Same input | 193 | 0 | 0 |
| Gemma 4 E2B | Same prefix path | 7 | 0 | 0 |

### All first-character candidates

Consider only the first unassisted decision. Subtract each character’s score on a blank input of the same size. Ties for first count as errors. Numbers contribute only their first digit. The table reports raw and adjusted ties and win rates. Compare the correct character to every alternative, counting a tie as half a win. Paired counts include only A/B pairs with distinct initial characters and show their denominator after the two hit counts.

| System | Input | Task type | Clip count | Raw hits | Adjusted hits | Gained | Lost | Tie | Original pairs / corrected pairs / log pairs | Win rate |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | Words | 36 | 2 | 4 | 4 | 2 | 1 / 1 | 0 / 0 / 18 | 0.532 / 0.549 |
| Qwen3-VL-2B | Original order | Digits | 72 | 1 | 7 | 6 | 0 | 10 / 1 | 0 / 0 / 24 | 0.344 / 0.515 |
| Qwen3-VL-2B | Shuffled | Words | 36 | 3 | 3 | 3 | 3 | 0 / 0 | 0 / 0 / 18 | 0.534 / 0.568 |
| Qwen3-VL-2B | Shuffled | Digits | 72 | 1 | 7 | 6 | 0 | 10 / 0 | 0 / 0 / 24 | 0.353 / 0.537 |
| Qwen3-VL-2B | Tool image | Words | 36 | 14 | 14 | 2 | 2 | 0 / 0 | 6 / 6 / 18 | 0.677 / 0.721 |
| Qwen3-VL-2B | Tool image | Digits | 72 | 28 | 30 | 6 | 4 | 0 / 3 | 8 / 8 / 24 | 0.628 / 0.711 |
| Gemma 4 E2B | Original order | Words | 36 | 1 | 4 | 4 | 1 | 0 / 0 | 0 / 0 / 18 | 0.484 / 0.423 |
| Gemma 4 E2B | Original order | Digits | 72 | 0 | 4 | 4 | 0 | 1 / 0 | 0 / 0 / 24 | 0.298 / 0.546 |
| Gemma 4 E2B | Shuffled | Words | 36 | 3 | 4 | 3 | 2 | 0 / 0 | 0 / 0 / 18 | 0.493 / 0.427 |
| Gemma 4 E2B | Shuffled | Digits | 72 | 0 | 4 | 4 | 0 | 0 / 0 | 0 / 0 / 24 | 0.259 / 0.535 |
| Gemma 4 E2B | Tool image | Words | 36 | 12 | 11 | 0 | 1 | 1 / 0 | 4 / 4 / 18 | 0.684 / 0.627 |
| Gemma 4 E2B | Tool image | Digits | 72 | 21 | 22 | 1 | 0 | 0 / 2 | 6 / 6 / 24 | 0.606 / 0.584 |

### Tool image dimensions

Nearest-neighbor prediction of sequence length from development trace widths scores 24/24, compared with the most frequent development length at 12.0/24. Ties split credit equally. This check only verifies number length. Full-white images retain their original sizes, thus may carry different information.

## Development

Original frame in order A/B Strictly correct, Qwen is **0/18**, Gemma is **0/18**.Gemma minus Qwen is +0.00 Percentage points.Both passed 0 Yes only Qwen over 0 pairs, Only Gemma over 0 pairs.

| Unit of mutual exchange between two systems | Number of groups | Non-zero difference group | Bilateral precision p |
| --- | ---: | ---: | ---: |
| Same content | 6 | 0 | No discriminative power |
| Integrate shared original clip content | 3 | 0 | No discriminative power |

Each content pair has three modalities. Permutation tests use groups. Merging shared sources accounts only for documented clip reuse. Dependencies between clips from one person remain. When the difference is zero, resampling gives a degenerate interval. We draw no significance conclusion or claim of equivalence.

### Free decoding and the first divergent decision

The first two columns use unassisted responses. Distinct outputs combine words and numbers. For the last four columns the analyst knows the candidate pair. When the candidates share a prefix, a separate probe forces that prefix. Assignment uses the difference between clip margins. Positive assignments include cases where both clips individually favor the correct character. These counts do not measure full recognition.

| System | Input | Item | A/B | Different answers | Correct assignment | Reversed | Tie | Both individually correct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 0/36 | 0/18 | 11 | 10 | 7 | 1 | 0 |
| Qwen3-VL-2B | Shuffled | 0/36 | 0/18 | 10 | 7 | 8 | 3 | 0 |
| Qwen3-VL-2B | White video | 0/36 | 0/18 | 4 | 0 | 0 | 18 | 0 |
| Qwen3-VL-2B | Tool image | 10/36 | 4/18 | 16 | 13 | 5 | 0 | 5 |
| Qwen3-VL-2B | White image | 0/36 | 0/18 | 6 | 2 | 3 | 13 | 0 |
| Gemma 4 E2B | Original order | 1/36 | 0/18 | 9 | 13 | 5 | 0 | 1 |
| Gemma 4 E2B | Shuffled | 1/36 | 0/18 | 8 | 8 | 10 | 0 | 1 |
| Gemma 4 E2B | White video | 0/36 | 0/18 | 4 | 0 | 0 | 18 | 0 |
| Gemma 4 E2B | Tool image | 9/36 | 4/18 | 12 | 10 | 7 | 1 | 4 |
| Gemma 4 E2B | White image | 0/36 | 0/18 | 4 | 1 | 2 | 15 | 0 |

### Individual and joint results

Three-way success requires the same side of a content pair to be strictly correct across modalities. Six-way success requires both sides. Speech is Mandarin and pen motion is synthetic. Words use Chinese National Sign Language and digits use Taiwan Sign Language. Longer sequences use concatenated recordings or synthetic motion.

| System | Input | Task type | Lip reading | Synthetic pen | Sign language | A/B | All three | All six |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Qwen3-VL-2B | Original order | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Qwen3-VL-2B | Shuffled | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Qwen3-VL-2B | Shuffled | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Qwen3-VL-2B | White video | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Qwen3-VL-2B | White video | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Qwen3-VL-2B | Tool image | Words | 0/4 | 4/4 | 0/4 | 2/6 | 0/4 | 0/2 |
| Qwen3-VL-2B | Tool image | Digits | 0/8 | 6/8 | 0/8 | 2/12 | 0/8 | 0/4 |
| Qwen3-VL-2B | White image | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Qwen3-VL-2B | White image | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Gemma 4 E2B | Original order | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Gemma 4 E2B | Original order | Digits | 1/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Gemma 4 E2B | Shuffled | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Gemma 4 E2B | Shuffled | Digits | 1/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Gemma 4 E2B | White video | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Gemma 4 E2B | White video | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |
| Gemma 4 E2B | Tool image | Words | 0/4 | 4/4 | 0/4 | 2/6 | 0/4 | 0/2 |
| Gemma 4 E2B | Tool image | Digits | 0/8 | 5/8 | 0/8 | 2/12 | 0/8 | 0/4 |
| Gemma 4 E2B | White image | Words | 0/4 | 0/4 | 0/4 | 0/6 | 0/4 | 0/2 |
| Gemma 4 E2B | White image | Digits | 0/8 | 0/8 | 0/8 | 0/12 | 0/8 | 0/4 |

### Changing the input for the same task

| System | Change | Identical answers | Item retention | Lost | Gained | Keep the pair | Lost | Gained |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order → Shuffled | 21 | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen3-VL-2B | Original order → White video | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Qwen3-VL-2B | Tool image → White image | 14 | 0 | 10 | 0 | 0 | 4 | 0 |
| Qwen3-VL-2B | Original order → Tool image | 6 | 0 | 0 | 10 | 0 | 0 | 4 |
| Gemma 4 E2B | Original order → Shuffled | 22 | 1 | 0 | 0 | 0 | 0 | 0 |
| Gemma 4 E2B | Original order → White video | 4 | 0 | 1 | 0 | 0 | 0 | 0 |
| Gemma 4 E2B | Tool image → White image | 20 | 0 | 9 | 0 | 0 | 4 | 0 |
| Gemma 4 E2B | Original order → Tool image | 4 | 0 | 1 | 9 | 0 | 0 | 4 |

### How ties affect accuracy

The three counts show correct answers without ties, observed correct answers and the upper bound if the correct path remained possible at the first error. Later decisions on alternative paths were not observed. The right side classifies free decoding errors by the first divergence.

| System | Input | Per-question lower / actual / upper | Lower bound / actual / upper bound | First character error | Subsequent character errors | End early | Too long |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 0 / 0 / 0 | 0 / 0 / 0 | 26 | 8 | 0 | 2 |
| Qwen3-VL-2B | Shuffled | 0 / 0 / 0 | 0 / 0 / 0 | 30 | 4 | 0 | 2 |
| Qwen3-VL-2B | White video | 0 / 0 / 0 | 0 / 0 / 0 | 36 | 0 | 0 | 0 |
| Qwen3-VL-2B | Tool image | 10 / 10 / 10 | 4 / 4 / 4 | 23 | 2 | 1 | 0 |
| Qwen3-VL-2B | White image | 0 / 0 / 0 | 0 / 0 / 0 | 32 | 3 | 0 | 1 |
| Gemma 4 E2B | Original order | 1 / 1 / 1 | 0 / 0 / 0 | 24 | 4 | 5 | 2 |
| Gemma 4 E2B | Shuffled | 1 / 1 / 1 | 0 / 0 / 0 | 25 | 5 | 3 | 2 |
| Gemma 4 E2B | White video | 0 / 0 / 0 | 0 / 0 / 0 | 36 | 0 | 0 | 0 |
| Gemma 4 E2B | Tool image | 9 / 9 / 9 | 4 / 4 / 4 | 16 | 8 | 1 | 2 |
| Gemma 4 E2B | White image | 0 / 0 / 0 | 0 / 0 / 0 | 24 | 9 | 0 | 3 |

### Call budget and verification

Decision and tie counts cover free decoding only. All three token totals include prefix probes. Visual tokens form part of the prompt. Different processors can require different computational budgets even for identical frame counts.

| System | Input | Free calls | Prefix probes | Tie | Decisions | Visual | Prompt | Output |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | 36 | 12 | 9 | 91 | 65248 | 81332 | 684 |
| Qwen3-VL-2B | Shuffled | 36 | 12 | 8 | 85 | 65248 | 81332 | 668 |
| Qwen3-VL-2B | White video | 36 | 12 | 0 | 76 | 65248 | 81332 | 644 |
| Qwen3-VL-2B | Tool image | 36 | 12 | 3 | 79 | 23959 | 39523 | 668 |
| Qwen3-VL-2B | White image | 36 | 12 | 4 | 76 | 23959 | 39523 | 652 |
| Gemma 4 E2B | Original order | 36 | 12 | 2 | 73 | 48448 | 68340 | 632 |
| Gemma 4 E2B | Shuffled | 36 | 12 | 2 | 75 | 48448 | 68340 | 638 |
| Gemma 4 E2B | White video | 36 | 12 | 0 | 100 | 48448 | 68340 | 720 |
| Gemma 4 E2B | Tool image | 36 | 12 | 0 | 100 | 12639 | 28215 | 756 |
| Gemma 4 E2B | White image | 36 | 12 | 0 | 108 | 12639 | 28215 | 760 |

Group identical inputs by model, shape, RGB values, instructions and prefix. Compare each call with the first in its group. Prefix comparisons use only calls that independently reached the specified prefix and the subsequent branches from the separate probe.

| System | Verify | Number of comparisons | Different responses | Different candidate scores |
| --- | --- | ---: | ---: | ---: |
| Qwen3-VL-2B | Same input | 60 | 0 | 0 |
| Qwen3-VL-2B | Same prefix path | 15 | 0 | 0 |
| Gemma 4 E2B | Same input | 60 | 0 | 0 |
| Gemma 4 E2B | Same prefix path | 25 | 0 | 0 |

### All first-character candidates

Consider only the first unassisted decision. Subtract each character’s score on a blank input of the same size. Ties for first count as errors. Numbers contribute only their first digit. The table reports raw and adjusted ties and win rates. Compare the correct character to every alternative, counting a tie as half a win. Paired counts include only A/B pairs with distinct initial characters and show their denominator after the two hit counts.

| System | Input | Task type | Clip count | Raw hits | Adjusted hits | Gained | Lost | Tie | Original pairs / corrected pairs / log pairs | Win rate |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-VL-2B | Original order | Words | 12 | 0 | 0 | 0 | 0 | 0 / 1 | 0 / 0 / 6 | 0.422 / 0.339 |
| Qwen3-VL-2B | Original order | Digits | 24 | 9 | 10 | 6 | 5 | 2 / 0 | 0 / 1 / 6 | 0.692 / 0.808 |
| Qwen3-VL-2B | Shuffled | Words | 12 | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 / 6 | 0.411 / 0.336 |
| Qwen3-VL-2B | Shuffled | Digits | 24 | 6 | 11 | 7 | 2 | 1 / 0 | 0 / 2 / 6 | 0.646 / 0.766 |
| Qwen3-VL-2B | Tool image | Words | 12 | 4 | 4 | 0 | 0 | 1 / 0 | 2 / 2 / 6 | 0.672 / 0.55 |
| Qwen3-VL-2B | Tool image | Digits | 24 | 8 | 8 | 0 | 0 | 2 / 0 | 2 / 2 / 6 | 0.752 / 0.806 |
| Gemma 4 E2B | Original order | Words | 12 | 0 | 1 | 1 | 0 | 0 / 0 | 0 / 0 / 6 | 0.542 / 0.711 |
| Gemma 4 E2B | Original order | Digits | 24 | 11 | 7 | 0 | 4 | 1 / 0 | 0 / 0 / 6 | 0.84 / 0.683 |
| Gemma 4 E2B | Shuffled | Words | 12 | 0 | 0 | 0 | 0 | 0 / 0 | 0 / 0 / 6 | 0.531 / 0.706 |
| Gemma 4 E2B | Shuffled | Digits | 24 | 11 | 8 | 0 | 3 | 1 / 0 | 0 / 0 / 6 | 0.833 / 0.692 |
| Gemma 4 E2B | Tool image | Words | 12 | 4 | 4 | 0 | 0 | 0 / 0 | 2 / 2 / 6 | 0.558 / 0.622 |
| Gemma 4 E2B | Tool image | Digits | 24 | 16 | 7 | 0 | 9 | 0 / 2 | 2 / 1 / 6 | 0.907 / 0.669 |
