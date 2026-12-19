# Checking the order of clips in reader packets

2026-12-18. Designed from review of existing reading packages, no human reference answers involved. Fixed prior to bulk generation. Study subjects: three pages from the same task group, same session, one recording. Each page contains full content; A and B each have one segment. No browsing behavior recorded, no score alteration.

## Three arrangements

1. **Independent shuffling**. Shuffle all clips uniformly independently, as current default baseline.
2. **Fixed half**. Randomly assign content pairs, placing one side in the first half and the other in the second half in the same order. Serves as a control with a long gap but fully revealed positions; not suitable for packaging.
3. **Random spacing**. Distance defined as absolute difference of side indices. At least 3 when package has ≥12 segments, at least 2 when 6–10 segments, no spacing limit for 2 or 4 segments. Uniformly random permutation per package; if distance not met, entire package re-draw. Maximum 256 trials per package; error on failure. Last two methods assign one of two sequential orders uniformly at random to each content pair across three signers, yielding six variants. Actual package distribution uses system random source.

Check pairwise adjacent counts for each length and triple counts for same-side occurrences. All arrangements must fully preserve questions and threefold coverage. For random intervals, require side patterns to not be fully identical and at least 6 segments with non-adjacent pairs. Report counts for distance 2, both sides in the same half, and attempt counts. At 4 segments, if forced non-adjacent, first segment pairs only with third, second with fourth, thus retaining interval uncertainty.

## The position itself can tell the observer what.

Observer knows only segment length, layout, and a sequence number within the page, without seeing video, questions, filenames, answer sheets, or other pages. Anchor points are uniformly selected across the page. For each anchor, predict the most likely matching position; compute exact expected hit rate. Also report the easiest anchor. Count all permitted unlabelled perfect matches equally weighted per page. Fixed half has exactly one match; independent random baseline is 1/(number of segments − 1). Verify counts by enumeration for 2 to 12 segments.

For each ordering and length of 4, 8, 12, 16, 24, 36 or 48 clips, generate 4,096 sets of three pages. Seed each stream using Python 3.12 `random.Random` and the string `m2m-order-1/{layout}/{count}`. Record partner positions for each anchor. Compare simulated frequencies with theoretical probabilities at each position and predict the partner from the theoretical optimum, breaking ties by the lowest index. Save a rolling SHA-256 digest of the permutations and a summary. Do not read local plans or reader data. Record fixed partner positions, spacing violations and generation failures and suspend the affected distribution option.

## Readers' post-recall descriptions

First, verify the actual page on the organizer's workbench. Before all materials are collected, only display the task assignment and progress. After collection is complete, count the number of hits for both the pilot and follow-up sequences, separately by expression and recording session; responses that are abandoned are counted as misses. For pairs of clips where all three packages have the pilot side aligned, a fixed segment comparison cannot be established; thus, alternative comparable pairs are identified. For each comparable video, calculate the hit ratio for readers who were in the pilot sequence and those in the follow-up sequence, then take the arithmetic average of the differences (follow-up minus pilot) across all videos. For long messages, the standardized factual record of the entire group shall prevail.

The order refers to the initial sequence on the page. Retrospection and skipping questions are allowed, and the actual viewing sequence is unknown. The above comparisons also incorporate reader differences, inter-clip intervals, and fatigue factors. This description is solely for descriptive purposes and shall not be used as evidence of causal effects, independent sample tests, inclusion or exclusion criteria, or as a basis for modifying original scores.
