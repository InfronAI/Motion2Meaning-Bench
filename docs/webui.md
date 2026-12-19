# Motion2Meaning WebUI

Use the WebUI on the evaluation machine to inspect clips, questions, reference answers and model submissions. Keep the interface, experiment directories, answers and task index inaccessible to the agent under evaluation.

## Frame-by-frame alignment and novel character verification

Open the [matched-frame comparison](http://127.0.0.1:8765/#/data/matched) or `matched.html`. Choose a split, task, modality and model, then switch inputs. Drag through the 16 verified RGB frames in forward or shuffled order to compare sample positions with source frame numbers. White inputs retain the original dimensions. Only the split affects the headline metric. Filters update individual hits, complete pairs and first divergences. Select synthetic pen digits to inspect the shared canvas, solid rectangle and white controls. Expand a record for branch scores, input digests and any supplied prefix. See [scoring and reproduction](video.md).

Open the [new vocabulary study](http://127.0.0.1:8765/#/data/newwords) or `newwords.html`. Select a held-out participant and character to play both conditions together. With equal-size mixing, inspect each training assignment. The page separates class scores, mean hits across folds, matched-frame retraining, test-time shuffling and the two annotation policies. In the [replication](../reports/holdout.md), fix the training group and select shared characters and new participants. The table retains all candidates. Select a shared character to see its contribution to success on all four inputs. See [sources and design](newwords.md).

```bash
.venv/bin/python -m m2m offline build/matched.html --family tasks-words --family tasks-digits --open-matched
.venv/bin/python -m m2m offline build/newwords.html --family tasks-words --open-newwords
```

Local viewing and frame page construction require FFmpeg. On first open, rebuild public input and verify records; subsequent opens check cached results. Generated HTML includes required media and can be opened in browser offline. These entry requirements correspond to two full splits of the public tasks, without reading on-site collection directories. Data collection, acceptance, blind reading, and dispute reconciliation use [dedicated private pages](field.md).

## Triplet diagnosis

From [Data Overview](http://127.0.0.1:8765/#/data) open [Three-Modal Diagnosis Experiment](http://127.0.0.1:8765/#/data/probes), or directly open v0.4 of `core.html`. This page only reads public word recognition and number reporting, with green rows indicating each model's tool diagram constraints. Comparing white diagrams can verify fixed outputs. Expanding the one-vs-one option allows viewing results after reordering the exchange options. After selecting a task, you can switch to other expressions of the same message, or to the other side of the same expression, and compare against the original clip and tool diagram to preview repeated intermediate frames, out-of-order sequences, and white diagrams. The table retains the original text per task. Here, answers are displayed and are not used for blind reading.

```bash
.venv/bin/python -m m2m offline build/core.html --family tasks-words --family tasks-digits --open-probes
```

Cluster intervals with paired accuracy, identify cross-pair dependencies from repeated segments, and list six full-correct and full-reordering diagnostics on the three core tasks. The baseline is marked for a single qualified system. Interpretations and limitations see [Protocol](protocol.md#cross-correctness).

## Same word, different person

From data overview enter [Same Word, Different Speaker](http://127.0.0.1:8765/#/data/transfer) or open `transfer.html`. The same speakers and geometric transformations respond to A and B, with three-way hit counts shown below each word. Toggle "same speaker, changed condition" to select the original and new clips of the same word in "Frame-by-Frame Comparison", observing normal speech vs. whisper, uniform vs. variable speed, front vs. side view. The method table recalculates based on current samples and candidates. Joint counts and actual participant numbers see [Experiment Instructions](transfer.md) Shown only when publicly available development split, test split, and release snapshot are opened simultaneously; private collection pages will not load it.

```bash
.venv/bin/python -m m2m offline build/transfer.html --family tasks-words --open-transfer
```

## Start

Run from the project root directory. Requires Python 3.12 and dependencies from [main instructions](../README.md). Open the browser to [127.0.0.1:8765](http://127.0.0.1:8765/).

```bash
uv sync --locked --python 3.12
.venv/bin/python -m m2m web
```

Server listens only to localhost by default, reading the 11 public task sets, `jobs/`, and `reports/runs/`. No dependency on Node, external fonts, or CDN. Browsing released versions does not require Docker or model services. Use a browser with H.264 support. Press Ctrl+C to exit, or add `--port 8766` to specify another port. Local links in the text are based on the default port and the currently released tasks.

| entry | What can be done |
| --- | --- |
| [Evaluation scenario](http://127.0.0.1:8765/#/scenes) | Try a different word or number, lip, pen, sign. Browse videos by modality, answer one question. |
| [Task browsing](http://127.0.0.1:8765/#/tasks) | Search messages, short codes, facts, or video summaries; select scene and episode; watch frame by frame; verify question, source, Harbor config, and past submissions. |
| [Experiment log](http://127.0.0.1:8765/#/runs) | Review parallel timelines, model inputs, raw outputs, field differences, triple and dual-view combinations to isolate individual items. |
| [Ranking](http://127.0.0.1:8765/#/board/all) | View across scenarios, click task set to view rankings, switch metrics, expand groups, compare experiments, export CSV. |
| [Data Overview](http://127.0.0.1:8765/#/data) | Distinguish real recordings, frame-extracted, spliced, and synthesized content; verify split assignments, frame counts, reference types, and alternate sampling progress. |

## From video start

- **How to express the same word?** Open [Three-Modal Recognition](http://127.0.0.1:8765/#/scenes?demo=m2m-98e0a3a1fd1477be), and click play to view the three expressions of "ge". Switch to three-modal number reporting, select a two- or three-digit number, and observe the reordering. You can hide the stroke overlay to view the original frame as received by Native. Click the title of any video to enter a single task.
- **Did the hand gestures change, or was the camera position different?** Open the "synchronized comparison" of [Chinese National Sign Language «jì»](http://127.0.0.1:8765/#/tasks/m2m-f6cd1575e8610db6). First examine A/B, then switch to "dual view," and finally to "different signers." In the dual view, the signer and vocabulary remain constant, enabling cross-participant comparison with fixed camera position and vocabulary. You may also view [ordered images «jīntiān»](http://127.0.0.1:8765/#/tasks/m2m-8ec49e8ed5033cca) or [Taiwan Sign Language «chīfàn»](http://127.0.0.1:8765/#/tasks/m2m-99b04403a1c01f58).
- **Can you tell the difference?** Select [Pinyin Lip-Reading Task](http://127.0.0.1:8765/#/tasks/m2m-95a307d1b173c3d6) to distinguish between "Li" and "Liu," comparing recordings from the two speakers. Alternatively, directly open [Hidden Answer Gestural Task](http://127.0.0.1:8765/#/tasks/m2m-415a27f5950a0bcd?blind=1) to determine the direction. Answer from the observer's perspective.
- **Try a Sample**   Click "Try a Question" in the top-right corner of the evaluation scene. A random public A/B pair is selected locally; one video is played, you answer, and the result is revealed with task access. Scene can be restricted. Count retained until window is closed. Practice prompts and difficulty differ from official questions; results do not enter Harbor or leaderboard.

![Three modalities and scene navigation](screens/scenes.png)

*Scene entry screenshot was taken during job execution. The number of experiments completed in each scene is based on the [archival report](../reports/README.md).)*

![Task browser and source information](screens/tasks.png)

## From leaderboard to individual videos

In [all scenarios](http://127.0.0.1:8765/#/board/all?split=test&metric=accuracy), select "Single Task Accuracy" or "Pairwise Accuracy". Click the result to enter the corresponding experiment, and click the task set to view the independent leaderboard for that subset. When changed to "Three-Modalities Accuracy", only the three-modalities scenarios are retained; when changed to "Dual-View Accuracy", only the two sets of Chinese National Sign Language are retained. Development and testing are separated; running entries display only progress. Export includes each individual experiment, with rankings calculated separately by subset and track.

1. View the supervised results for Native, Agent, and development sets in the [National Chinese Sign Language Test Set](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair). Open the group dropdown menu, select camera angle and signer, then click on a color block to view samples from that group. For the dual-view correct requirement, both camera views must be correct simultaneously, and cannot be split by camera. For example, in [dual-view results by signer](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=two_view&breakdown=by_signer), the overall model achieves correct responses for 2 out of 10 words for signer 03 across both camera views. Clicking 20% filters out the 20 submissions from this signer's [20 submissions](http://127.0.0.1:8765/#/runs/ridge-csl-pooled-test/m2m-9721e7d82caab5fc?scope=by_signer%2F03).
2. In the [Three-Modalities Number Reporting Experiment](http://127.0.0.1:8765/#/runs/qwen3vl-digits-native-test), conduct joint recording, select one number, and proceed to submit individual video and model outputs. After responding in the three modalities, align the responses according to the corresponding messages.
3. Review the "Field and Format Diagnosis" of [Hand Gesture Original Clip Experiment](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-native-test) and [16 Frame Puzzle Experiment](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test). Filter for cases with directional errors and action errors, then examine the actual images and submitted results. List format errors separately to prevent misinterpreting JSON structure issues as specific action recognition errors.

[Cross-scenario Benchmark](http://127.0.0.1:8765/#/board/all?split=test&metric=accuracy) supports switching by metric. When focusing only on sign language, switch to [Dual Viewpoint Accuracy](http://127.0.0.1:8765/#/board/all?split=test&metric=two_view). After clicking the score, expand the "Dual Viewpoint Joint Review" to view, line by line, the positive and left-side results for the same person signing the same word.

## Recheck a mistake in the leaderboard

1. Open [Standard Writing Test Set](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=all&metric=pair). In the Agent track, `qwen3vl-examples-test` achieves 100% transcription accuracy for individual clips and 7/18 accuracy for paired clips.
2. Click the time color block in "Change Type Decomposition". The list of individual tasks displays only this set of [6 experiments](http://127.0.0.1:8765/#/runs/qwen3vl-examples-test/m2m-39ecdeff88dc3e3a?scope=by_dimension%2Ftime). You can further filter by "Factual Errors".
3. Expand the "Field and Format Diagnosis". For example, click [8 entries with incorrect location](http://127.0.0.1:8765/#/runs/qwen3vl-examples-test/m2m-53ea70cb8b617b4a?filter=field%2F%E5%9C%B0%E7%82%B9%2Fextra) to identify which field has duplicate reports and which value is incorrect. The diagnosis applies to all numeric entries in this assignment; after clicking, previous sample grouping restrictions will be cleared. Only entries with valid formats that retain the submitted tasks will be included in field statistics. A single task may contain multiple errors.
4. Open "Original Submission" and "Model Prompt". If the image and prompt of this request match the recorded SHA-256, the interface displays the corresponding content. When no matching files are available, only verifiable information is shown. Execution time and token count are near "Runtime and Consumption".
5. Click "Review Task", select "Synchronized Comparison" at "Minimum Difference Pairs". Switch to "Same Topic, Different Versions" to compare standard and time-aligned rendering. Return to "Same Topic Experiment" to view another Agent's response to the video. Copying the link preserves the task or current experiment and filtering conditions.

In the "Ranking" section, click "Comparison Experiment". Select the left and right runs, filter samples that are correct on one side only, then click Reference Message to view the original submissions and normalized fields side by side. Switch between A side and B side to check if errors change with key facts. Copy the comparison link preserves the left-right experiments, filters, and current sample. For example [compare T04-B](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=agent&left=qwen3vl-examples-test&right=qwen3vl-matched-examples-test&filter=left&task=m2m-17974714bc451e18).

If service records output budget, it is possible to filter [three-modal output reporting at the upper limit](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-0e5f5a1ee34b792b?filter=output-limit). The condition is that the recorded number of output tokens exactly matches the configured upper limit. Scoring remains independent of the submitted content. Reaching this value does not necessarily indicate that the answer is incomplete.

### Word-level check of sign and lip reading results

In the full-model experiments for nine new tasks, conduct "retrospective by reference meaning". The title adapts to "retrospective by reference direction", "retrospective by reference number", etc. Each row groups different people, camera views, or expression styles under the same reference value, showing four outcomes: target field match, incorrect answers, missed fills, and invalid format. List up to three normalized values for common incorrect responses. Click the reference value to view all related trials; click a number to see only its results.

Answers can also be reverse-checked. For example, using [Pilot Experiment on Mandarin Lip-Reading Phoneme Recognition](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test). Clicking "Miao" at the top of the table reveals [All 19 Responses Marking 'Miao'](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99), including two instances of correct matches. Clicking on "Miao" as a common incorrect response under the "Men" row will simultaneously restrict both reference and response data, retaining only records where [two speakers said 'Men' but were misrecognized as 'Miao'](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-d00bb5ddb3a1f1f1?filter=answer%2F%E5%A6%99&scope=by_target%2F%E9%97%A8). Up to five responses are displayed above; others can be selected in the "Experiment Filtering" section. Format errors and missing entries will not be counted as responses.

For example, [two incorrect responses for "ge"](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-98e0a3a1fd1477be?filter=field%2F%E8%AF%8D%E4%B9%89%2Fwrong&scope=by_target%2F%E9%B9%85) includes only submissions that are format-valid but semantically erroneous. Switching to the paired "lu" removes the filter incompatible with the other word. A match in the target field does not guarantee the correctness of all factual details.

### Trace cases with identical answers across two trials

[Operation gesture test record](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test) Expand "A/B Answer Analysis". Click [Same Answer](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test/m2m-8e494d7772fb23e4?filter=pattern%2Fsame) Will filter out both responses for each pair. Click "View B Submission" to navigate to the next question. The "same answer" filter will be retained. Target value match means the values of the examined fields are identical in both submissions. Action name, description, and overall result may still differ.

In the [Operation Gesture Development Set](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-dev), expand "Format Example Comparison". The two columns for the same task use example instances labeled "Right" and "Left", respectively. The table can only be viewed after both models pass input validation. Clicking either direction allows viewing the corresponding puzzle, prompt, and submission. Modifications to the examples are solely for comparison purposes.

The leaderboard and individual task timeline screenshots for standard handwriting are retained in [Handwriting Specialization](../reports/writing.md#writing-leaderboard-and-individual-question-review).

For example, [two submissions of the sign language word "middle"](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3). The classifier only aggregates the entire action segment and classifies it as "active." After segmenting and analyzing by time intervals, it is identified as "middle." Switching to the A side to observe "east" allows verification whether this pair of signs is correctly recognized together.

![Compare responses field by field](screens/compare.png)

## Understand player

- Writing trajectories in a question are extracted from MP4 pixels. Switching to "original video" shows frames without accumulated pen traces. Lip, sign, and gesture videos play only their own footage. Hand gesture frame display duration is set to 0.4 seconds per frame.
- "Per second" uses the longest video as a clock; after a short clip finishes, the last frame is retained. Advancement proceeds at the highest frame rate, so videos at 25 fps and 50 fps align every two steps. Clips with different frame counts may have equal durations, for example, [this pair](http://127.0.0.1:8765/#/tasks/m2m-85ded629d9395708) both lasting 3.84 seconds.
- "Progress-based" plays each clip at the same time proportion, advancing frame by frame according to the clip with the highest frame count. It facilitates comparison of gestures, lip-reading, and inkless writing of varying durations, without guaranteeing that semantic events occur simultaneously. Frame numbers for each modality are calculated based on the original clip. Browsers may have minor decoding errors, and after pausing, all clips will be synchronized to a common position.
- Local real-world video imports without frame data can be played by second. Frame numbers for variable-frame-rate material are approximated by average frame rate.
- Single-frame playback supports space to pause/resume, left/right arrow to navigate frame by frame, 0.25× to 4× speed adjustment. Press `/` for directory search, Esc to close popup. On mobile, use "Directory" to expand sidebar. Eye button only hides current task's reference info and is not a confidentiality mechanism.
- Copying a [task link](http://127.0.0.1:8765/#/tasks/m2m-3422d47c54a19202?blind=1) in blind mode preserves `blind=1` and opens the original clip first. Recipients need the same data and a running local server.

![Synchronized playback](screens/sync.png)

## Real-time data, snapshots, export

Updates locally every 8 seconds when page is visible. Run status inferred from Harbor task lock, experiment results, submission, and validation files. Parallel timelines ordered by actual end times of completed experiments, with horizontal overlaps indicating concurrency. Progress bar ordered by question; clickable individually. Gaps between phases include waiting or environment cleanup not individually timed. Manual refresh reloads task index and summary. Interrupted jobs without end times may still show as running; check local Harbor logs.

```bash
# Only view specified episodes and local assignments, can also reinput --suite
.venv/bin/python -m m2m web --suite tasks/test --jobs jobs --no-snapshots

# Export completed public quiz bank assignment
.venv/bin/python -m m2m archive my-test-job --output build/review

# Recompute using published snapshots, excluding experiments added locally
mkdir -p build
.venv/bin/python -m m2m leaderboard --published > build/leaderboard.json

# Export the measured tables for nine new scenarios as Markdown
.venv/bin/python -m m2m tables > build/test-tables.md
.venv/bin/python -m m2m tables --split dev > build/dev-tables.md

# Generate a single-file version with 720 public questions and archived experiments, additional cross-speaker studies handled separately --open-transfer
.venv/bin/python -m m2m offline build/Motion2Meaning.html

# Three expressions with only 16 words, total 48 items
.venv/bin/python -m m2m offline build/three-ways.html --family tasks-words

# Only Mandarin short sentences and Taiwan Sign Language, 80 items
.venv/bin/python -m m2m offline build/lip-and-tsl.html --family tasks-lip --family tasks-sign

# Only Chinese National Sign Language original videos, frame extraction, and touchless gestures, totaling 320 items
.venv/bin/python -m m2m offline build/sign-and-gesture.html --family tasks-csl --family tasks-csl-sparse --family tasks-gesture
```

When large files are difficult to transmit, they can be retransmitted via `--family`. Task set names are listed in [Task List](../README.md#task-inventory). Each task set retains two complete subsets: dev and test, along with archived experiments; repeated specifications are bundled only once. Versions exported by scenario do not include the long-sentence data collection plan.

Export JSON for manual verification with current experiment details. Export CSV with current leaderboard version, splits, tracks, and ranking metrics (scores 0 to 1, CER may exceed 1); leave cost field blank if not reported. Command-line `archive` generates reproducible archive, defaulting to `reports/runs/`. Local job with same name takes precedence to avoid duplicate counting of snapshots. Recommend using a new name for your own replication experiments.

Open the offline HTML by double-clicking it. It does not refresh or read local `jobs/`, recording folders or unarchived experiments. Review answers in public snapshots before distribution. For local progress checks, use `--plan` and `--recordings` as described in the [collection guide](collection.md). Loading packaged human recordings via `--suite` exposes those videos and answers in the interface.

### Optional offline browser acceptance

[Original Page Test](../tests/browser.cjs) and [New Experiment Page Test](../tests/labs.cjs) use the local Chrome browser to open seven actual delivered HTML files. The test pages disable network access, and individually verify playback, side-by-side popups, filtering, frame extraction, training assignment, cross-page links, and narrow-screen functionality. [Data Collection Page Test](../tests/field.cjs) uses only a temporary directory and a simulated camera, requiring no human data. First, generate files according to the [Release Notes](../README.md#reproduce-the-reports). The Node.js dependencies and Python runtime environment used for acceptance testing are independent of each other; regular browsing does not require installation.

```bash
npm install --prefix build/browser-tools --no-save playwright@1.62.1
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/browser.cjs build/v0.5
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/labs.cjs build/v0.5
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/field.cjs
```

After local service startup, the same script can verify two new pages. Replace the last parameter of `tests/labs.cjs` with `http://127.0.0.1:8765`. The local frame page first checks 36 archived files' merged summaries, then recalculates scores based on call records. RGB decoding and verification of 16 frames occurs only when samples are opened. Before release, `scripts/verify_video.py` still reconstructs all inputs segment by segment and compares page records one by one.

## Time-only reference

[Data Overview](http://127.0.0.1:8765/#/data) shows a comparison of duration for four groups of cross-person identification tasks. In the development set clips, multiple answers may have durations equally close to a particular test clip's duration, with the table listing the number of such tied test questions. The expected value based solely on the duration column, using equal probability for tied answers, is used for data auditing alongside uniform guessing and does not participate in model ranking. The algorithm is described in [Evaluation Protocol](protocol.md#video-duration-alignment).

## Ranking audit

Ranking includes only experiments with the same task version, complete episodes, single sampling, no retries, independent validation, and calculable results from retained submissions. Native verifies each question's original video request and video summary. Development split supervises training set, algorithm, and classifier fingerprints plus input information. Control group, currently running tasks, partial runs, and anomalies are annotated with reasons. Invalid response formats score zero and are included in total assignment denominator. Summary mismatches, cross-episode runs, or duplicate experiments trigger top-level warnings and are skipped.

"Contrast experiment" is aligned by message, modality, round, and A/B side. Cross-version comparison is allowed only for synthetic task sets with identical reference texts and facts. Cross-track comparison permits diagnosis, but rankings are independent. See [Evaluation Protocol](protocol.md) and [Actual Run Report](../reports/README.md).
