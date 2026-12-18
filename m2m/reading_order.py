"""Order of A/B clips on the page. No tracking of playback, reader identifiers or times."""

from collections import defaultdict

from .catalog import MODES
from .message_reading import choice, reference

SPACED = "spaced-v1"


def minimum_distance(n):
    """Absolute difference of page positions. Four clips would have a unique non-adjacent pairing."""
    if n < 2 or n % 2:
        raise ValueError("Expected complete A/B pairs")
    return 3 if n >= 12 else 2 if n >= 6 else 1


def triplet(n, rng):
    """Sample three page orders. The two members of pair i have indices 2*i and 2*i+1."""
    limit = minimum_distance(n)
    # Each bit chooses which side comes first in one of the three packets.
    # Of the eight patterns omit only 000 and 111. Every single bit stays fair.
    bits = [rng.randrange(1, 7) for _ in range(n // 2)]
    pages, attempts = [], []
    for slot in range(3):
        positions = list(range(n))
        for attempt in range(1, 257):
            rng.shuffle(positions)
            if all(abs(x - y) >= limit for x, y in zip(positions[::2], positions[1::2])):
                break
        else:
            raise ValueError("Unable to space complete pairs. No packets written.")
        page = [None] * n
        for i, pattern in enumerate(bits):
            x, y = sorted(positions[2 * i : 2 * i + 2])
            first = (pattern >> slot) & 1
            page[x], page[y] = 2 * i + first, 2 * i + (1 - first)
        pages.append(page)
        attempts.append(attempt)
    return pages, attempts


def paired_names(rows, names):
    pairs = defaultdict(dict)
    for name in names:
        row = rows[name]
        sides = pairs[row["pair"]]
        if row["side"] in sides:
            raise ValueError("Repeated side in reading order")
        sides[row["side"]] = name
    if not pairs or any(sides.keys() != {"A", "B"} for sides in pairs.values()):
        raise ValueError("Missing side in reading order")
    return [(sides["A"], sides["B"]) for sides in pairs.values()]


def spaced_pages(rows, names, rng):
    flattened = [name for pair in paired_names(rows, names) for name in pair]
    orders, _ = triplet(len(flattened), rng)
    return [[flattened[i] for i in page] for page in orders]


def _roles(cases, packets):
    pages = defaultdict(list)
    for p in packets.values():
        role = p["family"], p["mode"], p.get("take", 1)
        pages[role].append(p)

    def key(role):
        family, mode, take = role
        return tuple(cases).index(family), MODES.index(mode), take

    for family, mode, take in sorted(pages, key=key):
        group = pages[family, mode, take]
        if len(group) != 3:
            raise ValueError("Expected three packet orders per role")
        pairs = paired_names(cases[family], group[0]["items"].values())
        positions = [{name: i for i, name in enumerate(p["items"].values())} for p in group]
        yield family, mode, take, pairs, group, positions


def audit(cases, packets):
    """Check the delivered order, never infer the design just from a fortunate shuffle."""
    spaced = any("order" in p for p in packets.values())
    if spaced and not all(p.get("order") == SPACED for p in packets.values()):
        raise ValueError("Unknown or mixed reading order designs")
    roles = []
    for family, mode, take, pairs, _, positions in _roles(cases, packets):
        n = 2 * len(pairs)
        limit = minimum_distance(n) if spaced else 1
        offsets = [[pos[b] - pos[a] for pos in positions] for a, b in pairs]
        distances = [abs(d) for group in offsets for d in group]
        unanimous = sum(min(group) > 0 or max(group) < 0 for group in offsets)
        if min(distances) < limit or (spaced and unanimous):
            raise ValueError("Reading order violates the requested pair spacing or direction")
        roles.append(
            {
                "family": family,
                "mode": mode,
                "take": take,
                "pairs": len(pairs),
                "appearances": len(distances),
                "adjacent": distances.count(1),
                "one_between": distances.count(2),
                "min_distance": min(distances),
                "required_distance": limit,
                "same_first": unanimous,
            }
        )
    return {"design": SPACED if spaced else "shuffle", "by_role": roles}


def compare(cases, packets, responses):
    """Describe earlier/later listings on complete panels, with an equal weight per shared clip."""
    results = defaultdict(list)
    for family, mode, take, pairs, group, positions in _roles(cases, packets):
        first = later = comparable = 0
        first_sum = later_sum = 0.0
        for a, b in pairs:
            for name, other in ((a, b), (b, a)):
                truth = reference(cases[family][name])
                pre, post = [], []
                for p, pos in zip(group, positions, strict=True):
                    value, _ = responses[p["id"]][name]
                    target = pre if pos[name] < pos[other] else post
                    target.append(choice(value) == truth)
                first += sum(pre)
                later += sum(post)
                if pre and post:
                    comparable += 1
                    first_sum += sum(pre) / len(pre)
                    later_sum += sum(post) / len(post)
        results[family].append(
            {
                "mode": mode,
                "take": take,
                "appearances": 3 * len(pairs),
                "first_correct": first,
                "later_correct": later,
                "clips": 2 * len(pairs),
                "comparable": comparable,
                "first_rate": first_sum / comparable if comparable else None,
                "later_rate": later_sum / comparable if comparable else None,
                "delta_pp": 100 * (later_sum - first_sum) / comparable if comparable else None,
            }
        )
    return dict(results)
