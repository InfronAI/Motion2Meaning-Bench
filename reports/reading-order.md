# Will splitting video pairs reveal pairing positions?

[simulation plan](../experiments/reading-order-protocol.md) · [Scheduling method](../m2m/reading_order.py) · [Precise counting and simulation](../experiments/reading_order.py) · [Summary data](reading-order.json) · [Sampling operation](../docs/field.md)

**For a word-recognition task with 12-segment packages, random spacing ensures at least two other segments between paired videos, at the cost of providing more contextual clues from position itself. Given the index of one segment, guessing the index of the other side based on packaging rules improves theoretical hit rate from 9.09% to 15.61%. Placing the other side in the second half of the package achieves 100% correct guesses. This check involves no reader and no guessing of word meanings.**

## First distinguish two risks

A, B adjacent allows readers to easily cross-reference. Even when all three packages list the same side first, comparison across video order (first vs. later) remains impossible. In default independent random order, with N segments per package, the probability of any adjacent pair is 2/N, yielding exactly one adjacent pair per package on average. The probability that all three packages list the same side first is 1/4.

1. **Fixed half-length** pairs sides separated by half the package length to ensure non-adjacency. If 12 segments, the second must pair with the eighth. Only as counterexample.
2. **Random spacing.** Shuffle each packet again if any pair violates the required gap. Leave at least two intervening clips for packets of 12 or more and one for 6 to 10 clips. With 4 clips, forbidding neighbors would leave only one of three possible pairings, so allow all gaps. For each pair, independently choose one of the six equally likely assignments that prevent all readers seeing A first or all seeing B first. Either side is equally likely to appear first on any one page. The three orders are intentionally related.

## Schedule check

For 7 bundle lengths and 3 schemes, each combination simulates 4,096 triple bundles, totaling 86,016 groups. Adjacent occurrences are when A and B are adjacent within the same bundle. Triple same-direction pairs with identical content and group are counted once. Both fixed-half and random-interval triple same-direction counts are zero. Adjacent counts for fixed-half are zero.

| number of segments per package | number of co-occurrences | independent random adjacent | randomly spaced adjacent | independent random order three sets / log-normal |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 24576 | 12299 | 12296 | 2134 / 8192 |
| 8 | 49152 | 12328 | 0 | 4095 / 16384 |
| 12 | 73728 | 12324 | 0 | 6246 / 24576 |
| 16 | 98304 | 12250 | 0 | 8117 / 32768 |
| 24 | 147456 | 12197 | 0 | 12267 / 49152 |
| 36 | 221184 | 12263 | 0 | 18399 / 73728 |
| 48 | 294912 | 12352 | 0 | 24303 / 98304 |

Except for 4 segments, in the random interval simulation, all 884,736 pairwise occurrences satisfy the spacing requirements. The maximum attempts per package reached 85, with a cap of 256. Among the 12-segment random intervals, 18,404 out of 73,728 pairwise occurrences remain within the same half and do not consistently split into front and back groups.

## How many can you guess from just the index?

Select a sequence number at random from a page with equal probability. Given the packet length and task assignment rules, determine the most likely matching position for this sequence number. The average values in the table are weighted equally across all starting sequence numbers. The highest value is taken only for the starting sequence number that is easiest to guess. The last column uses the theoretically selected matching position for simulation of the page, and when comparing, the smaller sequence number is chosen.

| number of segments per package | independent random order average | random interval average | random interval max | random interval simulation |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 33.33% | 33.33% | 33.33% | 33.27% |
| 8 | 14.29% | 21.53% | 22.22% | 21.44% |
| 12 | 9.09% | 15.61% | 16.93% | 15.60% |
| 16 | 6.67% | 9.35% | 9.79% | 9.33% |
| 24 | 4.35% | 5.29% | 5.37% | 5.38% |
| 36 | 2.86% | 3.23% | 3.25% | 3.19% |
| 48 | 2.13% | 2.33% | 2.33% | 2.34% |

All compliant position pairings are equally probable. The probability of pairing a fixed start with a candidate position equals the number of compliant pairings after removing both positions, divided by the total number of pairings. Original positions are retained; gaps are not shortened. Use inclusion-exclusion to subtract pairings involving forbidden short edges. Enumerate all small cases from 2 to 12 segments, verify counts per cell. For 12 segments with at least two segments between them, there are 1,146 valid pairings. In simulation, for each start and each pairing position, under random intervals, the maximum absolute difference between empirical and theoretical probabilities is 0.962 percentage points.

## How to use

If concerned about adjacent pair effects on readers or wish to compare sequences within the same clip, use `blind --space-pairs` during initial generation. For independent page arrangements and reduced positional cues, retain the original approach. Decide and record before distribution; do not alter packages upon formal collection. This option and number content layering are independent.

Comparison on workbench follows **page initial order**. Raw accuracy may be biased by side difficulty. For example, if all readers see the easier side first, comparing only the first and second columns would overestimate the first column's advantage. In comparable subsets, compute the accuracy ratio for each segment separately for the first and second columns, then average across segments equally. No comparable segments yield a difference. Pages allow replay and skip, with no playback logging. Reader expertise, fatigue, and segment intervals may also affect results, so differences cannot imply causal effects of order.

```bash
.venv/bin/python -m experiments.reading_order
.venv/bin/python -m unittest tests.test_reading_order
```

Simulate using fictional pair indices. Real request generation uses system-random sources, not derived from simulated recordings.
