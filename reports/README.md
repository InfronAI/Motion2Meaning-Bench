# Motion2Meaning v0.3 Experiment Report

See the [v0.5 review](review-v0.5.md), [matched-frame comparison](video.md), [canvas and placement controls](../docs/video.md), [new vocabulary](newwords.md), [new participants](holdout.md), [splice cues](screen.md), [digit simulation](number-design.md) and [reader order checks](reading-order.md). The tables below exclude these supplementary studies. No blind human readings or continuous recording pilot results are available.

[All scenarios](http://127.0.0.1:8765/#/board/all) · [Individual experiment](http://127.0.0.1:8765/#/runs) · [Development set summary](development.md) · [Ranking list JSON](leaderboard.json) · [Writing-specific tasks](writing.md) · [Replication experiment](../experiments/README.md)

This page records the Harbor results for v0.3. The v0.4 [independent evaluation](review-v0.4.md) and [not-ranked diagnosis](core/tables.md) use these original scores. See also [same-word new participants and conditional replication](transfer.md), which is used solely for comparing judgments under fixed vocabulary, different participants, and varying presentation conditions.

**All public tasks ran to completion.** The generative model processed 1,536 tasks, the supervised baseline processed 528 and the controls covered 25. The reference agent passed 720/720 independent Harbor tasks.

The 22 splits produced 56 valid scores across 48 leaderboards. Every job evaluated each task independently. The 72 handwriting test clips represent 36 distinct messages. See the [writing study](writing.md).

## Test split results

Each cell is the correct or valid count divided by the total number of samples in the category. **Pairwise full match** requires that all factual content in both A and B clips of the same pair is correct. **Target hit** only evaluates the specific field under examination, such as gesture direction. Invalid formats are scored as zero, with the denominator unchanged. Task name links to the local leaderboard; input column links to the original job snapshot. Development set results are available in [table](development.md) or [local development leaderboard](http://127.0.0.1:8765/#/board/all?split=dev).

| Test | Input | Both correct | Correct clips | Target hits | Valid format |
| --- | --- | ---: | ---: | ---: | ---: |
| [Words across three modalities](http://127.0.0.1:8765/#/board?suite=6ea70eda5ae5&track=all&metric=pair) | [Native](runs/qwen3vl-words-native-test.json) | 0/18 | 2/36 | 2/36 | 24/36 |
| [Words across three modalities](http://127.0.0.1:8765/#/board?suite=6ea70eda5ae5&track=all&metric=pair) | [Agent](runs/qwen3vl-words-board-test.json) | 3/18 | 9/36 | 9/36 | 9/36 |
| [Digits across three modalities](http://127.0.0.1:8765/#/board?suite=8a400dcfc41b&track=all&metric=pair) | [Native](runs/qwen3vl-digits-native-test.json) | 0/36 | 1/72 | 1/72 | 67/72 |
| [Digits across three modalities](http://127.0.0.1:8765/#/board?suite=8a400dcfc41b&track=all&metric=pair) | [Agent](runs/qwen3vl-digits-board-test.json) | 11/36 | 24/72 | 24/72 | 48/72 |
| [Mandarin lip reading](http://127.0.0.1:8765/#/board?suite=eaa23b00c21c&track=all&metric=pair) | [Native](runs/qwen3vl-lip-native-test.json) | 0/16 | 0/32 | 0/32 | 17/32 |
| [Mandarin lip reading](http://127.0.0.1:8765/#/board?suite=eaa23b00c21c&track=all&metric=pair) | [Agent](runs/qwen3vl-lip-board-test.json) | 0/16 | 0/32 | 0/32 | 0/32 |
| [Mandarin syllables](http://127.0.0.1:8765/#/board?suite=0542af7c3a69&track=all&metric=pair) | [Native](runs/qwen3vl-syllables-native-test.json) | 0/12 | 2/24 | 2/24 | 19/24 |
| [Mandarin syllables](http://127.0.0.1:8765/#/board?suite=0542af7c3a69&track=all&metric=pair) | [Agent](runs/qwen3vl-syllables-board-test.json) | 0/12 | 0/24 | 0/24 | 0/24 |
| [English commands](http://127.0.0.1:8765/#/board?suite=2c11f312dea0&track=all&metric=pair) | [Native](runs/qwen3vl-grid-native-test.json) | 0/12 | 0/24 | 3/24 | 15/24 |
| [English commands](http://127.0.0.1:8765/#/board?suite=2c11f312dea0&track=all&metric=pair) | [Agent](runs/qwen3vl-grid-board-test.json) | 0/12 | 0/24 | 2/24 | 6/24 |
| [Chinese National Sign Language](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair) | [Native](runs/qwen3vl-csl-native-test.json) | 0/30 | 0/60 | 0/60 | 30/60 |
| [Chinese National Sign Language](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-board-test.json) | 0/30 | 0/60 | 0/60 | 0/60 |
| [Chinese National Sign Language with sparse frames](http://127.0.0.1:8765/#/board?suite=64e382c8f485&track=all&metric=pair) | [Native](runs/qwen3vl-csl-sparse-native-test.json) | 0/72 | 0/144 | 0/144 | 132/144 |
| [Chinese National Sign Language with sparse frames](http://127.0.0.1:8765/#/board?suite=64e382c8f485&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-sparse-board-test.json) | 0/72 | 0/144 | 0/144 | 36/144 |
| [Taiwan Sign Language](http://127.0.0.1:8765/#/board?suite=39429355ed34&track=all&metric=pair) | [Native](runs/qwen3vl-sign-native-test.json) | 0/12 | 1/24 | 1/24 | 23/24 |
| [Taiwan Sign Language](http://127.0.0.1:8765/#/board?suite=39429355ed34&track=all&metric=pair) | [Agent](runs/qwen3vl-sign-board-test.json) | 0/12 | 0/24 | 0/24 | 18/24 |
| [Touchless gestures](http://127.0.0.1:8765/#/board?suite=b8c16ab28747&track=all&metric=pair) | [Native](runs/qwen3vl-gesture-native-test.json) | 1/18 | 5/36 | 10/36 | 31/36 |
| [Touchless gestures](http://127.0.0.1:8765/#/board?suite=b8c16ab28747&track=all&metric=pair) | [Agent](runs/qwen3vl-gesture-board-test.json) | 0/18 | 2/36 | 5/36 | 31/36 |

All generation experiments use the same [Qwen3-VL-2B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit/tree/9c4f5209e57b31f4b9dfba735de3fb983739c9cc) weights and MLX-VLM 0.8.5. The Native receives a silent MP4 clip, sampled at 8 frames per second with a maximum of 32 frames. The Agent receives a 4 × 4 puzzle of the video, and for the synthetic writing task, receives a trajectory map reconstructed from pixels. The prompts and visual inputs differ between the two conditions. Both independent writing tasks maintain the original 2 fps and trajectory map configuration, as shown in [separate table](writing.md#test).

## One meaning, three expressions

| Test | Method | Lip reading | Writing | Sign language | All three correct |
| --- | --- | ---: | ---: | ---: | ---: |
| Words across three modalities | [Native](runs/qwen3vl-words-native-test.json) | 1/12 | 1/12 | 0/12 | 0/12 |
| Words across three modalities | [Agent](runs/qwen3vl-words-board-test.json) | 0/12 | 9/12 | 0/12 | 0/12 |
| Digits across three modalities | [Native](runs/qwen3vl-digits-native-test.json) | 0/24 | 0/24 | 1/24 | 0/24 |
| Digits across three modalities | [Agent](runs/qwen3vl-digits-board-test.json) | 0/24 | 23/24 | 1/24 | 0/24 |

- In the original three-way word task, all 12 writing responses predicted “play”. Only [the actual “play” clip](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-2d46e190b273682a) matched. On 12 lip-reading tasks, 9 predictions were “hot” and only [the “hot” clip](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-4f02038fc243b57b) matched. All 12 sparse sign responses used strings where `facts` required an object.
- The three-way word agent transcribed all 12 written characters correctly in `text`. It earned 9 points because [hot](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-0e75daff9c2fd5f2), [throw](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-65b0214cbc19375b) and [donkey](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-d7d3542b5a761b38) had string-valued `facts`. All 12 lip-reading responses had the same schema error. All 12 sign responses used Markdown fences. Inspect raw outputs on the experiment page.
- The original clip experiment with three modalities correctly identified the Taiwan Sign Language [「four」](http://127.0.0.1:8765/#/runs/qwen3vl-digits-native-test/m2m-f3787c7aa6b4d86a). The reuse of multiple numbers from the same segment using individual digit materials cannot be considered as independently recorded, naturally consecutive number words.
- All 11 successful A/B pairs for the three-way digit agent came from writing. The trace plot produced only one error, reading [the digit 2](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-5aaa2b39bb42a89d) as 28. The [24 lip-reading montage outputs](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-0e5f5a1ee34b792b?filter=output-limit) were identical, repeating digits to the limit of 256 tokens without producing valid JSON. These failures cannot all be attributed to misreading the lips.

## Lip reading and transcription

| Test | Method | Exact transcripts | CER | Valid answers |
| --- | --- | ---: | ---: | ---: |
| Mandarin lip reading | [Native](runs/qwen3vl-lip-native-test.json) | 0/32 | 155.2% | 17/32 |
| Mandarin lip reading | [Agent](runs/qwen3vl-lip-board-test.json) | 0/32 | 100.0% | 0/32 |
| Mandarin syllables | [Native](runs/qwen3vl-syllables-native-test.json) | 2/24 | 91.7% | 19/24 |
| Mandarin syllables | [Agent](runs/qwen3vl-syllables-board-test.json) | 0/24 | 100.0% | 0/24 |
| English commands | [Native](runs/qwen3vl-grid-native-test.json) | 0/24 | 141.6% | 15/24 |
| English commands | [Agent](runs/qwen3vl-grid-board-test.json) | 0/24 | 115.2% | 6/24 |

CER computes the edit distance for entire character sequences. Excessive content may introduce insertion errors, potentially exceeding 100%. When the format is invalid, transcription is counted as complete deletion. For the 32 entries of the Mandarin short sentence Agent, all `facts` are strings, resulting in an effective count of 0. The numeric matches in the English command original clips are 3, but no single instance correctly answers all components—action, color, letter, and number. Format compliance, transcription, and factual understanding should be reviewed together.

All 19 valid responses to the original Mandarin syllable clips [predicted the same character, miao](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99). The only hits were the [first speaker](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-c4f486474ff6b8da) and [second speaker](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-0640f187f1a423b4) saying that syllable. The montage run produced 9 fenced responses and 15 invalid `facts` objects. [Two correct transcriptions of li](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-board-test/m2m-909d60db70af118b?filter=schema) count only toward the auxiliary text diagnostic.

## Sign language and camera angle

| Test | Method | Front | Left | Both views correct |
| --- | --- | ---: | ---: | ---: |
| Chinese National Sign Language | [Native](runs/qwen3vl-csl-native-test.json) | 0/30 | 0/30 | 0/30 |
| Chinese National Sign Language | [Agent](runs/qwen3vl-csl-board-test.json) | 0/30 | 0/30 | 0/30 |
| Chinese National Sign Language | [Pooled](runs/ridge-csl-pooled-test.json) | 8/30 | 5/30 | 3/30 |
| Chinese National Sign Language | [Temporal](runs/ridge-csl-temporal-test.json) | 11/30 | 8/30 | 5/30 |
| Chinese National Sign Language with sparse frames | [Native](runs/qwen3vl-csl-sparse-native-test.json) | 0/72 | 0/72 | 0/72 |
| Chinese National Sign Language with sparse frames | [Agent](runs/qwen3vl-csl-sparse-board-test.json) | 0/72 | 0/72 | 0/72 |
| Chinese National Sign Language with sparse frames | [Pooled](runs/ridge-csl-sparse-pooled-test.json) | 17/72 | 18/72 | 8/72 |
| Chinese National Sign Language with sparse frames | [Temporal](runs/ridge-csl-sparse-temporal-test.json) | 29/72 | 15/72 | 6/72 |

The Chinese National Sign Language submits the two camera views from the same individual separately. The two-view full match pairs are aligned by the same person and the same word, and the A/B metrics for comparing different words under the same person and same camera are evaluated independently. The frame-drawn version uses a different vocabulary set, and thus the difference cannot be directly attributed to frame rate.

Original model: 30 valid submissions out of 60 national hand gesture test items, 0 correct semantic matches. It renders [「Dongfang」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-native-test/m2m-3acecaa055c2a69a) and [stop](http://127.0.0.1:8765/#/runs/qwen3vl-csl-native-test/m2m-b3a10d9b4e2c00ba) All answered "A woman signing in a green background." Detected someone signing, but no words were identified.

On 16-frame montages of the same 60 clips, the model copied `text` into `facts` as a string every time. All 60 submissions were invalid. It predicted “ask for instructions” 26 times and “hello” 15 times, including [the sign for “borrow”](http://127.0.0.1:8765/#/runs/qwen3vl-csl-board-test/m2m-02bdfba35788527b) and [the sign for “an accident”](http://127.0.0.1:8765/#/runs/qwen3vl-csl-board-test/m2m-02d167a3f0a69308), respectively. Even an auxiliary comparison of raw text with the word and its accepted aliases found no matches. Official scoring still requires the correct schema.

For the additional 24 frame-based task items, out of 144 responses from Native, 132 had valid formats, yet the semantic matching remained at 0. In the normalized `facts`, [Question 21 only responded with "making gestures"](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-native-test/m2m-8ec49e8ed5033cca?filter=answer%2F%E5%81%9A%E6%89%8B%E5%8A%BF), including "today". Among the 72 pairs, 61 pairs had both responses valid, with 50 pairs providing different semantic interpretations, none of which matched the reference semantics.

On montages of these 144 clips, 108 responses used a string for `facts`. Of 36 valid responses, 17 predicted “ask for instructions” and 15 predicted “please”, including the clips for [basketball](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-board-test/m2m-211294afb479c811?filter=answer%2F%E8%AF%B7%E7%A4%BA) and [soccer](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-board-test/m2m-25c7a25beb6aa4cc?filter=answer%2F%E8%AF%B7), respectively. Only 4 pairs had two valid submissions.

Taiwan Sign Language [«hep»](http://127.0.0.1:8765/#/runs/qwen3vl-sign-native-test/m2m-27025b4ad6004ca3) One item, original video response: "shǐnǐ", normalized to "hè" per pre-defined Chinese translation. This task evaluates the meaning of isolated Chinese lexemes. Limited coverage of Chinese synonyms; performance does not reflect continuous sign language translation ability.

## Learn fixed categories using the development split

Same linear classifier using per-video aggregated features, and representations with added two- and four-segment temporal features. Each scene trained on its own development set labels, evaluated with a different signer at test time. Class set known, supervision performance ranked independently. A/B same-answer column: log of pairs with identical target values divided by log of pairs that are comparable.

| Test | Features | Correct clips | Target hits | Both correct | Both views correct | A/B Identical answers |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Mandarin syllables | [Pooled](runs/ridge-syllables-pooled-test.json) | 1/24 | 1/24 | 0/12 | — | 3/12 |
| Mandarin syllables | [Temporal](runs/ridge-syllables-temporal-test.json) | 2/24 | 2/24 | 0/12 | — | 3/12 |
| Chinese National Sign Language | [Pooled](runs/ridge-csl-pooled-test.json) | 13/60 | 13/60 | 2/30 | 3/30 | 11/30 |
| Chinese National Sign Language | [Temporal](runs/ridge-csl-temporal-test.json) | 19/60 | 19/60 | 1/30 | 5/30 | 7/30 |
| Chinese National Sign Language with sparse frames | [Pooled](runs/ridge-csl-sparse-pooled-test.json) | 35/144 | 35/144 | 5/72 | 8/72 | 8/72 |
| Chinese National Sign Language with sparse frames | [Temporal](runs/ridge-csl-sparse-temporal-test.json) | 44/144 | 44/144 | 6/72 | 6/72 | 6/72 |
| Touchless gestures | [Pooled](runs/ridge-gesture-pooled-test.json) | 8/36 | 15/36 | 0/18 | — | 13/18 |
| Touchless gestures | [Temporal](runs/ridge-gesture-temporal-test.json) | 12/36 | 24/36 | 1/18 | — | 2/18 |

For original Chinese National Sign Language clips, individual hits rose from 13/60 to 19/60 and two-view hits from 3/30 to 5/30, while paired hits fell from 2/30 to 1/30. The temporal model solved only [the left view of signer 01 signing “east” and “middle”](http://127.0.0.1:8765/#/runs/ridge-csl-temporal-test/m2m-df12015e2514efb5?filter=pair%2Fboth). In the front view it [misread “middle” as “Common Era”](http://127.0.0.1:8765/#/runs/ridge-csl-temporal-test/m2m-d9c402be43cc4f05). [Compare the two feature sets side by side](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3). Higher individual accuracy need not mean better discrimination within pairs.

The pooled model recognized 35/144 sparse sign clips. It recognized [sleep](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-pooled-test/m2m-128f6942c9e70066?scope=by_target%2F%E7%9D%A1%E8%A7%89) in all 6 clips across three signers and two cameras, but [get up](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-pooled-test/m2m-f963fbd6494dc1bf?scope=by_target%2F%E8%B5%B7%E5%BA%8A) only in the left view of signer 03. Both sides were correct in just 1/6 cases.

Per-segment model achieves 44/144 correct in frame-level sign reading, pair accuracy rises from 5/72 to 6/72, but dual-view pair accuracy drops from 8/72 to 6/72. Across same video, front camera has 16 items switching from wrong to correct, 4 from correct to wrong; left camera has 9 and 12 respectively. Example: [「Beijing」's 6 entries](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-temporal-test/m2m-59bcaca39923fcec?scope=by_target%2F%E5%8C%97%E4%BA%AC) All three questions correct in front view, one correct on left side. Gain from adding temporal features varies with shooting angle.

Direction accuracy per segment increases from 15 to 24 questions. Overall correct questions rise from 8 to 12, with 12 questions having correct direction but wrong action category. Despite improved direction detection, few opposite action pairs are correctly identified.

## Two additional checks

### Will the format example change the gesture direction?

[Gesture Puzzle Test](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test/m2m-8e494d7772fb23e4?filter=pattern%2Fsame) 31 out of 36 submissions have valid formats, all oriented to the right. Among 14 pairs out of 18 where direction can be compared, 14 pairs provided the same response. The original task used "right" as an example format.

After reviewing the experiment, replace the two "right" instances in the format example with "left" in the 12 development questions.[Original assignment](runs/qwen3vl-gesture-board-dev.json) vs [baseline task](runs/qwen3vl-gesture-example-left-dev.json) 12 puzzle pieces match exactly. 8 textual descriptions altered, 12 normalized facts unchanged, all directions 'right'. No correction applied to fixed responses. Single post-hoc inspection insufficient to identify cause. Contradiction not ranked, see [per-question alignment](gesture-example.json) and [replay instruction](../experiments/README.md#example-format-control).

### What if the video is shorter?

| Test | Class | Uniform guess | Duration only | Duration ties |
| --- | ---: | ---: | ---: | ---: |
| Mandarin syllables | 12 | 8.3% | 6.2% | 4/24 |
| Chinese National Sign Language | 10 | 10.0% | 17.8% | 33/60 |
| Chinese National Sign Language with sparse frames | 24 | 4.2% | 7.7% | 141/144 |
| Touchless gestures | 12 | 8.3% | 13.0% | 12/36 |

Find development item with closest duration in shared vocabulary task; when multiple categories tie, select uniformly; compute expected perfect accuracy on test items. Uniform guessing selects uniformly across all categories. This audit uses only labels and duration, not model inference. Original sign duration outperforms uniform guessing. Duration provides signal, but does not imply a model actually relies on duration. See [Method and Limitations](../docs/protocol.md#video-duration-alignment).

## Review and Scope

- Three-way word recognition Agent's first development assignment: old tool required "synthesis" in prompt, 4 handwriting tasks failed before model call. After fixing recognition criteria, reran full development set from scratch. Only included successful, repaired runs. Task, input, and scoring rules unchanged; initial failed runs not ranked.
- [720 Task List](inventory.json) and [Clip Audit](audit) cover 104,071 frames, 144 synthesized handwriting samples. Twenty-two subsets simulate fixed response of "A", with each subset achieving a 50% hit rate on individual tasks, and zero matched pair hits. The [Early Control](controls.json) also includes 300 simulated collection plans and handwriting job assignments, `dev-oracle.json` and `test-oracle.json` covering only standard handwriting. The verification basis for all scenarios is detailed in [Job Snapshot](runs).
- Scoring derived from Harbor 0.28.0 validator and recomputed from original answers. Oracle submits reference answer directly, verifying only the wrapper. Model input images per [SHA-256](inputs) Save. Verified 528 distinct source files, and reconstructed all 720 requested frames, each matching the runtime summary. All 8 supervision models retrained on corresponding development splits produced identical parameter files; independent container recompute of 528 predictions and features also matched exactly.
- All models run on-device. Tasks overlap in time, and generate requests are queued at the local service. Reported execution time includes waiting, in-container processing, and transmission. No paid inference API is used; device and power costs are not accounted for.
- Public vocabulary lists, multi-camera setups, synthesized trajectories, and repeated segments all affect the results. The model may have been exposed to public materials without verification of training set overlap. The results only describe the publicly available small sample version, and no overall score is computed across different scenarios.

```bash
mkdir -p build
.venv/bin/python -m m2m leaderboard --published > build/recomputed.json
.venv/bin/python -m m2m tables > build/test-tables.md
.venv/bin/python -m m2m tables --split dev > build/dev-tables.md
.venv/bin/python -m m2m gesture-contrast > build/gesture-example.json
.venv/bin/python scripts/verify_media.py
.venv/bin/python scripts/replay_media.py --published
.venv/bin/python experiments/ridge.py verify
```
