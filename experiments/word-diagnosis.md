# Sensitivity of post-hoc lip reading results to conflict resolution strategies

December 18, 2026. After completion of the primary analysis, it was found that, under the same training volume, the lip-reading performance improved from 9/50 to an average of 13.1667/50. When all participants were excluded and the character "starving" was removed, the score dropped from 16/54 to 15.65/54. Both pathways involved changes in samples, vocabulary, trainers, and participant numbers. The following analysis focuses solely on differences within this batch of data and does not constitute independent validation; the primary results remain unchanged.

Compare only the original condition with equal-mix. Keep all other steps unchanged, and report hit rates and differences for both methods at each step. Do not use conflicting frames; neither use pre-excluded normal pairs.

1. reproduce 5 people 10 characters. retain training and output layers, exclude "hun" during statistics, fix subsequent evaluation steps to 5 people × 9 characters.
2. Keep cross-fit; mask "hè" only when highest score is selected. Remove "hè" from training and output, retrain nine characters. Perform the same removal and retraining for each of the other nine characters individually, and verify if the change is consistent.
3. Leave 5 speakers separately, replace one of the remaining 4 trainees previously excluded (Fwml), exhaustively try 4 substitutions and average equally. Keep training scale, test speakers, test characters, and condition combinations fixed. All nine characters of Fwml are correctly annotated. Additionally list cumulative results for each exclusion, with denominator varying by left-out speaker.
4. Original 5 remain with one held out; others and Fwml participate in training. Training set becomes 5, balanced splits increase from 6 to 20. Finally, Fwml's hold-out result is included for verification if 6-person, 9-character sensitivity analysis can be precisely reproduced.

Use only the fixed v0.4 lip-reading algorithm. For each fold and each item, verify correctness twice. Any exclusion follows predefined annotations or full enumeration order, without seeking optimal subsets. Step order may affect attribution.
