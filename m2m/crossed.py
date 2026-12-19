"""Diagnostics for independently answered A/B x lip/write/sign cells."""

from .grade import KEYS
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from math import factorial

from .catalog import MODES
from .grade import canonical
from .numbers import PROFILE as NUMBER_PROFILE


def _histogram(matrix):
    """Exact permutation distribution of diagonal sums, counting labelled permutations."""
    n = len(matrix)
    if not 1 <= n <= 16 or any(len(row) != n for row in matrix):
        raise ValueError("Exact test requires square strata with 1..16 content pairs")

    @lru_cache(None)
    def visit(mask):
        i = mask.bit_count()
        if i == n:
            return {0: 1}
        counts = Counter()
        for j, value in enumerate(matrix[i]):
            if not mask & (1 << j):
                for total, count in visit(mask | (1 << j)).items():
                    counts[total + value] += count
        return counts

    return visit(0)


def _permute(strata, mode, observed):
    """Move a whole A/B block with all takes. Hold the other two modes fixed."""
    matrices = []
    for blocks in strata.values():
        matrix = [
            [
                sum(
                    all((source if m == mode else dest)[take, side, m]["exact"] for m in MODES)
                    for take, side, m0 in dest
                    if m0 == mode
                )
                for source in blocks
            ]
            for dest in blocks
        ]
        matrices.append(matrix)
    return permutation_summary(matrices, observed)


def permutation_summary(matrices, observed):
    """Combine independent within-stratum permutations of integer-valued scores."""
    hist = {0: 1}
    for matrix in matrices:
        combined = Counter()
        for x, nx in _histogram(matrix).items():
            for y, ny in hist.items():
                combined[x + y] += nx * ny
        hist = combined
    if observed not in hist:
        raise ValueError("Observed value is not attainable by these permutations")
    n = sum(hist.values())
    total = sum(k * v for k, v in hist.items())
    # Exact two-sided tail by distance to the conditional expectation, ties included.
    tail = sum(v for k, v in hist.items() if abs(k * n - total) >= abs(observed * n - total))
    return {
        "distribution": {str(k): hist[k] for k in sorted(hist)},
        "expected": round(total / n, 6),
        "delta": round(observed - total / n, 6),
        "p_two_sided": round(tail / n, 8) if len(hist) > 1 else None,
        "status": "informative"
        if len(hist) > 1
        else ("no_exchangeable_pairs" if n == 1 else "constant_null"),
    }


def _paired_takes(cells):
    """Match the same content in two role groups before counting joint hits."""
    if any({t for t, _, _ in block} != {1, 2} for block in cells.values()):
        raise ValueError("Continuous numbers require both recording roles for every pair")

    def overlap(modes, paired):
        counts = Counter()
        for block in cells.values():
            for sides in ("AB",) if paired else ("A", "B"):
                hits = tuple(
                    all(block[t, s, m]["exact"] for s in sides for m in modes) for t in (1, 2)
                )
                counts[hits] += 1
        both = counts[True, True]
        return {
            "n": counts.total(),
            "first": both + counts[True, False],
            "second": both + counts[False, True],
            "both": both,
            "first_only": counts[True, False],
            "second_only": counts[False, True],
            "neither": counts[False, False],
        }

    return {
        "by_mode": {
            m: {"messages": overlap([m], False), "pairs": overlap([m], True)} for m in MODES
        },
        "three_way": overlap(MODES, False),
        "all_cells": overlap(MODES, True),
    }


def crossed(rows):
    """Compute observed counts, format ceilings and conditional alignment tests."""
    if not rows or len({(r["profile"], r["split"]) for r in rows}) != 1:
        raise ValueError("One nonempty profile and split required")
    cells = defaultdict(dict)
    for row in rows:
        key = row["take"], row["side"], row["mode"]
        block = cells[row["pair"]]
        if key in block or (row["exact"], row["valid"]) not in ((0, 0), (0, 1), (1, 1)):
            raise ValueError("Duplicate cell or invalid hit flags")
        block[key] = row
    strata = defaultdict(list)
    modes = {
        mode: Counter(n=0, valid=0, exact=0, pairs=0, valid_pairs=0, exact_pairs=0)
        for mode in MODES
    }
    patterns = Counter()
    triples = complete = six = 0
    for pid, block in sorted(cells.items()):
        takes = tuple(sorted({t for t, _, _ in block}))
        if set(block) != set(product(takes, "AB", MODES)):
            raise ValueError(f"Incomplete A/B x three-way block: {pid}")
        dimensions = {r["dimension"] for r in block.values()}
        if len(dimensions) != 1:
            raise ValueError("Mixed contrast dimensions")
        lengths = []
        labels = []
        for side in "AB":
            refs = [block[t, side, m] for t, m in product(takes, MODES)]
            facts = {tuple(sorted(canonical(r["facts"], r.get("rules")).items())) for r in refs}
            if len(facts) != 1:
                raise ValueError("Misaligned references")
            labels.append(facts.pop())
            if rows[0]["profile"] in ("digits-v1", NUMBER_PROFILE):
                lengths.append(len(dict(labels[-1])[KEYS["number"]]))
        if labels[0] == labels[1]:
            raise ValueError("Identical A/B labels")
        stratum = (dimensions.pop(), tuple(lengths), takes)
        strata[stratum].append(block)
        for t in takes:
            for mode in MODES:
                a, b = (block[t, s, mode] for s in "AB")
                modes[mode].update(
                    n=2,
                    pairs=1,
                    valid=a["valid"] + b["valid"],
                    exact=a["exact"] + b["exact"],
                    valid_pairs=a["valid"] * b["valid"],
                    exact_pairs=a["exact"] * b["exact"],
                )
            for side in "AB":
                group = [block[t, side, m] for m in MODES]
                complete += all(r["valid"] for r in group)
                triples += all(r["exact"] for r in group)
                patterns["".join("1" if r["exact"] else "0" for r in group)] += 1
            six += all(block[t, s, m]["exact"] for s, m in product("AB", MODES))
    return {
        "mode_order": list(MODES),
        "by_mode": {m: dict(c) for m, c in modes.items()},
        "hit_patterns": dict(sorted(patterns.items())),
        "three_way": {
            "n": sum(patterns.values()),
            "valid": complete,
            "exact": triples,
            "ceiling": min(complete, *(c["exact"] for c in modes.values())),
        },
        "six_of_six": {"n": sum(patterns.values()) // 2, "exact": six},
        "content_pairs": len(cells),
        "strata": [
            {
                "dimension": d,
                "digit_lengths": list(length),
                "takes": list(takes),
                "pairs": len(group),
            }
            for (d, length, takes), group in sorted(strata.items())
        ],
        "permutations_per_mode": _permutations(strata),
        "alignment": {m: _permute(strata, m, triples) for m in MODES},
        **({"paired_takes": _paired_takes(cells)} if rows[0]["profile"] == NUMBER_PROFILE else {}),
    }


def _permutations(strata):
    result = 1
    for blocks in strata.values():
        result *= factorial(len(blocks))
    return result
