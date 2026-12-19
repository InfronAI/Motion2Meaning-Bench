# Parallel and repeated input verification in frame-level diagnosis

December 18, 2026. After reviewing the development results, an additional call to the test set indices is being made, and the output from this round has not yet been opened. No additional calls are being made here, and the greedy score is not being modified. The main comparison still proceeds according to [the original plan](video-protocol.md).

Development split identifies multiple tied top decoding steps. Records cover only the actual path taken; alternative branches have unknown subsequent scores. To distinguish quantized ties from clear errors, each boundary is checked segment by segment.

- Conservative counting includes only autonomous decoding of segments that were answered correctly and where all decisions have a unique highest score.
- Upper bound includes segments originally correct, as well as segments where the correct prefix is first misaligned but the correct option is still tied for highest. The latter indicates the record cannot exclude another tie-breaking rule succeeding. Even if the first step is correct, remaining digits may still be wrong. The upper bound is not a achievable score.
- Take intersection of A and B under the same principle within the same expression mode. Bounds are for recorded models, inputs, and quantization precision; assume identical scores for same prefixes, not sampling confidence intervals.
- Count first error. Wrong first character, wrong subsequent characters, early termination, extra digits — mutually exclusive with perfect accuracy. Only evaluate formal decoding without prefixes.

Verify repeated calls within the same system that have identical task descriptions and media byte summaries, identical input shapes, and enforced common prefixes. Additionally, for cases where autonomous output has exactly the specified prefix, compare the corresponding evidence call's common suffix trajectories. Report the number of inconsistencies without excluding anomalous entries. It is not sufficient to determine two inputs are equivalent based solely on the hash of the flattened pixel tensor. Dimensions, positions, and other processor parameters may all influence the outcome.
