# Training across recording conditions

2026-12-18. Known [condition recheck](conditions-protocol.md) 16-category routing under new conditions: 0/800 for three-way full match, also known [equal arc-length stroke experiment](ink-protocol.md) Can address the synthesis speed-variation issue here. Prior to adding portrait conditions in training or scoring, establish this counterpoint. Goal is to distinguish alignment issues at test time from the absence of similar conditions during training. Test clips and partial analyses are already public—this is a post-hoc intervention and does not count as a third independent validation.

## Keep unchanged

Use balanced group of 192 original and 192 new conditions, no new speakers, no new words, no test predictions to select new hyperparameters. Training uses only first-round speakers and P1 to P4. First-round 4 speakers add same-numbered whisper, 5 signers add same-word left. Retain original mouth bounding boxes, labels, and all valid records, target 64 and 80 segments. Check with tonal pinyin orentry. If per-record conflicts with lexicon, isolate; list valid training count, no change to test set. Classifier reads single video frame-by-frame from pixels, no access to other version.

## Comparison

1. Keep the original model and score of the first 208 segments.
2. Only swap pen classifier using arc-length-based inner product. Classes with different stroke counts are ranked after all classes with the same stroke count; tied highest scores do not receive bonus. Lip and sign movements share original scores.
3. Add face condition training in item 2. Fuse spoken and whispered conditions into a single lip model under the same setup. Fuse two sign language camera views into a single unordered motion model. During inference, do not provide condition labels; reevaluate the original and new batches separately. This condition also increases the number of training examples.
4. Allow reasoning with known lip or sign camera conditions in item 2. Original recording uses original scores; whisper uses only the first speaker's whisper template; lateral sign uses only the first speaker's lateral training. Compared to item 3, additional condition categories are required. This item cannot be used as an automatic recognition result. Both pen speeds use equal arc length method.

Primary metric is the number of single and triple-path correct predictions for the same word under two conditions by the same signer, additionally reporting original condition, new condition, and full A/B matching. 16-word classes, using the same 50 signer combinations. Report all pre-defined methods without post-hoc selection. Except for new training and equal-arc algorithms, no adjustments to template extraction, cropping, normalization, thresholding, or scoring. All results are limited to the existing corpus and synthesizer and require validation with new signers and independent new content.
