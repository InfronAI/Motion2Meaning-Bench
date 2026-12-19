# 300 real-world video segments with human annotation and verification

Public three-way blind reading and 384-segment continuous number reporting private pipeline in [another operating guide](studies.md).

Here, we separately plan to film each of the 48 long messages in Mandarin, live inkless writing, and natural sign language. The lip-reading, sign language lexicons, operational gestures, and three-modality sub-tasks available directly in v0.3 are described in [Scene Description](scenes.md). The 300 records in this plan remain to be filmed and reviewed and are not included in the publicly available task count.

[Shot List](../data/pilot/review.csv) Each row represents a segment of video to be recorded. The table contains only the planned and blank review fields. Generate a work copy under `private/`. The original footage and completed table will not be uploaded to the public repository.

**v0.5 adds segment-by-segment filming, independent interpretation, acceptance certification, video replay, and full-sentence blind reading.** It is recommended to follow the [Offline Operation Form](field.md). The following `pack` serves as an existing entry point compatible with MP4 and CSV files. The new workflow can begin with acceptance of the 84-segment development phase, and then determine whether to activate testing, using `--message-suite` to verify the majority consensus on complete factual content.

## How to allocate 300 segments

Each change type consists of 4 pairs of tasks: 1 pilot pair and 3 test pairs. For each pair, A and B maintain all other facts unchanged. For example, "print twelve copies" and "print twenty copies" differ only in quantity. This version uses separate tasks and participants to reduce cross-set memory.

| Scope | Question | Per stream assignment | video stream | three-view video |
| --- | --- | --- | ---: | ---: |
| Dev | 6 pairs | 2 speakers record 12 clips each, 3rd speaker records q01, t01 together for 4 clips | 28 | 84 |
| Test | 18 pairs | 2 people each record 36 clips | 72 | 216 |

This is the specific allocation of the original design total volume. The additional 12 segments are placed in the development set, with exactly 36 segments per category in the test set. Participants are assigned separately per modality; no requirement exists for the same individual across the three modalities. Each participant uses a cross-modal stable anonymous code, and no participant is repeated across the two sets. Due to limited sampling scale, we cannot claim broad representativeness of the population or dialects based on this data.

## Shot taking steps

1. Run `.venv/bin/python -m m2m plan private/plan`. The `messages.jsonl` file in the directory contains turn-by-turn reference answers, `schedule.jsonl` provides full pairings and roles, and `review.csv` is organized by role with prompts in random order. When prioritizing writing, only generate `--mode write`. Existing review sheets will not be overwritten.
2. Explain video purpose, visible facial and hand information, data retention period, withdrawal method, access rights, and external inference service usage to participants. Separate consent records from identity mapping. Record only after active participant consent, and use only within agreed scope. Use fictional daily messages.
3. Assign participants by `actor`. The same actor performs the entire role. Different actors in the same modality and split are performed by different people. Fill in `participant` for each row. Only use 1 to 48 characters consisting of letters, digits, hyphens, or underscores. Case is ignored.
4. Provide step-by-step prompts; exclude prompt cards, phones, and screens from the frame. Maintain consistent camera angle, lighting, background, clothing, and equipment for both participants. Record natural, independent performances. Retain a few static start/end frames to avoid cutting off gesture onset or offset. Do not concatenate words. Recommend 1080p, 30 or 60 fps, fixed camera. Turn off microphones at source.
5. Name each video as `recordings/<clip>.mp4`, where `clip` is the 16-digit string from the table. Retake if recording error occurs; do not show correct answers in the frame.

| modality | observation region | need to verify |
| --- | --- | --- |
| lip | Frontal and complete lip movements | Spoken at natural Chinese pace, with clear lip movements. Avoid subtitles, reflection cues, or exaggerated pronunciation. |
| write | grip, pen, wrist, motion range | Blank paper, no ink traces. Use a barrier or trim to hide the pen tip and contact point; inspect paper for pressure marks and reflections. Write continuously and fully, withoutprompting character count. |
| sign | hands, face, upper body, and full gesture space | Designed and reviewed by Deaf sign language users, expressing meaning in natural Chinese sign language. Allows varied word order, checks for numbers, time, and non-hand negation markers, retains natural lip movements. |

## Review and packaging

After independent verification of each segment, fill in the three columns based on actual circumstances. The three columns will be bundled only if `yes`.

- `consent` indicates participants have agreed to the usage.
- `visual_ok` indicates per-segment verification of visual conditions such as text, handwriting, pen tip, and image completeness.
- `meaning_ok` indicates the reviewer independently verifies that key facts align with the prompt. Sign language must be interpreted by proficient users. Ambiguous, missing time, confused spatial details, or negation require re-recording.

```bash
.venv/bin/python -m m2m pack private/pilot \
    --recordings recordings --review private/plan/review.csv
.venv/bin/python -m m2m check private/pilot/dev
.venv/bin/python -m m2m check private/pilot/test
```

`pack` and `plan` use the same `--mode` and `--pairs`. The script validates files, enforces inter-speaker isolation, and reviews records. Then it transcodes only the first regular video stream, removes audio, soft subtitles, chapter markers, and source metadata, outputting H.264 MP4. Output must have at least 320 pixels on the shorter side, at least 20 fps average, multiple frames, no extra streams. Identical outputs cannot be reused. On failure, no partial data is released; the target directory must be new.

The system cannot determine the validity of subtitle burning, pen obstruction, naturalness of sign language, identity of the person, or their consent. After packaging, the video clips must be reviewed again, and the task logs, assignments, and original data must be properly preserved. Before formal evaluation, a separate evaluator must conduct a blind test, recording disagreements and reasons for retakes; only after freezing the version should the model be evaluated.

## Expand the dataset

Each JSONL record describes a pair of items. Here is a set of examples directly usable for human annotation.

```json
{"id":"q05","split":"dev","dimension":"quantity","template":"摆好{}把椅子","variants":[["八","8"],["十","10"]],"facts":{"事项":"摆好","对象":"椅子","单位":"把"},"takes":2}
```

`template` A placeholder denotes a unique variable phrase. `variants` Successively provide the surface texts and standard values for A and B. `facts` Only record shared facts. `quantity/time/direction/negation/correction/location` Corresponding target key see [Directory Implementation](../m2m/catalog.py). Corrected tasks must also include "original time" in the shared facts. `takes` Specify the number of participants per modality, defaulting to 2. After replacing the question bank, generate a new worksheet and verify that test messages do not appear in the public or development sets.

## Check site progress

Run one of the following commands from the warehouse root directory, using the directory generated by `plan` and the local video directory.

```bash
.venv/bin/python -m m2m progress private/plan --recordings recordings
.venv/bin/python -m m2m web --plan private/plan --recordings recordings
```

[Data Overview](http://127.0.0.1:8765/#/data) Default only lists public plan count. After local progress is enabled, aggregate non-empty file counts, participant code completion, and review/readiness by modality and split. This entry outputs only counts and conflict types, does not read video frames, nor displays participant IDs, filenames, or directory paths. Does not mark as packable if anonymous identity or role conflicts exist. Readiness checks file existence and review fields; video encoding, frame rate, and duplicate videos are verified during the `pack` stage.

After packaging, you can locally check live tasks with `.venv/bin/python -m m2m web --suite private/pilot --no-snapshots`. This will provide the local evaluation interface with full videos, questions, and answers. Do not forward or make this service public.
