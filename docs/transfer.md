# Testing new participants and recording conditions

This independent supervision experiment asks: after a system correctly reads three modalities on a fixed vocabulary, how many correct judgments does it retain when switching to a new signer, altering pen rhythm, or changing hand gesture camera view?

[Watch full test table](../reports/transfer.md) · [Originality and Limitations](../reports/review-v0.4.md) · [Launch local page](webui.md) · [Enter same-word swap](http://127.0.0.1:8765/#/data/transfer)

## How to read the page

Open release item `transfer.html` without network, model, or FFmpeg. Default shows new speaker and signer, 16 fixed categories, split processing. First view five totals, then select a person and a pair of characters. The numbers below each character show how many paths this group answered correctly. A triple correct match requires all three segments to be correct. For the same group and changed pairs, both paired characters must be recognized correctly to count as a full six-item match. After selecting "same person, changed condition", change "frame-by-frame comparison" from A to B to a word's original and new clips. Playback progress is proportionally aligned and cannot be used to infer actual action synchronization.

Page provides only 510 video clips with complete A/B pairs from independent testing and revalidation, plus official word recognition tasks and snapshots. Training set and single-clip recordings missing one side can be traced via the index below. URL retains filters and participant info; saved links return to the same pair. Page includes answers—do not share with blind readers.

## Design & Scoring

Shared with [Three-modalities word recognition task](scenes.md) using 16 characters and 8 semantic pairs. The original task bank is divided by character. Here, all subsets learn or evaluate the same vocabulary list, organized by participant. Only one video clip is input per session. The pen stroke ID in the synthesized output corresponds to a geometric transformation. They share the same character stroke midline and cannot be treated as independent writers. The following experimental clips must not be included in the official task count.

| Materials and approach | Lip reading | Pen | Sign language | number of clips | Purpose |
| --- | ---: | ---: | ---: | ---: | --- |
| [First development cycle](../experiments/transfer-protocol.md) | 32 | 32 | 32 | 96 | two examples per stream per character |
| [First round test](../data/transfer/index.jsonl) | 32 | 32 | 48 | 112 | first change of signer |
| [New participants revalidation](../data/replication/index.jsonl) | 95 | 32 | 80 | 207 | First round: retain new participants |
| [Same-person condition](../data/conditions/index.jsonl) | 80 | 32 | 80 | 192 | same word same person retest |
| [post-hoc retraining](../data/adaptation/index.jsonl) | 64 | 0 | 80 | 144 | add only first-round whisper and lateral sign language |
| total | 303 | 128 | 320 | 751 | 32 segments cited from original dataset, 719 new continuous segments added |

- [Personality replication plan](../experiments/replication-protocol.md) documents a revision prior to scoring. The standard pronunciation annotation for Fwml Section 79 is e4, with the vocabulary entry "ge e2". This item is neither released nor guessed in pronunciation. The main analysis includes 5 speakers with complete vocabulary, 2 types of pen, and 5 signers, totaling 192 clips. The sensitivity analysis removes "ge" and "lu" simultaneously from all speakers and expressions, retaining 6 speakers for a total of 182 clips; scoring still uses the original 16 categories. There is overlap between the two sets. 95 clips with fully matched lip-reading are listed as a separate task.
- [Same-person condition scheme](../experiments/conditions-protocol.md) Match balance group frame-by-frame to whisper, speed-edit, or left camera view. Preserve word, speaker, model parameters, mouth window, and pen geometry. Base speech and whisper come from two recordings. Spot-check reveals Fhy's lower lip in initial match nearly touches clipping boundary with new whisper Mwq, potentially affecting alignment. Among 80 sign sequences, 51 have differing frame counts between two views; signer 10's "man" has 15 frontal and 51 side views. Speed-edit pen retains all sample points; total 180 frames unchanged, extra repeats placed only in first or last third. Cannot infer pure vocalization modes or camera-view causality effects.
- Cross all 5 speech speakers, 2 pen users, and 5 sign language users to obtain 50 pairs; 50 pairs per word. For the three-modalities setup, the denominator is 16 × 50, and for paired comparison, it is 8 × 50. For three-modalities hit rate, the product of the hit counts per modality is used for validation. For the six tasks, first count how many individuals correctly identify both A and B across each modality, then multiply the three counts together. Cross-condition analysis requires first computing the intersection of correct identifications for the same individual under two conditions. Multiplying the per-modality accuracy rates and combining the correct identifications by different individuals will result in errors.
- Alignment check aligns semantic dimensions by permuting entire word pairs, preserving A/B correspondence and all signers. Statistic is the difference between original pair matches and mean after reordering. Three-way independent reordering; constant distribution shows no significant effect. Only 8 content pairs and few exchangeable permutations; high overlap among signer combinations. Per-person and per-pair deletions yield descriptive results.

## What did the classifier see

1. [First round](../experiments/transfer.py) applies only to the development clip training for each of the 16 [ridge regression](../m2m/motion.py) across three modalities. The time pyramid aggregates motion across segments 1, 2, and 4, while the unordered control aggregates only the full segment. Additionally, unordered, repeated mid-frames, and nearest development sample selection by frame count are used as controls. The unordered selection is determined by the SHA-256 hash of frame count and sequence number, while the time pyramid still uses the original training order.
2. [Personnel Reverification](../experiments/replication.py) Keep the original model. Additional methods are trained on the first 208 segments and tested on unseen signers. When comparing splitting strategies, use the same time pyramid with identical training volume as reference. The initial test clips have already been used to fit these new models and are no longer reserved as held-out sets.
3. [Route Method](../experiments/aligned.py) Estimate the mouth region from pixels, remove the static frames at both ends, and sample 5×3 luminance and chroma values at 16 time points, centering in time and normalizing. When comparing two sequences, allow a dynamic time warping with a bandwidth of 4; scale the exponential similarity using the average cost between training samples, then solve via regularized linear optimization. Among 27 configurations, only the first 64 mouth segments from the first round are used, with speaker left-out [selection](../experiments/lip_selection.py). Post-hoc [eight ablation](../experiments/lip_ablation.py) are listed separately. For writing, estimate contact from grayscale pen shadows; perform template matching on the normalized pen tip position and weighted contact temporal sequences. For sign language, directly use the expanded training set of unordered motion baselines.
4. [Condition Replication](../experiments/conditions.py) Check the model summary against the identical model from the previous round. When comparing the original clip with the variant, verify each entry by matching the same person, same word, A/B sides, and video summary. Report stable correct and stable incorrect responses separately. The primary result uses the highest score from the 16 categories. The auxiliary binary choice provides paired words only during scoring, without altering the model. Ties receive no score. The score belongs to the reference classifier and cannot be combined with the JSON scores submitted by multimodal generation models.

## Limitations of fine-tuning comparison

[Post-hoc training comparison](../experiments/adaptation-protocol.md) Uses exactly the same 384 segment out-of-sample clips to compare four methods. The first method retains all initial predictions. The second method modifies only the [pen handling](../reports/ink.md) to perform equal arc-length per stroke. The third method further trains the two categories of lip-reading and two camera-view Chinese National Sign Language from the first round participants jointly, without providing any conditions during inference. The fourth method builds separate models, allowing access to lip-reading and camera-view conditions during inference. The last two methods include an additional 144 segments from the first round participants, without adding new evaluation samples. These methods are only available on the web page for a fixed 16-word new participant and same-person changed condition page. The improvements in each method are not verified on independent, previously unseen content.

## Offline recalculation

The project root directory uses Python 3.12; environment details are available in [Main Description](../README.md). The first command does not load model weights and is independent of networks or FFmpeg. The remaining pixel recompute and media checks require FFmpeg, ffprobe, and a locked version of Pillow.

```bash
.venv/bin/python scripts/verify_transfer.py
.venv/bin/python scripts/verify_transfer.py --refit
.venv/bin/python -m experiments.transfer_data
.venv/bin/python -m experiments.transfer_data --replication
.venv/bin/python -m experiments.transfer_data --altered
.venv/bin/python -m experiments.transfer_data --training
.venv/bin/python -m experiments.transfer_tables
.venv/bin/python -m m2m offline build/transfer.html --family tasks-words --open-transfer
```

`--refit` From publishing video retraining, pilot selection, and frame-by-frame extraction, each clip is compared against four batches of original scores, post-hoc ablation, and 96 playback trajectories. The contact state of each trajectory is verified frame-by-frame against the ground-truth rendered state, with a pen position tolerance of 2 pixels. Alternatively, the `python -m experiments.transfer predict new-file.jsonl` command can output independent results, with module names respectively being `transfer`, `replication`, `conditions`, and `adaptation`. Scores are computed using each module's `score --input new-file.jsonl`. The file includes model, protocol, and index summaries. The model and scoring code are released together, and hash values do not verify third-party independent blind testing.

## Optional per-source verification

[Source File List](../experiments/transfer_sources.json) lists upstream file links, sizes, MD5, and isolated item SHA-256. For Mandarin, the [Audio-Visual Whisper Database in Chinese v2](https://zenodo.org/records/17424107) by Jian Zhou is used, selecting normal and whisper single-syllable utterances, with each utterance cropped using a fixed window, audio tracks removed, and encoded to H.264. For Chinese National Sign Language, the [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) by Siyuan Jing is used, selecting front and left image sequences from the Pics dataset, reencoded at 0.4 seconds per frame, with audio tracks removed. Both datasets are credited with source and modifications under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and the licensing details for sign language are additionally provided in [DataCite](https://api.datacite.org/dois/10.6084/m9.figshare.27261843.v3) and [Institutional Statement](https://lise.lsnu.edu.cn/kxyj/dbxcg2.htm). Pen strokes are generated by [Hanzi Writer Data 2.0.1 Midline](../data/strokes/README.md), as detailed in the [Wen Ding Public License](../data/strokes/ARPHICPL.TXT).

When rebuilding clips, place 20 ZIP files, `gloss.csv`, and `corpus.docx` in the same `build/archives` directory. Hand gesture Pics and Videos archives may share the same name; select Pics by file number. The following command only extracts specified members, verifies against upstream annotations and per-file SHA-256 hashes in the project, and excludes original files from the release package. Users who have already extracted files via the same path may skip the first command. Each build command requires the target directory to not exist.

```bash
.venv/bin/python scripts/transfer_sources.py build/originals --archives build/archives
.venv/bin/python scripts/transfer_sources.py build/originals
.venv/bin/python -m experiments.transfer_data --originals build/originals --output build/rebuilt-first
.venv/bin/python -m experiments.transfer_data --replication --originals build/originals --output build/rebuilt-people
.venv/bin/python -m experiments.transfer_data --altered --originals build/originals --output build/rebuilt-conditions
.venv/bin/python -m experiments.transfer_data --training --originals build/originals --output build/rebuilt-training
```

Verify all 304 TextGrid files and 320 hand gesture original image sets including isolated items. Retain individual SHA-256 AVI, TextGrid, or ordered image files locally for reconstruction; do not include full compressed package. This version extracts only the specified byte range from upstream ZIP and verifies target member CRC against source digest, without treating the upstream declared full package MD5 as valid for local full download. Re-encoding uses FFmpeg 9.0.2 with libx264; version differences may alter file bytes. First round requires byte-level consistency with original 32 segments. Strict replay uses released final clips.
