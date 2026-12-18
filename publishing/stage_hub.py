"""Stage the Harbor web card with absolute links to identical public files."""

import hashlib
import shutil
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "release/harbor/Motion2Meaning-Bench"
TARGET = ROOT / "build/hub-card/Motion2Meaning-Bench"
SNAPSHOT = "37f0fe946d136f1af56bf6ca0a140dc2ac4572cd"
WEB = "https://huggingface.co/datasets/InfronAI/Motion2Meaning-Bench"


def main():
    manifest = tomllib.loads((SOURCE / "dataset.toml").read_text())
    card = (SOURCE / "README.md").read_text()
    for name, route in (("concept.png", "resolve"), ("SOURCES.md", "blob")):
        if f"]({name})" not in card:
            raise ValueError(f"Missing relative link to {name}")
        card = card.replace(f"]({name})", f"]({WEB}/{route}/{SNAPSHOT}/{name})")
    TARGET.mkdir(parents=True, exist_ok=True)
    for entry in manifest["files"]:
        path = SOURCE / entry["path"]
        if "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest() != entry["digest"]:
            raise ValueError(path)
        shutil.copyfile(path, TARGET / entry["path"])
    shutil.copyfile(SOURCE / "dataset.toml", TARGET / "dataset.toml")
    (TARGET / "README.md").write_text(card)


if __name__ == "__main__":
    main()
