"""Post-hoc fixed-length refits, order controls and an explicit frame-count shortcut."""

from m2m.grade import KEYS
import json
import math
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
from pathlib import Path

from experiments import aligned, newwords, transfer
from experiments import newwords_models as models
from experiments.newwords_data import DATA, read
from experiments.transfer_data import digest, video
from m2m import motion
from m2m.catalog import ROOT
from m2m.grade import _unique

PLAN = Path(__file__).with_name("frame-budget.md")
SCORES = ROOT / "reports/frame-budget-scores.jsonl"
REPORT = ROOT / "reports/frame-budget.json"
BUDGET = {"lip": 16, "sign": 8}
METHODS = ("original", "balanced")


def sample(frames, budget):
    """Take midpoints of disjoint intervals, refusing to pad or duplicate short clips."""
    n = len(frames)
    if not 0 < budget <= n:
        raise ValueError("Insufficient unique input frames")
    return [frames[(2 * i + 1) * n // (2 * budget)] for i in range(budget)]


def extract(row):
    mode = row["mode"]
    decoder = aligned.lip_frames if mode == "lip" else motion.decode
    frames = decoder(video(row, DATA))
    if len(frames) != row["frames"]:
        raise ValueError("Frame count changed")
    selected = sample(frames, BUDGET[mode])
    if mode == "lip":
        return aligned.lip_template(aligned.mouth_series(selected))
    return selected


def included(meta):
    return meta["mode"] in BUDGET and meta["method"] in METHODS


def records(rows):
    samples = {r["sha256"]: extract(r) for r in rows if r["mode"] in BUDGET}
    shuffled = {k: transfer.shuffled_frames(v) for k, v in samples.items()}

    @cache
    def distance(key, other, permuted=False):
        return aligned.distance((shuffled if permuted else samples)[key], samples[other])

    for meta, train, test in models.folds(rows):
        if not included(meta):
            continue
        keys = [r["sha256"] for r in train]
        labels = [r["text"] for r in train]
        lip = meta["mode"] == "lip"
        if lip:
            matrix = [[distance(a, b) for b in keys] for a in keys]
            weights = models.lip_fit(matrix, labels, meta["axis"])
        else:
            model = motion.fit(
                [samples[k] for k in keys],
                [{KEYS["meaning"]: v} for v in labels],
                "pooled",
                meta["training_sha256"],
            )
            if [r[KEYS["meaning"]] for r in model["classes"]] != meta["axis"]:
                raise ValueError("Unexpected category order")
        trials = []
        for r in test:
            key = r["sha256"]
            if lip:
                fixed, permuted = [
                    aligned.distance_scores(weights, [distance(key, k, p) for k in keys])
                    for p in (False, True)
                ]
            else:
                fixed = transfer.category_scores(model, samples[key])
                permuted = transfer.category_scores(model, shuffled[key])
                if fixed != permuted:
                    raise ValueError("Order-free scores changed under permutation")
            trials.append({"sha256": key, "fixed": fixed, "shuffled": permuted})
        yield dict(meta, trials=trials)


def credit(scores, index):
    """Return strict hit, uniform category tie credit, best set membership and tie flag."""
    if not scores or any(
        type(v) not in (int, float) or not math.isfinite(v) or round(v, 8) != v for v in scores
    ):
        raise ValueError("Invalid candidate scores")
    best = max(scores)
    tied = scores.count(best)
    present = scores[index] == best
    return present and tied == 1, Fraction(present, tied), present, tied > 1


def nearest(train, frames, axis):
    return [-min(abs(frames - r["frames"]) for r in train if r["text"] == w) for w in axis]


def observations(meta, train, test, references, record):
    trials = record.pop("trials", None)
    if transfer.line(record) != transfer.line(meta) or not isinstance(trials, list):
        raise ValueError("Different training assignment or missing trials")
    axis = meta["axis"]
    pairs = defaultdict(dict)
    for row, ref, trial in zip(test, references, trials, strict=True):
        if (
            not isinstance(trial, dict)
            or set(trial) != {"sha256", "fixed", "shuffled"}
            or trial["sha256"] != row["sha256"]
            or any(
                not isinstance(trial[k], list) or len(trial[k]) != len(axis)
                for k in ("fixed", "shuffled")
            )
            or (meta["mode"] == "sign" and trial["fixed"] != trial["shuffled"])
            or (ref["text"], ref["altered"]) != (row["text"], row["altered"])
        ):
            raise ValueError("Unexpected budget trial")
        word = row["text"]
        index = axis.index(word)
        pairs[word][row["altered"]] = {
            "reference": ref["exact"],
            "count": credit(nearest(train, row["frames"], axis), index),
            "fixed": credit(trial["fixed"], index),
            "shuffled": credit(trial["shuffled"], index),
        }
    if set(pairs) != set(axis) or any(set(v) != {False, True} for v in pairs.values()):
        raise ValueError("Incomplete pairs")
    return pairs


def measure(a, b):
    result = {"n": 1, "reference": a["reference"] and b["reference"]}
    for key in ("count", "fixed", "shuffled"):
        hit = a[key][0] and b[key][0]
        result.update(
            {
                key: hit,
                f"{key}_original": a[key][0],
                f"{key}_changed": b[key][0],
                f"{key}_retained": hit and result["reference"],
                f"{key}_gained": hit and not result["reference"],
                f"{key}_lost": not hit and result["reference"],
                f"{key}_tied_clips": int(a[key][3]) + int(b[key][3]),
            }
        )
    result.update(
        count_uniform=a["count"][1] * b["count"][1],
        count_in_best=a["count"][2] and b["count"][2],
        shuffled_retained_fixed=result["fixed"] and result["shuffled"],
        shuffled_gained_fixed=not result["fixed"] and result["shuffled"],
        shuffled_lost_fixed=result["fixed"] and not result["shuffled"],
    )
    return result


def evaluate(path=SCORES):
    rows = read()
    original = json.loads(newwords.REPORT.read_text())
    result = {
        "plan_sha256": digest(PLAN),
        "reference_sha256": digest(models.SCORES),
        "scores_sha256": digest(path),
        "budget": BUDGET,
        "fits": 0,
        "clips_per_order": 0,
    }
    groups = defaultdict(Counter)
    with path.open(encoding="utf-8") as stream:
        for (meta, train, test), (check, references) in zip(
            models.folds(rows), models.predictions(rows), strict=True
        ):
            if not included(meta):
                continue
            if meta != check:
                raise ValueError("Reference folds differ")
            record = json.loads(next(stream, ""), object_pairs_hook=_unique)
            pairs = observations(meta, train, test, references, record)
            key = meta["study"], meta["mode"], meta["method"]
            for pair in pairs.values():
                groups[key].update(measure(pair[False], pair[True]))
            result["fits"] += 1
            result["clips_per_order"] += len(test)
        if stream.read():
            raise ValueError("Unexpected additional fixed-length fits")
    for study in models.ANALYSES:
        result[study] = {}
        for mode in BUDGET:
            result[study][mode] = {}
            for method in METHODS:
                base = original[study][mode][method]
                n = base["assignments_per_actor"]
                stats = {
                    k: newwords.value(Fraction(v, n))
                    for k, v in groups[study, mode, method].items()
                }
                if stats["n"] != base["n"] or stats["reference"] != base["both"]:
                    raise ValueError("Reference pair counts differ")
                result[study][mode][method] = stats
    return result


def verify(*, refit=False):
    report = evaluate()
    if newwords.serialize(report) != REPORT.read_text():
        raise ValueError("Fixed frame analysis differs from the released report")
    if refit:
        with SCORES.open(encoding="utf-8") as file:
            for n, (record, expected) in enumerate(zip(records(read()), file, strict=True)):
                if transfer.line(record) + "\n" != expected:
                    raise ValueError(f"Frame-budget score changed in fold {n}")
    return report["fits"]


if __name__ == "__main__":
    with SCORES.open("x", encoding="utf-8") as stream:
        for record in records(read()):
            print(transfer.line(record), file=stream, flush=True)
    with REPORT.open("x", encoding="utf-8") as out:
        out.write(newwords.serialize(evaluate()))
