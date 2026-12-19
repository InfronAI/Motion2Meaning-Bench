"""Cross-fit fixed recognition rules. Neither test condition nor a paired example enters scoring."""

from m2m.grade import KEYS
import json
import math
from functools import cache
from itertools import combinations
from pathlib import Path
from statistics import mean

from experiments import aligned, ink, ink_study, transfer
from experiments.newwords_data import DATA, FIXED, cohort, read
from experiments.transfer_data import digest, video
from m2m import kinematics, motion
from m2m.catalog import MODES, ROOT
from m2m.grade import _unique

SCORES = ROOT / "reports/newwords-scores.jsonl"
ANALYSES = ("primary", "drop_word")
METHODS = ("original", "balanced", "duplicate", "combined", "changed")
PENS = ("arc", "count")


def header():
    return {
        "inputs": {p.name: h for p, h in FIXED.items()},
        "index_sha256": digest(DATA / "index.jsonl"),
        "models": {
            Path(m.__file__).name: digest(Path(m.__file__))
            for m in (aligned, ink, kinematics, motion)
        },
        "implementation_sha256": digest(Path(__file__)),
    }


def assignments(mode, others):
    if mode == "write":
        for key in PENS:
            yield key, ()
        return
    yield "original", ()
    n = len(others)
    for count in range(n // 2, (n + 1) // 2 + 1):
        for changed in combinations(others, count):
            yield "balanced", changed
    yield "duplicate", ()
    yield "combined", others
    yield "changed", others


def folds(rows):
    for study in ANALYSES:
        subset, people, words = cohort(rows, sensitivity=study == "drop_word")
        for mode in MODES:
            group = [r for r in subset if r["mode"] == mode]
            for holdout in people[mode]:
                other = tuple(a for a in people[mode] if a != holdout)
                test = [r for r in group if r["actor"] == holdout]
                pool = [r for r in group if r["actor"] != holdout]
                for method, changed in assignments(mode, other):
                    train = [
                        r
                        for r in pool
                        if method == "combined" or r["altered"] == (r["actor"] in changed)
                    ]
                    if method == "duplicate":
                        train = train * 2
                    n = (2 if method in ("combined", "duplicate") else 1) * len(words) * len(other)
                    if (
                        len(train) != n
                        or len(test) != 2 * len(words)
                        or {r["actor"] for r in train} != set(other)
                        or {r["sha256"] for r in train} & {r["sha256"] for r in test}
                    ):
                        raise ValueError("Unmatched or overlapping train/test folds")
                    meta = {
                        "study": study,
                        "mode": mode,
                        "held_out": holdout,
                        "method": method,
                        "changed_actors": list(changed),
                        "axis": list(words),
                        "training_clips": len(train),
                        "training_sha256": transfer.fingerprint(
                            [(r["sha256"], r["text"]) for r in train]
                        ),
                    }
                    yield meta, train, test


def extract(mode, path, sha, frames):
    """One stimulus in isolation. Reuse v0.4's pixel and rounding conventions."""
    if mode == "lip":
        decoded = aligned.lip_frames(path)
        features = aligned.lip_template(aligned.trim(aligned.mouth_series(decoded)))
    elif mode == "sign":
        features = decoded = motion.decode(path)
    else:
        decoded = ink_study.pixels(path, sha)
        features = ink_study.decoded({sha: decoded}, sha)
    if len(decoded) != frames:
        raise ValueError("Unexpected number of visible frames")
    return features


def lip_fit(matrix, labels, axis):
    # Identical to aligned.fit_distances with the new, explicit vocabulary.
    scale = mean(matrix[i][j] for i, j in combinations(range(len(labels)), 2))
    if scale <= 0 or len(labels) != len(matrix) or set(labels) != set(axis):
        raise ValueError("Incomplete lip-training design")
    gram = [[aligned._similarity(v, scale) for v in row] for row in matrix]
    return scale, motion.solve(gram, [[int(label == word) for word in axis] for label in labels])


def winner(axis, scores):
    available = [s for s in scores if s is not None]
    if not available:
        return None, "missing"
    best = max(available)
    if available.count(best) > 1:
        return None, "tied"
    return axis[scores.index(best)], "unique"


def pen_scores(library, points, axis, counts):
    lines = ink.strokes(points)
    sample = motion.normalized(ink.centered(lines)) if lines else []
    values = []
    for word in axis:
        valid = [v for n, v in library[word] if len(lines) == n]
        if not valid:
            values.append(None)
        else:
            values.append(0 if counts else round(mean(math.sumprod(sample, v) for v in valid), 8))
    if winner(axis, values)[0] != ink.recognize(library, lines, counts_only=counts):
        raise ValueError("Mismatch with the original stroke decoder")
    return values


def records(rows):
    """Cache label-free per-clip features and DTW distances only, never model state."""
    yield header()
    features = {
        r["sha256"]: extract(r["mode"], video(r, DATA), r["sha256"], r["frames"]) for r in rows
    }

    @cache
    def distance(left, right):
        return aligned.distance(features[left], features[right])

    for meta, train, test in folds(rows):
        mode = meta["mode"]
        axis = meta["axis"]
        keys = [r["sha256"] for r in train]
        labels = [r["text"] for r in train]
        if mode == "lip":
            matrix = [[distance(a, b) for b in keys] for a in keys]
            weights = lip_fit(matrix, labels, axis)
        elif mode == "sign":
            model = motion.fit(
                [features[k] for k in keys],
                [{KEYS["meaning"]: v} for v in labels],
                "pooled",
                meta["training_sha256"],
            )
            if [r[KEYS["meaning"]] for r in model["classes"]] != axis:
                raise ValueError("Unexpected category order")
        else:
            library = ink.templates([(v, features[k]) for v, k in zip(labels, keys, strict=True)])
        trials = []
        for row in test:
            key = row["sha256"]
            if mode == "lip":
                scores = aligned.distance_scores(weights, [distance(key, k) for k in keys])
            elif mode == "sign":
                scores = transfer.category_scores(model, features[key])
            else:
                scores = pen_scores(library, features[key], axis, meta["method"] == "count")
            trials.append({"sha256": key, "scores": scores})
        yield dict(meta, trials=trials)


def capture(output):
    rows = read()
    with output.open("x", encoding="utf-8") as stream:
        for record in records(rows):
            print(transfer.line(record), file=stream, flush=True)


def predictions(rows, path=SCORES):
    """Require every fold, every held-out example, and the exact prescribed training cohort."""
    with path.open(encoding="utf-8") as stream:
        if next(stream, None) != transfer.line(header()) + "\n":
            raise ValueError("Changed experimental header")
        for meta, _, test in folds(rows):
            line = next(stream, None)
            if not line:
                raise ValueError("Missing fold")
            obj = json.loads(line, object_pairs_hook=_unique)
            trials = obj.pop("trials", None) if isinstance(obj, dict) else None
            if transfer.line(obj) != transfer.line(meta) or not isinstance(trials, list):
                raise ValueError("Changed fold or training inputs")
            events = []
            for row, item in zip(test, trials, strict=True):
                scores = item.get("scores") if isinstance(item, dict) else None
                if (
                    not isinstance(scores, list)
                    or set(item) != {"sha256", "scores"}
                    or row["sha256"] != item["sha256"]
                    or len(scores) != len(meta["axis"])
                    or any(
                        v is not None
                        and (
                            type(v) not in (float, int) or not math.isfinite(v) or round(v, 8) != v
                        )
                        for v in scores
                    )
                    or (meta["mode"] != "write" and None in scores)
                    or (meta["method"] == "count" and any(v not in (0, None) for v in scores))
                ):
                    raise ValueError("Missing, extra or invalid score")
                prediction, status = winner(meta["axis"], scores)
                events.append(
                    {
                        "text": row["text"],
                        "altered": row["altered"],
                        "prediction": prediction,
                        "status": status,
                        "exact": prediction == row["text"],
                    }
                )
            yield meta, events
        if stream.read():
            raise ValueError("Unexpected extra folds")


if __name__ == "__main__":
    capture(SCORES)
