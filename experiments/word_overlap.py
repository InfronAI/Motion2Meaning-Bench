"""A descriptive permutation reference for the content shared by independently fitted systems."""

import json
from collections import Counter, defaultdict
from fractions import Fraction
from functools import cache
from itertools import combinations
from math import factorial, lcm
from pathlib import Path

from experiments import newwords
from experiments import newwords_models as models
from experiments.newwords_data import read
from experiments.transfer_data import digest
from m2m.catalog import ROOT

PLAN = Path(__file__).with_name("word-overlap.md")
REPORT = ROOT / "reports/word-overlap.json"
METHODS = ("original", "balanced", "combined")
LEADERS = {"我", "耳"}


def histogram(weights):
    """Exact assignment-sum distribution with multiplicity. Equal columns remain distinct."""
    n = len(weights)
    if not n or any(len(row) != n for row in weights):
        raise ValueError("Expected a square matrix")
    scale = lcm(*(cell.denominator for row in weights for cell in row))
    matrix = [[int(v * scale) for v in row] for row in weights]

    @cache
    def counts(available):
        if not available:
            return {0: 1}
        row = matrix[n - available.bit_count()]
        result = Counter()
        bits = available
        while bits:
            current = bits & -bits
            contribution = row[current.bit_length() - 1]
            for score, frequency in counts(available ^ current).items():
                result[score + contribution] += frequency
            bits ^= current
        return result

    totals = counts((1 << n) - 1)
    counts.cache_clear()
    return {Fraction(v, scale): n for v, n in totals.items()}


def describe(weights, *, distribution=True):
    n = len(weights)
    observed = sum(weights[i][i] for i in range(n))
    expected = Fraction(sum(map(sum, weights)), n)
    result = {
        "observed": newwords.value(observed),
        "mean": newwords.value(expected),
        "excess": newwords.value(observed - expected),
    }
    if not distribution:
        return result
    hist = histogram(weights)
    total = sum(hist.values())
    if (
        total != factorial(n)
        or sum(k * v for k, v in hist.items()) != total * expected
        or not hist.get(observed)
    ):
        raise ValueError("Assignment distribution failed a marginal check")
    q = {}
    tally = 0
    for score, freq in sorted(hist.items()):
        tally += freq
        for p in (5, 50, 95):
            if 100 * tally >= p * total:
                q.setdefault(str(p), newwords.value(score))
    result.update(
        permutations=total,
        below=sum(v for k, v in hist.items() if k < observed),
        equal=hist[observed],
        above=sum(v for k, v in hist.items() if k > observed),
        quantiles=q,
    )
    return result


def changes(matrix, baseline):
    """Evaluate both methods under the same column permutation before subtracting."""
    return [
        [x - y for x, y in zip(a, b, strict=True)] for a, b in zip(matrix, baseline, strict=True)
    ]


def joint_matrix(weights, groups):
    """Columns represent sign items. A doubleton is one unordered pair, not two draws."""
    vectors = {}
    for mode, group in weights.items():
        if not group or len({len(v) for v in group.values()}) != 1:
            raise ValueError("Unbalanced assignment multiplicity")
        vectors[mode] = [
            sum(
                Fraction(sum(set(g) <= both for both in fits), len(fits)) for fits in group.values()
            )
            for g in groups
        ]
    if not all(v == 6 for v in vectors["write"]):
        raise ValueError("Constant writing factor does not apply")
    return [[6 * a * b for b in vectors["sign"]] for a in vectors["lip"]]


def experiment(schedule, summary):
    words = summary["words"]
    contrasts = {}
    for count, key in ((1, "single"), (2, "pair")):
        groups = list(combinations(words, count))
        baseline = None
        for method in METHODS:
            records = {m: schedule[m, "arc" if m == "write" else method] for m in summary["people"]}
            if any(set(records[m]) != set(p) for m, p in summary["people"].items()):
                raise ValueError("Changed overlap cohort")
            matrix = joint_matrix(records, groups)
            info = describe(matrix, distribution=count == 1)
            target = summary["joint"][method][key]
            if info["observed"] != target["both"] or any(
                newwords.value(matrix[i][i]) != target["by_content"]["".join(g)]["both"]
                for i, g in enumerate(groups)
            ):
                raise ValueError("Unpermuted counts differ from previously published counts")
            info["n"] = target["n"]
            if baseline is None:
                baseline = matrix
            else:
                info["change_from_original"] = describe(
                    changes(matrix, baseline), distribution=count == 1
                )
            if count == 1:
                kept = [i for i, w in enumerate(words) if w not in LEADERS]
                subset = [[matrix[i][j] for j in kept] for i in kept]
                info["without_leaders"] = describe(subset, distribution=False)
                info["without_leaders"]["n"] = len(kept) * summary["joint"][method]["combinations"]
            contrasts.setdefault(method, {})[key] = info
    return contrasts


def evaluate():
    main = json.loads(newwords.REPORT.read_text())
    schedules = {s: defaultdict(lambda: defaultdict(list)) for s in models.ANALYSES}
    for meta, events in models.predictions(read()):
        method = meta["method"]
        if method not in (*METHODS, "arc"):
            continue
        paired = newwords.paired_events(events, meta["axis"])
        successes = {w for w, p in paired.items() if p["both"]}
        schedules[meta["study"]][meta["mode"], method][meta["held_out"]].append(successes)
    return {
        "plan_sha256": digest(PLAN),
        "scores_sha256": digest(models.SCORES),
        "removed": sorted(LEADERS),
        **{s: experiment(schedules[s], main[s]) for s in models.ANALYSES},
    }


def verify():
    report = evaluate()
    if newwords.serialize(report) != REPORT.read_text():
        raise ValueError("Changed overlap reference distribution")
    return report


if __name__ == "__main__":
    doc = evaluate()
    with REPORT.open("x", encoding="utf-8") as out:
        out.write(newwords.serialize(doc))
