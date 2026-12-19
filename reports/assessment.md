# Comprehensiveness and technical originality evaluation of Motion2Meaning-Bench

2026-12-17 · The evaluation targets the local v0.3 workspace, 81 publicly available job snapshots provided with the project, and existing release packages. Additionally, local development experiments are listed. This paper includes [related work comparison](related-work.md), [data verification](assessment-data.json), and [offline recompute script](reproduce_assessment.py).

## Conclusion

**Technically ready as a verifiable research tool, scientifically still in the validation of core assumptions phase.** The project enables third parties to trace errors from video to inference inputs and see how they affect ranking. Current data best answers where, under which fixed system, input, and step, an error occurs. It remains weak evidence for ranking mainstream models or estimating real-world communication capability.

The most promising design is to include two tasks within a single experiment. **Can the model distinguish between A and B when only one factual detail changes? Can the model correctly interpret the same factual content when expressed through lip reading, inkless writing, and Chinese National Sign Language, respectively?** Each video segment is submitted independently, and the evaluation phase groups results post-hoc in two directions. This design allows differentiation between understanding content, recognizing expression modalities, and relying on convenient cues from a particular modality. To truly answer these questions, natural expression, human-recognizable output, and distinct model performance are required.

Scoring for review judgment. Completeness: 5 points indicates completion of internal testing; 8 points indicates reusability and error detection by others; 10 points requires independent reproduction and sustained maintenance evidence. Originality: 3 points indicates direct precedent, mainly adaptation; 5 points indicates substantial recombination; 7 points indicates posing questions that existing benchmarks cannot easily answer; 9 points or above requires independent new results. Evaluation criteria apply to different objects and are not averaged.

| evaluation target | score / 10 | main basis |
| --- | ---: | --- |
| Harbor Delivery and Verification | **8** | real-world task, locked dependencies, independent validation, full snapshot and reconstruction chain, version discrepancy between current workspace and matching release package |
| WebUI and experiment traceability | **8** | Can locate original submission, error fields, input image, and reference video; multi-round process cannot replay at the same granularity |
| Research Benchmark Maturity | **5** | Question types and pairing are clear, core consists of 18 test content pairs, lacks human baseline, strong model comparison, and independent blind testing |
| Benchmark for external model selection | **3** | 48 splits have 40 with only one score, one public generative model has one baseline |
| Task and evaluation protocol originality | **7** | Cross-validate content differences and cross-expression correctness on the same independent video set, with both scoring operations having precedent |
| Originality of data | **4** | Chinese messages, formulations, filtering, and recombination involve design effort; real footage comes from existing datasets; three-way real human long messages remain to be collected |
| Originality of recognition algorithm | **3** | contact detection, segmental temporal features, ridge regression, tool invocation all have precedents; no validation of a new general recognition method |

**Decision recommendation.** Suitable for open-sourcing as a diagnostic tool and method prototyping platform. If targeting a benchmark paper, focus on measuring failure modes of "synonymic rephrasing" and "same expression, different facts." If targeting a method paper, current materials lack new methods under cross-shot conditions. Adding more misaligned categories provides limited marginal benefit to either goal.

## 1. How far does the engineering chain go

| this inspection | Results | Explain |
| --- | --- | --- |
| automated testing | Python 90/90, frontend logic 22/22 | Passes verified; no inference made about all browsers, GPUs, or remote CI |
| Question Bank & Leaderboard | [list](inventory.json) and [public leaderboard](leaderboard.json) Rebuild according to command, byte-by-byte consistent with repository files | Frame snapshot can be recalculated, cannot replace independent model rerun |
| Packaging | Ran the [release script](../scripts/release.py) on a temporary copy. All 3 offline pages and the ZIP passed verification. | Existing releases were preserved. The complete offline page is about 339 MB. Use a smaller package or local server for a first look. |
| version | v0.3 ZIP list: 8,079 files, workspace reconstruction of identical packages: 8,085, 18 changes, 6 new, no deletions | Video library and assignment snapshots unchanged. New files include statistics, unmarked tracking, multi-turn Agent, CUDA service, new testing, and licensing. Current Git branch has no commits; recommend next version use a new version number, commit ID, and immutable digest |
| Harbor: correct alignment | [archived Oracle](README.md) for 720/720 | Check reference answer entry into validator pathway. No re-execution of 720 container jobs conducted; Oracle score cannot verify human-eye readability or task difficulty. |
| freeze classifier | 264 test video clips × 2 weight sets, 528 original sequence outputs match archived references | Actual decoding, re-inference, and comparison of JSON content. Generative models use snapshot verification |

Three worthwhile engineering choices are as follows. First, the [protocol](../docs/protocol.md) encapsulates a video clip into a single task, with the evaluation end holding the pairing index, so the model does not need to know about the other sample. Second, the [aggregator](../m2m/report.py) determines the denominator based on index rather than the number of correct responses, and the [eligibility checker](../m2m/dashboard.py) filters out incomplete, retry, and control group jobs, reducing selective reporting. Third, the [WebUI](../docs/webui.md) enables comparison between the original clip, camera views, personnel, and the actual request image and answer received by the model, tracing scores down to individual tasks. For researchers, the third point is more valuable than adding another overall ranking table.

Release package includes reference answers, indices, validators, and offline answers. Suitable for on-site verification. In public competitions, separate unseen test questions and controlled execution environments must be provided, with public demo, hidden evaluation, and version records kept separately. Content hashes can detect file changes but cannot authenticate submitters, prove the model never saw the test set, or verify all calls were executed as declared.

## 2. How many distinct content types were evaluated in the 720 questions?

[Material List](inventory.json) Lists 11 task sets, 22 sub-sets, developed 196 tasks, and tested 524 tasks. Input includes 176 lip-reading clips, 352 sign language clips, 48 operation gesture clips, and 144 synthesized handwriting clips. Classified by production method: single-shot real footage 320, real footage with ordered images 208, single-digit digital stitching 48, synthesized 144. The library contains 528 independent upstream materials. The two dimensions are not additive.

| test split | video question | Scoring A/B pairs | log of unique pairs after deduplication by unordered facts | main repeat sources |
| --- | ---: | ---: | ---: | --- |
| Words across three modalities | 36 | 18 | 6 | Each content pair has three expressions |
| Digits across three modalities | 72 | 36 | 12 | Each content pair has three expressions, with lip reading and sign language tested using only 6 single-digit original clips |
| Chinese short sentences, phoneme discrimination, English commands | 80 | 40 | 26 | Short phrases and phoneme discrimination have redundant expressions of people; English commands only modified with numbers |
| original video footage of Chinese National Sign Language | 60 | 30 | 5 | 3 speakers × 2 camera views |
| Chinese National Sign Language frames | 144 | 72 | 12 | 3 speakers × 2 camera views |
| Taiwan Sign Language | 24 | 12 | 12 | cannot verify per-speaker isolation |
| operation gesture | 36 | 18 | 6 | 3 demonstrators per direction |
| Two Chinese long messages written | 72 | 36 | 18 | two synthetic conditions for the same message batch |

The test consists of **262 scoring pairs**. After sorting sets A/B by the original `facts` key value and full table deduplication, **96 distinct factual pairs** are obtained. The table above has merged the two versions of writing, and across rows, "you/me" appear simultaneously in both sign languages. The action and semantic boundaries for the same Chinese label may differ across languages. The 96 pairs only reflect label reuse and cannot be treated as independent sample sizes; however, repeated observations themselves hold research value.

Only the **144/720 tasks** truly support three-modal cross-validation, among which the testing set consists of **108/524 tasks, 36 targets, and 18 content pairs**. The word recognition component involves 16-option Mandarin monosyllabic words, synthetic characters, and frame-extracted Chinese National Sign Language. The counting task is replaced with Taiwan Sign Language; long numbers reuse single-digit materials, lacking connected speech or natural transitions. When transitioning from word recognition to counting, both linguistic content, material generation methods, and output spaces change simultaneously, thus it is inappropriate to attribute all score differences solely to lexical or sequence difficulty.

[Scene Description](../docs/scenes.md) has distinguished Chinese National Sign Language, Taiwan Sign Language, and non-linguistic gesture operations, and also notes that Mandarin short phrases may simultaneously modify multiple content items. Four data sources underwent cross-session personnel verification, with Taiwan Sign Language retaining unverified tags. This version can evaluate specific vocabulary lists, numbers, commands, and slots. Direct evidence for continuous natural sign language translation, everyday silent dialogue, and migration capability of real handwritten pen strokes remains absent. [300 real-life long messages](../docs/collection.md) is a data collection design and cannot be considered as existing data.

## Reasons for zero scores and leaderboard resolution

[Public leaderboard](leaderboard.json) 81 assignments include 25 controls; among 56 valid results, 22 native and 26 agent entries use the same Qwen3-VL-2B-Instruct-4bit model, with 8 supervision results from two Tikhonov regularized models across 4 task sets. Across 48 rankings, 40 have only one entry, and 8 have two; many first-place entries lack competition. Task, dataset, development, and test splits are well-separated, though evidence per comparable unit is sparse.

### How many of the three modalities actually meet scoring criteria?

The table checks [public test snapshots](runs). Format failures remain in the official denominator. Three valid submissions means that all three responses for one target are interpretable, regardless of correctness. Board uses a temporal montage or stroke extraction according to task type.

| Task and Protocol | Lip shape correct | written correctly | correct sign language | three valid ones | All three correct |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Recognize Word Native](runs/qwen3vl-words-native-test.json) | 1/12 | 1/12 | 0/12 | **0/12** | 0/12 |
| [Word Recognition Board](runs/qwen3vl-words-board-test.json) | 0/12 | 9/12 | 0/12 | **0/12** | 0/12 |
| [Count Native](runs/qwen3vl-digits-native-test.json) | 0/24 | 0/24 | 1/24 | 19/24 | 0/24 |
| [Count Board](runs/qwen3vl-digits-board-test.json) | 0/24 | 23/24 | 1/24 | **0/24** | 0/24 |

Three out of four rows are determined by formatting, resulting in zero scores for all three modalities. Both hand-sign submissions for word recognition are fully invalid. The 24 lip-phoneme outputs for Board reporting exceed the 256-token limit and fail parsing; all 11 correct A/B pairs originate from writing. Native reporting has 19 complete submissions, with lip and writing each scoring 0/24. **Reducing formatting loss is a necessary condition, but does not guarantee improved recognition performance.**

Three-way accuracy cannot exceed the lowest single-route accuracy. If any of the four rows has zero hits from one or more routes, the joint score provides no additional ranking information. Reverse direction also carries risk. This recalculation of `m2m sanity --suite tasks-words/test` submits the reference answer for each pair A and B; per-task 18/36, three-way 6/12, A/B 0/18. This artificially constructed comparison uses reference answers to demonstrate how three-way agreement may mask issues of inability to distinguish A from B.

Remove the handwriting from the nine newly added test sets, leaving 416 lip-reading, sign language, and gesture tasks. Native format passes: 327, all-true cases: 10; among 208 A/B pairs, 138 pairs have acceptable format in both A and B, with only 1 pair being fully correct. Board results are 115, 3, 37, and 0. This summary is solely for diagnosing the concentration of low scores; sample weights, task types, and vocabulary sets vary across tasks. Neither scheme can assign a stable ranking to the model, and neither can be extrapolated to represent the upper limit of general visual model capability.

### Understand text, extract facts, generate structured output are three tasks

[Scorer](../m2m/grade.py) Treats format-compliant and standardized `facts` as a single-item success with fully correct content; `text` must be non-empty and conform to constraints. Additional metrics include transcription accuracy and CER. In this run, reference facts are fixed, and all transcriptions are replaced with "placeholder"; 524/524 test items still achieve full single-item score. This unit experiment uses reference answers, solely for metric isolation. It demonstrates that the primary metric cannot simultaneously serve as a character-level transcription quality indicator.

Another direction by [handwriting demo](writing.md) Standard version correctly reads 36/36 original `text` with same trajectory input, generic prompt, and 8-example prompt. Generic prompt additionally includes 17 undefined fact keys and 1 duplicate key. Formal format validity: 18 vs 36; full fact accuracy: 7 vs 18; A/B full accuracy: 3 vs 7. Prompts also alter phrasing, making it impossible to attribute differences solely to example count.

McNemar test on individual-item accuracy yields p≈0.0074. Based on 18 pairs of the primary metric, only general cues succeed in 1 pair, only example cues succeed in 5 pairs, with bilateral p≈0.219. Time-aligned results range from 2/18 to 6/18, same p≈0.219, using identical message sets. Output structure and per-item score improvements can be reported; stable gain in the primary metric is not yet justified.

## Did the model actually use action order?

For the 264 video test clips of [four frozen classifier groups](../data/classifiers), decode all frames using [original feature extractor](../m2m/motion.py). Retain the frame sets from the same video, and apply reverse ordering and 20 rounds of random permutations with fixed seeds, without modifying weights, retraining, or altering video files. The two sets of predictions in original order match the snapshots exactly. The unordered model maintains identical predictions per task under reverse ordering and the first round of random permutation. The table presents the original label hit counts, with the random columns showing the average across 20 trials.

| data | number of samples | disordered model | temporal model original sequence | reverse temporal model | temporal model random | reverse sequence when original is reversed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| original video footage of Chinese National Sign Language | 60 | 13 | 19 | 7 | 10.50 | 59 |
| Chinese National Sign Language frames | 144 | 35 | 44 | 18 | 18.65 | 137 |
| operation gesture | 36 | 8 | 12 | 0 | 5.90 | 36 |
| Pinyin phoneme identification | 24 | 1 | 2 | 1 | 2.65 | 24 |

**Sparse sign clips showed the clearest sensitivity to frame order.** Forward and reversed counts for three signers were 14 vs. 4, 13 vs. 7 and 17 vs. 7 out of 48 each. Among 12 word pairs, 9 declined, 2 tied and 1 improved. We flipped the sign of each unordered pair’s differences jointly across signers and camera views. Enumerating all 2¹² combinations gave a two-sided p-value of about 0.0059. This exploratory test assumes independence across content groups despite shared signers. We did not preregister it or adjust for multiple comparisons.

**Order dependence and method superiority are two conclusions.** Hand gesture frame-based models achieve 35/144, while temporal models achieve 44/144. The former correctly predicts 16 items alone, the latter 25 items alone. McNemar exact test for per-item accuracy: p≈0.211; content-group flipped: p≈0.266. Per camera view: front increases from 17/72 to 29/72, side decreases from 18/72 to 15/72. A/B full agreement increases from 5/72 to 6/72. Feature dimensions rise from 360 to 2,520. Data supports the frozen classifier's sensitivity to order, but is insufficient to confirm that temporal features reliably improve cross-view performance.

**The revised answers do not guarantee correct semantic alignment.** The 36 reverse operations on gesture actions were fully re-answered, but only 8 were changed to the corresponding action in a pair; out of the original 12 correct responses, only 5 were changed to a paired action. The orientation of the palm, preparation, and closing gestures may cause the reversed playback to differ from the actual reverse motion. Signed language reverse playback often fails to form any natural word, so here we only assess sensitivity to perturbation. For Mandarin tone discrimination, all 24 responses were revised, and the original sequence accuracy remained below the random permutation baseline—thus, "greater variation" cannot be interpreted as better understanding. All these findings are limited to supervised classifiers and have not been re-run on generative models under sequential intervention.

## How far can technical originality be claimed?

[Item-by-item literature comparison](related-work.md) provides the paper, original data card, and six example tasks. The following is arranged according to the impact on the claimed paper.

1. **Cross-design is most recommended.** [Minimal Video Pairs](https://arxiv.org/abs/2506.09987) Required both video pairs to be correct for same-content, different answers. [Figure 2](https://arxiv.org/pdf/2512.08923#page=5) Proportion of correct responses across text, image, and mixed inputs for the same content. Motion2Meaning differs by having the same target expressed through three distinct human actions, with one video segment per expression, and a single prediction set supporting both intra-expression A/B and cross-expression all-correct evaluations. No identical evaluation protocol found; cannot claim world-first based on this.
2. **Data contributions are concentrated on selection, formulation, and control.** [CNSL-bench](https://aclanthology.org/2026.acl-long.1896.pdf) has aligned 6,707entry to descriptions, illustrations, and videos, and uses the same [NationalCSL-DP](https://www.nature.com/articles/s41597-025-04986-x) upstream source as this project, without verifying specific segment overlaps. [The Unwritten Benchmark Data Card](https://huggingface.co/datasets/RiRi-y/unwritten-benchmark) already includes inkless writing under silent conditions. [SLU-2K](https://arxiv.org/abs/2606.03788) already features semantic question-answering in continuous Chinese Sign Language. The more defensible contributions currently are Chinese temporal, correction, negation, and other verifiable facts, synchronized writing comparisons, and segment-by-segment traceable multi-modal formulations.
3. **The algorithm prioritizes engineering adaptation.** [Shading-based pen tip contact discrimination](https://patents.google.com/patent/US20150199033A1/en), [Temporal hierarchical pooling for action recognition](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/iet-cvi.2013.0306), [ReAct](https://arxiv.org/abs/2210.03629), and [ViperGPT executing visual analysis via Python](https://arxiv.org/abs/2303.08128) all have precedents. Here, a checkable lightweight implementation is used to address deployment and control, retaining practical value. Combining these components does not automatically result in a novel recognition principle.
4. **The unique value of the evaluation system lies in its verification.** [Harbor](https://github.com/harbor-framework/harbor) has provided a task execution framework. The project independently completes cross-task reorganization, media origin tracing, trajectory auditing, field-level error detection, and video cross-referencing. If the paper takes a systems-oriented approach, it can empirically compare whether independent teams can reproduce the results, whether they can more quickly identify pseudo-improvements caused by duration, prompts, or formatting issues.

Measures fact discrimination and cross-expression decoding on silent video with independent message and expression, and disentangles perceptual, structured output, and tool-induced errors via per-item verifiable evidence. Models can achieve correct responses across three expression types but may still employ three distinct, unconnected recognition pathways, precluding claims of learned shared semantic representations based solely on behavioral performance.

## 6. Maturity and risk of newly implemented features

### Multi-agent has signals; design comparison still needs completion

Local `jobs/carbon-*` has four complete development jobs, model field `gemini-4-carbon-low`, runtime log 1.5.32, no fixed model version. They are not included in 81 public snapshots. The table below is derived from local leaderboard, Harbor's per-question results, and `build/report-carbon-*.json`. Each cell contains the same 12 development questions, with full outputs from both strategies formatted correctly.

| scene | Native → ReAct single question | A/B fully correct | All three correct | average agent seconds |
| --- | ---: | ---: | ---: | ---: |
| Words across three modalities | 4/12 → 10/12 | 1/6 → 4/6 | 0/4 → 2/4 | 25.1→74.1 |
| operation gesture | 5/12 → 11/12 | 1/6 → 5/6 | not applicable | 20.1→73.7 |

Pair accuracy tests for the two main metrics yielded p=0.25, 0.125. Only two sets of word recognition content were provided. In 24 ReAct trials, 9 ended in a single round, and the remaining 15 proceeded to additional rounds. All tasks began with probes and automatically generated trajectory or puzzle maps. Native and ReAct inputs, prompts, available actions, and actual runtime differed. Current results support continued experimentation; gains cannot be isolated to multi-round reasoning. Recommend adding three conditions: fixed puzzle in single round, identical initial map disallowing further tools, and same budget permitting tools, and record actual request counts, costs, and wait times.

[Adapter](../m2m/agentic.py) CLI reads video once, but video_requests in summary is fixed at 1; timeout cases allow two attempts, prompt_sha256 only overrides the task body. Multi-turn records include turn number, execution count, and retry count, lacking full verifiable per-turn input media, tool actions, and output summary. Current[qualification check](../m2m/dashboard.py) Trust declared values. No evidence of violation is found; recommend displaying "adapter declaration" and "request log" for independent verification. Log only tool inputs, outputs, and necessary anonymized metadata.

[CUDA service](../experiments/serve_cuda.py) Explicitly adopts a single-turn protocol. In this instance, request parsing and verification without a model confirm that a single-user message is permitted, but is rejected when the assistant and user are appended. The built-in service cannot directly handle subsequent rounds of ReAct and requires a separate endpoint supporting multi-turn interactions. `max_frames` Data appears in both the template and return metadata; actual processor calls only explicitly pass video and fps, and further validation against long videos is needed to confirm whether the frame rate limit is effective. No GPU real-time inference results were obtained in this instance.

### Unsupervised rendering is strong contrast, extrapolation still lags

Run audit on 36 additional samples in local `build/tasks-kinematic/test` [audit](../m2m/audit.py) Among 23,307 frames, 13,991 frames had contact, 0 contact errors, average error 0.3856 pixels. In 18 pairs, 16 still have differing lengths. These samples are not within the public 720 questions. [tracker](../m2m/kinematics.py) Fix at 640×360, pen geometry, brightness threshold, and two shadow sampling regions; accurate on same-renderer does not validate robustness on real camera. Additionally, cross-variant pen, projection direction, background, compression, and isochrony conditions; finally, blind test on human inkless writing.

### Tools available; independent units still to be specified

[Statistics implementation](../m2m/stats.py) Provide exact binomial intervals, Wilson intervals, bootstrapped clustering by `pair`, and paired tests. Hand gesture frame extraction splits 72 A/B scoring pairs into 36 unique IDs, but only 12 distinct word pairs across three signers. Group by word pair if the research question is word-level generalization. Group by signer if the research question is person-level generalization. Only three testers are insufficient to precisely estimate population-level differences.

Zero-shot repeated resampling remains zero. For example, word recognition of "Native" with 0/18 pairs has a cluster self-consistent interval of [0, 0], and the 95% exact binomial upper bound under independent pair assumption is 18.5%. For three modalities, 0/12 and 0/24 correspond to 95% two-sided exact binomial upper bounds of approximately 26.5% and 14.2%. These upper bounds depend on independence and cannot correct for correlation across repeated speakers and segments. Degraded intervals and effective group counts should be annotated to avoid false certainty.

[Duration Alignment](inventory.json) Only examine the duration of neighboring frames in the development set, with the following expected hit rates: 17.8% for the original Chinese National Sign Language clips, 7.7% for frame sampling, and 13.0% for gesture features—compared to 10.0%, 4.2%, and 8.3% under uniform random selection. This indicates potential usable temporal cues, though no model has been proven to actually utilize duration information. We recommend adding single-frame, first/last-frame, background-only, synchronized timing, reverse, and randomized order comparisons, and refer to [TempCompass](https://arxiv.org/abs/2403.00476) to isolate samples where static cues are similar but temporal attributes conflict.

## 7. What evidence to prioritize in the next version

The following is a suggested experimental sequence and acceptance reference, without altering the current protocol or scoring.

| sequence | minimum viable product | decision rationale |
| --- | --- | --- |
| 1. zero score localization | Maintain original strict track, parallel run constrained JSON and only-answer content diagnostics. Follow modality public format, valid, readable transcriptions, target hit, factual completeness, paired and three-way results | Check if each modality achieves approximately 95% parseable results. Previous scores are not retrospectively adjusted. If format improvements still yield near-zero results, prioritize interpretability and model coverage. |
| 2. can a signer understand? | On the existing 36 three-way test targets, have subject-matter experts with relevant language or skill proficiency perform blind reading segment by segment, with at least 3 readers per segment, recording unrecognizable, plausible alternative interpretations, and disagreements. Sign language is co-designed and reviewed by Deaf sign language users. | 108 segments require 324 judgments. Publicly release per-stream, paired, and three-stream results along with agreement metrics, inspecting identical lip movements, homographic variants, unnatural expressions, and overly narrow reference answers. Retain issue list; do not reverse-select questions based on model errors. |
| 3. evaluate protocol increment | At least 3 different model families run on the same core tasks, fixed version, decoding budget, sampling, and tools. Compare: no video, single frame, random order, fixed tool, multi-turn tool. | Run 108 original clips first, 648 trial instances under 3 families × (original clip + fixed image) conditions. Set prompts on development split, report once on frozen split. List execution cost and all failures together. |
| 4. Make three-way the core data | according to [existing pilot scheme](../docs/collection.md) Record development set of 84 segments, verify legibility before recording isolated test set of 216 segments. All three modalities are natural expressions with signer and message isolation across sets. Retain a portion for blind testing not released | These 300 test clips still contain only 18 unique content pairs. Estimate effect size and disagreement rate, then determine how many new content items, signers, and shooting conditions are needed. |
| 5. support external comparison | Release code, question bank, and leaderboard with version numbers; establish independent validation for request logs, model revision numbers, and hidden set. Provide stratified statistics by content, participant, and perspective. | Let another maintainer rebuild from frozen package and trace problem scores and tool calls. Individual results show "baseline", with rank highlighted after qualified opponents |

**Key paper experiment** is to demonstrate that joint evaluation provides new information beyond single-route accuracy. Fix model, language, task, difficulty, and single-route hit rate; within exchangeable groups, reallocate one route in full A/B pairs, compare three-way all-correct rates of original vs. reallocated distributions, and report A/B hits for each expression. For small samples, list number of reassignable groups and original counts. If differences persist after adjustment, further investigate whether shared messages, repeated source clips, or same signer cause bias. If any route has zero hits or cannot be exchanged post-stratification, mark as undetermined.

This allows the establishment of a falsifiable outcome criterion. Even if two systems achieve similar scores on a single modality, one might only distinguish A/B in fixed expressions, while the other successfully distinguishes across expressions on the same batch of messages. If such differences are replicated on independent populations and held-out content, the protocol's incremental value gains empirical support. If all differences can be explained by format failures, duration, or the minimum single-modality score, the items should be repositioned toward convergence on fault diagnosis across modalities.

## How to verify

The local environment is Python 3.12.15, Harbor 0.28.0, FFmpeg 9.0.2, and Node.js 26.12.0. Prepare dependencies as per the [repository instructions](../README.md). The following commands are executed in the root directory of the workspace, which includes all tasks, snapshots, and evaluation attachments; the temporary directory stores only the verification outputs.

```bash
out="$(mktemp -d)"
.venv/bin/python -m unittest discover -s tests -v
node --test tests/ui.test.mjs
.venv/bin/python -m m2m inventory > "$out/inventory.json"
diff -u reports/inventory.json "$out/inventory.json"
.venv/bin/python -m m2m leaderboard --published > "$out/leaderboard.json"
diff -u reports/leaderboard.json "$out/leaderboard.json"
.venv/bin/python -m m2m sanity --suite tasks-words/test
.venv/bin/python -m m2m compare --published ridge-csl-sparse-pooled-test ridge-csl-sparse-temporal-test
.venv/bin/python reports/reproduce_assessment.py > "$out/assessment-data.json"
diff -u reports/assessment-data.json "$out/assessment-data.json"
```

[Recompute Script](reproduce_assessment.py) Only reads public tasks, frozen weights, and snapshots. Output includes input summary, leaderboard structure, format breakdown, fixed fact replacement text, pairwise comparison, original order replay, reverse order, and a complete count and stratified results from 20 fully randomized video orders. It directly reorders on decoded feature frames without generating new tasks or videos. Random seeds are fixed by video name. Changes in FFmpeg, Pillow, or Python version may affect results. The script verifies consistency between original predictions and archived versions.

Additional unmarked controls can be generated with `.venv/bin/python -m m2m synth --kinematic "$out/kinematic"` and `.venv/bin/python -m m2m audit "$out/kinematic/test"` for verification. Local development, ZIP differences, and new package changes depend on local files and are not included in generic reconciliation scripts. Leaderboard with local work can be verified using `.venv/bin/python -m m2m leaderboard`. The release script writes to `build/`; this run uses a separate directory copy, preserving the original package.

**Evaluation boundary.** The original shared link could not be directly parsed, and verification followed repository guidelines and existing protocols. No new human data was collected, no re-inference of public large models performed, and no development results were submitted to public leaderboard. Literature review scope see [Related Work](related-work.md) These scores are for staging decisions and do not replace external peer review or priority confirmation.
