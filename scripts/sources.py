"""Stage only the selected, digest-pinned public source files from local ZIPs.

This optional tool does not download corpora, extract arbitrary paths, execute
archive content or edit a packaged Harbor task. A rebuild from --packaged
requires neither this script nor raw sources.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from m2m.compile_scenes import locate
from m2m.scenes import BY_FAMILY, DATA, assets, scene_items


def selected(families, split):
    catalog = assets()
    keys = {
        key
        for family in families
        for row in scene_items(BY_FAMILY[family])
        if not split or row["split"] == split
        for key in row["clips"]
    }
    return {key: catalog[key] for key in sorted(keys)}


def archive_member(asset):
    path = PurePosixPath(asset["path"])
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Expected relative public source paths")
    corpus = asset["dataset"]
    if corpus == "tsl":
        return None, path
    if corpus in ("csl", "csl_sparse"):
        return f"national/{path.parts[1]}.zip", PurePosixPath(*path.parts[2:])
    if corpus in ("gestures", "mandarin", "grid"):
        return f"{path.parts[0]}/{path.parts[2]}.zip", PurePosixPath(*path.parts[2:])
    raise ValueError(f"Unknown source {corpus}")


def sources_by_archive(rows):
    groups = defaultdict(list)
    for key, item in rows.items():
        archive, _ = archive_member(item)
        groups[archive].append(key)
    return groups


def copy_one(archive, member, output):
    info = archive.getinfo(str(member))
    if info.file_size > 256 * 1024**2 or info.is_dir():
        raise ValueError(f"Expected a short regular clip or one frame: {member}")
    with archive.open(info) as src, output.open("xb") as dest:
        shutil.copyfileobj(src, dest)


def stage_item(root, asset, archive):
    """The destination is controlled exclusively by the public manifest."""
    _, member = archive_member(asset)
    dest = root / asset["path"]
    if not dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("Expected a destination inside the media folder")
    if dest.exists() or dest.is_symlink():
        locate(root, asset)
        return
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        path = stage / asset["path"]
        path.parent.mkdir(exist_ok=True, parents=True)
        if asset["dataset"] == "csl_sparse":
            path.mkdir()
            for i in range(1, asset["frames"] + 1):
                frame = f"{i:05}.jpg"
                copy_one(archive, member / frame, path / frame)
        else:
            copy_one(archive, member, path)
        locate(stage, asset)
        dest.parent.mkdir(exist_ok=True, parents=True)
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        path.rename(dest)


def prepare(rows, root, archives):
    for name, keys in sources_by_archive(rows).items():
        pending = []
        for key in keys:
            asset = rows[key]
            path = root / asset["path"]
            if path.exists() or path.is_symlink() or archives is None or name is None:
                locate(root, asset)
            else:
                pending.append(asset)
        if not pending:
            continue
        src = archives / name
        if name.startswith("national/"):
            info = json.loads((DATA / "national.json").read_text())["files"][src.stem]
            if src.stat().st_size != info["size"]:
                raise ValueError(f"Incomplete Figshare archive: {name}")
            with src.open("rb") as file:
                digest = hashlib.file_digest(file, "md5").hexdigest()
            if digest != info["computed_md5"]:
                raise ValueError(f"Figshare MD5 disagrees for {name}")
        root.mkdir(exist_ok=True, parents=True)
        with ZipFile(src) as archive:
            for asset in pending:
                stage_item(root, asset, archive)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--suite", choices=BY_FAMILY, nargs="+", default=list(BY_FAMILY))
    cli.add_argument("--split", choices=["dev", "test"])
    cli.add_argument("--originals", type=Path, help="Verify this tree of extracted originals")
    cli.add_argument(
        "--archives", type=Path, help="Extract missing source members from local public ZIPs"
    )
    args = cli.parse_args()
    if args.archives and not args.originals:
        cli.error("Use --originals for the destination of --archives")
    rows = selected(args.suite, args.split)
    if args.originals:
        prepare(rows, args.originals, args.archives)
        print("Verified", len(rows), "distinct sources")
        return
    for name, keys in sources_by_archive(rows).items():
        if name:
            print(name, len(keys), "source(s)")
        else:
            for key in keys:
                print(rows[key]["path"], rows[key]["link"])


if __name__ == "__main__":
    main()
