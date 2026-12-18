# Release checks

2026-12-18 | English task distribution `0.5.0-en.1` | Local validation only

| Area | Result |
| --- | --- |
| Harbor 0.28.0 | All lint rules passed. The directory dry run resolved 720 tasks. The publisher found one dataset and 720 task directories. |
| Task integrity | 720 unique single-stream H.264 videos matched their original bytes. All tasks use a non-root agent, a pinned base image, a separate verifier and no runtime network. |
| Scoring | All 720 references earned 1 in the Python verifier. All 5,760 rejection checks earned 0. Reusing answer A on both clips gave 360/720 individual successes and 0/360 pairs. |
| Historical parity | Replayed 2,798 archived submissions. Renamed fact keys in 2,125 valid submissions. All recorded metrics matched. This does not measure model performance on the new English prompts. |
| Docker | 15 reference trials covered all task family and channel combinations. They passed with the same runtime files as the final release. The final ZIP also passed the README example and an empty submission scored 0. |
| Hugging Face | Loaded the card and both Parquet splits offline with Datasets 5.2.0. Checked all 196 development and 524 test videos, prompts and optional vocabularies against Harbor. |
| Archive | All 8,218 files matched the Harbor directory. After extraction, Harbor sync changed zero digests. |
| Language | English documentation, source code, comments and instructions. Chinese data includes transcripts, labels, vocabularies, normalization rules, stroke keys and original credits. |
| Sources | Verified 528 distinct source IDs against the public inventory. Reviewed the 40 Taiwan Sign Language source pages for titles, credit and license markings. See [source terms](harbor/Motion2Meaning-Bench/SOURCES.md). |
| Scope | No study inboxes, private recordings, credentials, run logs, development environments or model weights are included. No uploads were performed. Remote creation, write access and hosted rendering have not been tested. |

## Fingerprints

- Harbor content hash from the local manifest is `b5888b64ed28648e42a9c43547ec995978b04439b7e1a1536e2460c6ed083b20`.
- The Harbor ZIP contains 105,702,935 bytes. Its SHA-256 is `326c56c93c9e0281c73e46663b997ac60d16a089606de581d969ebfc76dddc40`.
- The [full checksum list](huggingface/Motion2Meaning-Bench/SHA256SUMS) covers the Hugging Face files.

## Local environment notes

The source workspace had no Git commit. Harbor printed a Git revision warning
while collecting provenance. The trials completed successfully. Use the
directory form of `harbor run -p` with the tested CLI. Passing a manifest
file directly failed its local dry run. Use a clean copy for testing to
avoid creating a job directory inside an upload folder.

[Upload instructions](PUBLISH.md) | [Project overview](README.md)
