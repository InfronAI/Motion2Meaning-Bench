"""Audit all labels, input hashes, training folds and results, optionally refitting from pixels."""

import argparse
import json
import math
import sys
from collections import defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import (
    frame_budget,
    newwords,
    newwords_data,
    newwords_tables,
    transfer_data,
    word_diagnosis,
    word_overlap,
)
from experiments.newwords_models import ANALYSES, METHODS, predictions
from m2m.catalog import MODES, load
from m2m.inventory import FAMILIES
from m2m.scenes import WORD_BANK, assets


def overlap(rows):
    """Recording-level independence from v0.3 and every earlier word study, not new people."""
    earlier = [r for _, group in transfer_data.datasets() for r in group]
    videos = {r["sha256"] for r in earlier}
    for name in FAMILIES:
        for part in ("dev", "test"):
            videos.update(r["sha256"] for r in load(ROOT / name / part / "index.jsonl"))
    originals = {r["source_sha256"] for r in earlier if r["mode"] != "write"}
    originals.update(r["sha256"] for r in assets().values())
    if any(r["sha256"] in videos or r["source_sha256"] in originals for r in rows) or set(
        newwords_data.WORDS
    ) & set(WORD_BANK):
        raise ValueError("Unexpected sharing of previous inputs or words")


def enumerate_joint(rows, report):
    """Independent check. Intersect bit masks over explicit triples of out-of-fold predictions."""
    masks = defaultdict(list)
    for meta, events in predictions(rows):
        a = b = 0
        for r in events:
            if r["exact"]:
                code = 1 << meta["axis"].index(r["text"])
                if r["altered"]:
                    b |= code
                else:
                    a |= code
        masks[meta["study"], meta["mode"], meta["method"]].append((a, b, a & b))
    for study, method in product(ANALYSES, METHODS):
        groups = [masks[study, m, "arc" if m == "write" else method] for m in MODES]
        block = report[study]["joint"][method]
        multiplicity = math.prod(len(g) for g in groups) // block["combinations"]
        if not multiplicity:
            raise ValueError("Missing fits")
        singles = [0] * 3
        pairs = [0] * 3
        for l, w, s in product(*groups):
            for i in range(3):
                n = (l[i] & w[i] & s[i]).bit_count()
                singles[i] += n
                pairs[i] += n * (n - 1) // 2
        for key, counts in (("single", singles), ("pair", pairs)):
            for state, number in zip(("original", "changed", "both"), counts, strict=True):
                if round(float(Fraction(number, multiplicity)), 6) != block[key][state]:
                    raise ValueError(
                        "Explicit enumeration disagrees with the computed intersection"
                    )


def verify(*, refit=False):
    runs = newwords.verify(refit=refit)
    steps = word_diagnosis.verify(refit=refit)
    budget_fits = frame_budget.verify(refit=refit)
    word_overlap.verify()
    report = json.loads(newwords.REPORT.read_text())
    extra = json.loads(word_diagnosis.REPORT.read_text())
    rows = newwords_data.read()
    overlap(rows)
    enumerate_joint(rows, report)
    if (
        len(rows) != 358
        or report["primary"]["videos"] != 340
        or report["drop_word"]["videos"] != 324
        or runs != {"models": 506, "scored": 9520}
        or len(word_diagnosis.EXTRA.read_text().splitlines()) != 490
        or budget_fits != 413
        or newwords_tables.TABLE.read_text() != newwords_tables.render(report, extra)
    ):
        raise ValueError("Unexpected new-word inventory or result table")
    for study, key in (("primary", "full"), ("drop_word", "add_test")):
        record = report[study]["lip"]
        for method in ("original", "balanced"):
            r = record[method]
            if steps[key]["n"] != r["n"] or steps[key][method] != r["both"]:
                raise ValueError("Endpoint of the post-hoc diagnostic does not reproduce the study")
    return {**runs, "videos": len(rows), "extra_fits": 490, "budget_fits": budget_fits}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refit", action="store_true", help="Regenerate each score using pinned videos"
    )
    args = parser.parse_args()
    print("New-word study verified", verify(refit=args.refit))
