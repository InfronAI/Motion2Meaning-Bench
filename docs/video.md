# Frame-by-frame comparison between two systems

[Results table](../reports/video.md) · [Original call](../reports/video/) · [computation result](../reports/video-summary.json) · [Frame-by-frame reference page](http://127.0.0.1:8765/#/data/matched) · [pre-written plan](../experiments/video-protocol.md)

**No distinction observed between the two models on forward video sequences. Both models produced valid bounded responses on 108 test inputs: Qwen3-VL-2B matched 2, Gemma 4 E2B matched 1. For 54 scoring pairs (from 18 content pairs), both systems achieved 0/54 when both A and B were correct. 12 number pairs were grouped via shared original clips. After content-based result swapping or further material reuse, no group showed non-zero differences. Cannot thus rank or determine equivalence.**

## Distinguish five inputs and two calls

Process all 144 triple-path word and number sequences (development: 36, test: 108), compute separately. Model views one item at a time. For forward videos, divide each segment into 16 midpoints, retain original resolution and aspect ratio; short clips may repeat frame sampling. Two processors receive identical RGB frames, order, and 8 fps artificial timeline. Out-of-order uses a fixed 16-item permutation. For white videos, replace all 16 frames with white background, preserving shape.

Use verified previous input directly. Lip and sign movements are 16-puzzle pieces; pen trajectories are generated from original video's orange contact marks. Tool images reveal writing points absent in the forward 16-frame sequence and use different prompts. White images match tool images in size. Trajectory images are cropped by character shape and scale with content. Tool differences cannot be attributed solely to timing.

| Calls | Dev | Test | What questions can be answered |
| --- | ---: | ---: | --- |
| self-identification | 360 | 1,080 | Can the full content be directly provided from a video or image after constraint output format and task vocabulary? |
| also give common prefix | 120 | 240 | Given A/B shared beginnings, does the model favor the corresponding character at the first divergence? |

- Both systems use 4-bit MLX weights with fixed [revisions](../experiments/video-weights.json) and [candidate tokens](../experiments/video-axes.json). Each independent call uses temperature 0, seed 0 and at most 64 generated tokens, without selective retries. Visual encoders, templates, implementations and token budgets differ. Across 132 forward-order test calls per system, including prefixes, Qwen used 178,624 visual tokens and Gemma used 133,248. Local timing includes machine load and cannot establish relative service latency.
- Mandatory JSON and consistent factual fields. Word recognition may include all 16 characters. Count output can range from one to four digits, totaling 11,110 strings, with leading zeros allowed. Both tokenizers will merge certain double-character tokens, so only one Chinese digit character is permitted per instance. Step one selects a digit; steps two through four may optionally select another digit or terminate; automatic termination occurs after the fourth digit. Scores in logs include only truly optional branches. No model answers, correct digit counts, or score distributions are provided. Constraints ensure format validity, at the cost of being unable to evaluate autonomous format compliance.
- Use correct candidate for two-choice diagnosis. Only consider the first differing character between A and B. When no common prefix, read the first step of autonomous call. When a common prefix exists, initiate a separate call and enforce the prefix. Define the difference per segment as score of character A minus score of character B. If A's difference is greater than B's, it is positive. Both segments must strictly favor the correct character, and additionally, the differences must be one positive and one negative. In forward order, Qwen achieves 31 positive, 17 negative, 6 ties, with only 3 pairs favoring the correct character. Gemma achieves 21 positive, 32 negative, 1 tie, with only 2 pairs favoring the correct character. Merging these two calls cannot be counted as transcription hits.
- [First-character correction](../experiments/initial-protocol.md) and [Parallel range](../experiments/video-checks.md) are additional analyses introduced after reviewing the development results and before examining the test predictions. For each candidate, the raw first-character logit score is subtracted by the corresponding score from a full-white input of the same size, and the option with the highest resulting value is selected. This diagnosis cannot compensate for subsequent numerical values. In the test in-order sequence, neither model correctly identified a pair of A/B with different first characters after correction. Each system contains 42 such scoring pairs. Following the original decoding path, the branch that first deviates from the correct answer and has the highest true value is treated most leniently; the upper bound for in-order pairs remains 0/54.

## How to recalculate

Run the following commands from the repository root. The first two commands are based on release logs and do not require a model, network, or Docker. Use a locked Python 3.12 environment, FFmpeg, and Pillow. The third command generates an offline browsing page with built-in media, answers, and logs and is not suitable for blind reading.

```bash
.venv/bin/python scripts/verify_video.py
.venv/bin/python -m experiments.canvas_analysis
.venv/bin/python -m m2m offline build/video-review.html --family tasks-words --family tasks-digits --open-matched
```

Verify re-decode video, reconstruct images and prompts, check order, coverage, input, and protocol summaries of all eight files, candidate scores, greedy branches, and stop positions. Count code directly by comparing canonical strings against factual fields, and recalculate A/B, three-way, and six-way sets. Repeated pixel tensors and prompt token summaries serve as internal consistency checks. Without re-loading weights, it's impossible to independently prove from summaries that the model ever encountered a specific input. Both model and evaluation are run by the same team on public materials, not third-party isolated evaluation, and neither enters Harbor leaderboard.

## Optional local re-inference

This run operates in the environment of Apple Silicon, macOS 26.6.1, CPython 3.12.15, [locked MLX dependency](../experiments/mlx-requirements.txt), and FFmpeg 9.0.2. The two model files collectively amount to approximately 5 GiB, with weights not included in the package. Please adhere to the usage terms of each upstream and converted model. If an identical environment and weights are already available, skip installation and remove `--download`. The additional script uses only publicly available tasks and images. Ensure the output directory is dedicated to this particular run and retain interruption records; separately rerun the entire interrupted batch if needed.

```bash
uv venv --python 3.12 build/mlx
uv pip install --python build/mlx/bin/python -r experiments/mlx-requirements.txt
export PYTHONHASHSEED=0
for split in dev test; do
  for family in words digits; do
    for model in gemma qwen; do
      build/mlx/bin/python -m experiments.video_mlx "$model" "$split" "$family" build/equal-replay --download || exit 1
    done
  done
done
.venv/bin/python scripts/verify_video.py --logs build/equal-replay > build/equal-replay.json

for model in gemma qwen; do
  build/mlx/bin/python -m experiments.canvas "$model" build/canvas-replay || exit 1
done
.venv/bin/python -m experiments.canvas_analysis --logs build/canvas-replay > build/canvas-replay.json
```

Separate new logs from release logs. Retracing timing may alter file hashes; underlying numeric differences can affect tied branches. Verify predictions, scores, processor hashes, and inputs—not full log byte-for-byte consistency. Recalculate canvas against fixed reference of first-run original image.

## Additional experiment one: how many writing matches when the outer image is fixed?

[Control Scheme](../experiments/canvas-protocol.md) · [Each prediction and summary](../reports/canvas.json) · [256 additional calls](../reports/canvas/)

Test score for first round of toolmaps: Qwen 38/108, Gemma 25/108. Synthetic writing alone contributed 35 and 23 entries. All pairwise successes for both systems came from synthetic writing. Initial trajectory map dimensions are determined by character shape; judging digit count for writing IDs in test set via absolute distance in development samples achieves 24/24 accuracy. Most common length in development set is three digits; guessing three digits consistently yields 12/24 correct. In original uniform white maps, Qwen fixed prediction length at two, Gemma at three. Available size information may not be utilized by the models.

After reviewing the first-round test results, four additional inputs were added to each of the 32 handwriting number sets with format constraints and no prefixes. The 64 responses, branch scores, prompts, and processor pixel summaries from sequential re-plays of the original images remained identical to the first round. The fixed canvas centers the original image on a 1408 × 448 white background, preserving every stroke pixel. A solid rectangle fills the entire area inside the minimum bounding box with stroke color, retaining visible range and position. The fixed white canvas is completely cleared.

| Models and test inputs | bit count | complete number pairs | A/B fully correct | Total visual tokens |
| --- | ---: | ---: | ---: | ---: |
| Qwen original image | 23/24 | 23/24 | 11/12 | 8,666 |
| Qwen fixed canvas | 20/24 | 14/24 | 4/12 | 14,784 |
| Qwen solid rectangle | 6/24 | 0/24 | 0/12 | 14,784 |
| Qwen fixed white background | 6/24 | 0/24 | 0/12 | 14,784 |
| Gemma original image | 19/24 | 13/24 | 3/12 | 6,285 |
| Gemma fixed canvas | 20/24 | 14/24 | 4/12 | 6,264 |
| Gemma solid rectangle | 6/24 | 0/24 | 0/12 | 6,264 |
| Gemma fixed white background | 12/24 | 0/24 | 0/12 | 6,264 |

Qwen retains 14, loses 9, no new. Gemma retains 11, loses 2, gains 3. Among the 14/24, both correctly identify 9, each independently correct on 5, both miss 5. Replacing handwriting with solid rectangles or clearing all, neither system fully matches on test set. Development split shows differences: Gemma matches 1 out of 8 rectangle inputs, development and length results remain in summary.

Fixed canvas removes variation in external image size, but the horizontal range of pen strokes still allows the same nearest-neighbor rule to identify 24/24 test character positions. Model performance may be influenced jointly by position, margins, scaling, and actual token budget. Cannot attribute Qwen's 9 loss solely to guessing character positions using external image size.

## Append experiment two: only translate identical pen traces

[Positioning scheme](../experiments/placement-protocol.md) · [Per-position results](../reports/placement.json) · [320 raw calls](../reports/placement/)

Fixed background, prompts, stroke color, and size. Take the centered frame from previous step, shift left or right by 1 or 16 pixels before model processing, fill blanks with white, no interpolation. Each shift restores the original frame byte by byte, preserving all stroke information. Across all positions, visual token count, prompt token count, and prompt summary are identical. Each model's 32 centered replays match the centered record from prior step, including candidate scores.

The table uses "complete number matches, A/B pair matches" for representation. Each column is statistically derived from 24 test number sets and 12 content pairs. Three-position requirements pass when centered or shifted ±1 pixel. Five-position requirements additionally pass when shifted ±16 pixels. These are post-hoc validation checks based on observed test data.

| System | left 16 | left 1 | centered | right 1 | right 16 | three-position all correct | five-position all correct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen | 16，6 | 15，5 | 14，4 | 13，4 | 15，6 | 13，4 | 13，4 |
| Gemma | 14，4 | 14，3 | 14，4 | 13，3 | 16，5 | 12，2 | 12，2 |

At the three-position setting, Qwen has 5 responses that changed, with 2 affecting correctness. Gemma has 4 responses that changed, all 4 affecting correctness. At the five-position setting, both systems have 8 responses that changed. Even though both systems correctly answered 4 pairs when centered, **only 1 pair was jointly passed by both systems**. The development set contains only 8 responses, 4 pairs; at the five-position setting, Qwen correctly answered 2 clips, 0 pairs, while Gemma correctly answered 4 clips, 2 pairs.

For example, Qwen responds "liu yi" to test case `n08` B-side "liu si", correctly for center and right-shift by 1 pixel, but incorrectly for left-shift by 1 pixel, giving "liu si". Gemma responds "er" to test case `n05` A-side "er", correctly for center and left-shift by 1 pixel, but incorrectly for right-shift by 1 pixel, giving "er er". Both cases have no tied highest scores in decision paths. Other entries show ties; logs should retain such cases. This evaluates sensitivity to input presentation, without identifying a specific encoding layer, and without verifying human inkless writing.

```bash
.venv/bin/python -m experiments.placement_analysis
# Optional rerun using the above MLX environment and the same model file
for model in gemma qwen; do
  build/mlx/bin/python -m experiments.placement "$model" build/offset-replay || exit 1
done
.venv/bin/python -m experiments.placement_analysis --logs build/offset-replay > build/offset-replay.json
```

When viewing offline reference sheets, select "counting" and "synthesized pen". In the canvas table, expand the translation reference. A and B's responses are per-item results of the selected pair; the right side shows aggregated statistics across the full set. Main experiment: 1,800 trials, unified canvas: 256 trials, translation: 320 trials, total model calls: 2,376. Each includes replay and diagnosis; the total does not represent the number of independent questions.
