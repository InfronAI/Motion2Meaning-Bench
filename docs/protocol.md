# Evaluation protocol v0.3

## One question, one independent input

Each Harbor task contains one silent MP4. Its directory name starts with `m2m-` followed by the first 16 hexadecimal characters of the video's SHA-256 digest. The model sees an English instruction, `/app/input.mp4` and a public response guide in `/app/response-*.json`. The guide contains a formatting example and any fixed vocabulary for that task type. The evaluator keeps the split, pair, take and reference answers in `index.jsonl`. Models must process clips independently, without access to the index, references, verifier, other tasks, WebUI or external databases. Do not reuse conversation history, speaker templates or cached answers. The supervised track allows frozen parameters trained on the designated development split.

The [scene prompt](../m2m/templates/scene.md) specifies the language, question and output fields. The [scene definitions](../m2m/scenes.py) use a shared vocabulary of 16 words across three modalities, 12 candidates with pinyin for Mandarin syllables and fixed action and direction lists for gestures. Other tasks do not disclose the A/B alternatives. Binary choices in the WebUI are for practice only. Standard writing, duration-matched writing and human recordings of Chinese messages use the [message prompt](../m2m/templates/instruction.md). Keep Chinese transcriptions and required literal values in Chinese, as shown below.

Output file at `/app/output/answer.json`, UTF-8, at most 16 KiB. Top-level contains only `text` and `facts`. No duplicate keys, empty text, or unsupported fields. `text` at most 512 characters, filled with transcription, translation, or action description. `facts` are objects as defined in the question, each value a string, standardized, up to 64 characters. Scorer supports integers; numeric values with leading zeros must be strings and not directly converted to numbers.

| Input | output example | Additional statistics |
| --- | --- | --- |
| Words | `{"text":"猫","facts":{"meaning":"猫"}}` | All three modalities correct |
| Digits | `{"text":"一五一","facts":{"number":"151"}}` | All three modalities correct |
| Mandarin syllables | `{"text":"李","facts":{"meaning":"李"}}` | 12 candidates across speakers |
| Mandarin sentences | `{"text":"孙英开飞机","facts":{"action":"开"}}` | Transcription error rate |
| English commands | `{"text":"bin blue at l six now","facts":{"action":"bin","color":"blue","letter":"l","digit":"6"}}` | Digit accuracy and transcription error rate |
| Isolated signs | `{"text":"今天","facts":{"meaning":"今天"}}` | Both views correct when available |
| Touchless gestures | `{"text":"双指向右滑动","facts":{"action":"双指滑动","direction":"右"}}` | Direction accuracy |
| Chinese messages | `{"text":"把周三下午三点的会议改到下午五点","facts":{"event":"开会","weekday":"3","previous_time":"15:00","time":"17:00"}}` | Time accuracy and transcription for writing |

## A/B, three-view, dual perspective

The pairing criteria for A/B pairs are specified by the scenario. [Scene Description](scenes.md) lists item by item the speaker, camera setup, vocabulary list, target field, and other potentially varying information. The Chinese message strictly alters one standardized fact, while the English command replaces only the numeric word. A Mandarin sentence may simultaneously modify the subject, verb, and object, and hand signs commonly use semantic correspondence. It is not feasible to interpret all 360 pairs as visual experiments altering only one factor.

Example: Chinese National Sign Language, signer 04, front-facing "borrow" vs. "throw" as A/B pair; front and left views of "borrow" by signer 04 as dual perspective. Both metrics share the same denominator but differ in sample pairing. In three-stream recognition, the lip, pen, and sign components for "cat" form another combination. All combinations are aggregated at evaluation end with models not seeing multiple videos simultaneously.

`take` is the round of within-group repeated observation. In the two-view task, 1 corresponds to the front view and 2 to the left view, with personnel identified by `signer`. It distinguishes repeated recordings of the same group in both Mandarin short sentences and operational gestures. The same round number across scenes does not necessarily refer to the same individual.

Each subset in the list is counted as `pairs`, with `pair + take + mode` statistics on the number of scorable A/B pairs, and `pair_ids` on the number of distinct content identifiers. The three-modalities recognition test set contains 6 content identifiers, each with 3 expressions, resulting in 18 pairs. The two camera views use different `take`. Development and testing are computed separately, yielding a total of 360 scoring pairs across all subsets.

## Synthetic handwriting and experimental variants

[Standard version](../tasks) and [Synchronized version](../tasks-controlled) share 48 reference messages, split into segments and evaluated by the scorer; each version's 48 video clips constitute the Harbor task. Each version contains only the writing modality, `three_way` left blank. The public leaderboard counts statistics separately by version and segment. The second rendering of the same sentence cannot be treated as an independent second language sample.

- Standard version `standard` generates 640 × 360, 30 fps video from original stroke-by-stroke trajectories. Of 24 pairs, 21 have different durations.
- Duration-matched version `matched-v1` takes the maximum number of frames from raw trajectories A and B, then rounds up to the nearest whole second. Both trajectories are uniformly resampled to this length, with interpolation within identical stroke states and the nearest original point at state transitions. Each pair shares a common position, scale, tilt, and minor longitudinal offset. All 24 pairs have identical intra-group durations. Rendering alters both motion speed and geometric parameters, preventing the difference from being attributed to a single causal effect of duration.
- [Pixel Audit](../m2m/audit.py) Perform frame-by-frame comparison between the original rendering path and independently estimated contact points derived from compressed video, recording stroke frames, number of strokes, and positional errors. `python -m m2m audit tasks-controlled/test` Can be verified in environments equipped with FFmpeg and ffprobe. The static web page uses a cache indexed by video SHA-256 hashes, with coordinates retained to 0.1 pixels. After re-creating the materials, the audit and `scripts/cache_points.py` must be rerun.
- Two experimental variants are generated in separate directories. `--kinematic` generates unmarked writing `kinematic-v1`, then adds `--controlled` to generate isochronal unmarked writing `kinematic-matched-v1`. The pen tip remains gray-white. [Pen-shadow tool](../m2m/kinematics.py) estimates pen rod contours from grayscale frames and compares brightness at two locations on the paper. Tools, webpages, and replay programs select algorithms based on the variant. Additional experimental parameters `--adaptive` are manually invoked for calibration of grayscale and mirror directions. Neither of the two variants nor the [disturbance experiment](../experiments/README.md#pixel-ground-truth-for-unmarked-writing) is included in the 720 tasks.
- Zero in on time lag without excluding other clues. Public dataset contains only 18 test pairs, 3 per category. A single pair change can shift overall pair accuracy by about 5.6 percentage points and category-level accuracy by about 33.3 percentage points. Both numerator and denominator should be provided to avoid misinterpreting this small-scale experiment as a stable model capability ranking.

## Scoring

Harbor runs `/tests/test.sh` in a container, imports `/app/output/answer.json` from Agent. Verifier writes to `/logs/verifier/reward.txt` and `/logs/verifier/metrics.json`. Reward is either 0 or 1. Harbor job average evaluates only per-question performance; papers or rankings should be based on the paired results from `python -m m2m report`.

| metrics | Definition |
| --- | --- |
| **Pair accuracy** `pair.accuracy` | Group by `pair, take, mode`. Count 1 only if all facts for A and B are correct. Equal weight per group. |
| `accuracy` | The answer must be valid and match every normalized fact. Extra or missing facts count as errors. |
| `three_way.accuracy` | Group by `pair, side, take`. The lip, writing and sign clips for the same message must all be correct. |
| `two_view.accuracy` | Group by `pair, side, signer`. Both front and left views of the same signer and word must be correct. |
| `target_accuracy` | The answer must be valid and match the target field. Chinese messages must include the event. Affirmative messages default to no negation. |
| `fact_f1` | Micro F1 equals twice the number of correct key-value pairs divided by the total number of predicted and reference pairs. |
| `cer` vs `text_accuracy` | Compute only on lip and write subsets. CER is the sum of character edit distances divided by reference total characters, and the proportion of fully identical transcriptions. CER can exceed 1. |

Use frozen alias table from evaluation phase, convert digit-by-digit and preserve duplicates. Six types of Chinese message variations: quantity, time, direction, negation, corrected time, and location; corrected items must retain original and final times. Normalize to support full/semi-angle, spaces, common numerals, weekday forms, times, directions, omission of affirmation, and minor synonyms. Transcription only applies NFKC, case, space, and punctuation processing, so "twelve" and "12" align factually but differ in transcription.

The main reward depends on `facts`, `text` must be valid, but semantic consistency between the two is not checked. A fixed dictionary may miss reasonable translations, and the quality and naturalness of sign language translation require manual evaluation. After modifying rules, aliases, or reference answers, a new version must be released and re-evaluated. See [Scoring Module for New Scenarios](../m2m/grade.py) and [Scoring Module for Original Task Freezing](../m2m/templates/tests/grade_v2.py).

## Additional diagnostics

Task scores are fully determined by the validator. `diagnostics` are for analysis and do not affect rewards. `text_only_exact` and `text_only_cer` evaluate only the valid `text` for lip reading and writing, ignoring `facts` formatting issues; they decouple transcription errors from JSON structure errors. `fenced_recoverable_valid` and `fenced_recoverable_exact` separately count submissions recoverable after stripping outer Markdown code fences. Official scores remain zero and fully deleted for format violations. `confidence_intervals` provide 95% exact Clopper-Pearon, Wilson, and bootstrap confidence intervals for pair accuracy and per-item correctness, grouped by directory pair ID. `python -m m2m compare <left> <right>` performs paired two-sided exact McNemar test and difference bootstrap intervals.

`fact_fields` compares submissions for valid and computable formats using the same normalization logic as the validator. For each field present in either the reference or submission, separately counts exact matches, missing, extra, and value errors. Skips when neither the reference nor submission contains the field. `format_failures` independently records missing submissions, duplicate keys, out-of-vocabulary entries, and other structural issues. All can be filtered and viewed on the experiment page.

### A/B Answer Analysis

`report.diagnostics.contrasts` by `pair + take + mode`, counted once per pair. `outcomes` first lists pairs with missing submissions or runtime errors (`unavailable`), then pairs with at least one invalid entry (`invalid`). The remainder is split into: both correct, A only correct, B only correct, and both incorrect. The sum of the six categories equals the total number of pairs in the subset. The pair accuracy remains based on the total number of pairs.

`target_patterns` Analyze each pair of tasks individually, treating only those pairs with valid formats. During normalization, merge the synonym mappings provided by each pair. For missing negative fields, treat them as "not negated" according to existing rules; pairs with missing target fields are recorded in `absent` and are not passed to `comparable_targets`. Comparable pairs are categorized as: identical target values (`same`), exact opposite responses (`swapped`), both target values correct (`correct_order`), and others (`other`). For example, if both can distinguish "left/right" but misidentify double-finger swiping as palm swiping, and both correctly determine direction, the entire task may still be marked as incorrect. This diagnosis does not alter individual task scoring.

## Core reference

`python -m m2m sanity --suite tasks-words/test` on 36 questions simulates passing each group's A answer to B. Single-question accuracy: 18/36, three-way: 6/12, perfect pair: 0/18. Using `tasks-csl/dev` yields 10/20 hits, 5/10 groups with full dual-view accuracy, 0/10 pairs with A/B full agreement. No video reading, yet half of single and joint questions may be correct. This explains separate reporting of pair results.

Without `--suite`, `sanity` performs identical simulation on 300 pending collection plan records, yielding 150/300 per question, 50/100 for three modalities, and 0/150 for paired cases. No model calls are made in these controls. Oracle directly copies the reference answer and is additionally used for per-question validation of Harbor's real packaging and verification workflow.

There is also a [format example comparison](../experiments/README.md#example-format-control) in the operation gesture development set. The evaluator fixes the video, puzzle, and model settings, replaces the two "right" instances in the format example with "left," and then compares responses one task at a time. This comparison is designed after viewing the original results and serves only for diagnostic purposes. The A/B pairings differing in video content are separately counted.

### Video duration alignment

[list](../reports/inventory.json) The `duration_controls` use four task sets with identical task categories between development and test splits, and separated participants. The actual frame count from audit is divided by frame rate to obtain duration in seconds. For a given test clip length, select all samples from the development set of the same task with absolute duration difference minimized, then deduplicate based on complete reference. If k distinct answers tie and include the correct one, the expected score is 1/k; otherwise, 0. Compute the mean per question and compare it to the expected all-correct rate when one task is uniformly sampled across all categories. Two-handed sign camera views have no additional weighting; gesture categories include both action and direction. Task sets without shared vocabulary between development and test sets are excluded from this comparison.

This describes the association between duration and labels. With limited samples, repeated categories, and camera-specific correlations, this check does not evaluate statistical significance and cannot determine whether a specific model has utilized duration information. The clip length in frame-based sign language only reflects the number of sampled images. Results are not included in the model leaderboard.

## Reports and comparability

- A task includes one model version, one split, and one sampling. Repeat experiments use a new task name, report results sequentially, and do not select the highest score. Model, Agent, environment, and version information are retained per task.
- `report` Calculate the denominator based on indexing, verify the task content summary and Harbor rewards. Each individual question scores zero if not run, abnormal, missing, or invalid, and transcription is counted as fully deleted. When missing or abnormal, `complete=false`; such cases cannot be considered valid for the complete leaderboard score. The `valid` in the report refers to the number of format-compliant entries; blank answers may complete the experiment but are format-ineligible.
- Report overall, per-modality, per-change-type, and per-participant results. Strictly compare using the same version of the full test set. Three-way joint accuracy computed from three segments per round, without across-round answer fusion.
- Native: one request per original clip, Agent with tool access and repeated analysis; Supervised: trained on labeled development set samples; ranked separately. Supervised baseline reports test results only on Mandarin lip-reading (same lexicon, different speakers), national hand gesture, hand gesture frame extraction, and operation gestures. Models know class labels prior to training and are not compared under open generation conditions. Supervised results verified via training set fingerprint, frozen classifier, and per-question media summary. See [Replication Guidelines](../experiments/README.md).
- Default per question: 300 seconds, 2 CPUs, 2048 MB. Independent validation adds 60 seconds. Execution time measured by `agent_execution`. Oracle, Nop, simulated models, and formatting examples grouped under `control`.
- `agent_seconds_mean` is the mean of timed trials. `cost_usd_observed` only accumulates fees paid to Harbor and is given coverage by `priced_trials`. Fees for unreported APIs, external models, and hardware must be disclosed separately. If coverage is insufficient, sorting by cost is not applied.
- Formal evaluation runs on controlled host. No repository, host files, reference answers, question indices, or other videos from the same group may be provided to the evaluated systems. Custom Harbor Agent runs on the host and must be reviewed by the evaluation team. Public materials, privately collected materials, and different presentations of the same material are reported separately.

## Additional diagnostics for v0.4

These outputs do not modify the validator, historical rewards, or rankings. Run the following command on the full assignment. Public native and agent tracks are provided. The command enables cross-track comparison for the same task, with differences encompassing both input and method variations.

```bash
.venv/bin/python -m m2m analyze qwen3vl-words-board-test --published
.venv/bin/python -m m2m compare ridge-csl-sparse-pooled-test ridge-csl-sparse-temporal-test --published
```

### Statistics unit

- `analyze` performs `content_interval` to standardize all reference facts on both sides, ignoring A/B direction, and clusters using the same unordered facts. Perform full resampling of content, camera, and three expression modalities for different IDs with identical content, and retain original scoring weights within clusters. Default sampling is with replacement for 2,000 iterations, seed 0, and the 95% percentile interval is taken. If all groups have identical success rates, the interval collapses to a single point, and no uncertainty can be asserted.
- `compare` beyond original single and paired bilateral exact McNemar, add `by_fact_contrast`. Within the same cluster, invert all left-minus-right differences. Enumerate bilateral tails via integer-count convolution, and provide the resampled difference interval for the full group. Report no p-value for zero-group differences. Pairwise exchange assumption requires additional evaluation of speaker and material dependence. Bilateral tails of McNemar use integer summation of binomial coefficients, truncated to 1, then expressed to six decimal places, rounded to even at exact midpoint. A 0.0 in command line may result from rounding of a minimal value.
- The three-modal task assigns `compare` another `all_cells`; each content pair produces a single binary result. For public word recognition and number reporting, both A and B have three expressions, requiring correct performance on all six items. For private consecutive numbers, each expression requires both recorders to pass, totaling twelve items. `analyze` and the web page's `crossed.paired_takes` are separately listed in two groups with their intersection, with denominators as specified in [Sampling Interpretation](studies.md#decision-for-trial-mining). Multiple statistics share the same input batch, and prior designation of the primary outcome must be made before reporting.
- `source_linkage` further links factual pairs derived from the same real-world video source. The 12 factual pairs in the reporting test set form a single connected component, making inter-component variation unestimable, so `by_source_component` is empty. The number of connected components is not a valid sample size, and fragment IDs cannot detect near-duplicate scenes, identities, or pre-training overlaps.
- Statistics within the same set do not control for cross-set participants, language, training intensity, or camera differences. Multiple metrics are reported as exploratory findings without multiple comparison correction.

### Cross correctness

`crossed` used in three-way word recognition, three-way digit, and sequential counting. Each unit consists of one message and six tasks—same lip, writing, and sign language expressions per round. Same round only for pairing; different expressions may be performed by different signers. Each message is recorded as a 3-bit 0/1 vector indicating whether all three modalities are correct, in order per `mode_order`. The count of fully aligned triplets is capped at the minimum of the total number of fully correct triplets and the lowest per-route correct count, representing an upper bound for three-way agreement. This upper bound may not be achieved. `six_of_six` requires all three expressions (A/B) to be correct.

To evaluate how many three-modalities hits can be increased under content-matched pairing while keeping the fixed single-modality performance constant, stratify by change type, number of digits per side, and round collection. Fix two modalities, and move the third modality's A/B pair along with all recorded rounds, preserving A/B orientation and paired hits across modalities. Perform conditional reordering separately for each three-modality setup. Each stratum contains at most 16 pairs; use dynamic programming with bitmasks to compute the distribution of labeled three-modality hits, then convolve across strata. Report observed values, conditional expectations, differences, and two-sided tail probabilities. The tail includes points equidistant from the observed value as the expectation. When no exchangeable pairs exist or the distribution is stationary, the p-value is empty. Current data lacks difficulty measurement, and intra-stratum exchangeability is not guaranteed; shared source clips further weaken this assumption. Reordering results cannot be used to infer shared semantic representations.

[Additional reasoning](../experiments/README.md#recompute-and-rerun-with-three-way-diagnosis) Instead use publicly available inputs and models. Answer strictly, provide only content, and ensure answer constraints are met; the two candidate conditions must be independently interpreted. The last three categories are not recorded in the Harbor job snapshot.

### Request evidence

The v0.4 built-in generator adapter saves `metadata.calls` for correct responses. Each round must have exactly one entry, with up to three for multi-round interactions. Tool code, execution status, observed text, and new images are recorded per turn as summaries. HTTP request payloads are hashed using SHA-256 of the normalized JSON, excluding headers. CLI prompts, models, and structures are hashed separately; media is handled independently. Each round's response summary is validated against the submitted string. Intermediate responses and program states are retained only as summaries and cannot be replayed; they do not prove internal retries, CLI file read counts, or third-party enforcement of declared constraints.

Both new and old archives verify model, sampling, and adapter consistency for the same job. When frame count is declared, it must not exceed the upper limit. The new version of video budget declarations must include the sampled frame count. Missing round-by-round records in historical snapshots will not be supplemented. Partial billing coverage in multi-round submissions does not count local costs as the total price. Jobs with inconsistent sampling and tools are only suitable for system-level comparisons.

## Ranking and recalculation

`python -m m2m leaderboard` and WebUI read the same data. Distributed fingerprint `cohort` binds indices containing paired, modality, round, text, and fact, as well as Harbor's package summary per task. Each job checks the lock file, task summary per task, Harbor rewards, validation metrics, and retains `answer.json`. Across the same experiment, the model, Agent, version, available model revisions, and inference engine must remain consistent.

Formal ranking requirements: job completion, exactly one attempt per question, complete coverage, no experimental errors or retries, independent verification environment, clear model identification, and submitted results that are reproducible. For Native submissions, one original clip request must be provided and matched against the input video summary. Submissions with formatting deficiencies may be included in the denominator but will not receive rewards. Oracle, Nop, and simulation models are all designated as control groups. Reasons for not being listed are provided with each assignment. Records unable to verify the summary or structure are categorized under reading issues. Duplicate runs are listed separately and ranked by paired full-match rate in descending order, with ties assigned equal ranks, e.g., 1, 1, 3. When evaluating interface transition character error rate, sorting is applied in ascending order.

Each snapshot in `reports/runs/` preserves normalized experiment logs, original submissions, and content fingerprints. Scores and aggregated metrics are recomputed upon loading; model request graphs and prompts are displayed only after summary verification. The summary can detect unexpected changes but does not verify the identity of the experiment submitter or the source of input. Official evaluation must retain original assignments, controlled runtime environments, and independent audit records.
