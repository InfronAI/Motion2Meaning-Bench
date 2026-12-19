"""Balanced word inventory for the separate, closed-vocabulary transfer study."""

import argparse
import csv
import hashlib
import json
import re
import tempfile
from pathlib import Path

from m2m.audit import probe
from m2m.build import inspect_video
from m2m.catalog import ROOT, dump, read_index
from m2m.compile_scenes import centered_motion, compose, frames_digest
from m2m.grade import _unique
from m2m.scenes import DATA, WORD_BANK, assets
from m2m.synthetic import render

FOLDER = ROOT / "data/transfer"
REPLICA = ROOT / "data/replication"
ALTERED = ROOT / "data/conditions"
ADDITIONAL = ROOT / "data/adaptation"
PARTS = {
    "dev": {"lip": ("Fhy", "Mdyf"), "write": ("P1", "P2"), "sign": ("04", "05")},
    "test": {"lip": ("Fdx", "Mccy"), "write": ("P3", "P4"), "sign": ("01", "02", "03")},
}
HELD_OUT = {
    "lip": ("Flrm", "Fpxj", "Fwml", "Mlt", "Mpc", "Mwq"),
    "write": ("P5", "P6"),
    "sign": ("06", "07", "08", "09", "10"),
}
# A single fixed crop per speaker, chosen from the starting frames.
CROP_ORIGINS = {
    "Flrm": (696, 686),
    "Fpxj": (660, 620),
    "Fwml": (744, 652),
    "Mlt": (672, 680),
    "Mpc": (732, 668),
    "Mwq": (720, 612),
}
# Fixed per rendering, shared by every character. (dx, dy, scale, horizontal shear)
AFFINE = {
    "P1": (-11, 5, 0.96, 0.07),
    "P2": (11, -5, 1.04, -0.07),
    "P3": (-4, -10, 1.05, 0.04),
    "P4": (4, 10, 0.95, -0.04),
    "P5": (8, 8, 0.93, 0.10),
    "P6": (-8, -8, 1.07, -0.10),
}
BUDGET = 180


def digest(path):
    if path.suffix in {".md", ".py"} and path.resolve().is_relative_to(ROOT):
        from m2m.provenance import receipt_digest

        return receipt_digest(path)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def paired_conditions(rows, *, training=False):
    """Hold people, word labels, crop geometry and pen transforms fixed."""
    for r in rows:
        if training:
            if r["split"] not in PARTS or r["mode"] == "write":
                continue
        elif r["split"] != "replication" or r["actor"] == "Fwml":
            continue
        row = {
            k: v
            for k, v in r.items()
            if k not in {"sha256", "source_sha256", "annotation_sha256", "frames", "task"}
        }
        row.update(split="training" if training else "conditions", original_sha256=r["sha256"])
        if r["mode"] == "write":
            row["slow"] = {"P5": "first", "P6": "last"}[r["actor"]]
        else:
            row["source"] = (
                r["source"].replace("/normal/", "/whisper/").replace("/front/", "/left/")
            )
        yield row


def conditions(*, replication=False):
    """Generate the complete expected matrix from v0.3 assignments, not the new index."""
    refs, used, crops = {}, {}, {}
    catalog = assets()
    for split in PARTS:
        for case in read_index(ROOT / "tasks-words" / split):
            mode, text = case["mode"], case["text"]
            ref = refs.setdefault(text, {k: case[k] for k in ("pair", "side", "dimension", "text")})
            if mode == "write":
                continue
            (clip,) = case["clips"]
            asset = catalog[clip]
            if mode == "sign":
                actor = asset["signer"]
                ref["gloss"] = asset["gloss"]
            else:
                _, actor, number = clip.split("-")
                crops[actor] = asset["crop"]
                ref.update(number=number, phonetic=asset["phonetic"])
            if actor not in PARTS[split][mode]:
                raise ValueError("Transfer study must preserve the public participant split")
            used[text, mode, actor] = case["name"]
    layout = PARTS
    if replication:
        layout = {"replication": HELD_OUT}
        for mode, actors in HELD_OUT.items():
            if any(set(actors).intersection(part[mode]) for part in PARTS.values()):
                raise ValueError("Replication cohort contains a returning participant")
        crops.update({k: [x, y, 480, 320] for k, (x, y) in CROP_ORIGINS.items()})
    for split, modes in layout.items():
        for mode, actors in modes.items():
            for actor in actors:
                for word in WORD_BANK:
                    ref = refs[word]
                    row = {k: ref[k] for k in ("text", "pair", "side", "dimension")}
                    row.update(split=split, mode=mode, actor=actor)
                    if mode == "sign":
                        row.update(
                            gloss=ref["gloss"], source=f"Participant_{actor}/front/{ref['gloss']}"
                        )
                    elif mode == "lip":
                        n = ref["number"]
                        if actor == "Fwml" and n == "79":
                            # Conflicting syllable tones in the corpus list and TextGrid.
                            continue
                        row.update(
                            source=f"{actor}/normal/{n}/{n}.avi",
                            crop=crops[actor],
                            phonetic=ref["phonetic"],
                        )
                    else:
                        row.update(source="data/strokes/medians.json", affine=list(AFFINE[actor]))
                    if key := used.get((word, mode, actor)):
                        row["task"] = key
                    yield row


def time_indices(length, slow=None, *, budget=BUDGET):
    """Preserve the exact point sequence and duration, changing only dwell times."""
    if not 1 < length <= budget:
        raise ValueError("A stroke would be lost")
    if slow is None:
        return [round(i * (length - 1) / (budget - 1)) for i in range(budget)]
    n = max(1, length // 3)
    start = {"first": 0, "last": length - n}[slow]
    # Stretch only the specified third, without skipping a single frame.
    size = budget - length + n
    return [
        *range(start),
        *(start + i * n // size for i in range(size)),
        *range(start + n, length),
    ]


def pen_path(text, actor, slow=None, *, medians=None, budget=BUDGET):
    """Stretch without deleting any frame, changing contact states or looking up labels by time."""
    path = list(centered_motion(text, medians=medians))
    dx, dy, scale, shear = AFFINE[actor]
    for i in time_indices(len(path), slow, budget=budget):
        (x, y), lift = path[i]
        yield (320 + dx + scale * (x - 320) + shear * (y - 180), 180 + dy + scale * (y - 180)), lift


def video(row, folder=FOLDER):
    if "task" in row:
        return ROOT / "tasks-words" / row["split"] / row["task"] / "environment/input.mp4"
    return folder / "videos" / (row["sha256"] + ".mp4")


def convert(row, originals, glosses, dest):
    mode = row["mode"]
    if mode == "write":
        path = pen_path(row["text"], row["actor"], row.get("slow"))
        render(row["text"], dest, trajectory=path, marker=False)
        return {"source_sha256": digest(ROOT / row["source"])}
    path = originals / row["source"]
    if mode == "sign":
        if re.sub(r"\d+-\d+$", "", glosses[row["gloss"]]) != row["text"]:
            raise ValueError(f"Mismatched gloss for {path}")
        n = len(list(path.glob("*.jpg")))
        evidence = {"source_sha256": frames_digest(path, n)}
        asset = {"dataset": "csl_sparse"}
    else:
        grid = path.with_suffix(".TextGrid")
        phonetics = re.findall(r'text\s*=\s*"([^"]+)"', grid.read_text(encoding="utf-8-sig"))
        if phonetics != [row["phonetic"]]:
            raise ValueError(f"Unexpected TextGrid reading for {path}: {phonetics}")
        evidence = {"source_sha256": digest(path), "annotation_sha256": digest(grid)}
        asset = {"dataset": "mandarin", "crop": row["crop"]}
    compose([(asset, path)], dest)
    if mode == "sign" and probe(dest)["frames"] != n:
        raise ValueError("Lost a sign image while encoding")
    return evidence


def build(originals, output, *, replication=False, altered=False, training=False):
    if sum((replication, altered, training)) > 1:
        raise ValueError("Choose one study")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Use a fresh destination: {output}")
    gloss = originals / "gloss.csv"
    if digest(gloss) != json.loads((DATA / "national.json").read_text())["gloss_csv_sha256"]:
        raise ValueError("Unexpected NationalCSL-DP glossary")
    with gloss.open(encoding="utf-8-sig", newline="") as stream:
        glosses = {r[0]: r[1] for r in csv.reader(stream)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        base = Path(tmp)
        stage = base / "corpus"
        (stage / "videos").mkdir(parents=True)
        rows = []
        if training or altered:
            plan = paired_conditions(read(replication=altered), training=training)
        else:
            plan = conditions(replication=replication)
        for row in plan:
            target = base / "clip.mp4"
            row.update(convert(row, originals, glosses, target))
            row.update(
                sha256=inspect_video(target, frame_sequence=row["mode"] == "sign"),
                frames=probe(target)["frames"],
            )
            if "task" in row:
                if digest(video(row)) != row["sha256"]:
                    raise ValueError(
                        "Re-encoded input differs from v0.3. Check source and FFmpeg build."
                    )
                target.unlink()
            else:
                target.rename(video(row, stage))
            rows.append(row)
        dump(stage / "index.jsonl", rows)
        read(stage, replication=replication, altered=altered, training=training)
        stage.rename(output)
    return len(rows)


def read(folder=None, *, inspect=False, replication=False, altered=False, training=False):
    """Enforce balanced cells, source isolation, exact reuse and an allow-list of media paths."""
    if sum((replication, altered, training)) > 1:
        raise ValueError("Choose one study")
    if folder is None:
        folder = (
            ADDITIONAL if training else ALTERED if altered else REPLICA if replication else FOLDER
        )
    index = folder / "index.jsonl"
    if folder.is_symlink() or index.is_symlink() or (folder / "videos").is_symlink():
        raise ValueError("Local regular files required")
    rows = [json.loads(line, object_pairs_hook=_unique) for line in index.read_text().splitlines()]
    primary = read() if replication or altered or training else []
    if training:
        plan = paired_conditions(primary, training=True)
        expected_size = (144, 144)
    elif altered:
        primary.extend(read(replication=True))
        plan = paired_conditions(primary)
        expected_size = (192, 192)
    else:
        plan = conditions(replication=replication)
        expected_size = (207, 207) if replication else (208, 176)
    videos = {r["sha256"] for r in primary}
    sources = {r["source_sha256"] for r in primary if r["mode"] != "write"}
    paths = set()
    old = {row["name"]: row for split in PARTS for row in read_index(ROOT / "tasks-words" / split)}
    for row, expected in zip(rows, plan, strict=True):
        hashes = {"sha256", "source_sha256"}
        if expected["mode"] == "lip":
            hashes.add("annotation_sha256")
        if any(not re.fullmatch("[0-9a-f]{64}", row.get(k, "")) for k in hashes) or (
            {k: v for k, v in row.items() if k not in hashes | {"frames"}} != expected
        ):
            raise ValueError("Unexpected transfer record")
        if type(row["frames"]) is not int or not 4 <= row["frames"] <= 900:
            raise ValueError("Out-of-range frame count")
        if row["mode"] == "write":
            if row["frames"] != BUDGET or row["source_sha256"] != digest(ROOT / row["source"]):
                raise ValueError("Unexpected pen rendering")
        elif row["source_sha256"] in sources:
            raise ValueError("Repeated recording or frame sequence")
        else:
            sources.add(row["source_sha256"])
        file = video(row, folder)
        if "task" in row:
            original = old[row["task"]]
            (key,) = original["clips"]
            if (
                row["sha256"] != original["sha256"]
                or row["source_sha256"] != assets()[key]["sha256"]
            ):
                raise ValueError("Original word task does not match its source")
        else:
            paths.add(file)
        root = ROOT if "task" in row else folder.resolve()
        if (
            file.is_symlink()
            or not file.is_file()
            or not file.resolve().is_relative_to(root)
            or row["sha256"] in videos
            or digest(file) != row["sha256"]
        ):
            raise ValueError(f"Missing, changed or duplicated video: {file}")
        videos.add(row["sha256"])
        if inspect:
            inspect_video(file, frame_sequence=row["mode"] == "sign")
            media = probe(file)
            expected_format = {
                "sign": (256, 256, 2.5),
                "lip": (480, 320, 30),
                "write": (640, 360, 30),
            }
            w, h, fps = expected_format[row["mode"]]
            if media != {"width": w, "height": h, "fps": fps, "frames": row["frames"]}:
                raise ValueError(f"Incorrect geometry or frame count: {file}")
    if set((folder / "videos").iterdir()) != paths or (len(rows), len(paths)) != expected_size:
        raise ValueError("Unexpected transfer video inventory")
    return rows


def datasets():
    """Validated inventories and explicit locations. Never glob a release tree."""
    videos, sources = set(), set()
    for folder, flags in (
        (FOLDER, {}),
        (REPLICA, {"replication": True}),
        (ALTERED, {"altered": True}),
        (ADDITIONAL, {"training": True}),
    ):
        rows = read(**flags)
        for r in rows:
            if r["sha256"] in videos or (r["mode"] != "write" and r["source_sha256"] in sources):
                raise ValueError("Overlapping source or encoded clip across studies")
            videos.add(r["sha256"])
            sources.add(r["source_sha256"])
        yield folder, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals", type=Path)
    parser.add_argument("--output", type=Path)
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument("--replication", action="store_true", help="Use the new participant set")
    subset.add_argument("--altered", action="store_true", help="Whisper, retiming and left view")
    subset.add_argument("--training", action="store_true", help="Additional training views")
    args = parser.parse_args()
    if bool(args.originals) != bool(args.output):
        parser.error("Use --originals and --output together for a rebuild")
    study = {"replication": args.replication, "altered": args.altered, "training": args.training}
    n = (
        build(args.originals, args.output, **study)
        if args.originals
        else len(read(inspect=True, **study))
    )
    print(n, "validated word videos")


if __name__ == "__main__":
    main()
