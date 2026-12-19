"""Stage a new Harbor dataset from the 22 frozen public task splits only."""

import argparse
import csv
import hashlib
import json
import re
import shutil
import tomllib
from collections import Counter
from pathlib import Path

import toml
from harbor.cli.add import _resolve_local_task
from harbor.models.dataset.manifest import DatasetFileRef, DatasetInfo, DatasetManifest
from harbor.models.task.task import Task
from prompts import instruction

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAME = "Motion2Meaning-Bench"
ORG = "infronai"
VERSION = "0.5.0-en.1"
LABEL = json.loads((HERE / "labels.json").read_bytes())
KEYS = {v: k for k, v in LABEL["keys"].items()}
FAMILIES = {
    "tasks": "writing",
    "tasks-controlled": "controlled",
    **{
        f"tasks-{k}": k
        for k in (
            "csl",
            "csl-sparse",
            "digits",
            "grid",
            "gesture",
            "lip",
            "sign",
            "syllables",
            "words",
        )
    },
}
ASSETS = json.loads((ROOT / "data/scenes/assets.json").read_bytes())
SOURCE = json.loads((ROOT / "data/scenes/collections.json").read_bytes())
NOTES = {
    "mandarin": "Normal Mandarin speech. Cropped to the mouth.",
    "grid": "Selected with word alignments and cropped to the mouth.",
    "gestures": "Trimmed around the action, resized without mirroring and labeled by screen direction.",
    "tsl": "Preserved the full sign and display aspect ratio. Re-encoded at 30 fps.",
    "csl": "Deinterlaced and resized to 640 x 360. Removed sense numbers from the gloss.",
    "csl_sparse": "Encoded ordered 256 x 256 frames at 0.4 seconds each. Removed sense numbers from the gloss.",
}
TSL_TITLES = dict(
    zip(
        sorted(k for k, v in ASSETS.items() if v["dataset"] == "tsl"),
        [
            "Taipei",
            "Leave or drive away",
            "Two years",
            "Announce",
            "Tainan",
            "Run",
            "Ten",
            "Six",
            "University",
            "Doctorate",
            "Five",
            "Eight",
            "Introduce",
            "Drink",
            "Look",
            "Later or in the future",
            "You",
            "Come",
            "Clap",
            "Make a phone call",
            "Wait a moment",
            "Happy",
            "Think",
            "Before or in the past",
            "Twenty",
            "Friend",
            "Seven",
            "Nine",
            "Seventy",
            "Four",
            "Eighty",
            "One",
            "Two",
            "Self",
            "Be ill",
            "Understand or know",
            "Listen",
            "I",
            "Three years",
            "Eat",
        ],
        strict=True,
    )
)
STROKES = """Synthetic motion rendered from [hanzi-writer-data 2.0.1](https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz),
based on [Make Me a Hanzi](https://github.com/skishore/makemeahanzi).
On 2026-12-16 the project selected stroke centerlines and combined them without
changing their coordinates. The pen interpolates these points without leaving ink.
The dataset includes the modified coordinate data and the Arphic Public License."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(file, obj):
    file.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
    )


def translated(gold):
    """Rename schema fields without changing the transcript, facts or alias values."""
    result = {
        "text": gold["text"],
        "facts": {KEYS[k]: v for k, v in gold["facts"].items()},
        "target": KEYS[gold["target"]],
    }
    if "rules" in gold:
        rules = gold["rules"]
        if set(rules) - {"slots", "aliases"}:
            raise ValueError("Unknown normalization rule")
        out = {"slots": [KEYS[k] for k in rules["slots"]]}
        if "aliases" in rules:
            out["aliases"] = {KEYS[k]: v for k, v in rules["aliases"].items()}
        result["rules"] = out
    return result


def credit(key, item=None):
    source = SOURCE[key]
    link = source["link"]
    title = source["title"].replace(" · ", " - ")
    creators = ", ".join(re.findall(r"[ -~]+", source["credit"].split(chr(183))[0].strip()))
    if key == "tsl":
        creators = (
            "Wu Jia-yu and Lin Ya-xiu. Cataloged by Qi Yan Co., Ltd., Taiwan Cultural Memory Bank"
        )
        title = "Taiwan Sign Language Vocabulary"
        if item:
            link = ASSETS[item]["link"]
            title += " - " + TSL_TITLES[item]
    if key.startswith("csl"):
        creators += ". [Version 3 rights record](https://api.datacite.org/dois/10.6084/m9.figshare.27261843.v3)"
    return (
        f"[{title}]({link}) by {creators}. [{source['license']}]({source['terms']}). {NOTES[key]}"
    )


def sources(row):
    clips = row.get("clips", [])
    if not clips:
        if row["mode"] != "write":
            raise ValueError("Missing source video")
        return STROKES
    parts = []
    for item in clips:
        asset = ASSETS[item]
        parts.extend(
            (credit(asset["dataset"], item), f"Source `{item}`, SHA-256 `{asset['sha256']}`.")
        )
    if len(clips) > 1:
        parts.append("Joined the listed isolated digit clips in order.")
    parts.append("Silent H.264 derivative. Audio and container metadata removed where present.")
    return "\n\n".join(parts)


def export_task(folder, origin, row, family):
    name = row["name"]
    if not re.fullmatch("m2m-[0-9a-f]{16}", name):
        raise ValueError("Unexpected source ID")
    source = origin / name
    video = (source / "environment/input.mp4").read_bytes()
    if digest(video) != row["sha256"] or name != "m2m-" + row["sha256"][:16]:
        raise ValueError(f"Changed media in {name}")
    gold = json.loads((source / "tests/gold.json").read_bytes())
    ref = json.loads((source / "solution/reference.json").read_bytes())
    if gold != {k: row[k] for k in ("text", "facts", "target", "rules") if k in row} or ref != {
        "text": gold["text"], "facts": {KEYS[k]: v for k, v in gold["facts"].items()}
    }:
        raise ValueError(f"Source reference mismatch in {name}")
    release = translated(gold)
    config = tomllib.loads((source / "task.toml").read_text())
    cfg = config["task"]
    cfg.update(name=f"{ORG}/{name}", version=VERSION)
    cfg["keywords"] = list(dict.fromkeys([*cfg["keywords"], family, row["split"]]))
    if row["mode"] == "write":
        cfg["description"] = "Read a message from a synthetic pen moving without ink."
    config["metadata"].update(family=family, split=row["split"], protocol="english-v1")
    config["agent"]["user"] = "participant"
    if (
        config["environment"]["network_mode"] != "no-network"
        or config["verifier"]["environment_mode"] != "separate"
    ):
        raise ValueError("Expected a separate offline verifier")
    task = folder / name
    task.mkdir()
    for directory in ("tests", "solution", "environment"):
        (task / directory).mkdir()
    (task / "task.toml").write_text(toml.dumps(config))
    (task / "instruction.md").write_text(instruction(family, row["mode"]))
    (task / "environment/input.mp4").write_bytes(video)
    dockerfile = (HERE / "Dockerfile").read_text()
    vocab = LABEL.get({"gesture": "gestures"}.get(family, family))
    if family in ("words", "syllables", "gesture"):
        dump(task / "environment/vocabulary.json", vocab)
        dockerfile += "COPY vocabulary.json /app/vocabulary.json\n"
    (task / "environment/Dockerfile").write_text(dockerfile)
    dump(task / "tests/language.json", LABEL["language"])
    dump(task / "tests/gold.json", release)
    dump(task / "solution/reference.json", {k: release[k] for k in ("text", "facts")})
    (task / "solution/SOURCES.md").write_text("# Source and changes\n\n" + sources(row) + "\n")
    if row["mode"] == "write":
        shutil.copyfile(ROOT / "data/strokes/ARPHICPL.TXT", task / "solution/ARPHICPL.TXT")
    shutil.copyfile(HERE / "grade.py", task / "tests/grade.py")
    for script in ("solution/solve.sh", "tests/test.sh"):
        shutil.copyfile(source / script, task / script)
        (task / script).chmod(0o755)
    Task(task)
    return _resolve_local_task(task)


def build(folder):
    folder.mkdir(parents=True, exist_ok=False)
    manifest = DatasetManifest(
        dataset=DatasetInfo(
            name=f"{ORG}/{NAME}",
            version=VERSION,
            description="Read silent videos and distinguish closely related messages.",
            keywords=[
                "video",
                "visual-speech",
                "sign-language",
                "gesture",
                "handwriting",
                "paired-evaluation",
            ],
        )
    )
    catalog = []
    used = set()
    for part in ("dev", "test"):
        for dirname, family in FAMILIES.items():
            origin = ROOT / dirname / part
            for line in (origin / "index.jsonl").read_text().splitlines():
                row = json.loads(line)
                if row["split"] != part:
                    raise ValueError("Unexpected split")
                ref = export_task(folder, origin, row, family)
                manifest.tasks.append(ref)
                used.update(row.get("clips", []))
                catalog.append(
                    {
                        "task_id": row["name"],
                        "split": part,
                        "family": family,
                        "mode": row["mode"],
                        "pair": row["pair"],
                        "take": row["take"],
                        "side": row["side"],
                        "media_sha256": row["sha256"],
                    }
                )
    if (
        used != set(ASSETS)
        or len(used) != 528
        or Counter(r["split"] for r in catalog) != {"dev": 196, "test": 524}
    ):
        raise ValueError("Incomplete dataset")
    with (folder / "catalog.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(catalog[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(catalog)
    shutil.copyfile(HERE / "TASK_CARD.md", folder / "README.md")
    for name in ("concept.png", "score.py"):
        shutil.copyfile(HERE / name, folder / name)
    for name in ("medians.json", "ARPHICPL.TXT"):
        shutil.copyfile(ROOT / "data/strokes" / name, folder / name)
    dump(
        folder / "credits.json",
        {
            "collection": "Taiwan Sign Language Vocabulary",
            "credit_as_published": SOURCE["tsl"]["credit"],
            "license": SOURCE["tsl"]["license"],
            "entries": [
                {"id": k, "title_as_published": ASSETS[k]["title"], "url": ASSETS[k]["link"]}
                for k in sorted(TSL_TITLES)
            ],
        },
    )
    license_text = (ROOT / "LICENSE").read_text().partition("\n---")[0].rstrip()
    (folder / "LICENSE").write_text(
        license_text
        + "\n\nThe MIT license applies to project code. See SOURCES.md for data terms.\n"
    )
    (folder / "SOURCES.md").write_text(
        "# Sources and changes\n\nEach task lists its sources in `solution/SOURCES.md`. "
        "Audio and container metadata were removed where present. Multi-digit sequences combine isolated clips. "
        "Original Taiwan Sign Language titles and creator names are in `credits.json`.\n\n"
        + "\n\n".join(credit(k) for k in sorted(NOTES))
        + "\n\n"
        + STROKES
        + "\n"
    )
    for p in sorted(folder.iterdir()):
        if p.is_file() and p.name != "README.md":
            manifest.files.append(
                DatasetFileRef(path=p.name, digest="sha256:" + digest(p.read_bytes()))
            )
    (folder / "dataset.toml").write_text(manifest.to_toml())
    print(manifest.dataset.name, manifest.unique_task_count, manifest.compute_content_hash())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="New Harbor dataset directory")
    build(parser.parse_args().target)
