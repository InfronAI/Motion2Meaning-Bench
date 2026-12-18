"""Decode the public videos and check Harbor packages, audits and playback data.

Read-only, including for the compressed trajectory cache. Requires FFmpeg.
"""

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from m2m.audit import audit
from m2m.build import check
from m2m.catalog import PAIRS
from m2m.dashboard import Library
from m2m.inventory import inventory
from m2m.report import sanity
from m2m.scenes import BY_FAMILY
from m2m.trace import detect


def verify():
    library = Library(jobs=None, snapshots=None)
    reports = ROOT / "reports"
    counts = inventory(library)
    if counts != json.loads((reports / "inventory.json").read_text(encoding="utf-8")):
        raise ValueError("The video inventory or source manifests changed")
    with gzip.open(reports / "trajectories.json.gz", "rt", encoding="utf-8") as stream:
        cached = json.load(stream)
    total = frames = paths = 0
    for suite in sorted(library.suites.values(), key=lambda s: s.folder):
        label = suite.folder.relative_to(ROOT)
        reference = None if suite.family in BY_FAMILY else PAIRS
        n = check(suite.folder, reference)
        control = sanity(list(suite.cases.values()))
        if (
            n != control["n"]
            or control["valid"] != n
            or control["accuracy"] != 0.5
            or control["pair"] != {"n": n // 2, "accuracy": 0}
            or any(
                control.get(key) and control[key]["accuracy"] != 0.5
                for key in ("three_way", "two_view")
            )
        ):
            raise ValueError(f"Fixed-A control failed in {label}")
        measured = audit(suite.folder)
        if measured != dict(suite.info["audit"], clips=suite.clips):
            raise ValueError(f"Recomputed audit differs in {label}")
        for name, row in suite.cases.items():
            if suite.has_trace(name):
                observed = [
                    [round(x * 10) for x in p] if p else None for p in detect(suite.video(name))
                ]
                if cached.pop(row["sha256"], None) != observed:
                    raise ValueError(f"Playback coordinates differ for {name}")
                paths += 1
        total += n
        frames += measured["frames"]
        print(f"{label}   {n} tasks   {measured['frames']} frames", flush=True)
    if cached or total != counts["tasks"] or paths != counts["by_mode"]["write"]:
        raise ValueError("Unexpected video or trajectory count")
    print(
        f"Verified {total} tasks, {frames} frames, {paths} trajectories and {len(library.suites)} fixed-A controls"
    )


if __name__ == "__main__":
    verify()
