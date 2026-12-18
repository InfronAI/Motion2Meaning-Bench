"""Export the four public synthetic rendering conditions to one local lab page."""

import argparse
from pathlib import Path

from m2m.audit import audit
from m2m.build import check
from m2m.catalog import PAIRS, ROOT
from m2m.dashboard import Library
from m2m.offline import payload, write_page


def export_comparison(unmarked, matched, output):
    if output.suffix.lower() != ".html" or output.exists():
        raise ValueError("Choose a new .html destination")
    library = Library([ROOT / "tasks", ROOT / "tasks-controlled", unmarked, matched], jobs=None)
    expected = {
        (profile, split)
        for profile in ("standard", "matched-v1", "kinematic-v1", "kinematic-matched-v1")
        for split in ("dev", "test")
    }
    if (
        len(library.suites) != len(expected)
        or {(s.info["profile"], s.info["split"]) for s in library.suites.values()} != expected
    ):
        raise ValueError("Expected the four synthetic renderings in both splits")
    for suite in library.suites.values():
        if suite.info["source"] != "synthetic":
            raise ValueError("Only synthetic writing tasks may enter this page")
        check(suite.folder, PAIRS)
        if not suite.clips:
            quality = audit(suite.folder)
            suite.clips = quality.pop("clips")
            suite.info["audit"] = quality
    archive = payload(library)
    write_page(archive, output)
    return len(library.tasks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unmarked", type=Path, help="Dataset created with --kinematic")
    parser.add_argument("matched", type=Path, help="Dataset created with --kinematic --controlled")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(export_comparison(args.unmarked, args.matched, args.output), "videos")


if __name__ == "__main__":
    main()
