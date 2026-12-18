"""Select and verify word-study sources from local ZIPs, without a network or model."""

import argparse
import csv
import json
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import holdout_data, newwords_data
from experiments.transfer_data import datasets, digest
from m2m.compile_scenes import frames_digest
from m2m.grade import _unique
from m2m.scenes import DATA
from scripts.sources import copy_one

PROVENANCE = ROOT / "experiments/transfer_sources.json"
SOURCE_SHA256 = "33ebeba3ca64199a58277cc913fbab86bb6b2e7ccd67809db862fa627ad977af"


def sources():
    """Use the canonical video inventories, including the excluded annotation discrepancy."""
    if digest(PROVENANCE) != SOURCE_SHA256:
        raise ValueError("Unexpected source manifest")
    catalog = json.loads(PROVENANCE.read_text(), object_pairs_hook=_unique)
    conflict = catalog["mandarin"]["withheld"]
    rows = [r for _, part in datasets() for r in part if r["mode"] != "write"]
    if conflict["file"] in {r["source"] for r in rows}:
        raise ValueError("Excluded sample in word matrix")
    rows.append(
        {
            "mode": "lip",
            "source": conflict["file"],
            "source_sha256": conflict["sha256"]["source"],
            "annotation_sha256": conflict["sha256"]["annotation"],
            "phonetic": conflict["catalog"],
            "text": "鹅",
            "conflict": conflict["annotation"],
        }
    )
    for mode, key, extra in (("lip", "mandarin", "corpus.docx"), ("sign", "csl", "gloss.csv")):
        names = {Path(r["source"]).parts[0] + ".zip" for r in rows if r["mode"] == mode}
        if names | {extra} != catalog[key]["files"].keys() or len(names) != 10:
            raise ValueError("Unexpected upstream inventory")
    return rows, {
        "corpus.docx": conflict["sha256"]["catalog"],
        "gloss.csv": json.loads((DATA / "national.json").read_text())["gloss_csv_sha256"],
    }


def members(rows):
    """Only these paths can be read from the 20 archives, including all ordered frames."""
    files = defaultdict(list)
    for r in rows:
        path = Path(r["source"])
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Expected a relative source path")
        name = path.parts[0] + ".zip"
        if r["mode"] == "lip":
            files[name].extend((path, path.with_suffix(".TextGrid")))
        else:
            files[name].extend(path / f"{i:05}.jpg" for i in range(1, r["frames"] + 1))
    return files


def verify(root):
    rows, extra = sources()
    root = root.resolve()
    for path in [*extra, *(p for group in members(rows).values() for p in group)]:
        f = root / path
        if f.resolve() != f or not f.is_file():
            raise ValueError(f"Missing or nonregular source: {path}")
    for name, expected in extra.items():
        if digest(root / name) != expected:
            raise ValueError(f"Unexpected source reference: {name}")
    with ZipFile(root / "corpus.docx") as doc:
        tree = ET.fromstring(doc.read("word/document.xml"))
    syllables = {
        "".join(node.text or "" for node in p.findall(".//{*}t")).lower()
        for p in tree.findall(".//{*}p")
    }
    with (root / "gloss.csv").open(encoding="utf-8-sig", newline="") as stream:
        glosses = {r[0]: r[1] for r in csv.reader(stream)}
    conflicts = 0
    for r in rows:
        path = root / r["source"]
        if r["mode"] == "sign":
            actual = frames_digest(path, r["frames"])
            if re.sub(r"\d+-\d+$", "", glosses[r["gloss"]]) != r["text"]:
                raise ValueError(f"Unexpected gloss: {path}")
        else:
            actual = digest(path)
            grid = path.with_suffix(".TextGrid")
            phonetic = r["phonetic"]
            expected = f"{path.stem}.{phonetic[:-1]}-{phonetic[-1]}{r['text']}"
            if expected not in syllables or digest(grid) != r["annotation_sha256"]:
                raise ValueError(f"Unexpected catalog or annotation: {path}")
            labels = re.findall(r'text\s*=\s*"([^"]+)"', grid.read_text(encoding="utf-8-sig"))
            if labels != [r.get("conflict", phonetic)]:
                raise ValueError(f"Unexpected reading: {path}")
            conflicts += labels != [phonetic]
        if actual != r["source_sha256"]:
            raise ValueError(f"Changed source: {path}")
    if conflicts != 1:
        raise ValueError("Expected exactly the documented Fwml/79 disagreement")
    return len(rows), conflicts


def verify_newwords(root):
    return newwords_data.verify_sources(root), len(newwords_data.CONFLICTS)


def stage(archives, output, *, newwords=False, holdout=False):
    """Read only pinned members. ZIP names and permissions cannot create filesystem entries."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Use a fresh destination: {output}")
    if holdout and newwords:
        raise ValueError("Select one inventory")
    if holdout:
        rows, extra = holdout_data.sources(), newwords_data.CATALOGS
    elif newwords:
        rows, extra = newwords_data.sources(), newwords_data.CATALOGS
    else:
        rows, extra = sources()
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp) / "originals"
        folder.mkdir()
        for name, expected in extra.items():
            if digest(archives / name) != expected:
                raise ValueError(f"Unexpected source reference: {name}")
            shutil.copyfile(archives / name, folder / name)
        for name, paths in members(rows).items():
            with ZipFile(archives / name) as z:
                for path in paths:
                    dest = folder / path
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    copy_one(z, path.as_posix(), dest)
        if holdout:
            result = holdout_data.verify_sources(folder), 0
        else:
            result = verify_newwords(folder) if newwords else verify(folder)
        folder.rename(output)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("--archives", type=Path, help="Stage a new folder from local ZIPs first")
    inventory = parser.add_mutually_exclusive_group()
    inventory.add_argument(
        "--newwords", action="store_true", help="Use the separate ten-word inventory"
    )
    inventory.add_argument(
        "--holdout", action="store_true", help="Use follow-up clips from complementary people"
    )
    args = parser.parse_args()
    if args.archives:
        n, excluded = stage(
            args.archives, args.originals, newwords=args.newwords, holdout=args.holdout
        )
    elif args.holdout:
        n, excluded = holdout_data.verify_sources(args.originals), 0
    else:
        n, excluded = (verify_newwords if args.newwords else verify)(args.originals)
    print(f"Verified {n} recordings and labels, including {excluded} withheld conflict")
