---
pretty_name: Motion2Meaning-Bench
language:
  - en
  - zh
license: other
license_name: mixed
license_link: https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench/blob/main/SOURCES.md
size_categories:
  - n<1K
tags:
  - video
  - harbor
  - benchmark
  - lip-reading
  - sign-language
  - handwriting
  - gesture-recognition
configs:
  - config_name: default
    data_files:
      - split: dev
        path: data/dev.parquet
      - split: test
        path: data/test.parquet
---
# Motion2Meaning-Bench

Can a model tell two similar messages apart from motion alone? Each task gives
the agent **one silent video**. It must recover the message and write a short
transcript or description plus the facts that matter.

![Each clip is answered separately. A pair passes only if both answers match their own references.](concept.png)

## What the tasks cover

**720 tasks in 360 pairs** span 196 development clips and 524 test clips.

| Tasks | Clips | What to recover |
| --- | ---: | --- |
| Shared words and numbers | 144 | The same message from lips, signing or a moving pen |
| Lip reading | 128 | Mandarin syllables and sentences, or English GRID commands |
| Sign recognition | 304 | Isolated Chinese National Sign Language and Taiwan Sign Language entries |
| Touchless gestures | 48 | The action and its direction |
| Writing without ink | 96 | Facts such as time, quantity, direction or negation |

## Why pairs matter

A model that always gives the same answer can get one clip right and miss the
change. **A pair passes only when both clips pass.** For 48 shared messages we
also check whether the model succeeds in all three forms. The agent never sees
the other clips during a task.

## How scoring works

Read `/app/input.mp4` and write `text` and `facts` as JSON to
`/app/output/answer.json`. The offline verifier awards 1 for a valid answer
with exactly the expected facts after normalization, otherwise 0. Transcript
errors are reported separately. The diagram uses illustrative numbers.

A sample English GRID answer looks like this.

```json
{"text":"set green at c two now","facts":{"action":"set","color":"green","letter":"c","digit":"2"}}
```

## Try it

Browse the clips here or [download the complete Harbor dataset](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench/resolve/main/Motion2Meaning-Bench.zip).
Unzip it, enter `Motion2Meaning-Bench` and run one reference check with Harbor 0.28.0 and Docker.

```bash
harbor run -p . -a oracle -l 1
```

The oracle copies a public reference to check the setup. After a complete
single-attempt run, use `python3 score.py path/to/job` to report each split separately.

Instructions and field names are English. Some answers require Chinese.
Writing is synthetic and multi-digit recordings use joined clips.
This public benchmark is for diagnostics. See [sources and licenses](SOURCES.md).
