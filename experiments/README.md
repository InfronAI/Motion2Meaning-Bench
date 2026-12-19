# Reproducing experiments and verifying inputs

## Supplementary experiments for v0.5

All new studies are separated from the previous rankings. The 3,072 plans from [Number Sampling Simulation](../reports/number-design.md) and the 86,016 sets of three-page sequences from [Reading Order Verification](../reports/reading-order.md) do not use private data or human recollection. The following command uses a locked Python 3.12 environment, FFmpeg, and ffprobe and can be executed in offline environments without loading generative models. Allocation of minutes is reserved for pixel recomputation based on native computing power.

```bash
.venv/bin/python scripts/verify_video.py
.venv/bin/python -m experiments.canvas_analysis
.venv/bin/python -m experiments.placement_analysis
.venv/bin/python scripts/verify_newwords.py --refit
.venv/bin/python -m experiments.holdout --refit
.venv/bin/python -m experiments.holdout_overlap
.venv/bin/python -m experiments.screening --decode
.venv/bin/python -m experiments.number_design
.venv/bin/python -m experiments.reading_order
```

- [Matched frames video, unified canvas, and pan](../docs/video.md) includes model version, decoding constraints, optional MLX reruns, and per-item raw records. The model only accesses public tasks. Autonomous responses and explicitly provided shared prefixes are separately counted.
- [Ten-character and Nine-character Replication](../docs/newwords.md) includes individual reservation, equal-numbered training, three-modality intersection reordering, participant substitution, frame count and sequence alignment. Add `--refit` to recompute scores for all categories from the original released clips. The numbers here represent the number of re-fitting or scoring iterations.
- [Another group of participants replications](../reports/holdout.md) Apply the same 482 lip and sign configurations to 120 segments of material from an additional 8 expressers, and calculate shared hits under identical, two-character, and changed-condition settings. Replication requires separate retention of the per-category scores from the original ten-character experiment.
- [Frame jump verification](../reports/screen.md) Perform verification against known splicing and single original clips. See also [Full workflow demonstration using only temporary color cards](../docs/field.md#rehearse-the-workflow). Actual field trials and recovery files are retained in private directories.

## Original Harbor experiment

All commands should be executed from the root directory of the repository. Follow [Main Description](../README.md) to set up the virtual environment, Harbor, and Docker. Only when recomputing archived answers should `.venv/bin/python -m m2m leaderboard --published` be executed. The linear classification experiment across new participants requires only Docker and project dependencies, and can be directly viewed in [Supervised Baseline](#supervision-baseline).

## Generative models and input

Public report uses [MLX community's Qwen3-VL-2B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit/tree/9c4f5209e57b31f4b9dfba735de3fb983739c9cc), revision number `9c4f5209e57b31f4b9dfba735de3fb983739c9cc`. Executed on Apple Silicon using Python 3.12.15, MLX 0.32.5, mlx-vlm 0.8.5, and Transformers 5.27.1. Ordinary browsing and Harbor packaging self-check do not require MLX.

| track | Harbor Agent | media sent | Scope |
| --- | --- | --- | --- |
| Native | `m2m.native:NativeVideo` | complete original task MP4 | All |
| Agent | `m2m.native:BoardAgent` | 16-frame puzzle, pen using pixel-extracted trajectory map | nine new task sets |
| Agent | `m2m.native:TraceAgent` | Trajectory plot and general question stem | standard, timed writing |
| Agent | `m2m.native:TraceExamples` | same trajectory plot and [8 out-of-distribution examples and dedicated prompts](../m2m/templates/trace-examples.txt) | standard, timed writing |

A new Harbor environment is created for each task, with one configuration sent per environment without historical requests; the service checks that visual tokens are non-empty. Temperature set to 0, random seed set to 0, output capped at 256 tokens. The model's original text is directly passed to an independent validator without JSON or field repair. [Task prompt translation](../m2m/prompts.py), Media and computational load may both affect the results. The difference between the puzzle and the original clip, as well as between general prompts and example prompts, is used solely for describing these configurations.

- Native model for new task uses built-in processor, requests 8 fps, up to 32 frames. Existing two Chinese handwriting tasks request 2 fps, up to 32 frames. Processor can interpolate final frames or adjust sampling count. Interface frame rate derived from time grid and time patch size. Original sign language footage at 2.5 fps; increasing frame rate cannot restore motion details.
- [Puzzle Generator](../m2m/storyboard.py) Splits the complete sequence into 16 segments, takes the midpoint of each segment. Repeats are allowed when the sequence is shorter than 16 frames. Rescales proportionally and fills to 224 × 168, with 4 images per row and 4 rows, separated by 4 pixels, generating a 908 × 684 palette PNG.
- [Trajectory Tool](../m2m/trace.py) Uses FFmpeg and Pillow within a sandbox to detect the orange pen tip, connecting stroke points by time. It leverages color markers from the synthesizer. For the three-modal task, only the writing branch employs the trajectory diagram.

## Prepare environment

Follow the [main instructions](../README.md) to set up Harbor and Docker. The following commands should be executed from the root directory of the repository. The model uses an isolated environment to avoid dependency conflicts between MLX and the task tools. The first run will download approximately 1.8 GB of publicly available model files; neither the repository nor the offline web page includes the model weights.

```bash
uv venv --python 3.12 build/mlx
uv pip install --python build/mlx/bin/python -r experiments/mlx-requirements.txt
build/mlx/bin/python experiments/serve_mlx.py build/weights --download --check
build/mlx/bin/python experiments/serve_mlx.py build/weights --fps 8 --max-frames 32
```

The first model command downloads and verifies 14 files from the [list](weights.sha256). If identical files already exist, they are skipped `--download`. If the local machine already has `build/mlx/` and `build/weights/`, the command directly executes `build/mlx/bin/python experiments/serve_mlx.py build/weights --check` to perform file validation and skips environment preparation. The second command launches a service on the local machine `127.0.0.1:18721`, using offline loading during inference. The service only accepts the specified model, one user turn, and one inline MP4 or PNG; it does not access external inference APIs. After completion, the service can be stopped with Ctrl+C.

## Execute on another terminal

Multiple task sets can be specified at once. For example, 56 items from four development sets—Mandarin short sentences, Chinese National Sign Language, Taiwan Sign Language, and touchless gestures—total 8 independent Harbor jobs and 112 item instances when selecting both Native and Agent.

```bash
.venv/bin/python experiments/run.py --suite tasks-lip tasks-csl tasks-sign tasks-gesture \
  --agent native board --split dev --prefix pilot --dry-run
```

`--dry-run` Read-only index and output a JSON plan, listing episodes, agents, number of tasks, and whether a job with the same name already exists. No inference service or Docker startup is required. After reviewing the plan, use the ready model service and remove `--dry-run` to execute the tasks in sequence. If there is a parameter incompatibility or an existing job directory with the same name, the process will halt before the first job begins. Each job covers only one scene, one episode, and one input type, with separate rankings.

Try a development split first, then run the full scenario. Use independent prefixes to view validation results and public snapshots side by side in the WebUI.

```bash
.venv/bin/python experiments/run.py --suite tasks-lip --agent native --split dev --concurrency 1 --prefix try
.venv/bin/python experiments/run.py --suite tasks-gesture --agent native board --prefix replay
.venv/bin/python -m m2m report tasks-gesture/test jobs/replay-gesture-native-test
```

Preview all nine new tasks below. Each Agent runs dev and test splits by default, with `-k 1`, and internal parallelism set to 2. Nine combinations total 36 jobs, 1,248 instances. Each rerun uses a new prefix. Script clears child process's `M2M_API_KEY` and connects to local port.

```bash
.venv/bin/python experiments/run.py \
  --suite tasks-words tasks-digits tasks-lip tasks-syllables tasks-grid \
          tasks-csl tasks-csl-sparse tasks-sign tasks-gesture \
  --agent native board --prefix rerun --dry-run
```

To reproduce 288 standard and isochronal writing items, first stop the 8 fps service, then start the service terminal with `build/mlx/bin/python experiments/serve_mlx.py build/weights --fps 2 --max-frames 32`. Run the following command afterward.

```bash
.venv/bin/python experiments/run.py --suite tasks --agent native trace examples --prefix replay
.venv/bin/python experiments/run.py --suite tasks-controlled --agent native trace examples --prefix replay
.venv/bin/python -m m2m report tasks/test jobs/replay-examples-test
.venv/bin/python -m m2m leaderboard --no-snapshots > build/local-results.json
```

[stop.yaml](stop.yaml) Reduce the grace period for idle Agent container processes to 1 second. Keep the validator task configuration unchanged. Agent runtime budget: 300 seconds, validation: 60 seconds. Retain the original `jobs/` directory during review. Use WebUI or CLI to report submission files, media, prompts, summaries, duration, and format errors. Overlapping jobs in the experiment are handled by the local model service in serial. Reported Agent duration includes waiting, internal analysis, and file transfer, and cannot be used to compare pure inference speed. Electricity and hardware costs are not measured.

## Example format control

Many gesture montage submissions gave the same direction. To test sensitivity to the JSON example, we held the 12 development tasks and 16-frame montages fixed and changed “right” to “left” in the example description and direction field. Preprocessing and model settings stayed fixed. The original job used 2 concurrent workers and the control used 1. Only development tasks ran, with the modified job marked as `control`.

```bash
# Recompute using existing snapshots and verified request images, without models or Docker
.venv/bin/python -m m2m gesture-contrast

# On the original 8 fps setup, conduct a new experiment to reproduce the experiment
.venv/bin/python experiments/run.py --suite tasks-gesture --agent board --split dev --prefix verify
.venv/bin/python experiments/run.py --suite tasks-gesture --agent example-left --split dev --concurrency 1 --prefix verify
```

First command reads two released development set snapshots. It validates version, task, and media summaries, inference records, format examples, and prompt summaries aligned by task. Only questions with both submissions passing and non-empty directions enter direction change statistics. Verify [reference report](../reports/gesture-example.json) changes and per-question rows. On re-run with new prefix, compare the two new assignments via experiment logs or report; snapshot remains unchanged.

## Integrate with other models, Linux/CUDA services, and multi-turn sandbox Agent

Native support for `video_url` in Chat Completions-compatible services, image and multi-turn sandbox Agent support for `image_url`. [`serve_cuda.py`](serve_cuda.py) Launches a single-turn local service with PyTorch / Transformers. Built-in MLX and PyTorch services accept one user message and an inline media, rejecting `response_format`. HTTP `--json-schema` or multi-turn `react` requires explicit use of supported `--endpoint`. Whether endpoints enforce schema constraints depends on the service itself. CLI with `--backend agy` supports `native`, `board`, and `react`, using locally installed tools and the currently logged-in service.

```bash
# Use a local sample to validate the processor without loading model weights
python experiments/serve_cuda.py --model Qwen/Qwen3-VL-2B-Instruct --video-backend pyav \
  --fps 8 --max-frames 32 --check-input "$(find tasks-digits/dev -name input.mp4 | head -1)"

# Linux/CUDA local service example; full experiment requires --revision to lock model
python experiments/serve_cuda.py --model Qwen/Qwen3-VL-2B-Instruct --video-backend pyav \
  --device cuda:0 --fps 8 --max-frames 32

# SandboxReActAgent with any compatible endpoint and multi-turn sandbox interaction
export M2M_ENDPOINT=http://127.0.0.1:8000/v1/chat/completions
.venv/bin/python experiments/run.py --suite tasks-gesture --agent react --split dev \
  --endpoint "$M2M_ENDPOINT" --model YOUR_MODEL --json-schema --prefix custom

# Execute native agy CLI in isolated sandbox for direct film lip-reading or multi-turn sandbox interaction
.venv/bin/python experiments/run.py --suite tasks-gesture --agent native react --split dev \
  --backend agy --model gemini-4-carbon-high --prefix agy-carbon
```

Use an independent PyTorch environment. By default, `--video-backend processor` is assigned to [Transformers Video Processor](https://huggingface.co/docs/transformers/en/main_classes/video_processor) for decoder selection, which may require TorchCodec. When explicitly choosing `pyav`, first invoke the processor's sampling function to decode once with the original frame index and time information, and disable secondary sampling. Entry checks visual pixels, corresponding tokens, and time grid. The reported frame count corresponds to the time grid, and may include frames padded by the processor. For processors of other architectures lacking the corresponding interface, first use `--check-input` for troubleshooting—do not assume that different models actually access the same frames.

MP4 and PNG pre-check performed on local Qwen3-VL processor using CPU with PyTorch 2.16.0, torchvision 0.29.2, Transformers 5.27.1, and av 19.1.0. CUDA weight loading, result generation, and memory requirements pending validation on actual GPU. Inference requires installing PyTorch and accelerate compatible with the device. Do not switch these libraries directly in the evaluation environment.

v0.4 Treat single-turn CLI timeout as error handling; do not automatically resubmit. Multi-turn interactions allow up to 3 model calls, including formatting corrections. Each successful trial logs an adapter call summary, see [request evidence](../docs/protocol.md#request-evidence) Do not interpret adapter count as provider billing count.

Custom Agent verified by evaluator against host code and access scope. Sandbox defaults to offline with Python, FFmpeg, and Pillow. When using models, online installation, or modified resources, log versions, network policies, budgets, and external costs separately.

## Supervision baseline

[Linear classifier](../m2m/motion.py) learns only on its respective development set. The original clips of Chinese National Sign Language use 20 clips to learn 10 words, frame extraction uses 48 clips to learn 24 words, and gesture in mid-air uses 12 clips to learn 12 actions. Each of these three groups has a development set with 1 demonstrator and a test set with 3 additional demonstrators. Lip-reading in Mandarin uses 24 clips from 2 demonstrators to learn 12 characters, with 24 clips from 2 other demonstrators used during testing. Frontal and left-side camera views provide different perspectives. This experiment originally includes predefined categories and labels, with a separate `supervised` track.

Decode each video frame by frame, resize to 48×48, compute luminance and red difference, estimate changes on 6×6 and 12×12 grids. Normalize non-zero feature blocks. `pooled` takes temporal standard deviation per grid, yielding 360-dim features, invariant under frame order shuffle. `temporal` further splits time into 2 and 4 segments, computes signed differences from per-segment to overall mean, resulting in 2,520-dim features. Fit multi-output ridge regression with λ = 0.25, scale weights by 100,000 and round to integer, submit the highest-scoring class. First and second-place margins come from raw classification scores, not probabilities. Temporal features also alter dimensionality and model capacity.

On rechecking the released version, retrain and compare frozen parameters within Docker, then recompute predictions in an unlabeled sandbox and verify against archived results. Omitting `--suite` processes all four groups.

```bash
.venv/bin/python experiments/ridge.py fit --suite tasks-gesture
.venv/bin/python experiments/ridge.py verify --suite tasks-gesture
```

Re-run the entire Harbor pipeline using the following command. `fit` defaults to refusing overwrites with different parameters; add `--output build/inspect` to investigate discrepancies. `run` and `verify` always load [data/classifiers](../data/classifiers) frozen file. Use `--variant pooled` or `--variant temporal` to run only one. Each test item passes only the video, feature extraction code, and corresponding parameters. `verify` reads the archive; after rerun, first execute `archive`.

```bash
.venv/bin/python experiments/ridge.py run --suite tasks-gesture --prefix local- --concurrency 2
.venv/bin/python -m m2m archive local-ridge-gesture-pooled-test local-ridge-gesture-temporal-test
.venv/bin/python experiments/ridge.py verify --suite tasks-gesture --prefix local-
```

## Recheck images and archive

On package download, directly reconstruct each image as it was given to the model using a snapshot. Only requires Docker and the question package; no model download or preservation of the original `jobs/` needed. Command first verifies archive, prompts, and existing PNGs, then reprocesses from silent MP4 with per-frame SHA-256 comparison. `--published` does not write to input directory.

```bash
# Spot-check three modalities: counting and gesture operations, 144 images
.venv/bin/python scripts/replay_media.py --published --family tasks-digits --family tasks-gesture
# Verify the complete release package of 720 images
.venv/bin/python scripts/replay_media.py --published
```

Rerun model, replay in job directory, and archive.

```bash
.venv/bin/python scripts/replay_media.py jobs/replay-gesture-board-dev jobs/replay-gesture-board-test
.venv/bin/python -m m2m archive replay-gesture-native-test replay-gesture-board-test --output build/review
```

Replay scripts for puzzle reconstruction or pixel tracking within the same Docker dependency environment; write only PNGs with identical SHA-256 to `reports/inputs/`. Image byte differences due to platform or PNG encoder variations may occur. Failed checksums are not shown as actual model inputs. Archive retains computation runtime info and model responses without raw logs, environment variables, full command lines, or model parameters. Default write location: `reports/runs/`, reviewed before public release for response and data authorization scope.

## Recompute and rerun with three-way diagnosis

Here is the local diagnosis for v0.4. The formal experiment continues to use the Harbor protocol as described above. The diagnosis directly invokes a single-machine inference function, with the evaluation script holding a public index and passing only an anonymous media file and prompt to the model. No independent validation or isolation by Harbor is performed during runtime. Raw outputs and summaries are stored in [reports/core](../reports/core/tables.md), separate from the official job. The experiment can be reproduced using the Python 3.12 environment, FFmpeg, and Pillow available in the repository—no model, Apple hardware, GPU, or network is required.

```bash
.venv/bin/python scripts/verify_core.py
.venv/bin/python -m experiments.analyze_core test
.venv/bin/python -m experiments.analyze_core test --model intern
.venv/bin/python -m experiments.choice test
.venv/bin/python -m experiments.reuse
.venv/bin/python -m experiments.planning
.venv/bin/python -m experiments.core_tables
```

First command reconstructs each input with prompt, verifying summary, recording order, model version, frame count, tokenization, and output format, recalculating metrics and tables, then decodes video brightness sequences. It detects inconsistencies between a recording and current code, archives, and statistics, but cannot verify who operated the inference engine. Each summary JSON corresponds to a named JSONL file with `raw_sha256` bound to the original file. Prompts can be located by `prompt_sha256` in the summary. Two candidates are saved: letter token indices and first-step scores. Data changes must be reviewed alongside the generation script and report.

### Re-run local model

On Apple Silicon, follow the previous steps to prepare `build/mlx` and Qwen weights. Run these commands without starting an HTTP service. Files, revisions, and SHA-256 for the two additional models are listed in [Weight List](panel_weights.json) On first run, append `experiments.panel` to the end of the `--download` command; omit it for offline runs. Retraining uses a new directory, and each command refuses to overwrite existing JSONL files. Recommend running sequentially to limit memory usage.

```bash
mkdir -p build/replication
for split in dev test; do
  build/mlx/bin/python -m experiments.core_probe "$split" "build/replication/$split.jsonl"
  .venv/bin/python -m experiments.analyze_core "$split" --input "build/replication/$split.jsonl" > "build/replication/$split.json"
  for model in intern smol; do
    build/mlx/bin/python -m experiments.panel "$model" "$split" "build/replication/$model-$split.jsonl"
    .venv/bin/python -m experiments.analyze_core "$split" --model "$model" --input "build/replication/$model-$split.jsonl" > "build/replication/$model-$split.json"
  done
  build/mlx/bin/python -m experiments.choice "$split" --record "build/replication/choice-$split.jsonl"
  .venv/bin/python -m experiments.choice "$split" --input "build/replication/choice-$split.jsonl" > "build/replication/choice-$split.json"
done
```

Latency-driven write per line; rerun file SHA-256 naturally differs. Alignment by model, subset, question ID, condition, and option prior to media and prompt summary, model revision, response, metric, and first-step score comparison. Different system libraries, chips, or concurrency may alter floating-point results; retain discrepancies and failures without favoring favorable runs.

### Input and decoding

| Condition | What does the model see | Output rules |
| --- | --- | --- |
| `native`、`board` | Qwen original video or tool image assignment | Score strictly according to the archived original text, no new inference |
| `video-json` | Same MP4 as original, 8 fps, up to 32 frames | constrained candidate tree |
| `board-json` | same 4×4 temporal puzzle or reconstruction of writing, with tool hints | constrained candidate tree |
| `blank-json` | Unify 908×684 white background, retain per-track hints | constrained candidate tree |
| `middle-json` | Copy puzzle piece 9 to all 16 pieces | constrained candidate tree |
| `shuffle-json` | Reorder 16 cells in puzzle according to seed 20261218 fixed layout | constrained candidate tree |
| `board-text` | same tool image, shorten prompt, respond only with content | match exactly one Chinese character or 1 to 4-digit Chinese numerals after removing leading and trailing whitespaces |
| one or the other | Each candidate pair is presented twice, once with tool image, once with white image, once with scrambled image | Only A or B, see[fixed design](choice-protocol.md) |

Only Qwen processes the original clips, answers content only, and handles repeated frames, out-of-order sequences, and binary selection. The other two multimodal systems only process tool images and white-image constraints. The original handwriting image is a reconstructed pen trace and cannot be split into 16 frames, so out-of-order and repeated frame processing is not performed. Repeated and out-of-order frame processing follows the temporal order of the original clip, and differences cannot be fully attributed to action sequence. The white image is a content-free visual input that still contains image tokens; its dimensions may differ from those of the trajectory image.

Constrained decoding builds a prefix tree from all allowed complete JSON tokens using per-tokenizers; each step greedily selects tokens that still lead to valid answers. Vocabulary includes 16 public characters. Numbers include all 11,110 possibilities of 1 to 4-digit values with leading zeros and repetitions, without reduction by digit count or episode grouping. Transcription and facts are strictly aligned. It simultaneously alters answer space, length, field dependencies, and tokenization paths, and cannot be viewed as merely fixing JSON. Binary choice additionally uses paired reference information, must be listed separately.

`multi_digit` and `relaxed_all_lengths` are descriptive checks added after partial output observation, rules see [Counting Table](../reports/core/tables.md)`at_generation_cap` records the number of requests that reach the generation limit, reaching the limit does not itself indicate sentence truncation.

## Swap speakers and pairing conditions revalidation

The [study and source checks](../docs/transfer.md) describe the groups, sources and processing of 751 clips. The [detailed report](../reports/transfer.md) covers participants, words, pairs, whole-pair permutations and overlapping correct predictions across conditions. Run `python scripts/verify_transfer.py` offline. Add `--refit` to repeat model selection, training and prediction from the clips. The study has its own index and results. Do not report first-round test scores for a classifier trained on those test labels.

## Pixel ground truth for unmarked writing

Two test splits use the standard 48 message sets with 24 A/B pairs, both without orange prompts. The second matches intra-group frame counts and shares geometric transformations. Neither adds independent content nor enters the leaderboard. FFmpeg and ffprobe prepared, generate all videos, contact sheets, and [full-frame stress test](../reports/pen-stress.json).

```bash
.venv/bin/python -m m2m synth build/plain-pen --kinematic
.venv/bin/python -m m2m synth build/equal-pen --kinematic --controlled
.venv/bin/python -m m2m audit build/equal-pen/test
.venv/bin/python -m experiments.writing_lab build/plain-pen build/equal-pen build/writing.html
.venv/bin/python -m experiments.pen_stress build/equal-pen > build/pen-stress.json
```

Last command verifies per-frame rendering trajectories; defaults to full dev and test splits. Use `--split dev` first. Encoder or Pillow version differences may affect video summarization and critical pixel detection. Web and Harbor's `TraceAgent` and `scripts/replay_media.py` default to fixed-threshold algorithms. For local job revalidation, use `.venv/bin/python scripts/replay_media.py --suite build/equal-pen jobs/JOB`. Experiment calibration can be run via `.venv/bin/python m2m/kinematics.py input.mp4 trace.png --adaptive` without needing prompt or reference text.

[Experiment](pen_stress.py) Apply seven transformations sequentially to the 640 × 360 grayscale frames. All transformations are directly derived from the original frame. During mirroring, reflect across the reference horizontal axis. Calibration version estimates brightness between paper and pen, detects mirroring based on vertical contour position, and compensates for tip position based on contour shortening. Development split used to verify grayscale range, contour, and shadow spacing. Parameters fixed prior to testing. When shadows are erased, frames lacking measurement evidence are marked as no contact.

| Test conditions | fixed-threshold localization success | Calibration positioning successful | False positive / False negative |
| --- | ---: | ---: | ---: |
| original grayscale | 14,746 | 14,743 | 0 / 1 |
| horizontal mirror | 0 | 14,743 | 0 / 1 |
| darkened · 0.65 × grayscale | 14,747 | 14,743 | 0 / 1 |
| low contrast · 0.6 × grayscale + 80 | 20 | 14,744 | 0 / 0 |
| horizontal mirroring and low contrast | 670 | 14,744 | 0 / 0 |
| bilinearly scale to 160 × 90 then zoom | 0 | 14,404 | 79 / 2 |
| Set all grayscale values greater than 150 to 245 | 14,747 | 0 | 0 / 14,747 |

Localization success requires detecting contact in the true pen-down frame with distance no more than 2 pixels, denominator fixed at 14,747. Additionally, 9,793 lift-up frames can generate false positives. The original algorithm incorrectly classifies all 9,793 frames as pen-down, thus false positives must be considered. Smoothing highlights also affects paper texture and cannot attribute all differences to shadowing. Calibration misses 3 frames under clean conditions. Height-correlated frames on a fixed renderer cannot be treated as independent samples and cannot be extrapolated to real handheld writing.

## Post-hoc transcription alignment

[Test Table](../reports/ink.md) and [design rationale](ink-protocol.md) Two experiments demonstrated. Single-character recognition uses only the first 64 pen samples for learning. The sentence decoder knows the 120 character lines and rendering scales of this project, jointly deciding character boundaries and shapes via dynamic programming without candidate sentences. Only text transcription is measured. Single-frame interpolation added after encountering failure records, controlled by an independent switch. Applies only when the synthesizer has clear time gaps between pen-down and pen-up events.

```bash
# Pixel-level recalibration without video generation
.venv/bin/python -m experiments.ink_study verify
.venv/bin/python -m experiments.ink_study tables
# Single synthetic video, output text and interpolated frame index. Unmarked pen: --unmarked, post-hoc interpolation with --bridge
.venv/bin/python -m experiments.ink tasks/dev/m2m-035be8bc56e31570/environment/input.mp4
# Use the unlabeled data generated in the previous section to verify 64 training, 64 evaluation, and 192 full-sentence segments pixel by pixel
.venv/bin/python -m experiments.ink_study verify --pixels build/plain-pen build/equal-pen
# Save pixel measurements and recalculate
.venv/bin/python -m experiments.ink_study capture build/plain-pen build/equal-pen build/ink-points.json.gz
.venv/bin/python -m experiments.ink_study score --input build/ink-points.json.gz
```

`reports/ink-points.json.gz` Only supplements the first round of 64 segments and two unmarked version contact sequences of 96 segments. The rest come from `reports/trajectories.json.gz` and `reports/transfer-trajectories.json.gz`. Frame-indexed measurements are retained with a precision of one-tenth of a pixel, without inputting actual trajectories. If the FFmpeg and encoder builds differ, the SHA-256 of the newly generated video may vary. Static recompute and re-encoding from original material are two types of verification.
