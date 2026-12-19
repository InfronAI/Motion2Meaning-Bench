# Scenes, corpus, and participant splits

The nine new tasks in version 0.3 package traceable silent materials into 624 independent Harbor tasks. Additionally, there are two versions of synthetic handwriting, each containing 48 tasks. Each task delivers only one video. Pairing, cross-expression, and cross-perspective results are computed by the evaluator after inference.

## Three ways to express the same message

| example | Lip reading | Writing | Sign language | scoring |
| --- | --- | --- | --- | --- |
| [Cat and bird](../data/scenes/tasks-words.jsonl) | A speaker pronounces a Mandarin syllable | A synthetic pen writes a character | Sampled front-view frames of Chinese National Sign Language | Identify a word from 16 candidates |
| [15 and 51](../data/scenes/tasks-digits.jsonl) | Concatenated recordings of spoken Mandarin digits | A synthetic pen writes Chinese numerals | Concatenated Taiwan Sign Language digits | Recover the digits in order, including repetitions |

**Three-Modal Recognition** consists of 16 sets, each containing 3 tasks, covering categories such as animals, actions, properties, sensations, and materials. Isolated lip-reading for monosyllabic words lacks contextual information, and multiple characters may be difficult to distinguish based solely on visible gestures. The vocabulary list remains consistent throughout. The development set uses "cat," "bird," "full," and "soft," while the test set uses "geese," "donkey," "throw," "raise," "touch," "play," "hot," "dizzy," "wooden," "silver," "beautiful," and "chaotic." Each target character appears in only one subset. Stroke order, dictionary entries, and monosyllabic pronunciation are aligned with the same reference character. The expressers across the three modalities and the original durations may differ.

**Three-way digit recognition** covers 32 groups of 3 tasks. There are 8 single digits and 24 two- or three-digit sequences with changes in order, substitutions and repetitions. Development uses 1 and 5. Testing uses 2, 4, 6, 7, 8 and 9. Each split reuses individual clips with their original boundaries. The 48 multi-digit speech and sign clips test order recovery without natural transitions. They do not represent 48 independent continuous recordings.

![The same word across modalities](screens/words.png)

## Lip reading

- [Mandarin short sentences](../data/scenes/tasks-lip.jsonl) consists of 24 short sentences, each with 2 speakers. For each A/B pair, the comparison is conducted within the same speaker, for example, "Sun Ying flies a plane" versus "Xiao Bao catches a mouse." The main verbs are "fly" and "catch," with variations in subject and object. The response requirement is to transcribe the full sentence; the factual score evaluates only the main verb. The verb performance and transcription error rate can be analyzed side by side.
- [Pinyin Lip-Reading](../data/scenes/tasks-syllables.jsonl) contains 6 pairs, 12 characters, each character spoken once by 4 speakers. The pairs are:眯/蒙, 门/谋, 灭/妙, 李/柳, 农/能, 绕/肉. In each pair, the initials and tones are identical, but the rhyme is different. Raw `TextGrid` involves step-by-step verification of tonal pinyin. Each task features only one video clip, with the full 12-character sequence and their correct pronunciations provided in the prompt. The development and test sets share the same vocabulary list, partitioned by speaker. All participants use the same cropping frame for each task. Lip movements remain ambiguous, and the evaluation focuses on single-syllable recognition under a restricted vocabulary list.
- [English GRID cue](../data/scenes/tasks-grid.jsonl) has 16 pairs, for example `bin blue at l six now` and `bin blue at l three now`. Each pair differs only in numeric vocabulary, with two videos from different speakers. The test evaluates four factual dimensions: action, color, letter, and number, while also comparing six-word transcriptions. Differences in speaker introduce visual variations beyond just the numeric words.

![Mandarin lip reading](screens/lip.png)

## Sign language semantics and gesture operations

Sign language is a natural language. Here, semantic meaning is identified by language, while spatial operations are recognized by action and direction. The task involves only the content expressed in the video, without annotating or inferring the signer's hearing, speech abilities, or identity.

- [Chinese National Sign Language video](../data/scenes/tasks-csl.jsonl) Select 10 words, with each word expressed by 4 signers in both front and left camera angles, totaling 80 tasks. Retain the original video's frame count and frame rate: 74 clips at 50 fps, 6 clips at 25 fps. For interlaced material, output one frame per source frame with deinterlacing. Each modality preserves the spatial information of the face, upper body, and both hands.
- [Chinese National Sign Language frame extraction](../data/scenes/tasks-csl-sparse.jsonl) Uses an additional 24 words, for example, today versus yesterday, library versus gym, basketball versus football. 4 people × 2 camera angles, totaling 192 tasks. The raw material consists of 8 to 41 sequentially ordered images, each measuring 256 × 256 pixels, played at a rate of 0.4 seconds per frame. The 16 sign language sequences from the three-modalities task also employ this frame extraction method, each containing 12 to 22 images. Playback duration is determined by encoding settings and cannot be used to infer the actual action speed. The two sets of dual-view tasks differ in vocabulary, temporal sequence, and image size, making it impossible to estimate the independent impact of frame extraction based on these differences.
- Two groups of two-view tasks used the same vocabulary for cross-participant testing. First, each camera viewpoint was individually evaluated, followed by the calculation of the proportion of correct responses for the same word and same participant across both camera views. Pairing metrics assessed two different words from the same participant and the same viewpoint. Words with similar or related meanings may exhibit multiple differences in action.
- [Taiwan Sign Language (TSL)](../data/scenes/tasks-sign.jsonl) uses 32 independent lexical items, including "arrival and departure," "past and future." Items are scored based on similarity to given synonymous expressions. No verifiable person-level breakdowns are available, thus cross-participant generalization cannot be reported.
- [touchless gesture](../data/scenes/tasks-gesture.jsonl) Distinguish palm slide, two-finger slide, flat hand up-down, and push-pull. Left/right and up/down are judged from viewer's perspective; near/far from camera perspective. 12 effective combinations, each demonstrated by 4 participants. A/B toggle operation direction within the same signer, switched to different signer during testing. Task oriented toward human-computer interaction, independent of sign language understanding.

On the [writing task page](http://127.0.0.1:8765/#/tasks/m2m-40e735b042111db6), compare the three signers from the same camera angle. The clips play side by side at matching relative positions. Movements may start and end at different times.

![Two views of Chinese National Sign Language](screens/sign.png)

![Touchless gestures](screens/gesture.png)

Chinese National Sign Language and Taiwan Sign Language reported separately. Lexical matching may overlook acceptable translations. This version has not been evaluated for natural dialogue, continuous sign grammar, or independent contributions of facial non-hand cues or free translation quality. Expansion for real-world use requires participation of Deaf sign language users in design, translation, and review, see [data collection protocol](collection.md).

## Media list and split

[Material Table](../data/scenes/assets.json) 528 entries each with SHA-256, as per [problem statement recipe](../data/scenes) Associate `clips` one-to-one. Each independent source is presented exactly once. Multiple digits are reused in sequence from the same subset. Mandarin, GRID, Chinese National Sign Language, and gesture actions are globally cross-verified by upstream participant IDs, covering three-track and single-modality tasks. Two sign video camera views, two writing versions, and homograph hetero-speaker videos should not be treated as independent language samples.

| independent source | Quantity | development split number | test set id |
| --- | ---: | --- | --- |
| Mandarin | 120 | Fhy、Mdyf | Fdx、Mccy |
| GRID | 32 | s1、s4 | s16、s17、s2、s3 |
| Chinese National Sign Language, video | 80 | 04 | 01、02、03 |
| Chinese National Sign Language, ordered image set | 208 | 04 | 01、02、03 |
| Taiwan Sign Language | 40 | by term | Cannot verify signer overlap |
| operation gesture | 48 | User1 | User3、User4、User9 |

The number only holds meaning within its corresponding corpus. Each record of image material corresponds to an ordered set of images. `python -m m2m inventory` Verify the source summary, source attribution, episode reuse, known personnel segmentation, task fingerprint, decoded frame rate, and [audit record](../reports/audit). `python scripts/verify_media.py` Decode all actual clips and cross-check each item against the report and writing trajectory cache. See [comprehensive statistics](../reports/inventory.json).

## Source, License, and Modifications

[Source Table](../data/scenes/collections.json) Summarizes authors, licenses, and processing notes. Specific entry links and modifications for each new task are provided under `solution/SOURCES.md` and task details. All videos released are silent H.264 files after removal of audio tracks, subtitles, container metadata, and other information; the original compressed packages are not included in project releases.

1. Jian Zhou, Anhui University, 2025, [An Audio-Visual Whisper Database in Chinese, v2](https://zenodo.org/records/17424107), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Under normal conditions, the mouth region is fixed and cropped at 480 × 320, 30 fps. A total of 120 clips, including short sentences, single syllables, and digits. The number of frames in the original AVI header may exceed the actual decodable frames; the list is based on fully decoded results.
2. Martin Cooke, Jon Barker, Stuart Cunningham, Xu Shao, 2006, [The Grid Audio-Visual Speech Corpus](https://zenodo.org/records/3625687), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Select sentence pairs based on word-level alignment, fix the mouth region, resize to 480 × 320, 25 fps.
3. Siyuan Jing, Leshan Normal University, 2025, [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3). License basis [Leshan Normal University Laboratory Release Notes](https://lise.lsnu.edu.cn/kxyj/dbxcg2.htm) as specified under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [File Number and Upstream Abstract](../data/scenes/national.json) differentiates between Video and Pic compressed packages. After deinterlacing, videos are resized to 640 × 360; images are retained in original order at 256 × 256. Lexical meanings are derived from `gloss.csv`, with item numbers removed.
4. Wu Jiayu, Lin Yaxiu, file entry for Qiyan Limited Company, National Cultural Memory Repository, [Taiwan Sign Language Heritage Examples](https://tcmb.culture.tw/zh-tw/detail?id=657959&indexCode=Culture_Media). Selected target examples from [CC BY 3.0 TW](https://creativecommons.org/licenses/by/3.0/tw/) +, see [original page links for each term](../data/scenes/assets.json). Retain full motion and display ratio, 480 × 360. Source clip at approximately 29.97 fps, retain each decoded frame, encoded at 30 fps. Eight digits used for three-modal reporting.
5. Simone Porcu, Alessandro Floris, Luigi Atzori, 2025, [Dataset for Dynamic Hand Gesture Recognition Systems](https://zenodo.org/records/16040322), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retains primary actions with minimal start and end margins, 640 × 360, 30 fps. Direction labels follow the definition of the project's video frames.
6. synthetic pen using [Hanzi Writer Data 2.0.1 stroke order](../data/strokes/README.md), licensed under [Arphic Public License](../data/strokes/ARPHICPL.TXT) No cumulative strokes displayed; pen tip color indicates down and up strokes.

## Reconstruct from task or source file

Use a new output directory. Execute the following command at the project root: `--packaged` verifies and reuses a complete set of released MP4s, reconstructs tasks according to the recipe, without re-downloading the original corpus.

```bash
.venv/bin/python -m m2m scene tasks-csl build/csl-copy --packaged tasks-csl
.venv/bin/python -m m2m check build/csl-copy/dev
.venv/bin/python -m m2m audit build/csl-copy/test
diff -qr tasks-csl build/csl-copy
```

To revalidate upstream materials, list the relative paths required for local archiving. Retrieve the corresponding files from the specified sources and place them in `build/archives/`. Compressed packages for Chinese National Sign Language should be named by file ID to avoid naming conflicts. Taiwan Sign Language sources are independent videos and must be placed in `build/originals/` according to the listed paths. The extraction tool reads only local files and verifies the summaries of selected entries. Use `--split dev` to check only development materials; full reconstruction requires two splits.

```bash
.venv/bin/python scripts/sources.py --suite tasks-csl
.venv/bin/python scripts/sources.py --suite tasks-csl --archives build/archives --originals build/originals
.venv/bin/python -m m2m scene tasks-csl build/csl-from-source --originals build/originals
diff -qr tasks-csl build/csl-from-source
```

[Compiler](../m2m/compile_scenes.py) Verifies all required source clips prior to rendering. Each frame's image group is concatenated in order, with file sequence numbers starting from 00001, and the SHA-256 hash of each frame is computed sequentially, followed by a final SHA-256 hash. Duplicate videos are rejected upon generation. Both paths of the project have been cross-verified file by file under FFmpeg 9.0.2 and libx264 environments. Byte-level re-encoding may vary due to tool versions or platforms, resulting in changes to the output clip's hash. Strict reproduction is required when using `--packaged`.

Originally two synthetic datasets; generated using the following commands. After modifying the corpus, recipe, normalization rules, generator, or encoder, reindex, audit, and record experiments for the new version to avoid reusing old fingerprints.

```bash
.venv/bin/python -m m2m synth build/standard
.venv/bin/python -m m2m synth build/matched --controlled
.venv/bin/python -m m2m check build/matched/test --pairs data/pairs.jsonl
```
