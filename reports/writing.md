# Synthetic handwriting experiment

Retain v0.2's two synthetic renderings and original baseline. v0.3 uses the same task suite with 12 model jobs. Lip reading, sign language, touchless gestures, and three-way experiments see [Updated Summary Report](README.md).

Writing experiment compares three configurations on a local model. Two synthetic renderings each have a development set of 12 items and a test set of 36 items, totaling 12 model jobs and 288 independent inferences. Each item is executed and validated once. Both versions use the same 48 Chinese messages, reported by split and track separately, without combining into a larger sample.

**On the standard handwriting test set, direct reading of the original clips failed all pairs. After frame-by-frame reconstruction, the general prompt passed 3 pairs, while the prompt with 8 examples passed 7 pairs. The latter configuration achieved fully correct transcription, but only 18/36 messages were factually accurate. These results describe performance on publicly available synthetic data.**

- The model uses [mlx-community/Qwen3-VL-2B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit/tree/9c4f5209e57b31f4b9dfba735de3fb983739c9cc), running on a local Apple Silicon device, with mlx-vlm 0.8.5, temperature set to 0, and a maximum of 256 output tokens.
- Harbor 0.28.0 uses an isolated validation environment. The model receives either a raw clip or a PNG frame extracted from the video frame by frame, without access to the corresponding pair. 96 raw clip requests and 192 trajectory requests can match media summaries. Both trajectory configurations produce identical PNG bytes from the same video, despite differing prompts.
- The original clips are sampled at 2 frames per second, up to a maximum of 32 frames, within the model. The tool processes all 30 fps frames of the synthesized video and utilizes clear stroke markers. The input and analysis budgets differ between the two tracks. The prompts for eight example clips also altered the task phrasing.
- No paid inference service was invoked. The model cost field is `null`, and hardware overhead has not been accounted for. At most two tasks can be processed concurrently per job, with overlapping runtime across different jobs. The model service processes tasks sequentially, and the time includes waiting periods. Specific stages can be viewed on the experiment page.

[Standard Edition Test Rank](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=all&metric=pair) · [Temporal Test Ranking](http://127.0.0.1:8765/#/board?suite=cabf912f2cc2&track=all&metric=pair) · [Scene-agnostic machine-readable output](leaderboard.json) · [Replication method](../experiments/README.md) · [Evaluation Protocol](../docs/protocol.md)

## Test

36 independent videos per row, 18 A/B pairs. Primary metric is pair accuracy. Per-question reward evaluates only format and facts. Transcription accuracy requires valid format. Character Error Rate (CER) uses total edit distance divided by total reference characters; may exceed 100%.

| version | Tracks and Inputs | Both correct | Correct clips | Valid format | field change hit | Fact F1 | Exact transcripts | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| standard | [native original](runs/qwen3vl-native-test.json) | 0/18 | 0/36 | 11/36 | 0/36 | 0% | 0/36 | 201.1% |
| standard | [Agent Trajectory Map and General Prompt](runs/qwen3vl-trace-test.json) | 3/18 | 7/36 | 18/36 | 15/36 | 50.3% | 18/36 | 64.0% |
| standard | [Agent trajectory map with 8 examples](runs/qwen3vl-examples-test.json) | **7/18** | 18/36 | 36/36 | 28/36 | 73.2% | 36/36 | 0% |
| duration-matched | [native original](runs/qwen3vl-matched-native-test.json) | 0/18 | 0/36 | 14/36 | 3/36 | 0% | 0/36 | 207.2% |
| duration-matched | [Agent Trajectory Map and General Prompt](runs/qwen3vl-matched-trace-test.json) | 2/18 | 6/36 | 15/36 | 13/36 | 43.9% | 15/36 | 71.6% |
| duration-matched | [Agent trajectory map with 8 examples](runs/qwen3vl-matched-examples-test.json) | **6/18** | 15/36 | 34/36 | 28/36 | 72.4% | 34/36 | 11.4% |

Field change hit is diagnosed individually. For negative questions, the "negation" field in the affirmative statement may be omitted. A hit for this change is achieved as long as the "matter" is submitted and correctly expresses either affirmation or negation, even if the value of "matter" is incorrect, and no matching fact key-value pair exists. Thus, a native version with 3 field change hits and factual F1 score of zero can coexist.

### From transcription to fact

**Format issue.** The standard version of the general trajectory prompt has 36 original `text` entries matching the reference, of which 17 use fact keys undefined in the prompt and 1 has a repeated key. All formal transcriptions are fully deleted, resulting in 18/36 correct formal transcriptions. Original transcription diagnosis does not rewrite responses or provide rewards.

**Quantity and unit.** Both runs transcribed [the reservation for three tickets](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=agent&left=qwen3vl-trace-test&right=qwen3vl-examples-test&task=m2m-b7d5a8f745e7e952) identically. The generic prompt included the unit twice, once in the quantity and again as a separate field. The example prompt separated the numeral 3 from its unit. On standard traces, both prompts solved 2 pairs, only the generic prompt solved 1, only the example prompt solved 5 and neither solved 10.

**Extra facts.** [Compare the two renderings](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=agent&left=qwen3vl-examples-test&right=qwen3vl-matched-examples-test&filter=left&task=m2m-17974714bc451e18). With 8 examples, only T04 changed pair outcomes among the 18 pairs. Both transcriptions specified a Sunday morning pickup at ten. The duration-matched version added an unstated original time of 09:00 and a station location. Changes to position and slant prevent attribution to duration alone.

### Number of passed pairs by change type

Each category has a denominator of 3 pairs, accounting for approximately 33.3 percent. Both Native trials have zero perfect pair matches across the six categories. The following table lists only the tool-assisted configurations.

| Versions and Prompts | Quantity | Time | Direction | Negation | correction | Place |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard · General | 2 | 0 | 0 | 0 | 0 | 1 |
| Standard · 8 example sequences | 2 | 2 | 1 | 1 | 0 | 1 |
| Duration-matched · General-purpose | 2 | 0 | 0 | 0 | 0 | 0 |
| Duration-matched · 8 examples | 2 | 1 | 1 | 1 | 0 | 1 |

## Development

For debugging, provide separately the number of perfectly matched pairs, single-item perfect matches, and validly formatted entries. Denominators are 6, 12, and 12 respectively.

| Configuration | standard | duration-matched |
| --- | --- | --- |
| Native clip | [0、0、2](runs/qwen3vl-native-dev.json) | [0、0、3](runs/qwen3vl-matched-native-dev.json) |
| Agent trajectory map and general prompts | [0、0、4](runs/qwen3vl-trace-dev.json) | [0、0、5](runs/qwen3vl-matched-trace-dev.json) |
| Agent trajectory and 8 example cases | [3、7、12](runs/qwen3vl-examples-dev.json) | [3、7、12](runs/qwen3vl-matched-examples-dev.json) |

## Packaging and media review

The Harbor reference agent passed 96/96 independent checks across [standard development](dev-oracle.json), [standard test](test-oracle.json), [duration-matched development](runs/matched-dev-oracle.json) and [duration-matched test](runs/matched-test-oracle.json). It reads the answers, so its scores cannot measure model performance. [Other controls](controls.json) used one task each to check zero credit for an empty response and the single-request pipeline with a mock endpoint. Always submitting side A on 300 planned records gave 150/300 individual, 0/150 paired and 50/100 three-way hits without video inference.

| [frame-level audit](audit) | frame count | pen frame | stroke | different intra-session durations | pen error |
| --- | ---: | ---: | ---: | ---: | ---: |
| development split | 6,751 | 4,044 | 479 | 5/6 | 0 |
| standard test | 23,307 | 13,991 | 1,705 | 16/18 | 0 |
| development split | 7,080 | 4,252 | 479 | 0/6 | 0 |
| temporal test | 24,540 | 14,747 | 1,705 | 0/18 | 0 |

[Per-question snapshot](runs) Retain actual submissions; verify task fingerprints upon loading and re-score accordingly. [Request image](inputs) Named using SHA-256. `trajectories.json.gz` Retain decoded contact points obtained from video pixels for browser overlay display. Run the following command to regenerate the aggregated results from the snapshot.

```bash
.venv/bin/python -m m2m leaderboard --published > reports/leaderboard.json
```

## Writing leaderboard and individual question review

The figure below records the standard handwriting experiment v0.2, retaining the original navigation and number of assignments. v0.3 still allows access to [Standard Handwriting Ranking](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=all&metric=pair) and [Trajectory Map Experiment](http://127.0.0.1:8765/#/runs/qwen3vl-trace-test) for individual verification.

![Evaluation interface](../docs/screens/board.png)

![Evaluation interface](../docs/screens/runs.png)
