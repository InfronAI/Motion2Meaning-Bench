"""Post-hoc changes of evaluation set, vocabulary and training actors, one at a time."""

import json
import math
from collections import defaultdict
from fractions import Fraction
from functools import cache
from pathlib import Path

from experiments import aligned
from experiments.newwords import serialize, value
from experiments.newwords_data import DATA, PEOPLE, WORDS, read
from experiments.newwords_models import (
    SCORES,
    assignments,
    extract,
    lip_fit,
    winner,
)
from experiments.transfer import fingerprint, line
from experiments.transfer_data import digest, video
from m2m.catalog import ROOT
from m2m.grade import _unique

PLAN = Path(__file__).with_name("word-diagnosis.md")
EXTRA = ROOT / "reports/word-diagnosis-scores.jsonl"
REPORT = ROOT / "reports/word-diagnosis.json"
HELD = "Fwml"
WORD = "饿"
COHORT = tuple(p for p in PEOPLE["lip"] if p != HELD)
SMALL = tuple(w for w in WORDS if w != WORD)


def folds(rows):
    # Each arm uses four training people. Either change vocabulary, or also swap a
    # single training person, without changing any of the held-out people or words.
    for drop in WORDS:
        axis = [w for w in WORDS if w != drop]
        for actor in COHORT:
            swaps = [None] + ([p for p in COHORT if p != actor] if drop == WORD else [])
            for replace in swaps:
                people = tuple(p for p in PEOPLE["lip"] if p not in (actor, replace or HELD))
                pool = [r for r in rows if r["mode"] == "lip" and r["text"] in axis]
                test = [r for r in pool if r["actor"] == actor]
                for method, changed in assignments("lip", people):
                    if method not in ("original", "balanced"):
                        continue
                    train = [
                        r
                        for r in pool
                        if r["actor"] in people and r["altered"] == (r["actor"] in changed)
                    ]
                    if len(people) != 4 or len(train) != 36 or len(test) != 18:
                        raise ValueError("Unbalanced post-hoc fold")
                    yield (
                        {
                            "drop": drop,
                            "replace": replace,
                            "held_out": actor,
                            "method": method,
                            "changed": list(changed),
                            "axis": axis,
                            "train": fingerprint([(r["sha256"], r["text"]) for r in train]),
                            "test": [r["sha256"] for r in test],
                        },
                        train,
                        test,
                    )


def records(rows):
    samples = {
        r["sha256"]: extract("lip", video(r, DATA), r["sha256"], r["frames"])
        for r in rows
        if r["mode"] == "lip"
    }

    @cache
    def distance(x, y):
        return aligned.distance(samples[x], samples[y])

    for meta, train, _ in folds(rows):
        keys = [r["sha256"] for r in train]
        matrix = [[distance(a, b) for b in keys] for a in keys]
        model = lip_fit(matrix, [r["text"] for r in train], meta["axis"])
        values = [
            aligned.distance_scores(model, [distance(x, t) for t in keys]) for x in meta["test"]
        ]
        yield dict(meta, scores=values)


def observe(groups, key, meta, test, scores, *, mask=None):
    axis = list(meta["axis"])
    if mask:
        column = axis.index(mask)
        axis.pop(column)
    hits = defaultdict(list)
    for row, values in zip(test, scores, strict=True):
        if (
            not isinstance(values, list)
            or len(values) != len(meta["axis"])
            or any(
                type(v) not in (int, float) or not math.isfinite(v) or round(v, 8) != v
                for v in values
            )
        ):
            raise ValueError("Invalid word-diagnosis output")
        if mask:
            values = values[:column] + values[column + 1 :]
        hits[row["text"]].append(winner(axis, values)[0] == row["text"])
    if any(len(v) != 2 for v in hits.values()):
        raise ValueError("Expected exactly two views")
    for w, values in hits.items():
        groups[key, meta["method"], meta["held_out"], w].append(all(values))


def measurement(groups, key, people, words, repeats):
    result = {"n": len(words) * len(people)}
    totals = []
    for method, n in zip(("original", "balanced"), repeats, strict=True):
        total = Fraction(0)
        for actor in people:
            for word in words:
                block = groups[key, method, actor, word]
                if len(block) != n:
                    raise ValueError("Expected complete balanced training allocations")
                total += Fraction(sum(block), n)
        result[method] = value(total)
        totals.append(total)
    result["delta_pp"] = value(100 * (totals[1] - totals[0]) / result["n"])
    return result


def evaluate():
    rows = read()
    by_hash = {r["sha256"]: r for r in rows}
    groups = defaultdict(list)
    with SCORES.open(encoding="utf-8") as stream:
        next(stream)
        for line_in in stream:
            r = json.loads(line_in, object_pairs_hook=_unique)
            if r["mode"] != "lip" or r["method"] not in ("original", "balanced"):
                continue
            test = [by_hash[t["sha256"]] for t in r["trials"]]
            scores = [t["scores"] for t in r["trials"]]
            observe(groups, r["study"], r, test, scores)
            if r["study"] == "primary":
                observe(groups, "masked", r, test, scores, mask=WORD)
    with EXTRA.open(encoding="utf-8") as stream:
        for meta, _, test in folds(rows):
            saved = json.loads(next(stream, ""), object_pairs_hook=_unique)
            scores = saved.pop("scores")
            if line(saved) != line(meta):
                raise ValueError("Changed held-out arm, person or fit")
            if meta["replace"]:
                observe(groups, "swap", meta, test, scores)
                observe(groups, ("replace", meta["replace"]), meta, test, scores)
            else:
                observe(groups, meta["drop"], meta, test, scores)
        if stream.read():
            raise ValueError("Unexpected word-diagnosis fits")
    steps = {
        "full": measurement(groups, "primary", COHORT, WORDS, (1, 6)),
        "score_nine": measurement(groups, "primary", COHORT, SMALL, (1, 6)),
        "mask_one": measurement(groups, "masked", COHORT, SMALL, (1, 6)),
        "fit_nine": measurement(groups, WORD, COHORT, SMALL, (1, 6)),
        "swap_one": measurement(groups, "swap", COHORT, SMALL, (4, 24)),
        "add_training": measurement(groups, "drop_word", COHORT, SMALL, (1, 20)),
        "add_test": measurement(groups, "drop_word", PEOPLE["lip"], SMALL, (1, 20)),
    }
    return {
        "plan_sha256": digest(PLAN),
        "main_sha256": digest(SCORES),
        "extra_sha256": digest(EXTRA),
        "steps": steps,
        "drop_training_word": {
            word: measurement(groups, word, COHORT, [w for w in WORDS if w != word], (1, 6))
            for word in WORDS
        },
        "replace_training_person": {
            person: measurement(
                groups, ("replace", person), [a for a in COHORT if a != person], SMALL, (1, 6)
            )
            for person in COHORT
        },
    }


def verify(*, refit=False):
    report = evaluate()
    if serialize(report) != REPORT.read_text():
        raise ValueError("Changed diagnosis")
    if refit:
        with EXTRA.open(encoding="utf-8") as stream:
            for n, (record, expected) in enumerate(zip(records(read()), stream, strict=True)):
                if line(record) + "\n" != expected:
                    raise ValueError(f"Changed diagnosis fold {n}")
    return report["steps"]


if __name__ == "__main__":
    with EXTRA.open("x", encoding="utf-8") as stream:
        for record in records(read()):
            print(line(record), file=stream, flush=True)
    with REPORT.open("x", encoding="utf-8") as out:
        out.write(serialize(evaluate()))
