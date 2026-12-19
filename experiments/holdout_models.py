"""Apply the previously specified fits to disjoint people, after checking the old score paths."""

from m2m.grade import KEYS
import json
import math
import tempfile
from functools import cache
from pathlib import Path

from experiments import aligned
from experiments import holdout_data as data
from experiments import newwords_models as prior
from experiments.transfer import category_scores, line
from experiments.transfer_data import digest, video
from m2m import motion
from m2m.catalog import ROOT
from m2m.grade import _unique

SCORES = ROOT / "reports/holdout-scores.jsonl"
PREVIOUS = "741578309515b89a69c6df85369691342067475c2f6e974514cc967e994ffdde"


def header():
    if digest(prior.SCORES) != PREVIOUS:
        raise ValueError("Unexpected original fit log")
    return {
        "prior_sha256": PREVIOUS,
        "inputs": {p.name: h for p, h in data.FIXED.items()},
        "index_sha256": digest(data.DATA / "index.jsonl"),
        "implementation_sha256": digest(Path(__file__)),
    }


def folds(old, new):
    a = {r["sha256"] for r in new}
    b = {r["source_sha256"] for r in new}
    people = {(r["mode"], r["actor"]) for r in new}
    if (
        len(a) != len(new)
        or len(b) != len(new)
        or any(
            (r["mode"], r["actor"]) in people or r["sha256"] in a or r["source_sha256"] in b
            for r in old
        )
    ):
        raise ValueError("Prior participant or media in holdout")
    with prior.SCORES.open(encoding="utf-8") as fh:
        if next(fh, None) != line(prior.header()) + "\n":
            raise ValueError("Prior implementation changed")
        for meta, train, original in prior.folds(old):
            rec = json.loads(next(fh), object_pairs_hook=_unique)
            expected = rec.pop("trials")
            if line(meta) != line(rec):
                raise ValueError("Training scheme changed")
            if meta["mode"] == "write":
                continue
            test = [r for r in new if r["mode"] == meta["mode"] and r["text"] in meta["axis"]]
            yield meta, train, original, expected, test
        if fh.read():
            raise ValueError("Extra archived fits")


def records(old, new):
    """Only isolated image features and symmetric distances are shared. No cross-person pooling."""
    yield header()
    features = {
        r["sha256"]: prior.extract(r["mode"], video(r, folder), r["sha256"], r["frames"])
        for folder, rows in ((prior.DATA, old), (data.DATA, new))
        for r in rows
        if r["mode"] != "write"
    }

    @cache
    def distance(left, right):
        return aligned.distance(features[left], features[right])

    for meta, train, original, expected, test in folds(old, new):
        axis = meta["axis"]
        xs = [r["sha256"] for r in train]
        ys = [r["text"] for r in train]
        lip = meta["mode"] == "lip"
        if lip:
            weight = prior.lip_fit([[distance(a, b) for b in xs] for a in xs], ys, axis)
        else:
            weight = motion.fit(
                [features[x] for x in xs],
                [{KEYS["meaning"]: y} for y in ys],
                "pooled",
                meta["training_sha256"],
            )
            if [r[KEYS["meaning"]] for r in weight["classes"]] != axis:
                raise ValueError("Wrong class order")
        for rows in (original, test):
            trials = []
            for row in rows:
                key = row["sha256"]
                scores = (
                    aligned.distance_scores(weight, [distance(key, x) for x in xs])
                    if lip
                    else category_scores(weight, features[key])
                )
                trials.append({"sha256": key, "scores": scores})
            if rows is original:
                if line(trials) != line(expected):
                    raise ValueError("Failed to reproduce held-out scores of the original fit")
            else:
                yield dict(meta, trials=trials)


def events(axis, rows, trials):
    for row, item in zip(rows, trials, strict=True):
        scores = item.get("scores") if isinstance(item, dict) else None
        if (
            not isinstance(scores, list)
            or set(item) != {"sha256", "scores"}
            or item["sha256"] != row["sha256"]
            or len(scores) != len(axis)
            or any(
                type(x) not in (int, float) or not math.isfinite(x) or round(x, 8) != x
                for x in scores
            )
        ):
            raise ValueError("Unmatched or invalid score vector")
        prediction, status = prior.winner(axis, scores)
        yield {
            "actor": row["actor"],
            "text": row["text"],
            "altered": row["altered"],
            "prediction": prediction,
            "status": status,
            "exact": prediction == row["text"],
        }


def results(old, new, *, scores=SCORES):
    with scores.open(encoding="utf-8") as stream:
        if next(stream, None) != line(header()) + "\n":
            raise ValueError("Unexpected follow-up header")
        for meta, _, orig, expected, test in folds(old, new):
            rec = json.loads(next(stream, "null"), object_pairs_hook=_unique)
            trials = rec.pop("trials", None) if isinstance(rec, dict) else None
            if not isinstance(trials, list) or line(rec) != line(meta):
                raise ValueError("Unexpected holdout fit")
            yield (
                meta,
                list(events(meta["axis"], orig, expected)),
                list(events(meta["axis"], test, trials)),
            )
        if stream.read():
            raise ValueError("Extra holdout fits")


def capture():
    old = prior.read()
    new = data.read(inspect=True)
    with tempfile.TemporaryDirectory(dir=SCORES.parent) as tmp:
        path = Path(tmp) / SCORES.name
        with path.open("x", encoding="utf-8") as out:
            for entry in records(old, new):
                print(line(entry), file=out)
        print("Reproduced fits", sum(1 for _ in results(old, new, scores=path)))
        SCORES.hardlink_to(path)


if __name__ == "__main__":
    capture()
