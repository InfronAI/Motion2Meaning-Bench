"""Complementary people for the ten-word study. Keep every prior recording out of this set."""

import argparse
import re
import tempfile
from itertools import product
from pathlib import Path

from experiments import newwords_data as ten
from experiments.transfer import line
from experiments.transfer_data import FOLDER, digest, video
from m2m.audit import probe
from m2m.build import inspect_video
from m2m.catalog import ROOT, dump, load
from m2m.compile_scenes import compose, frames_digest
from m2m.scenes import assets

DATA = ROOT / "data/holdout"
PLAN = Path(__file__).with_name("holdout-protocol.md")
MANIFEST = PLAN.with_name("holdout-sources.jsonl")
FIXED = {
    PLAN: "703d3ffd5984ab043c18dc6459cee9107be40f6e77a1615aa25b6586650f1bcc",
    MANIFEST: "8c9853a766d2f68ddcd21993fcecfde82eb656fd5e760e6246e3ece576660992",
}
PEOPLE = {"lip": ("Fdx", "Fhy", "Mccy", "Mdyf"), "sign": ("01", "02", "03", "04")}
EXCLUDE = {"lip": set("门柳李肉"), "sign": {"我"}}
SHARED = tuple(sorted(set(ten.WORDS) - set.union(*EXCLUDE.values())))


def selection():
    """Audit exclusion by original path before considering any decoded result."""
    used = {a["path"] for a in assets().values()}
    for mode, actors in PEOPLE.items():
        if set(actors) & set(ten.PEOPLE[mode]):
            raise ValueError("Training participant in follow-up")
        for actor, word in product(actors, ten.WORDS):
            n, gloss, phone = ten.CODES[word]
            group = []
            for altered, view in enumerate(ten.VIEWS[mode]):
                row = {"mode": mode, "actor": actor, "text": word, "altered": bool(altered)}
                if mode == "lip":
                    row.update(source=f"{actor}/{view}/{n}/{n}.avi", phonetic=phone)
                else:
                    row.update(source=f"Participant_{actor}/{view}/{gloss}", gloss=gloss)
                group.append(row)
            seen = any(p.endswith("/" + r["source"]) for p in used for r in group)
            if seen != (word in EXCLUDE[mode]):
                raise ValueError("Unplanned overlap with an earlier source path")
            if not seen:
                yield from group


def collect(folder):
    folder = folder.resolve()
    ten.catalog(folder)
    for row in selection():
        path = folder / row["source"]
        if path.resolve() != path:
            raise ValueError("Unexpected source link")
        if row["mode"] == "lip":
            grid = path.with_suffix(".TextGrid")
            if grid.is_symlink():
                raise ValueError("Unexpected annotation link")
            labels = re.findall(r'text\s*=\s*"([^"]+)"', grid.read_text(encoding="utf-8-sig"))
            if len(labels) != 1 or labels[0].strip() != row["phonetic"]:
                raise ValueError(f"Unexpected annotation {path}: {labels}")
            row.update(
                source_sha256=digest(path), annotation_sha256=digest(grid), annotated=labels[0]
            )
        else:
            n = len(list(path.glob("*.jpg")))
            row.update(source_sha256=frames_digest(path, n), frames=n)
        yield row


def sources():
    if any(p.is_symlink() or digest(p) != sha for p, sha in FIXED.items()):
        raise ValueError("Changed selection protocol or held-out sources")
    rows = ten.read_lines(MANIFEST)
    previous = {r["source_sha256"] for r in ten.sources()}
    prior_paths = {r["source"] for r in ten.sources()}
    unique = {r["source_sha256"] for r in rows}
    if len(rows) != len(unique) or unique & previous or prior_paths & {r["source"] for r in rows}:
        raise ValueError("Repeated follow-up source")
    for row, ref in zip(rows, selection(), strict=True):
        if any(row[k] != v for k, v in ref.items()):
            raise ValueError("Source table differs from selected follow-up")
    return rows


def verify_sources(folder):
    rows = sources()
    if line(rows) != line(list(collect(folder))):
        raise ValueError("Held-out label or recording changed")
    return len(rows)


def design():
    crops = {}
    for row in load(FOLDER / "index.jsonl"):
        if row["mode"] == "lip" and crops.setdefault(row["actor"], row["crop"]) != row["crop"]:
            raise ValueError("Variable prior speaker window")
    for r in sources():
        if r["mode"] == "lip":
            r["crop"] = crops[r["actor"]]
        yield r


def read(folder=DATA, *, inspect=False):
    rows = ten.read_lines(folder / "index.jsonl")
    seen = set()
    for row, ref in zip(rows, design(), strict=True):
        key, n = row["sha256"], row["frames"]
        if (
            not re.fullmatch("[a-f0-9]{64}", key)
            or key in seen
            or type(n) is not int
            or not 4 <= n <= 240
            or line(row) != line(dict(ref, frames=ref.get("frames", n), sha256=key))
        ):
            raise ValueError("Unexpected or duplicate follow-up case")
        path = video(row, folder)
        if path.is_symlink() or digest(path) != key:
            raise ValueError("Missing or changed follow-up media")
        if inspect:
            media = probe(path)
            sign = row["mode"] == "sign"
            size = (256, 256, 2.5) if sign else (480, 320, 30)
            if tuple(media[k] for k in ("width", "height", "fps", "frames")) != (*size, n):
                raise ValueError("Incorrect follow-up geometry or frame count")
            inspect_video(path, frame_sequence=sign)
        seen.add(key)
    directory = folder / "videos"
    if directory.is_symlink() or {p.name for p in directory.iterdir() if p.name != ".DS_Store"} != {
        n + ".mp4" for n in seen
    }:
        raise ValueError("Unexpected item in held-out media")
    return rows


def build(folder, output):
    if output.exists() or output.is_symlink():
        raise FileExistsError("Choose a fresh follow-up destination")
    verify_sources(folder)
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)
        (stage / "videos").mkdir()
        rows = []
        for row in design():
            target = stage / "clip.mp4"
            sign = row["mode"] == "sign"
            asset = (
                {"dataset": "csl_sparse"} if sign else {"dataset": "mandarin", "crop": row["crop"]}
            )
            compose([(asset, folder / row["source"])], target)
            row.update(
                sha256=inspect_video(target, frame_sequence=sign), frames=probe(target)["frames"]
            )
            target.rename(video(row, stage))
            rows.append(row)
        dump(stage / "index.jsonl", rows)
        read(stage)
        stage.rename(output)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("--output", type=Path, help="Build in a fresh directory")
    args = parser.parse_args()
    if args.output is None:
        print("Verified held-out source files", verify_sources(args.originals))
    else:
        print("Encoded held-out samples", build(args.originals, args.output))
