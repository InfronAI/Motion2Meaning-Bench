# Three-way blind reading and sequential counting trial

These studies address "Can public speakers understand lip reading?" and "Can continuous number reading be performed without segment reuse?" Blind reading results and live video recordings for continuous number reading have not yet been collected. Execute the following commands from the project root directory. Generation commands accept only new directories. Existing studies use corresponding query commands, retaining the initial random IDs, splits, and control tables.

**v0.5 Recommended reading first [Trial Extraction Operation Form](field.md)**, then begin with existing studies `panel.html` or newly collected `index.html`. The following section describes the research design and compatible commands. `readers` Only checks previously submitted responses and counts them; it does not verify the assignment table. Formal data collection should use `panel`, and continuous filming should use the original film summaries provided by `field-kit`, `intake`, and `verify-intake`.

## Verify existing 108 test video segments

```bash
.venv/bin/python -m m2m blind private/core-test --split test
.venv/bin/python -m m2m readers private/core-test
```

First command generates 18 independent HTML files. Recognizes 12 target words, counts 24 target numbers, with each message having lip movement, synthesized handwriting, and sign language; each combination defaults to 3 independently shuffled reading packages, requiring 324 judgments. If debugging the workflow in a separate directory using `--split dev`, the dev split contains 108 judgments.

Add `--space-pairs` when first generating packets. The three readers still answer independently. Their pages use coordinated orders so both orders of each pair occur, with wider spacing in longer packets. Before distribution, inspect `order.by_role` for counts by task family, modality and take. Each packet contributes once, for three occurrences per pair. With independent shuffles, all three readers may see the same side first. See the [order check](../reports/reading-order.md).

1. The organizer retains `coordinator.json` and `responses/`. **Provide only one HTML file corresponding to a single role to the designated reader**. Do not provide answers, other participants' results, offline demo pages, or task banks. Each video must be independently assessed by three different individuals. Assignment verification requires that each person handle only one package within a task group, to avoid judging lip-reading after having seen the writing. Randomized identifiers are used to isolate responses and prevent verification of identity or independence. The organizer separately records personnel assignments, linguistic backgrounds, and pre-existing exposure.
2. Lip readers should be proficient in Mandarin. For word recognition, use standard Chinese Sign Language with front-frame extraction; for number reporting, use Taiwan Sign Language. Assign experienced users, especially Deaf sign language users, for design, blind reading, and interpretation. Synthesized handwriting readers should understand pen markings. Do not treat sign language and non-linguistic gestures as the same task.
3. Open in browser locally. Replay, review, mark as unrecognizable, or record reasons for misinterpretation and occlusion. Provide word list identical to the model's 16-word list. Counting uses consecutive Arabic digits, preserving leading zeros and repeated digits. No score feedback. Page is offline, no auto-save; download results before closing. Do not include personal information like name in notes.
4. Save the returned JSON files unchanged in the study’s `responses/` directory and run the second command. Missing packets yield progress only. Check duplicate submissions, omissions, unknown IDs and format errors against the originals. Review [source licenses and permitted uses](scenes.md) before sharing and preserve attribution. Exclude readers familiar with the public test set. Prior exposure cannot be ruled out.

### How to read results

- `individual` counts total judgments, hits, unrecognizable cases, and complete A/B matches for the same signer, plus the number of identical and comparable readable responses when both signers provide readable answers. Unrecognizable cases are included in the accuracy denominator, but mutual unrecognizability does not count as a match. This is raw agreement rate, uncorrected for chance agreement.
- `majority` requires at least 2 annotators to assign the same legible value. Cases without majority agreement are counted as misses. Three-way majority voting describes a group of annotators with distinct expertise and does not imply one annotator is proficient in all three domains. Results are used solely for legibility assessment and are not ranked alongside the JSON-model tracks.
- `pair_support` further verifies if both sides are correctly read by the same group of speakers. For a fixed stream, recording session, and content pair, count the number of speakers who correctly read both A and B. `histogram` lists pair counts by 0, 1, 2, 3 speakers respectively. `per_side` reports the number of correct pairs per side. `same_readers` requires at least two identical speakers to correctly read the full pair. Long messages are normalized against ground truth facts; incomplete responses are still counted as misses.
- `panel` is assigned `analysis` based on the task family, providing `by_order`. The raw hit count includes all pilot and follow-up judgments. Each clip is positioned either before or after its counterpart on three separate pages. Only clips with both orders are considered, and the average hit rate for pilot and follow-up judgments is computed for each, then averaged across clips with equal weighting. `delta_pp` represents the percentage point difference between the follow-up and pilot. When no comparable clips exist, the value is `null`. Long messages are evaluated based on entire factual groups; unanswered responses are still counted as misses.
- `review` retain tasks with partial agreement, disagreements, or notes; do not export reader original responses or identities. Organizers may retrieve notes using their private reference table. First categorize by human ambiguity, unclear actions, linguistic misinterpretation, reference scope, and data collection errors, then decide whether to revise the new version. Do not remove tasks or adjust scores based on model performance.

For example, A is correctly read byreader A andreader B, and B is correctly read byreader B andreader C. Both sides exceed half, yet onlyreader B correctly reads the paired clip. `different_majorities` List the two task numbers for these paired clips. Each of the three readers has two correct/incorrect judgments, resulting in 64 possible combinations. Cases where at least one side exceeds half total 16, among which 10 have at least two readers correctly identifying the paired clips, and the remaining 6 are of the same type as the example. [Exhaustive testing](../tests/test_crossed.py) Only verifies the rules. The actual correct/incorrect patterns are not necessarily equally probable.

`by_role` Group reading packages by expression and recording session, `by_mode` aggregate within a single modality. `all_modes` Fix content pairs and recording sessions, requiring each modality to satisfy the corresponding condition. `all_takes` Additionally, all recording sessions for the same content pair must individually satisfy the condition. Verify that the same reader is only recorded once per modality, and do not treat readers with identical IDs across different packages as the same individual. Retain the majority-side decision for core tasks in `pair_overlap`, and additionally require correct matching for the same person in paired clips in `same_reader_overlap`. Both evaluation methods use the same model answer and full denominator.

## New number requires continuous expression

Public number-recall tasks can recover the stitching order from single-digit material within the same episode, as detailed in [Source Reuse Experiment](../reports/review-v0.4.md). Subsequent research eliminates the single-digit template, digit-by-digit stitching, and synthetic writing. It is separated from [300-Section Long Message Project](collection.md) and the total number of tasks from both projects cannot be simply added together to represent the total number of collected tasks.

```bash
.venv/bin/python -m m2m number-plan private/numbers
.venv/bin/python -m m2m number-audit private/numbers
.venv/bin/python -m m2m progress private/numbers --recordings private/numbers/recordings
.venv/bin/python -m m2m web --plan private/numbers --recordings private/numbers/recordings
```

| Split | per layer content | target number | each expression | 3-route total | per streamer |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 2 | 16 | 32 | 96 | 2 speakers each record 16 segments |
| Test | 6 | 48 | 96 | 288 | 2 people each record 48 segments |

Organized in three and four-digit sequences with adjacent transpositions and single-digit substitutions, forming four layers. The numbers are randomly generated by the system, with 64 complete number sets being distinct and excluding those listed in the public counting directory. Digits may repeat, and leading zeros are permitted. The default scheme begins with rotating positions from the first digit of each layer; the development set contains only two pairs per layer, thus changes only occur starting from the first two digits. There is no mandatory balancing of digit frequency, leading zeros, or repeated digits. The organizer will store `numbers.sha256` as a frozen credential, and the summaries from the original directory can only be verified for consistency.

`number-audit` can be rerun prior to recording. It verifies number summaries, messages, schedules, and 12 actual HTML cue cards, outputting per-episode counts of leading zeros, arbitrary repeated digits, adjacent repeated digits, and the frequency of each digit from 0 to 9. Each number is counted once. A number may have both leading zeros and repeats. The four-level `first_difference` array starts at the first position, showing the count of content pairs where each position is the first differing position. Results exclude full numbers and should be retained alongside organizers' private materials. The program does not modify the schedule.

### Another option: stratify by hard examples

New study: if evaluating all variation positions, leading zeros, and repetitions under identical collection volume, select one of the following schemes prior to generation. Choose one scheme only; does not override existing plans, no re-drawing after score review. First option executes once. Retain `catalog_sha256` separately; reference it as `M2M_CATALOG` thereafter.

```bash
.venv/bin/python -m m2m number-plan private/numbers-balanced --balanced
.venv/bin/python -m m2m number-audit private/numbers-balanced --expected "${M2M_CATALOG:?}" --require-balanced
.venv/bin/python -m m2m field-kit private/numbers-balanced private/numbers-balanced-dev --split dev
.venv/bin/python -m m2m field-kit private/numbers-balanced private/numbers-balanced-dev --split dev --verify
```

The layering scheme controls the range of total frequency counts for each subset to a difference of 1. Develop 3 and test 9 leading-zero sets. Half of the numbers in each layer have a repeated digit, with half of those digits being adjacent. The test also includes a control set where the position of replacement does not involve a repeated digit. No three consecutive digits are shared across different content pairs or with the publicly available counting directory. During review, the cross-layer `shared_triples` and the public task `public_triples` are separately tallied, and the layering constraints are recalculated from the actual number assignments. Both options can be used independently. The `--require-balanced` is omitted when only the original plan summary preserved for review is compared.

[simulated plans: 3,072](../reports/number-design.md) Repetitions and zeros in display may still hint at substitution locations. The layered approach intentionally amplifies certain difficult cases. During development, changes are focused on repeated positions; testing also evaluates cases where repeated positions remain unchanged. Do not directly attribute across-set variations to individuals, nor use them to estimate error rates in everyday communication.

### Shot and verification

1. `cues/` provides 12 offline cue cards per modality, dataset, and recording signer. First allocate 6 cards with `-dev-` suffix to corresponding recording personnel only. Viewable in mobile browser with pagination; save `.mp4` files using the 16-digit ID on each card. Cards do not activate camera or include cues from other signers. Keep test cards, full worksheet, and directory confidential and separately stored, with personnel-signer mappings kept private.
2. Confirm participation, saving, blind reading, and post-use scope. Mandarin syllables spoken continuously, real person writes Chinese digits left to right with inkless pen, Taiwan sign language expressed in natural, user-recognized manner. Full number shot in one take, retain natural transitions and start/end, avoid digit clipping, mirror-reversed characters, subtitles, or regular background cues. Unified camera setup and shooting conditions, shot in randomized order by role ID. Encoding requirements follow [Long Message Trial Sampling](collection.md) Same.
3. Fill anonymous `review.csv` in `participant`, set `consent` in `visual_ok`, `meaning_ok`, and `yes` after confirming agreement, visual, and meaning. One person per role; different individuals for the same scene and expression across two reviews; no personnel overlap between scenes. Progress check only reads count and file status; cannot verify video editing, speaker-identifier alignment, natural signing, or sufficient authorization.
4. After the development split is ready, package it, verify packaging and legibility, then decide whether to record the test split. Do not use copies, composites, or empty videos to fill missing materials.

```bash
.venv/bin/python -m m2m number-pack private/numbers private/pilot --recordings private/numbers/recordings --dev-only
.venv/bin/python -m m2m check private/pilot/dev --number-plan private/numbers
.venv/bin/python -m m2m audit private/pilot/dev
.venv/bin/python -m m2m blind private/pilot-readers --split dev --number-suite private/pilot/dev
.venv/bin/python -m m2m readers private/pilot-readers --number-suite private/pilot/dev
```

Blind reading for sequential number reporting generated 18 HTML files per expression, shooter, and reader. Development split contains 16 segments per file; test split contains 48 segments per file. Two expressers recorded the same numbers and were assigned to different blind reading groups. Development set requires 288 judgments; test set requires 864 judgments. Files delivered only upon receipt of appropriate authorization.

```bash
.venv/bin/python -m m2m number-pack private/numbers private/continuous --recordings private/numbers/recordings
.venv/bin/python -m m2m check private/continuous/test --number-plan private/numbers
.venv/bin/python -m m2m audit private/continuous/test
.venv/bin/python -m m2m web --suite private/continuous --no-snapshots
```

Full package requires all videos and verification. For blind reading testing, replace the development blind reading directory with the new research directory, `--split test` and `--number-suite private/continuous/test`. Each task includes a reference answer and identifiable signer footage; private directories and original submissions must not be included in public demo pages or release lists. Network model endpoints require separate authorization verification.

### Decision for trial mining

After blind reading is collected, `continuous.individual_by_take` counts per pair of expressers, with each expresser corresponding to three readers. Each video first undergoes majority voting, then intersection is checked in `continuous.majority.paired_takes` between two groups. The first group takes the first expresser per track, the second group similarly. Lip, writing, and sign movements within groups can come from different individuals. `first_only` and `second_only` represent counts where only one group passes individually. `neither` indicates neither group passed, and errors may not be identical.

| judge | number of correct video clips per target | development split | test split |
| --- | ---: | ---: | ---: |
| same number, two speakers both on `by_mode.*.messages.both` | 2 | 16 | 48 |
| two speakers both correct A and B `by_mode.*.pairs.both` | 4 | 8 | 24 |
| same id two groups three way all match `three_way.both` | 6 | 16 | 48 |
| Both groups correct on all three modalities for a pair `all_cells.both` | 12 | 8 | 24 |

For full local model runs, view the same counts in run details or use the commands below. Replace the job name with the actual name. In `compare`, `all_cells` succeeds if all 12 segments of a pair are correct. This intersection may be rare and must be checked against each stream's and both sets' results individually. Manual blind reading does not enter model runs or ranking.

```bash
.venv/bin/python -m m2m analyze JOB_A --suite private/continuous/test --no-snapshots
.venv/bin/python -m m2m compare JOB_A JOB_B --suite private/continuous/test --no-snapshots
```

Group side, three-stream, and two-recording versions into the same statistical unit. Per-speaker accuracy, indistinguishability, and disagreement lists must be individually reviewed, checking for effects of lip-sync, gesture habits, number length, and recording equipment. First define a primary binary outcome, then estimate required independent content pairs using measured model disagreement, see [sample size scenarios](../reports/core/planning.json) The new test set contains only 24 pairs; repeated recordings help assess inter-personal stability, and the 288 segments should not be treated as 288 independent items. Formal comparisons should follow the finalized conclusion, freeze generation, review, and analysis protocols, and retain independent, independently reproducible sets with different signers and non-public content.
