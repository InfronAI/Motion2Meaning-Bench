"""Expectations over balanced training assignments, retaining all repeated-measure structure."""

import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, product
from math import prod

from experiments.newwords_data import DATA, cohort, read
from experiments.newwords_models import (
    ANALYSES,
    METHODS,
    PENS,
    SCORES,
    predictions,
    records,
)
from experiments.transfer import line
from experiments.transfer_data import digest
from m2m.catalog import MODES, ROOT

REPORT = ROOT / "reports/newwords.json"
STATES = ("original", "changed", "both")


def paired_events(events, words):
    """Keep both observations of a word within one held-out person and one fitted model."""
    lookup = {(r["text"], r["altered"]): r for r in events}
    if len(lookup) != len(events) or set(lookup) != set(product(words, (False, True))):
        raise ValueError("Incomplete observations of a held-out participant")
    result = {}
    for word in words:
        a, b = (lookup[word, x] for x in (False, True))
        hit, other = a["exact"], b["exact"]
        result[word] = {
            "original": hit,
            "changed": other,
            "both": hit and other,
            "original_only": hit and not other,
            "changed_only": other and not hit,
            "neither": not hit and not other,
            "same_prediction": a["prediction"] is not None and a["prediction"] == b["prediction"],
            "ties": int(a["status"] == "tied") + int(b["status"] == "tied"),
            "missing": int(a["status"] == "missing") + int(b["status"] == "missing"),
        }
    return result


def mass(samples, words, key):
    """P(all requested words correct), never the product of the marginal word accuracies."""
    return Fraction(sum(all(fold[w][key] for w in words) for fold in samples), len(samples))


def value(n):
    return int(n) if n == int(n) else round(float(n), 6)


def counts(data, words):
    events = next(iter(data.values()))[0][words[0]]
    result = {
        "actors": len(data),
        "n": len(data) * len(words),
        "assignments_per_actor": len(next(iter(data.values()))),
    }
    for event in events:
        result[event] = value(
            sum(
                Fraction(sum(s[w][event] for s in samples for w in words), len(samples))
                for samples in data.values()
            )
        )
    result["by_actor"] = {
        actor: {key: value(sum(mass(v, [w], key) for w in words)) for key in STATES}
        for actor, v in data.items()
    }
    result["by_word"] = {
        w: {key: value(sum(mass(v, [w], key) for v in data.values())) for key in STATES}
        for w in words
    }
    return result


def changes(baseline, other, words):
    if (
        not baseline
        or baseline.keys() != other.keys()
        or any(len(v) != 1 for v in baseline.values())
    ):
        raise ValueError("A single reference fit per held-out participant is required")
    joint = Counter()
    differences = {}
    for actor, samples in baseline.items():
        for w in words:
            old = int(samples[0][w]["both"])
            new = mass(other[actor], [w], "both")
            differences[actor, w] = new - old
            joint["retained"] += old * new
            joint["gained"] += (1 - old) * new
            joint["lost"] += old * (1 - new)
            joint["neither"] += (1 - old) * (1 - new)
    n = len(differences)
    result = {k: value(v) for k, v in joint.items()}
    result["delta_pp"] = value(100 * sum(differences.values()) / n)
    for i, (key, levels) in enumerate((("actor", baseline), ("word", words))):
        leave = []
        for dropped in levels:
            kept = [d for t, d in differences.items() if t[i] != dropped]
            leave.append(value(100 * sum(kept) / len(kept)))
        result[f"drop_one_{key}_pp"] = [min(leave), max(leave)]
    return result


def intersection(data, words):
    """Different modalities draw independent training allocations. Test people stay fixed."""
    n = prod(len(data[mode]) for mode in MODES)
    result = {"combinations": n}
    for size, kind in ((1, "single"), (2, "pair")):
        groups = list(combinations(words, size))
        totals = Counter()
        by_group = {}
        for group in groups:
            hits = {}
            for key in STATES:
                # A particular held-out actor contributes the fraction of assignments under
                # which every word in this group is recognized in all requested conditions.
                count = prod(sum(mass(s, group, key) for s in data[m].values()) for m in MODES)
                totals[key] += count
                hits[key] = value(count)
            by_group["".join(group)] = hits
        result[kind] = {
            "n": len(groups) * n,
            **{key: value(v) for key, v in totals.items()},
            "by_content": by_group,
        }
    return result


def summarize(groups, people, words):
    output = {}
    for mode in MODES:
        methods = PENS if mode == "write" else METHODS
        base = groups[mode, methods[0]]
        detail = {}
        for method in methods:
            data = groups[mode, method]
            if set(data) != set(people[mode]) or len({len(s) for s in data.values()}) != 1:
                raise ValueError("Incomplete held-out assignment design")
            info = counts(data, words)
            if method != methods[0]:
                info["change_from_" + methods[0]] = changes(base, data, words)
            if method == "combined":
                info["change_from_duplicate"] = changes(groups[mode, "duplicate"], data, words)
            detail[method] = info
        output[mode] = detail
    output["joint"] = {
        method: intersection(
            {m: groups[m, "arc" if m == "write" else method] for m in MODES}, words
        )
        for method in METHODS
    }
    return output


def evaluate(raw=SCORES):
    rows = read()
    groups = {k: defaultdict(lambda: defaultdict(list)) for k in ANALYSES}
    calls = Counter()
    for meta, events in predictions(rows, raw):
        study = meta["study"]
        folds = groups[study][meta["mode"], meta["method"]][meta["held_out"]]
        folds.append(paired_events(events, meta["axis"]))
        calls["models"] += 1
        calls["scored"] += len(events)
    result = {"scores_sha256": digest(raw), "videos": len(rows), "runs": dict(calls)}
    for study in ANALYSES:
        selected, people, words = cohort(rows, sensitivity=study == "drop_word")
        result[study] = {
            "videos": len(selected),
            "people": people,
            "words": words,
            **summarize(groups[study], people, words),
        }
    return result


def serialize(report):
    return json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def verify(*, refit=False):
    rows = read(DATA, inspect=True)
    report = evaluate()
    if REPORT.read_text() != serialize(report):
        raise ValueError("New-word analysis differs from the released report")
    if refit:
        with SCORES.open(encoding="utf-8") as file:
            for n, (record, expected) in enumerate(zip(records(rows), file, strict=True)):
                if line(record) + "\n" != expected:
                    raise ValueError(f"New-word score changed in fold {n}")
    return report["runs"]
