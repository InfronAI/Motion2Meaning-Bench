# Motion2Meaning-Bench

One silent video, one independent answer. Can a model read a change in a
number, a direction or a message from motion alone?

![Answer each clip independently and require both answers to pass.](harbor/Motion2Meaning-Bench/concept.png)

The benchmark contains **720 clips in 360 pairs**. It covers lip reading,
isolated signs, touchless gestures and synthetic writing without ink.
For 48 messages it tests the same content through lips, signs and a moving
pen. This makes it possible to check whether successes carry over between
different forms of expression.

The verifier compares the complete set of normalized facts. A pair counts
only when both answers pass. Transcript errors are measured separately.

## Choose the upload directory

| Destination | Local project | Contents |
| --- | --- | --- |
| Harbor Hub | [infronai/Motion2Meaning-Bench](harbor/Motion2Meaning-Bench/README.md) | Pinned manifest, 720 runnable tasks and scoring tools |
| Hugging Face Datasets | [InfronAI/Motion2Meaning-Bench](huggingface/Motion2Meaning-Bench/README.md) | Dataset card, embedded videos and the [Harbor ZIP](huggingface/Motion2Meaning-Bench/Motion2Meaning-Bench.zip) |

Upload only the corresponding project folder. Both contain public answers.
Keep the benchmark separate from blind studies.

[Published versions](PUBLISHED.md) | [Verification results](CHECKS.md) | [Upload commands](PUBLISH.md)

## Restore the Hugging Face files after cloning

Run `sh release/github/restore.sh` from the repository root before using the
Hugging Face directory. The script copies the PNG and Parquet files, joins
the two ZIP parts and verifies the entire directory against SHA256SUMS.
It preserves existing files and needs no network access or Git LFS.
