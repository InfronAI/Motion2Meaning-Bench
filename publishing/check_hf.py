"""Read the upload tree as an offline Hugging Face dataset."""

import argparse
import csv
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from datasets import Video, load_dataset
from huggingface_hub import DatasetCard


def verify(root):
    harbor = root / "harbor/Motion2Meaning-Bench"
    hub = root / "huggingface/Motion2Meaning-Bench"
    with (harbor / "catalog.csv").open() as f:
        rows = {r["task_id"]: r for r in csv.DictReader(f)}
    card = DatasetCard.load(hub / "README.md")
    assert card.data.license == "other" and card.data.configs[0]["config_name"] == "default"
    fields = {
        "task_id",
        "video",
        "media_sha256",
        "instruction",
        "vocabulary_json",
        "family",
        "mode",
    }
    with TemporaryDirectory() as temp:
        splits = load_dataset(str(hub.resolve()), cache_dir=temp)
        assert {k: len(v) for k, v in splits.items()} == {"dev": 196, "test": 524}
        for split, data in splits.items():
            assert set(data.features) == fields and isinstance(data.features["video"], Video)
            for example in data.cast_column("video", Video(decode=False)):
                name = example["task_id"]
                row = rows.pop(name)
                assert row["split"] == split
                assert all(example[k] == row[k] for k in ["mode", "family", "media_sha256"])
                assert hashlib.sha256(example["video"]["bytes"]).hexdigest() == row["media_sha256"]
                assert example["video"]["path"] == name + ".mp4"
                assert example["instruction"] == (harbor / name / "instruction.md").read_text()
                vocab = harbor / name / "environment/vocabulary.json"
                assert example["vocabulary_json"] == (
                    vocab.read_text().strip() if vocab.exists() else None
                )
            print("Verified", split, len(data), "embedded videos, instructions and vocabularies")
        assert not rows
    print("Dataset card and both video splits loaded locally. All tasks accounted for.")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    verify(parser.parse_args().root)
