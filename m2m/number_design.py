"""Optional stratified design for the continuous-number pilot. No media or responses."""

from collections import Counter, defaultdict
from itertools import combinations, pairwise, product

DIGITS = "0123456789"
CELLS = tuple(product(("order", "substitution"), (3, 4)))


def triples(numbers):
    return {n[i : i + 3] for n in numbers for i in range(len(n) - 2)}


def _positions(rng, dev):
    """Two different positions per cell and block. Rotate omissions across the test blocks."""
    if dev:
        first = rng.randrange(2)
        return [[(0, 1), (first, 2), (1 - first, 2), (rng.randrange(3), 3)]]

    def cycle():
        a, b, c = rng.sample(range(3), 3)
        return [(a, b), (b, c), (c, a)]

    a, b, c, d = rng.sample(range(4), 4)
    return list(zip([(0, 1)] * 3, cycle(), cycle(), [(a, b), (c, d), (a, c)], strict=True))


def _controls(rng, layouts):
    """Keep repeats unrelated to some substitutions, without moving the per-cell marginals."""
    blocks = [{} for _ in layouts]
    # One three-digit block and one or two different four-digit blocks. This gives a
    # repeated position a 2/3 or 1/2 chance of changing, respectively, in expectation.
    three = rng.choice([i for i, layout in enumerate(layouts) if 1 in layout[2]])
    others = [i for i in range(3) if i != three]
    for n, stable in ((3, [three]), (4, rng.sample(others, rng.choice((1, 2))))):
        remaining = []
        adjacent = rng.choice((False, True))
        need = 3
        for i, layout in enumerate(layouts):
            x, y = layout[n - 1]
            if i not in stable:
                remaining.extend([(i, x), (i, y)])
                continue
            # On a three-digit input, two unchanged adjacent positions leave an
            # endpoint for the change. A separated pair leaves the middle position.
            switch = (x == 1) == adjacent if n == 3 else rng.randrange(2)
            if switch:
                x, y = y, x
            blocks[i][n, x] = "keep-adjacent" if adjacent else "keep-apart"
            blocks[i][n, y] = "distinct"
            need -= 2 * adjacent
            adjacent = not adjacent
        possible = [key for key in remaining if n == 4 or key[1] != 1]
        apart = rng.sample(possible, len(remaining) - need)
        for i, pos in remaining:
            blocks[i][n, pos] = "apart" if (i, pos) in apart else "adjacent"
    return blocks


def _patterns(rng, positions, controls):
    """Digits are symbolic within each pair. Compare adjacent and separated repeats."""
    pairs = []
    for (kind, n), locations in zip(CELLS, positions, strict=True):
        x, y = locations
        if rng.randrange(2):
            x, y = y, x
        # A separated repeat in a three-digit substitution must change an endpoint.
        if kind == "substitution" and n == 3 and y == 1:
            x, y = y, x
        for j, pos in enumerate((x, y)):
            a = list(range(n))
            if kind == "order":
                if j:
                    # Swapping moves one duplicate next to, or away from, its twin.
                    near = rng.choice([i for i in (pos - 1, pos + 2) if 0 <= i < n])
                    a[near] = pos + rng.randrange(2)
                b = a.copy()
                b[pos], b[pos + 1] = a[pos + 1], a[pos]
            else:
                rule = controls.get((n, pos), "apart" if j else "adjacent")
                unchanged = [i for i in range(n) if i != pos]
                if rule.startswith("keep-"):
                    choices = [
                        (u, v)
                        for u, v in combinations(unchanged, 2)
                        if (v - u == 1) == (rule == "keep-adjacent")
                    ]
                    u, v = rng.choice(choices)
                    a[v] = u
                b = a.copy()
                if rule in ("adjacent", "apart"):
                    source = [i for i in unchanged if (abs(i - pos) == 1) == (rule == "adjacent")]
                    b[pos] = rng.choice(source)
                else:
                    b[pos] = n
            pairs.append((kind, a, b))
    return pairs


def _allocate(rng, patterns, five):
    """Distribute 56 occurrences over ten bins. Four bins take five and six take six."""
    tokens = defaultdict(list)
    for i, (_, a, b) in enumerate(patterns):
        for symbol, weight in Counter(a + b).items():
            tokens[weight].append((i, symbol))
    # Multiplicities per block are {4:2, 3:4, 2:16, 1:4}, or {4:3, 3:2, 2:16, 1:6}
    # with one cell containing the unchanged-repeat and all-distinct controls.
    # Put the heavy tokens into separate bins. Pair two singles with triples so that
    # precisely four totals are odd. Fill the remaining capacity with weight-two tokens.
    heavy = len(tokens[4])
    bins = {4: list(range(heavy)), 3: list(range(heavy, heavy + len(tokens[3])))}
    rest = [i for i in range(10) if i not in bins[3]]
    bins[1] = rng.sample(bins[3], 2) + rng.sample(rest, len(tokens[1]) - 2)
    loads = Counter()
    for weight, group in bins.items():
        for index in group:
            loads[index] += weight
    bins[2] = [i for i in range(10) for _ in range((6 - loads[i]) // 2)]
    where = {}
    for weight, group in bins.items():
        rng.shuffle(group)
        where.update(zip(tokens[weight], group, strict=True))
    odd = [i for i in range(10) if loads[i] % 2]
    even = [i for i in range(10) if i not in odd]
    starts = defaultdict(list)
    for i, (_, a, b) in enumerate(patterns):
        if len({where[i, k] for k in set(a + b)}) != len(set(a + b)):
            return None
        for side in (a, b):
            starts[where[i, side[0]]].append((i, len(side)))
    # Three leading zeros, in two pairs of different lengths. One is a first-position change.
    candidates = [
        k
        for k in (odd if "0" in five else even)
        if len(starts[k]) == 3 and len(set(starts[k])) == 2 and len({n for _, n in starts[k]}) == 2
    ]
    if not candidates:
        return None
    zero = rng.choice(candidates)
    digits = {zero: "0"}
    for group, values in ((odd, five), (even, [d for d in DIGITS if d not in five])):
        available = [d for d in values if d != "0"]
        rng.shuffle(available)
        digits.update(zip((i for i in group if i != zero), available, strict=True))
    result = []
    for i, (kind, a, b) in enumerate(patterns):
        numbers = ["".join(digits[where[i, k]] for k in side) for side in (a, b)]
        rng.shuffle(numbers)
        result.append({"dimension": kind, "numbers": numbers})
    return result


def separate(pairs, blocked):
    """A three-digit run may recur inside its contrast, never in another contrast."""
    seen = set(blocked)
    for pair in pairs:
        current = triples(pair["numbers"])
        if seen & current:
            return False
        seen.update(current)
    return True


def _portion(rng, excluded, split, controls):
    # Discard an unproductive layout, not the constraints or a previous split.
    for _ in range(16):
        blocked = set(excluded)
        positions = _positions(rng, split == "dev")
        rules = _controls(rng, positions) if controls and split == "test" else [{}] * len(positions)
        # Across three test blocks each digit has one or two five-count assignments.
        order = rng.sample(DIGITS, 10)
        order.extend(rng.sample(order[:8], 2))
        portion = []
        for i, layout in enumerate(positions):
            for _ in range(1024):
                batch = _allocate(rng, _patterns(rng, layout, rules[i]), order[i * 4 : i * 4 + 4])
                if batch and separate(batch, blocked):
                    break
            else:
                break
            blocked.update(triples(n for p in batch for n in p["numbers"]))
            portion.extend(dict(pair, split=split) for pair in batch)
        else:
            rng.shuffle(portion)
            return portion
    raise ValueError("Could not construct a balanced block. No plan was written.")


def generate(rng, public, *, controls=True):
    """Use unexposed contrasts. Disabling the test controls is for the simulation only."""
    blocked = triples(public)
    dev = _portion(rng, blocked, "dev", controls)
    blocked.update(triples(n for p in dev for n in p["numbers"]))
    return dev + _portion(rng, blocked, "test", controls)


def coverage(pairs):
    """Summarize groups of distinct content, without showing answers or packet codes."""
    numbers = [n for p in pairs for n in p["numbers"]]
    counts = Counter("".join(numbers))
    zero = Counter(sum(n.startswith("0") for n in p["numbers"]) for p in pairs)
    first, by_cell = Counter(), []
    for kind, length in CELLS:
        group = [
            p["numbers"] for p in pairs if p["dimension"] == kind and len(p["numbers"][0]) == length
        ]
        positions = [0] * (length - (kind == "order"))
        repeats = adjacent = 0
        for a, b in group:
            j = next(i for i in range(length) if a[i] != b[i])
            first[j] += 1
            positions[j] += 1
            for n in (a, b):
                repeats += len(set(n)) < length
                adjacent += any(x == y for x, y in pairwise(n))
        by_cell.append(
            {
                "dimension": kind,
                "length": length,
                "first_difference": positions,
                "repeated_digit": repeats,
                "adjacent_repeat": adjacent,
            }
        )
    return {
        "pairs": len(pairs),
        "messages": len(numbers),
        "leading_zero": zero[1] + 2 * zero[2],
        "leading_zero_pairs": {"one_side": zero[1], "both": zero[2]},
        "repeated_digit": sum(c["repeated_digit"] for c in by_cell),
        "adjacent_repeat": sum(c["adjacent_repeat"] for c in by_cell),
        "digit_frequency": [counts[d] for d in DIGITS],
        "first_difference": [first[j] for j in range(4)],
        "changes": by_cell,
    }


def meets_design(pairs, public):
    """Audit an already validated number plan from the strings, not the sampler's internals."""
    if not separate(pairs, triples(public)):
        return False
    for split, blocks in (("dev", 1), ("test", 3)):
        group = [p for p in pairs if p["split"] == split]
        summary = coverage(group)
        frequencies = summary["digit_frequency"]
        if (
            len(group) != 8 * blocks
            or max(frequencies) - min(frequencies) != 1
            or not all(summary["first_difference"])
            or summary["leading_zero_pairs"] != {"one_side": blocks, "both": blocks}
        ):
            return False
        leading, stable = Counter(), Counter()
        for p in group:
            a, b = p["numbers"]
            if a.startswith("0") or b.startswith("0"):
                leading[len(a)] += 1
            repeats = [len(n) - len(set(n)) for n in (a, b)]
            if max(repeats) > 1:
                return False
            if p["dimension"] == "substitution" and sum(repeats) == 2:
                pos = next(i for i in range(len(a)) if a[i] != b[i])
                if a.count(a[pos]) != 1 or b.count(b[pos]) != 1:
                    return False
                stable[len(a)] += 1
        if split == "dev" and stable:
            return False
        if split == "test" and (stable[3] != 1 or stable[4] not in (1, 2)):
            return False
        if leading != {3: blocks, 4: blocks}:
            return False
        for cell in summary["changes"]:
            positions = cell["first_difference"]
            if (
                sum(positions) != 2 * blocks
                or max(positions) - min(positions) > 1
                or cell["repeated_digit"] != 2 * blocks
                or cell["adjacent_repeat"] != blocks
            ):
                return False
    return True
