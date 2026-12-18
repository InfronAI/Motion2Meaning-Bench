"""Create the Hub dataset card, self-contained videos and portable Harbor archive."""

import argparse
import csv
import hashlib
import shutil
import stat
import zipfile
from pathlib import Path

from datasets import Dataset, Features, Value, Video

NAME = "Motion2Meaning-Bench"
CARD = """---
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
"""
INTRO = """## Try it

Browse the clips here or [download the complete Harbor dataset](https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench/resolve/main/Motion2Meaning-Bench.zip).
Unzip it, enter `Motion2Meaning-Bench` and run one reference check with Harbor 0.28.0 and Docker.

"""
FEATURES = Features(
    {
        "video": Video(),
        "task_id": Value("string"),
        "family": Value("string"),
        "mode": Value("string"),
        "instruction": Value("string"),
        "vocabulary_json": Value("string"),
        "media_sha256": Value("string"),
    }
)


def pack(folder, target):
    """Preserve executable scripts and the exact Harbor directory layout."""
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for f in sorted(folder.rglob("*")):
            if f.is_symlink():
                raise ValueError(f"Unexpected symbolic link {f}")
            if not f.is_file():
                continue
            info = zipfile.ZipInfo(
                NAME + "/" + f.relative_to(folder).as_posix(), (2026, 12, 18, 0, 0, 0)
            )
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if f.suffix == ".sh" else 0o644)) << 16
            archive.writestr(
                info, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6
            )


def record(folder, row):
    task = folder / row["task_id"]
    clip = (task / "environment/input.mp4").read_bytes()
    if hashlib.sha256(clip).hexdigest() != row["media_sha256"]:
        raise ValueError(task)
    vocab = task / "environment/vocabulary.json"
    return {
        "video": {"path": row["task_id"] + ".mp4", "bytes": clip},
        "task_id": row["task_id"],
        "family": row["family"],
        "mode": row["mode"],
        "instruction": (task / "instruction.md").read_text(),
        "vocabulary_json": vocab.read_text().strip() if vocab.exists() else None,
        "media_sha256": row["media_sha256"],
    }


def build(folder, target):
    target.mkdir(parents=True, exist_ok=False)
    (target / "data").mkdir()
    with (folder / "catalog.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    for split, n in (("dev", 196), ("test", 524)):
        subset = [record(folder, row) for row in rows if row["split"] == split]
        if len(subset) != n:
            raise ValueError(f"Unexpected {split} size")
        table = Dataset.from_list(subset, features=FEATURES)
        table.to_parquet(target / "data" / f"{split}.parquet", batch_size=32)
    pack(folder, target / f"{NAME}.zip")
    for name in (
        "LICENSE",
        "SOURCES.md",
        "ARPHICPL.TXT",
        "credits.json",
        "medians.json",
        "concept.png",
        "catalog.csv",
    ):
        shutil.copyfile(folder / name, target / name)
    readme = (folder / "README.md").read_text()
    body = readme.split("## Try it")[0] + INTRO + "```bash" + readme.split("```bash", 1)[1]
    (target / "README.md").write_text(CARD + body)
    (target / ".gitattributes").write_text(
        "".join(
            f"*.{ext} filter=lfs diff=lfs merge=lfs -text\n" for ext in ["parquet", "zip", "png"]
        )
    )
    with (target / "SHA256SUMS").open("x") as manifest:
        for f in sorted(target.rglob("*")):
            if f.is_file() and f.name != "SHA256SUMS":
                with f.open("rb") as stream:
                    print(
                        hashlib.file_digest(stream, "sha256").hexdigest(),
                        f.relative_to(target).as_posix(),
                        sep="  ",
                        file=manifest,
                    )
    print(f"InfronAI/{NAME} with {len(rows)} embedded videos and a Harbor ZIP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.source, args.target)
