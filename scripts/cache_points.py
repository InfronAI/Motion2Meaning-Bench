"""Cache ten sub-pixels per pixel from decoded public MP4s for FFmpeg-free review."""

import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from m2m.dashboard import Library
from m2m.scenes import public_suite
from m2m.trace import detect


def transfer_videos():
    from experiments.transfer_data import datasets, video

    return {
        r["sha256"]: video(r, folder)
        for folder, rows in datasets()
        for r in rows
        if r["mode"] == "write" and r["split"] != "dev"
    }


def transfer_points():
    from m2m.kinematics import detect as pen

    return {
        sha: [[round(x * 10) for x in p] if p else None for p in pen(path)]
        for sha, path in transfer_videos().items()
    }


def save(db, name):
    raw = json.dumps(db, sort_keys=True, separators=(",", ":")).encode()
    (ROOT / "reports" / name).write_bytes(gzip.compress(raw, mtime=0))
    print(f"Cached {len(db)} trajectories from {sum(map(len, db.values()))} frames")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transfer", action="store_true", help="Only the separate word study")
    if parser.parse_args().transfer:
        return save(transfer_points(), "transfer-trajectories.json.gz")
    db = {}
    library = Library(jobs=None, snapshots=None)
    if not all(public_suite(suite) for suite in library.suites.values()):
        raise ValueError("Only released suites can be cached")
    for key, suite in library.tasks.items():
        if not suite.has_trace(key):
            continue
        row = suite.cases[key]
        points = [[round(x * 10) for x in p] if p else None for p in detect(suite.video(key))]
        audit = suite.clips[key]
        if len(points) != audit["frames"] or sum(map(bool, points)) != audit["contacts"]:
            raise ValueError(f"Frame detection disagrees with the audit: {key}")
        db[row["sha256"]] = points
    save(db, "trajectories.json.gz")


if __name__ == "__main__":
    main()
