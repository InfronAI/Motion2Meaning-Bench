"""Audit page layouts with exact pair-position counts and deterministic simulations only."""
from m2m.provenance import receipt_digest


import argparse
import hashlib
import json
import random
from functools import cache
from math import prod
from pathlib import Path

from m2m.reading_order import minimum_distance, triplet

PLAN = Path(__file__).with_name("reading-order-protocol.md")
REPORT = PLAN.parents[1] / "reports/reading-order.json"
SIZES = (4, 8, 12, 16, 24, 36, 48)
METHODS = ("shuffle", "half", "spaced")
DRAWS = 4096


def pair_counts(n, limit):
    """Count each allowed edge's completions. Forbid short edges by inclusion-exclusion."""
    if not 1 <= limit <= n // 2 or n % 2:
        raise ValueError("Invalid size or spacing")
    vertices = tuple(range(n))

    @cache
    def forbidden(v):
        # Coefficient k counts sets of k disjoint forbidden edges. The first
        # vertex is either unused or paired with one of its short-range neighbors.
        if len(v) < 2:
            return (1,)
        counts = list(forbidden(v[1:]))
        for j in range(1, len(v)):
            if v[j] - v[0] >= limit:
                break
            sub = forbidden(v[1:j] + v[j + 1 :])
            if len(sub) == len(counts):
                counts.append(0)
            for k, value in enumerate(sub, 1):
                counts[k] += value
        return tuple(counts)

    def valid(v):
        # Fix k disjoint short edges. Pair up remaining vertices without constraints.
        return sum(
            (-1) ** k * value * prod(range(len(v) - 2 * k - 1, 0, -2))
            for k, value in enumerate(forbidden(v))
        )

    count = valid(vertices)
    matrix = [[0] * n for _ in vertices]
    for i in vertices:
        for j in range(i + limit, n):
            matrix[i][j] = matrix[j][i] = valid(
                vertices[:i] + vertices[i + 1 : j] + vertices[j + 1 :]
            )
    forbidden.cache_clear()
    if count <= 0 or any(sum(row) != count or min(row) < 0 for row in matrix):
        raise ValueError("Inconsistent edge counts")
    return count, matrix


def enumerate_counts(n, limit):
    """Small-case reference: explicitly visit every permitted matching exactly once."""
    matrix = [[0] * n for _ in range(n)]

    def visit(v, edges):
        if not v:
            for i, j in edges:
                matrix[i][j] += 1
                matrix[j][i] += 1
            return 1
        return sum(
            visit(v[1:k] + v[k + 1 :], edges + [(v[0], other)])
            for k, other in enumerate(v[1:], 1)
            if other - v[0] >= limit
        )

    return visit(list(range(n)), []), matrix


def exact(method, n):
    if method == "half":
        return 1, [[int(abs(j - i) == n // 2) for j in range(n)] for i in range(n)]
    return pair_counts(n, minimum_distance(n) if method == "spaced" else 1)


def draw(method, n, rng):
    if method == "spaced":
        return triplet(n, rng)
    if method == "shuffle":
        return [rng.sample(range(n), n) for _ in range(3)], [1] * 3
    if method != "half":
        raise ValueError("Unknown comparator")
    directions = [rng.randrange(1, 7) for _ in range(n // 2)]
    pages = []
    for i in range(3):
        first = [2 * j + ((bits >> i) & 1) for j, bits in enumerate(directions)]
        rng.shuffle(first)
        pages.append(first + [k ^ 1 for k in first])
    return pages, [1] * 3


def measure(method, n, draws):
    rng = random.Random(f"m2m-order-1/{method}/{n}")
    stamp = hashlib.sha256()
    adjacent = one_between = same_half = same_first = attempts = most_tries = 0
    total, matrix = exact(method, n)
    predicted = [row.index(max(row)) for row in matrix]
    observed = [[0] * n for _ in range(n)]
    for _ in range(draws):
        pages, tries = draw(method, n, rng)
        attempts += sum(tries)
        most_tries = max(most_tries, *tries)
        earlier = [0] * (n // 2)
        if len(pages) != 3:
            raise ValueError("Wrong number of readers")
        for order in pages:
            if sorted(order) != list(range(n)):
                raise ValueError("Incomplete coverage")
            stamp.update(bytes(order))
            positions = [0] * n
            for i, item in enumerate(order):
                positions[item] = i
            for pair, (a, b) in enumerate(zip(positions[::2], positions[1::2], strict=True)):
                if matrix[a][b] == 0:
                    raise ValueError("Impossible arrangement")
                earlier[pair] += int(a < b)
                adjacent += abs(a - b) == 1
                one_between += abs(a - b) == 2
                same_half += (a < n // 2) == (b < n // 2)
                observed[a][b] += 1
                observed[b][a] += 1
        same_first += earlier.count(0) + earlier.count(3)
    maxima = [max(row) for row in matrix]
    if method == "spaced" and (same_first or (n >= 6 and adjacent) or max(maxima) == total):
        raise ValueError("Spaced layouts failed the design check")
    pages = draws * 3
    return {
        "layout_sha256": stamp.hexdigest(),
        "attempts": attempts,
        "max_attempts": most_tries,
        "pair_groups": n // 2 * draws,
        "appearances": n // 2 * pages,
        "adjacent": adjacent,
        "one_between": one_between,
        "same_half": same_half,
        "same_first": same_first,
        "matchings": total,
        "best_mean": round(sum(maxima) / (n * total), 9),
        "best_max": round(max(maxima) / total, 9),
        "simulated_mean": round(
            sum(observed[i][j] for i, j in enumerate(predicted)) / (n * pages), 9
        ),
        "max_frequency_error": round(
            max(
                abs(observed[i][j] / pages - matrix[i][j] / total)
                for i in range(n)
                for j in range(n)
            ),
            9,
        ),
    }


def simulate():
    for n in range(2, 13, 2):
        for limit in range(1, min(n // 2, 3) + 1):
            if pair_counts(n, limit) != enumerate_counts(n, limit):
                raise ValueError("Inclusion-exclusion and enumeration differ")
    result = {
        "protocol_sha256": receipt_digest(PLAN),
        "status": "layout_only",
        "triplets_per_cell": DRAWS,
        "sizes": {str(n): {m: measure(m, n, DRAWS) for m in METHODS} for n in SIZES},
    }
    return json.dumps(result, indent=2) + "\n"


def verify():
    if simulate() != REPORT.read_text(encoding="utf-8"):
        raise ValueError("Reading order simulation changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the first aggregate report")
    args = parser.parse_args()
    if args.write:
        raw = simulate()
        with REPORT.open("x", encoding="utf-8") as stream:
            stream.write(raw)
    else:
        verify()
    print(f"Checked {DRAWS * len(METHODS) * len(SIZES)} simulated page triplets. No reader data.")
