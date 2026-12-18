# Motion2Meaning-Bench release record

The English distribution `0.5.0-en.1` contains 720 tasks in 360 pairs. The
[local validation report](CHECKS.md) covers the checks before publication.

## Hugging Face Datasets

[Dataset and viewer](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench) ·
[Published snapshot](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench/tree/37f0fe946d136f1af56bf6ca0a140dc2ac4572cd) ·
[Download the Harbor archive](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench/resolve/37f0fe946d136f1af56bf6ca0a140dc2ac4572cd/Motion2Meaning-Bench.zip)

All 13 public files downloaded without credentials and matched the local
SHA-256 hashes. The viewer reported 196 development videos and 524 test
videos. The first video in each split returned MP4 data. The card links
to the concept diagram and the archive.

Archive SHA-256 is `326c56c93c9e0281c73e46663b997ac60d16a089606de581d969ebfc76dddc40`.
The archive includes answers. Keep it outside the agent environment during
evaluation.

## Harbor Hub

[Public task collection](https://hub.harborframework.com/orgs/infronai/datasets/Motion2Meaning-Bench/latest/readme)
was verified on 2026-12-18. Both `latest` and `0.5.0-en.1` resolved to Hub
version **1.0.1**, revision 2. Anonymous requests returned all 720 tasks and
eight supporting files. Every name and digest matched the local manifest.

Hub content hash is `8df2b0a247a6e4c898af6d8927c3e4f583c9cbfba54ddad0a515e685bb09ac60`.

A Docker check on revision 1 fetched `infronai/m2m-7fc2bab37c729f66`
through the public dataset and returned a valid oracle reward of 1.0.
This checks the execution path. It does not measure model performance.

Revision 2 only changed the web card links. Harbor resolved relative images
against the page URL. The [staging script](../publishing/stage_hub.py)
points the web card to the diagram and source notes in the pinned Hugging
Face snapshot. The public card now references the verified PNG. The ZIP
keeps relative links for offline use.

Run a single reference task with Harbor Framework 0.28.0 and Docker.

```bash
harbor run -d infronai/Motion2Meaning-Bench@0.5.0-en.1 -a oracle -l 1
```
