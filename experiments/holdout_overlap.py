"""Joint success of two real channels on shared, previously unused person-word recordings."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations, permutations, product
from math import comb
from pathlib import Path

from experiments import holdout
from experiments import holdout_data as data
from experiments import holdout_models as models
from experiments.newwords import serialize, value
from experiments.transfer_data import digest
from m2m.catalog import ROOT

PLAN = Path(__file__).with_name("holdout-overlap.md")
REPORT = ROOT / "reports/holdout-overlap.json"
METHODS = tuple(product(("original", "balanced"), repeat=2)) + tuple(
    (key, key) for key in ("duplicate", "combined", "changed")
)
STUDIES = (("primary", "shared"), ("primary", "without_e"), ("drop_word", "shared"))


def intersections(voices, signers, words):
    """One set per person per fit. Use one mask for both conditions and both words."""

    def masks(rows):
        if not rows or not rows[0] or len({len(r) for r in rows}) != 1:
            raise ValueError("Missing or uneven training draws")
        return [
            tuple(sum(1 << i for i, w in enumerate(words) if w in a) for a in group)
            for group in rows
        ]

    totals = []
    for left, right in product(masks(voices), masks(signers)):
        counts = [(a & b).bit_count() for a, b in product(left, right)]
        totals.append((sum(counts), sum(comb(n, 2) for n in counts)))
    return tuple(zip(*totals, strict=True))


def compare(voices, signers, words):
    """Compute expected counts by summing word products. Cross-check by explicit masks."""
    if len(words) < 2 or sorted(set(words)) != list(words):
        raise ValueError("Expected distinct sorted words")

    def mass(groups, labels):
        return {
            pair: Fraction(sum(set(pair) <= a for g in groups for a in g), len(groups))
            for pair in labels
        }

    counted = intersections(voices, signers, words)
    people = len(voices[0]) * len(signers[0])
    result = {}
    distributions = []
    for size, key in enumerate(("single", "pair"), 1):
        labels = list(combinations(words, size))

        left, right = mass(voices, labels), mass(signers, labels)
        counts = {"".join(pair): left[pair] * right[pair] for pair in labels}
        observed = sum(counts.values(), Fraction())
        trials = counted[size - 1]
        if observed != Fraction(sum(trials), len(trials)):
            raise ValueError("Different paired count from explicit mask enumeration")
        expected = sum(left.values()) * sum(right.values()) / len(labels)
        totals = []
        for order in permutations(words):
            exchange = dict(zip(words, order, strict=True))
            totals.append(
                sum(left[p] * right[tuple(sorted(exchange[w] for w in p))] for p in labels)
            )
        if observed != totals[0] or expected != sum(totals) / len(totals):
            raise ValueError("Misaligned word permutations")
        distributions.append(totals)
        result[key] = {
            "n": people * len(labels),
            "observed": value(observed),
            "reordered": value(expected),
            "reordered_range": [value(min(totals)), value(max(totals))],
            "fit_range": [min(trials), max(trials)],
            "contributions": {k: value(v) for k, v in counts.items()},
            "drop_one": {
                w: value(sum(c for label, c in counts.items() if w not in label)) for w in words
            },
        }
    return result, distributions


def evaluate():
    source = json.loads(holdout.REPORT.read_text())
    result = {
        "plan_sha256": digest(PLAN),
        "scores_sha256": digest(models.SCORES),
        "single_report_sha256": digest(holdout.REPORT),
    }
    groups = defaultdict(list)
    for meta, _, events in models.results(holdout.ten.read(), data.read()):
        mode = meta["mode"]
        actors = data.PEOPLE[mode]
        codes = Counter((e["actor"], e["text"]) for e in events if e["exact"])
        groups[meta["study"], mode, meta["method"]].append(
            [{w for w in meta["axis"] if codes[a, w] == 2} for a in actors]
        )
    for study, scope in STUDIES:
        words = source[study]["lip"][scope]["words"]
        if words != sorted(words) or words != source[study]["sign"][scope]["words"]:
            raise ValueError("Mismatched common targets")
        block = {"words": words, "methods": {}}
        distributions = {}
        for lip, sign in METHODS:
            draws = []
            for m, key in [("lip", lip), ("sign", sign)]:
                items = groups[study, m, key]
                marginals = source[study][m][scope]["methods"][key]
                for w in words:
                    if (
                        value(Fraction(sum(w in a for g in items for a in g), len(items)))
                        != marginals["by_word"][w]["both"]
                    ):
                        raise ValueError("Different original per-word count")
                draws.append(items)
            table, dist = compare(*draws, words)
            block["methods"][lip + "-" + sign] = table
            if lip == sign:
                distributions[lip] = dist
        contrasts = {}
        for i, key in enumerate(("single", "pair")):
            diffs = [
                a - b
                for a, b in zip(
                    distributions["balanced"][i], distributions["original"][i], strict=True
                )
            ]
            contrasts[key] = {
                "n_permutations": len(diffs),
                "change": value(diffs[0]),
                "reordered_change": value(sum(diffs) / len(diffs)),
                "change_range": [value(min(diffs)), value(max(diffs))],
            }
        block["contrast"] = contrasts
        result.setdefault(study, {})[scope] = block
    return result


def verify():
    report = evaluate()
    if serialize(report) != REPORT.read_text():
        raise ValueError("Changed joint follow-up distribution")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the initial descriptive table")
    args = parser.parse_args()
    if args.write:
        raw = serialize(evaluate())
        with REPORT.open("x") as stream:
            stream.write(raw)
    else:
        verify()
        print("Verified paired-person intersections and exact reorderings")
