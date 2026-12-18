# Publish Motion2Meaning-Bench

The two local projects use the same 720 videos. Only the English task
distribution belongs on these Hubs. Never upload the research workspace,
job logs or participant materials. The release includes public reference
answers and identifiable source footage. Review the [source terms](harbor/Motion2Meaning-Bench/SOURCES.md)
and the intended public visibility before publication.

## Local checks

Run these commands from the source repository root. Use its virtual environment
to select Harbor Framework 0.28.0. The system may also have a different program
named `harbor`. Pass the directory containing `dataset.toml` to this CLI.

```bash
tasks=release/harbor/Motion2Meaning-Bench
dataset=release/huggingface/Motion2Meaning-Bench
.venv/bin/harbor --version
.venv/bin/harbor lint --select ALL "$tasks"/m2m-*
.venv/bin/harbor run -p "$tasks" -a oracle --dry-run
(cd "$dataset" && shasum -a 256 -c SHA256SUMS)
```

[Build and check instructions](../publishing/README.md) include media and scoring tests.

## Upload when ready

These commands publish externally. Use a fresh, scoped credential at the
interactive login prompt. Keep credentials out of the files and shell history.
Check for an existing repository, its visibility and your organization role.
The commands below request **public** visibility for new projects. Existing
repositories may retain their visibility.

### Harbor Hub

```bash
.venv/bin/harbor auth status
.venv/bin/harbor auth org list
.venv/bin/harbor publish release/harbor/Motion2Meaning-Bench --public --tag 0.5.0-en.1
```

The [manifest](harbor/Motion2Meaning-Bench/dataset.toml) names
`infronai/Motion2Meaning-Bench`. Publishing also registers the 720
`infronai/m2m-*` tasks. After publication, verify the task count and run
`.venv/bin/harbor run -d infronai/Motion2Meaning-Bench -a oracle -l 1`.

### Hugging Face Datasets

```bash
.venv/bin/hf auth login
.venv/bin/hf auth whoami
.venv/bin/hf upload InfronAI/Motion2Meaning-Bench release/huggingface/Motion2Meaning-Bench . --repo-type dataset --no-private
```

Check that the card renders its diagram, the download link works and the
viewer shows 196 development and 524 test videos. The ZIP contains the same
files as the Harbor directory. The viewer splits omit answers and pair sides.
References are available in the archive.

[Harbor publishing](https://docs.harborframework.com/datasets/create-a-dataset)
and [Hugging Face upload guide](https://huggingface.co/docs/huggingface_hub/guides/cli).
