# Can abrupt frame changes help reviewers check single takes?

**For locating review moments, cannot verify material authenticity.** In the public test set, 36 clips composed of single digits with lip and Taiwan sign language digits each showed at least one genuine seam, precisely localized at 59 out of 60 instances. Among 224 segments from original clips, 6 segments also triggered alerts. Without on-site verification, it's unknown whether the original clips were edited, making it impossible to estimate the true false positive or false negative rates during actual sampling.

[Prior plan](../experiments/screen-protocol.md) · [Sampling and Recalculation](../experiments/screening.py) · [Workbench implementation](../m2m/screen.py) · [How to replay](../docs/field.md)

## Sample and selection process

The marked `sequence` consists of 48 segments, from which 80 boundaries are derived by summing the actual frame counts of each original clip. The counting index represents the number of frames existing prior to the switch, with the interface displaying the next frame number starting from 1. No forward or backward tolerance is allowed. Additionally, all 320 segments from `recording` and 118 segments of lip-reading for newly introduced vocabulary are taken. Clips involving intentionally sparsely sampled sign language and all synthetic writing are excluded. When a segment number is reused multiple times, the hit count cannot be used for independent trial validation.

Resize each frame to 32 × 24. Compute d as the average of absolute pixel gray-level differences between adjacent frames. Only the baseline d ≥ 35 found no seams. New rule requires d ≥ 2 and d at least four times the median of the four nearest neighboring differences. Neighborhood excludes current difference; median lower bound is 0.5. When fewer than four neighboring differences exist, use only baseline. Trigger alert if either rule is met.

Thresholds derived from 96 single-frame segments in the development split. At 2x, 3x, and 4x scales, 23, 3, and 0 segments triggered alerts. First threshold meeting both overall alert rate ≤ 2% and per-stream ≤ 5% is 4. No splice samples or test scores used for threshold setting. Test set single-frame upper limit is set at 5% overall as planned; per-gesture operations reached 2/36; additional materials require per-stream verification.

| sample | single clip per prompt | at least one aligned frame | precise seam | number of hints at other locations in contact sheet |
| --- | ---: | ---: | ---: | ---: |
| Development total | 0/96 | 12/12 | 20/20 | 0 |
| Test lip reading | 3/98 | 18/18 | 30/30 | 0 |
| Test signs | 1/90 | 18/18 | 29/30 | 0 |
| Test gestures | 2/36 | None | None | None |
| Test total | 6/224 | 36/36 | 59/60 | 0 |
| New words: lip reading | 0/118 | None | None | None |

**Why is it being missed?** The hand-sign number starting with `c0aae263582cccf4` is indeed concatenated between frame 147 and frame 148. At this location, the value d is only 0.516, approximately 1.03 times the lower-bound local median. The two segments, which are nearly static, can be smoothly connected. In contrast, rapid local actions within a single original clip might trigger the rule. Review personnel must combine contextual information, filming records, and the original footage to make a judgment.

## Results vary with toolchain and re-encoding

- [First-round frame-by-frame data](screen-first-scores.jsonl) and [First-round results](screen-first.json) use FFmpeg 9.0.2's `scale=32:24:flags=area+accurate_rnd+bitexact,format=gray`. Testing at position 58/60, at least one localization achieved for 36/36 clips, with 6/224 original clips flagged. Differences in grayscale integer values appear after switching to Linux FFmpeg 7.0.2.
- After observing the above results, the grayscale calculation was revised. The original 8-bit brightness plane is retained, with Pillow BOX resampling, applying a fixed integer mapping from the limited range 16 to 235 to 0 to 255, with out-of-bounds clipping. This convention serves the current batch of YUV inputs. The threshold remains unchanged. The current [frame-by-frame data](screen-scores.jsonl) and [results](screen.json) have been cross-verified on both builds. Compared to the first round, only the input beginning with `fc0879f45b95f6a9` added a seam detection after frame 170. The table above shows the revised performance scores, subject to the limitation of having reviewed the test data.
- Also, all 486 segments were processed through a single pilot encoding. [Re-encoded frame difference](screen-intake-scores.jsonl) and [Position comparison](screen-intake.json) show that all prompt positions remain consistent. Here, only one set of encoding parameters was tested, and thus cannot be extrapolated to scenarios such as smartphone shake reduction, live streaming frame loss, different exposures, or cross-device editing.
- Verify additional annotations for adjacent display time intervals ≥ 250 ms, low motion, extreme darkness or brightness, and preview consistency. These signals are not included in the table above and are not automatically excluded. Organizers must still review on-site continuous recordings, attribution, authorization, occlusion, text in frame, sign naturalness, and legibility.

## Local recalculation

1. Analyze reconstruction from three released frame diffs, sources, frame counts, and official film summaries.   2. Re-decode current version.   3. Recalculate first and re-encoded passes, matching current FFmpeg and libx264 builds; prioritize first two steps across platforms.

```bash
.venv/bin/python -m experiments.screening
.venv/bin/python -m experiments.screening --decode
.venv/bin/python -m experiments.screening --decode --decode-first --reencode
```

Save each line of the reading file with input summary, diversity, actual frame count, boundaries, and sum of integer pixel differences. Divide by 768 to get average grayscale difference. New file can be generated via `--collect build/another-screen.jsonl`, and reencoded sampling with `--reencode`, both requiring the file to not exist yet.
