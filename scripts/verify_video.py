"""Replay the two-system experiment without weights and independently count its outcomes."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import video_analysis, video_tables
from experiments.video_inputs import CONDITIONS, FAMILIES, MODELS, SIZES
from experiments.video_receipts import PATH
from m2m.catalog import MODES, read_index
from m2m.grade import _unique


def independent(data, split, directory=PATH):
    """Tabulate hits from canonical strings and A/B sets without calling the grader or joins."""
    calls = Counter()
    free, forced = {}, set()
    cases = {}
    for f in FAMILIES:
        for row in read_index(ROOT / f"tasks-{f}" / split):
            if row["name"] in cases or row["split"] != split:
                raise ValueError("Unexpected matched input index")
            cases[row["name"]] = row
        for model in MODELS:
            with (directory / f"{model}-{split}-{f}.jsonl").open(encoding="utf-8") as file:
                for line in file:
                    log = json.loads(line, object_pairs_hook=_unique)
                    condition, name = log["condition"], log["name"]
                    key = model, condition, name
                    calls[bool(log["forced"])] += 1
                    if log["forced"]:
                        if key in forced or key not in free:
                            raise ValueError("Repeated or orphaned prefix record")
                        forced.add(key)
                        continue
                    if key in free:
                        raise ValueError("Repeated recognition")
                    answer = json.loads(log["raw"], object_pairs_hook=_unique)
                    row = cases[name]
                    truth = {k: row[k] for k in ("text", "facts")}
                    free[key] = answer == truth
    if (
        len(cases) != SIZES[split][0]
        or set(free) != set(product(MODELS, CONDITIONS, cases))
        or (calls[False], calls[True])
        != tuple(v * len(MODELS) * len(CONDITIONS) for v in SIZES[split])
    ):
        raise ValueError("Unexpected coverage of matched experiment")
    for m, c in product(MODELS, CONDITIONS):
        entries = [(r, free[m, c, name]) for name, r in cases.items()]
        results = data[m]["conditions"][c]
        bounds = data["checks"][m][c]
        for f in ("all", *FAMILIES):
            cohort = [(r, right) for r, right in entries if f == "all" or r["profile"] == f + "-v1"]
            valid = results["recognition"] if f == "all" else results[f]["recognition"]
            by_pair = defaultdict(set)
            by_side = defaultdict(set)
            for r, right in cohort:
                if right:
                    by_pair[r["pair"], r["mode"]].add(r["side"])
                    by_side[r["pair"], r["side"]].add(r["mode"])
            singles = sum(v for r, v in cohort)
            paired = sum(v == {"A", "B"} for v in by_pair.values())
            check = bounds[f]
            if (
                valid["n"] != len(cohort)
                or valid["valid"] != len(cohort)
                or valid["exact"] != singles
                or valid["exact_pairs"] != paired
                or check["single_bounds"][1] != singles
                or check["pair_bounds"][1] != paired
                or sum(check["outcomes"].values()) != len(cohort)
                or any(x != sorted(x) for x in (check["single_bounds"], check["pair_bounds"]))
            ):
                raise ValueError("Independent counts or tie bounds disagree")
            if f == "all":
                if c == "ordered" and data["primary"][m] != paired:
                    raise ValueError("Primary pair count inconsistent")
                continue
            crossed = results[f]["crossed"]
            three = {(p, s) for (p, s), v in by_side.items() if v == set(MODES)}
            six = sum(s == "A" and (p, "B") in three for p, s in three)
            if len(three) != crossed["three_way"]["exact"] or six != crossed["six_of_six"]["exact"]:
                raise ValueError("Crossed results disagree")
    return {"recognition": calls[False], "prefix": calls[True]}


def score(directory, *, capture=None):
    """Rebuild both splits and cross-check all outcomes for one complete experiment."""
    result = video_analysis.evaluate(directory, capture=capture)
    counts = {split: independent(result[split], split, directory) for split in SIZES}
    return result, counts


def verify():
    from m2m import paired_view as view
    from m2m.report import digest_of

    def compare(split, stream, probes):
        if digest_of(stream) != digest_of(list(view._archived(split))):
            raise ValueError("Viewer records differ from regenerated requests")

    if view._fingerprint(view._files()) != view.PUBLISHED:
        raise ValueError("Published matched study fingerprint changed")
    result, counts = score(PATH, capture=compare)
    if video_analysis.REPORT.read_text() != video_analysis.serialize(result):
        raise ValueError("Matched experiment differs from its published result")
    if video_tables.TABLE.read_text() != video_tables.render(result):
        raise ValueError("Changed matched-experiment tables")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--logs", type=Path, help="Rescore eight new files and write the JSON summary to stdout"
    )
    args = parser.parse_args()
    if args.logs is None:
        print("Matched input and output logs verified", verify())
    else:
        print(video_analysis.serialize(score(args.logs)[0]), end="")
