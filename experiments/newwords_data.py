"""A disjoint ten-character inventory. Keep source conflicts out of all usable media."""

import argparse
import csv
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from itertools import product
from pathlib import Path
from zipfile import ZipFile

from experiments.transfer import line
from experiments.transfer_data import AFFINE, CROP_ORIGINS, digest, pen_path, video
from m2m.audit import probe
from m2m.build import inspect_video
from m2m.catalog import MODES, ROOT, dump
from m2m.compile_scenes import compose, frames_digest
from m2m.grade import _unique
from m2m.scenes import WORD_BANK, assets
from m2m.synthetic import render

DATA = ROOT / "data/newwords"
PEN = ROOT / "data/newwords-medians.json"
MANIFEST = Path(__file__).with_name("newwords-sources.jsonl")
PROTOCOL = MANIFEST.with_name("newwords-protocol.md")
FIXED = {
    PROTOCOL: "b22b61bade57dd9fce683bc5932cd13572602626ebb4aeaafeda0016e4f02375",
    PEN: "7bcccb44c9f38ab45de61978f7b7067f9ab8739a65ff1595d3e03d4dc3c379a5",
    MANIFEST: "2bc31d92be5e98ae56b31b97a7cf61d92817629ad03b0014449907785d05fa35",
}
CATALOGS = {
    "corpus.docx": "a40ba92326ea257b21883c1f0c313e6a37c11698f7ad85c3fc057b157dfb784d",
    "gloss.csv": "b93ce81cbcf6a5cfbee166fc0b81ecd44a418a4a0e1a07853fdd5e774226fa21",
}
CODES = {
    "门": (19, "2066", "men2"),
    "柳": (43, "1638", "liu3"),
    "李": (47, "6569", "li3"),
    "肉": (55, "4270", "rou4"),
    "嫩": (40, "0576", "nen4"),
    "饿": (81, "4249", "e4"),
    "耳": (83, "1314", "er3"),
    "我": (94, "1928", "wo3"),
    "也": (80, "5086", "ye3"),
    "撸": (41, "4244", "lu1"),
}
WORDS = tuple(sorted(CODES))
PEOPLE = {
    "lip": tuple(CROP_ORIGINS),
    "write": tuple(AFFINE),
    "sign": tuple(f"{n:02}" for n in range(5, 11)),
}
VIEWS = {"lip": ("normal", "whisper"), "sign": ("front", "left")}
BUDGET = 240
CONFLICTS = {("Fwml", "饿", "whisper"): "e2"}


def catalog(root):
    for name, expected in CATALOGS.items():
        f = root / name
        if f.is_symlink() or digest(f) != expected:
            raise ValueError(f"Unexpected source catalog {name}")
    with ZipFile(root / "corpus.docx") as doc:
        tree = ET.fromstring(doc.read("word/document.xml"))
    syllables = {
        "".join(node.text or "" for node in p.findall(".//{*}t")).lower()
        for p in tree.findall(".//{*}p")
    }
    with (root / "gloss.csv").open(encoding="utf-8-sig", newline="") as stream:
        glosses = {row[0]: row[1] for row in csv.reader(stream)}
    for word, (n, gloss, phone) in CODES.items():
        expected = f"{n}.{phone[:-1]}-{phone[-1]}{word}"
        if expected not in syllables or glosses.get(gloss) != word:
            raise ValueError(f"Catalog disagreement for {word}")


def selection():
    """The IDs determine all source paths. No path comes from an unverified index."""
    for mode, views in VIEWS.items():
        for actor, word, view in product(PEOPLE[mode], WORDS, views):
            n, gloss, phone = CODES[word]
            row = {"mode": mode, "actor": actor, "text": word, "altered": view == views[1]}
            if mode == "lip":
                row.update(source=f"{actor}/{view}/{n}/{n}.avi", phonetic=phone)
            else:
                row.update(source=f"Participant_{actor}/{view}/{gloss}", gloss=gloss)
            yield row


def collect(root):
    """Independently bind both dictionaries and every frame, including excluded sources."""
    root = root.resolve()
    catalog(root)
    for row in selection():
        path = root / row["source"]
        if path.resolve() != path:
            raise ValueError("Unexpected linked source")
        if row["mode"] == "sign":
            count = len(list(path.glob("*.jpg")))
            row.update(frames=count, source_sha256=frames_digest(path, count))
        else:
            grid = path.with_suffix(".TextGrid")
            if grid.is_symlink():
                raise ValueError("Unexpected linked annotation")
            labels = re.findall(r'text\s*=\s*"([^"]+)"', grid.read_text(encoding="utf-8-sig"))
            key = row["actor"], row["text"], path.parts[-3]
            if [v.strip() for v in labels] != [CONFLICTS.get(key, row["phonetic"])]:
                raise ValueError(f"New annotation conflict at {path}: {labels}")
            row.update(
                source_sha256=digest(path), annotation_sha256=digest(grid), annotated=labels[0]
            )
        yield row


def read_lines(path):
    if path.is_symlink():
        raise ValueError("Unexpected linked evidence")
    return [json.loads(s, object_pairs_hook=_unique) for s in path.read_text().splitlines()]


def sources():
    if any(digest(f) != expected for f, expected in FIXED.items()):
        raise ValueError("Unexpected protocol, stroke data or source manifest")
    rows = read_lines(MANIFEST)
    for row, ref in zip(rows, selection(), strict=True):
        if any(row[k] != v for k, v in ref.items()):
            raise ValueError("Mismatched source path or label")
    previous = {r["sha256"] for r in assets().values()}
    selected = {r["source_sha256"] for r in rows}
    if (
        selected & previous
        or len(selected) != len(rows)
        or set(WORDS) & set(WORD_BANK)
        or len(rows) != 240
    ):
        raise ValueError("Unexpected overlap with the public materials")
    return rows


def verify_sources(root):
    rows = sources()
    if line(rows) != line(list(collect(root))):
        raise ValueError("Source hash or label disagreement")
    return len(rows)


def design():
    excluded = {(actor, text) for actor, text, _ in CONFLICTS}
    for ref in sources():
        row = ref.copy()
        if row["mode"] == "lip":
            if (row["actor"], row["text"]) in excluded:
                continue
            row["crop"] = [*CROP_ORIGINS[row["actor"]], 480, 320]
        yield row
    for actor, word, altered in product(PEOPLE["write"], WORDS, (False, True)):
        slow = "first" if int(actor[-1]) % 2 else "last"
        yield {
            "mode": "write",
            "actor": actor,
            "text": word,
            "altered": altered,
            "source": str(PEN.relative_to(ROOT)),
            "source_sha256": FIXED[PEN],
            "frames": BUDGET,
            "affine": list(AFFINE[actor]),
            "slow": slow if altered else None,
        }


def cohort(rows, *, sensitivity=False):
    """Drop affected speakers for the primary analysis, affected words for the sensitivity."""
    reject = {k[int(sensitivity)] for k in CONFLICTS}
    key = "text" if sensitivity else "actor"
    subset = [r for r in rows if r[key] not in reject]
    people = {m: tuple(p for p in PEOPLE[m] if sensitivity or p not in reject) for m in MODES}
    words = tuple(w for w in WORDS if not sensitivity or w not in reject)
    expected = {(m, a, w, b) for m in MODES for a, w, b in product(people[m], words, (False, True))}
    actual = {(r["mode"], r["actor"], r["text"], r["altered"]) for r in subset}
    if actual != expected or len(actual) != len(subset):
        raise ValueError("Incomplete matched cohort")
    return subset, people, words


def read(folder=DATA, *, inspect=False):
    rows = read_lines(folder / "index.jsonl")
    seen = set()
    for row, ref in zip(rows, design(), strict=True):
        name = row["sha256"]
        if (
            not re.fullmatch("[a-f0-9]{64}", name)
            or name in seen
            or type(row["frames"]) is not int
            or not 4 <= row["frames"] <= BUDGET
            or line(row) != line(dict(ref, sha256=name, frames=ref.get("frames", row["frames"])))
        ):
            raise ValueError("Duplicate media or changed sample metadata")
        path = video(row, folder)
        if path.is_symlink() or not path.is_file() or digest(path) != name:
            raise ValueError("Missing or different new-word video")
        if inspect:
            media = probe(path)
            size = {"lip": (480, 320, 30), "write": (640, 360, 30), "sign": (256, 256, 2.5)}[
                row["mode"]
            ]
            if (media["width"], media["height"], media["fps"]) != size or media["frames"] != row[
                "frames"
            ]:
                raise ValueError("Media geometry or timing changed")
            inspect_video(path, frame_sequence=row["mode"] == "sign")
        seen.add(name)
    directory = folder / "videos"
    if directory.is_symlink() or {p.name for p in directory.iterdir() if p.name != ".DS_Store"} != {
        n + ".mp4" for n in seen
    }:
        raise ValueError("Unexpected file in the new-word videos")
    cohort(rows)
    cohort(rows, sensitivity=True)
    return rows


def build(originals, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a fresh output folder")
    verify_sources(originals)
    medians = json.loads(PEN.read_text(), object_pairs_hook=_unique)["medians"]
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        (stage / "videos").mkdir()
        rows = []
        for row in design():
            target = stage / "clip.mp4"
            if row["mode"] == "write":
                points = pen_path(
                    row["text"], row["actor"], row["slow"], medians=medians, budget=BUDGET
                )
                render(row["text"], target, trajectory=points, marker=False)
            else:
                asset = (
                    {"dataset": "mandarin", "crop": row["crop"]}
                    if row["mode"] == "lip"
                    else {"dataset": "csl_sparse"}
                )
                compose([(asset, originals / row["source"])], target)
            frames = probe(target)["frames"]
            if row.get("frames", frames) != frames:
                raise ValueError("Frames lost or added")
            row.update(
                sha256=inspect_video(target, frame_sequence=row["mode"] == "sign"), frames=frames
            )
            target.rename(video(row, stage))
            rows.append(row)
            if len(rows) % 50 == 0:
                print(f"Encoded {len(rows)}", file=sys.stderr, flush=True)
        dump(stage / "index.jsonl", rows)
        read(stage)
        stage.rename(output)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        print("Encoded", build(args.originals, args.output))
    else:
        print("Checked", verify_sources(args.originals))
