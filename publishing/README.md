# Build the English task release

The export is a separate distribution of the 720 public tasks. It preserves
the original clips, answers, controlled variants and development/test splits.
The English prompt and field schema use version `0.5.0-en.1`. Re-evaluate
models before comparing their performance under these instructions.

## Rebuild locally

Run from the repository root with Python 3.12, uv, FFmpeg and Docker.
Choose a fresh destination. The builders refuse to overwrite an existing one.

```bash
uv sync --locked --python 3.12
uv venv --python 3.12 build/hub-viewer
uv pip install --python build/hub-viewer/bin/python datasets==5.2.0 pyarrow==26.0.1

out=build/new-release
tasks="$out/harbor/Motion2Meaning-Bench"
card="$out/huggingface/Motion2Meaning-Bench"
.venv/bin/python -B publishing/build.py "$tasks"
HF_HUB_OFFLINE=1 build/hub-viewer/bin/python -B publishing/huggingface.py "$tasks" "$card"
.venv/bin/harbor lint --select ALL "$tasks"/m2m-*
.venv/bin/harbor run -p "$tasks" -a oracle --dry-run
.venv/bin/python -B publishing/check.py "$out" --media
HF_HUB_OFFLINE=1 build/hub-viewer/bin/python -B publishing/check_hf.py "$out"
```

Harbor's publisher looks for each task immediately under the dataset root.
The builder uses its own content hash algorithm via the installed Harbor
package. Always pass the directory to `harbor run -p` with this CLI version.

[The card template](TASK_CARD.md) is shared by both exports. The Hugging Face
builder adds its metadata and a download link. Parquet files contain the
video bytes and task instructions. An optional `vocabulary_json` field gives
the exact fixed vocabulary available to that task. The ZIP also contains
the verifier and public references. Use the ZIP for benchmark runs.

The source catalog is an allowlist. Do not add jobs, private recordings,
participant pages, model weights or unrelated research files. The
`labels.json` data holds the field mapping and Chinese language resources.
The release only translates field names. It keeps original response strings
and titles in data files. The checks replay archived predictions after
renaming their fields and reject incomplete or repeated trials in paired scoring.

Build checks run locally. Upload steps are separate. See the
[Harbor dataset guide](https://docs.harborframework.com/datasets/create-a-dataset)
and [Hugging Face dataset cards](https://huggingface.co/docs/hub/datasets-cards).
