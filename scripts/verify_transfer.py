"""Check the separate held-out-person study without network access or model downloads."""

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import (
    adaptation,
    conditions,
    lip_ablation,
    replication,
    transfer,
    transfer_data,
    transfer_tables,
)
from m2m.web import cached_points
from scripts.cache_points import transfer_points
from scripts.transfer_sources import sources


def verify_traces(refit):
    paths = cached_points(True)
    clips = {
        r["sha256"]: r
        for _, rows in transfer_data.datasets()
        for r in rows
        if r["mode"] == "write" and r["split"] != "dev"
    }
    if clips.keys() != paths.keys() or len(clips) != 96:
        raise ValueError("Unexpected transfer trace inventory")
    for sha, r in clips.items():
        path = transfer_data.pen_path(r["text"], r["actor"], r.get("slow"))
        for point, (tip, lift) in zip(paths[sha], path, strict=True):
            if (point is None) != bool(lift) or (
                point is not None
                and (
                    any(type(v) is not int for v in point)
                    or math.dist([v / 10 for v in point], tip) > 2
                )
            ):
                raise ValueError(f"Playback disagrees with the renderer: {sha}")
    if refit and transfer_points() != paths:
        raise ValueError("Regenerate markers with python scripts/cache_points.py --transfer")


def verify(refit=False):
    rows, _ = sources()
    if len(rows) != 624:
        raise ValueError("Incomplete reference inventory")
    initial = transfer.verify(refit)
    print(
        f"Verified initial study on {initial['clips']} clips, {initial['test']} held out",
        flush=True,
    )
    extra = replication.verify(refit)
    print(f"Verified {extra['clips']} additional clips and both analysis cohorts", flush=True)
    changes = conditions.verify(refit)
    print(f"Verified {changes['test']} paired changes with unchanged models", flush=True)
    adapted = adaptation.verify(refit)
    print("Verified post-hoc treatment comparisons", flush=True)
    ablation = lip_ablation.verify(refit)
    verify_traces(refit)
    if transfer_tables.REPORT.read_text() != transfer_tables.render(
        initial, extra, ablation, changes, adapted
    ):
        raise ValueError(
            "Regenerate reports/transfer.md using python -m experiments.transfer_tables"
        )
    print("Verified post-hoc ablations and tables" + (" with pixel refit" if refit else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refit", action="store_true", help="Refit from pixels and compare every score"
    )
    verify(parser.parse_args().refit)
