# Motion2Meaning-Bench

Can a model read a silent sentence, recognize a sign or recover a message from a moving pen that leaves no ink? Motion2Meaning tests whether the model can distinguish two similar messages when it sees only one video at a time.

**720 videos · 360 pairs · 196 development tasks · 524 test tasks**

[Harbor Hub](https://hub.harborframework.com/orgs/infronai/datasets/Motion2Meaning-Bench/latest/readme) · [Hugging Face](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench) · [Protocol](docs/protocol.md) · [Test results](reports/README.md) · [Development results](reports/development.md)

Each video is a standalone [Harbor](https://github.com/harbor-framework/harbor) task. The evaluator pairs the answers after submission. For 16 words and 32 numbers, the same content appears as speech, a sign and inkless writing. A model must recognize all three independently to earn joint credit. The [original proposal](https://chatgpt.com/share/6b224c39-0404-83e8-8245-2530e3f6395a) described this design. The temporary ZIP is no longer available, so the tasks and protocol were reconstructed from the description.

![Three ways to express the same word](docs/screens/scenes.png)

## Which results apply to these instructions?

The checkout uses English instructions and English fact keys. Keep transcripts, signs, character choices and Chinese fact values in the language specified by each task. The [81 archived jobs](reports/runs) used the original prompts. Their scores describe those runs only. Run the models again to measure performance under English instructions. The [task version map](reports/task-versions.json) links each English package to the original by its content hash. The [published English distribution](release/PUBLISHED.md) has its own pinned prompts and packaging.

The [v0.5 review](reports/review-v0.5.md) covers collection, verification and experiments. In the [matched-frame study](reports/video.md), both four-bit systems scored **0 of 54 pairs** with frames in order. With tool-generated images, all fully correct pairs came from synthetic writing. In the [ten-character study](reports/newwords.md), lip-reading changes varied by person and vocabulary even at equal training size. In a [separate group](reports/holdout.md), a gain in one modality could coincide with fewer joint hits. These diagnostics stay outside the ranking. Independent readers or new material are needed to check how far the results generalize.

See also the [v0.4 review](reports/review-v0.4.md), [image and two-option controls](reports/core/tables.md), [abrupt frame changes](reports/screen.md) and [number sampling](reports/number-design.md).

## Explore the videos

Use Python 3.12 and uv from the project root.

```bash
uv sync --locked --python 3.12
.venv/bin/python -m m2m web
```

Open [Scenes](http://127.0.0.1:8765/#/scenes) and select a word or number to compare all three clips in sync. In [Tasks](http://127.0.0.1:8765/#/tasks), hide the answer and step through the frames. Practice answers stay off the leaderboard. Open a row in the [leaderboard](http://127.0.0.1:8765/#/board/all) to inspect the [run](http://127.0.0.1:8765/#/runs), input, raw output, verifier results and errors. The [interface guide](docs/webui.md) explains the controls.

Browsing public results requires no model, API key, Docker or Node.js. The release builder also produces seven self-contained HTML files for browsers with H.264 support. They contain answers. Keep them away from blind readers.

| Offline file | Local view | What to compare |
| --- | --- | --- |
| `matched.html` | [Matched frames](http://127.0.0.1:8765/#/data/matched) | Two systems, 16 frames, tool images, blank inputs and individual decoding steps |
| `newwords.html` | [New words](http://127.0.0.1:8765/#/data/newwords) | Held-out participants, training allocation and equal-frame retraining |
| `transfer.html` | [Transfer](http://127.0.0.1:8765/#/data/transfer) | The original 16 characters across people, views and conditions |
| `core.html` | [Controls](http://127.0.0.1:8765/#/data/probes) | Input images, prompts, reordered frames and reuse |
| `three-ways.html`, `lip-and-tsl.html` | [Scenes](http://127.0.0.1:8765/#/scenes) | Three modalities for each word, or Mandarin sentences and Taiwan Sign Language |
| `Motion2Meaning.html` | [Data](http://127.0.0.1:8765/#/data) | All ranked tasks, results and additional studies |

To export just the 80 Mandarin sentence and Taiwan Sign Language tasks, run `.venv/bin/python -m m2m offline build/lip-and-tsl.html --family tasks-lip --family tasks-sign`. Rebuilding matched inputs and exporting the associated views requires FFmpeg.

## Task inventory

The [inventory](reports/inventory.json) counts **176 lip-reading, 352 sign, 48 gesture and 144 synthetic writing clips**. Each view, rendering and modality counts separately. Repeated content, camera angles and concatenated clips introduce dependencies.

| Task family | Dev | Test | Input and scoring target |
| --- | ---: | ---: | --- |
| [Words](tasks-words) | 12 | 36 | Identify one of 16 words from Mandarin lips, pen motion or frontal Chinese National Sign Language frames. |
| [Digits](tasks-digits) | 24 | 72 | Read 32 sequences in Mandarin, writing or Taiwan Sign Language. Keep order and repeats. Longer speech and sign clips concatenate isolated digits. |
| [Mandarin sentences](tasks-lip) | 16 | 32 | Transcribe natural speech and extract the main verb. |
| [Mandarin syllables](tasks-syllables) | 24 | 24 | Distinguish finals with the same initial and tone across four speakers and 12 characters. |
| [English commands](tasks-grid) | 8 | 24 | Recover the verb, color, letter and digit in a six-word GRID command. Only the digit changes. |
| [Chinese National Sign Language](tasks-csl) | 20 | 60 | Identify 10 words across four signers and two views at the original timing. |
| [Sparse signs](tasks-csl-sparse) | 48 | 144 | Identify another 24 words across four signers and two views at 0.4 seconds per frame. |
| [Taiwan Sign Language](tasks-sign) | 8 | 24 | Translate 32 isolated signs into Chinese. |
| [Touchless gestures](tasks-gesture) | 12 | 36 | Identify the action and direction for 12 gestures performed by four people. |
| [Standard writing](tasks) | 12 | 36 | Recover quantities, times, directions, negations, corrections and locations in 48 synthetic messages. |
| [Matched writing](tasks-controlled) | 12 | 36 | Read the same messages with equal duration and shared position, scale and shear within each pair. |

Of these, 320 tasks use individual recordings, 208 use ordered stills, 48 combine recorded digits and 144 use synthetic pens. The two sign languages are scored separately. Isolated vocabulary results cannot establish continuous translation ability. See [sources, licenses, splits and pairing constraints](docs/scenes.md).

## Verify a split with Harbor

Use Harbor 0.28.0, Docker Compose v2 and BuildKit. Video generation and validation require FFmpeg with libx264 and ffprobe. Without uv, create the environment with `python3.12 -m venv .venv` and run `.venv/bin/python -m pip install harbor==0.28.0 pillow==11.3.0 httpx==0.29.0`.

```bash
.venv/bin/python -m m2m check tasks-lip/dev
.venv/bin/harbor run -p tasks-lip/dev -a oracle -n 1 -k 1 --job-name demo-lip
.venv/bin/python -m m2m report tasks-lip/dev jobs/demo-lip
.venv/bin/python -m m2m sanity --suite tasks-words/test
```

The oracle copies the reference answer. Expect 16/16 clips and 8/8 pairs on the Mandarin development split. Use a new job name each time and keep the locks, trials and verifier outputs under `jobs/`. Use `-a nop` for an empty submission or `-l 1` for a smoke test, which counts as incomplete. See the [build cache script](scripts/prime-wheels.sh) if dependency downloads fail.

Each package contains `instruction.md`, `task.toml`, `environment/{Dockerfile,input.mp4}`, `solution/` and `tests/`. Use only the instructions, `/app/input.mp4` and the public `/app/response-*.json` file. This file provides a fixed example and any allowed vocabulary, identical across tasks of the same type. Write a UTF-8 JSON object to `/app/output/answer.json`. A separate verifier awards 1 for a complete normalized fact match and 0 otherwise. Split indexes contain answers. Use a separate holdout for confidential evaluations.

## Interpreting results

**Pair accuracy** requires both A and B to be correct. Three-way accuracy groups three expressions of the same message. Two-view accuracy groups the same signer and word across two cameras. The [protocol](docs/protocol.md) also covers individual tasks, target fields, fact F1 and transcription metrics.

| Track | Allowed input | Implementations |
| --- | --- | --- |
| Native | One request with the MP4 | `m2m.native:NativeVideo`, `m2m.agentic:AntigravityNative` |
| Agent | Image extraction, pen tracking or interactive sandbox analysis | `BoardAgent`, `TraceAgent`, `TraceExamples`, `m2m.agentic:SandboxReActAgent`, `AntigravityReAct` |
| Supervised | Known classes learned from the development split | Linear classifiers for speech, signs and gestures across people |

Preview eight jobs with 112 development trials without downloading weights. Follow the [experiment guide](experiments/README.md) to start inference, then remove `--dry-run`. The guide also covers training, Docker input replay and archiving. Oracle, Nop and mock services are controls. Results are ranked separately by task family, split and track.

```bash
.venv/bin/python experiments/run.py --suite tasks-lip tasks-csl tasks-sign tasks-gesture \
  --agent native board --split dev --prefix pilot --dry-run
```

### Inspect individual errors

- [Mandarin syllables](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99) The model gave the same character for all 19 valid responses. Two were correct.
- [Chinese National Sign Language](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3) Compare pooled and temporal features on the sign for “middle” and inspect its partner “east”.
- [Taiwan Sign Language](http://127.0.0.1:8765/#/runs/qwen3vl-sign-native-test/m2m-27025b4ad6004ca3) Compare the meanings “drink” and “drink water” against the accepted aliases.
- [Touchless gestures](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-dev) Both example directions elicited “right” for all 12 development clips.

![Compare two submissions for the same sign](docs/screens/compare.png)

## Studies outside the leaderboard

The [transfer study](reports/transfer.md) holds out people while keeping 16 words and eight A/B pairs fixed. It covers 751 clips, including 32 original tasks and 719 additional clips. The initial study used 208 clips. Replication used 207. The 192 changed inputs include whispers, variable pen speed and side views. Another 144 training clips test the effect of changing training conditions. Each changed input has an original counterpart. Joint scores reuse people and clips. See [methods and licenses](docs/transfer.md).

The [pen study](reports/ink.md) compares frame-based matching with distance along the trajectory and examines sentence recovery using 120 stroke templates. The [ten-character replication](docs/newwords.md) uses 358 clips and holds out all recordings of one participant per fold. The [follow-up](reports/holdout.md) adds 120 lip and sign clips from eight people outside classifier training. These two studies share no rendered clips but draw on previously used corpora and participants. [Frame, canvas and placement controls](docs/video.md) examine the role of input presentation.

No human study results have been collected. The [study plan](docs/studies.md) starts with 324 judgments on 108 clips and a pilot of 96 continuous numbers. The [reading order](reports/reading-order.md) and [number sampling design](reports/number-design.md) address spacing, leading zeros, repetition and position. Check consent, participant separation and single-take recording before blind reading. The remaining 288 number clips and [300 long messages](docs/collection.md) are planned separately. Only authorized personnel may use the local [collection and review pages](docs/field.md).

## Reproduce the reports


```bash
.venv/bin/python -m m2m inventory
.venv/bin/python -m m2m leaderboard --published
.venv/bin/python -m m2m compare qwen3vl-trace-test qwen3vl-examples-test --published
.venv/bin/python -m m2m analyze qwen3vl-words-board-test --published
# Rebuild diagnostic requests, tables and reuse controls without model weights.
.venv/bin/python scripts/verify_core.py
.venv/bin/python scripts/verify_transfer.py
.venv/bin/python scripts/verify_video.py
.venv/bin/python -m experiments.canvas_analysis
.venv/bin/python -m experiments.placement_analysis
.venv/bin/python -m experiments.screening --decode
.venv/bin/python -m experiments.number_design
.venv/bin/python -m experiments.reading_order
.venv/bin/python scripts/verify_newwords.py --refit
.venv/bin/python -m experiments.holdout --refit
.venv/bin/python -m experiments.holdout_overlap
# Refit the supervised controls from 751 videos.
.venv/bin/python scripts/verify_transfer.py --refit
.venv/bin/python -m experiments.ink_study verify
# Rebuild the tables from public jobs.
.venv/bin/python -m m2m tables
.venv/bin/python -m m2m tables --split dev
.venv/bin/python -m m2m audit tasks-csl/test
# Decode the 22 splits and check trajectories and constant-answer controls.
.venv/bin/python scripts/verify_media.py

# Use Docker to reconstruct request images without model weights.
.venv/bin/python scripts/replay_media.py --published
.venv/bin/python -m m2m scene tasks-words build/words --packaged tasks-words
.venv/bin/python -m unittest discover -s tests -v
# Use Node.js 22.7 or later for the browser logic tests.
node --test tests/ui.test.mjs
.venv/bin/python -m m2m offline build/Motion2Meaning.html
# Verify the distribution using only the Python standard library.
python3.12 scripts/verify_baseline.py --require-v05 build/v0.5/Motion2Meaning-Bench-v0.5.zip
```

Run `.venv/bin/python scripts/release.py` from a complete checkout to validate the public file list and build the ZIP, seven offline pages and SHA-256 manifest under `build/v0.5/`. The package includes public answers and small development-trained classifiers. It excludes raw jobs, personal recordings, model caches and runtimes. See the [stroke data license](data/strokes/README.md), [Lucide license](m2m/webui/LICENSE-Lucide) and [release restoration instructions](release/README.md).
