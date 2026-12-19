"""Reproducible sampling diagnostics. Reads public exclusions only. No study or reader paths."""
from m2m.provenance import receipt_digest


import argparse
import hashlib
import json
import random
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from m2m import number_design as design
from m2m import numbers

DRAWS = 1024
PLAN = Path(__file__).with_name("number-design-protocol.md")
REPORT = numbers.ROOT / "reports/number-design.json"
METHODS = ("original", "stratified", "controls")


def draw(method, i, public):
    rng = random.Random(f"m2m-number-design-1/{i}")
    if method == "original":
        pairs = numbers.random_pairs(rng, public)
    elif method in METHODS:
        pairs = design.generate(rng, public, controls=method == "controls")
    else:
        raise ValueError("Unknown number design")
    numbers._items(pairs)
    if method == "controls" and not design.meets_design(pairs, public):
        raise ValueError("Failed independent coverage check")
    return pairs


def part_metrics(group, excluded):
    stats = design.coverage(group)
    hist = stats["digit_frequency"]
    values = [n for p in group for n in p["numbers"]]
    cells = stats["changes"]
    return {
        "all_positions": all(stats["first_difference"]),
        "no_leading_zero": not stats["leading_zero"],
        "zero_both_lengths": {len(n) for n in values if n.startswith("0")} == {3, 4},
        "both_repeat_types_every_cell": all(
            0 < c["adjacent_repeat"] < c["repeated_digit"] for c in cells
        ),
        "leading_zero": stats["leading_zero"],
        "repeat": stats["repeated_digit"],
        "adjacent_repeat": stats["adjacent_repeat"],
        "digit_spread": max(hist) - min(hist),
        "distinct_bigrams": len({n[j : j + 2] for n in values for j in range(len(n) - 1)}),
        "any_public_triple": bool(design.triples(values) & excluded),
    }


def profile(n):
    """Equal digits map to their first occurrence. Do not use the other side or the seed."""
    shape = tuple(n.index(d) for d in n)
    return {"length": len(n), "shape": shape, "shape_zero": (shape, n.find("0"))}


def probability(indices, correct):
    return Fraction(int(correct in indices), len(indices))


def guesses(n, pos, counts):
    positions = range(len(n))
    repeats = [j for j in positions if n.count(n[j]) > 1]
    scores = {
        "uniform": probability(positions, pos),
        "repeat": probability(repeats or positions, pos),
    }
    if counts is not None:
        for method, key in profile(n).items():
            choices = counts.get((method, key), {})
            best = max(choices.values(), default=0)
            mode = [j for j in positions if choices.get(j, 0) == best]
            scores[method] = probability(mode, pos)
    return scores


def cue_report(groups):
    """A single correct answer as oracle input. Never feed related plans into the learned rule."""
    counts = defaultdict(Counter)
    cells = defaultdict(Counter)
    for train, examples in groups:
        for pair in examples:
            if pair["dimension"] != "substitution":
                continue
            a, b = pair["numbers"]
            pos = next(j for j in range(len(a)) if a[j] != b[j])
            for n in (a, b):
                # Accumulate guesses for held-out plans only after all training draws.
                if train:
                    for method, key in profile(n).items():
                        counts[method, key][pos] += 1
                scores = guesses(n, pos, None if train else counts)
                for k in (str(len(n)), "all"):
                    cells["all", k].update(n=1, uniform=scores["uniform"], repeat=scores["repeat"])
                    if not train:
                        cells["held", k].update(n=1, **scores)
    report = {}
    for (part, k), cell in cells.items():
        n = cell["n"]
        rates = {method: round(float(v / n), 8) for method, v in cell.items() if method != "n"}
        report.setdefault(part, {})[k] = {"n": n, "hit_rates": rates}
    return report


def measure(method, draws):
    records = defaultdict(lambda: defaultdict(list))
    public = numbers._public()
    blocked = design.triples(public)
    failures, tests = [], []
    overlap = 0
    stamp = hashlib.sha256()
    for i in range(draws):
        try:
            pairs = draw(method, i, public)
        except ValueError:
            failures.append(i)
            continue
        stamp.update((json.dumps([i, pairs], sort_keys=True) + "\n").encode())
        runs = []
        for split in ("dev", "test"):
            group = [p for p in pairs if p["split"] == split]
            runs.append(design.triples(n for pair in group for n in pair["numbers"]))
            if split == "test":
                tests.append((i < draws // 2, group))
            for k, val in part_metrics(group, blocked).items():
                records[split][k].append(val)
        overlap += bool(runs[0] & runs[1])
    report = {
        "accepted": len(tests),
        "failed_draws": failures,
        "draws_sha256": stamp.hexdigest(),
        "any_shared_triple": overlap,
    }
    for split, columns in records.items():
        report[split] = {
            k: sum(v)
            if isinstance(v[0], bool)
            else {"min": min(v), "mean": round(sum(v) / len(v), 6), "max": max(v)}
            for k, v in columns.items()
        }
    report["substitution_location"] = cue_report(tests)
    return report


def simulate():
    result = {
        "protocol_sha256": receipt_digest(PLAN),
        "status": "design_simulation_only",
        "draws_per_method": DRAWS,
        "fit_draws": DRAWS // 2,
        "methods": {m: measure(m, DRAWS) for m in METHODS},
    }
    return json.dumps(result, ensure_ascii=False, indent=2) + "\n"


def verify():
    if simulate() != REPORT.read_text(encoding="utf-8"):
        raise ValueError("Different number design simulation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the initial aggregate table")
    args = parser.parse_args()
    if args.write:
        raw = simulate()
        with REPORT.open("x", encoding="utf-8") as stream:
            stream.write(raw)
    else:
        verify()
    print(f"Checked {len(METHODS) * DRAWS} simulated plans. No participant data.")
