"""Private continuous pilot checks. Keep subject IDs, responses and target strings local."""

from .grade import KEYS
import csv
import json
from collections import Counter, defaultdict
from itertools import pairwise

from .field import recheck
from .grade import _unique
from .screen import review_items


def bind(plan, suite, split, pairs, expected):
    """Join only an independently checked intake. Never copy private codes into a dashboard."""
    if suite is None or suite.name != split or suite.parent.name != "suite":
        raise ValueError("Use the reviewed intake's suite/dev or suite/test for --audit-plan")
    root = suite.parent.parent
    checked = recheck(plan, root, expected=expected, pairs=pairs)
    with (root / "review.csv").open(encoding="utf-8-sig", newline="") as stream:
        participants = {r["participant"].strip().casefold() for r in csv.DictReader(stream)}
    receipt = json.loads((root / "receipt.json").read_text(), object_pairs_hook=_unique)
    return participants, review_items(receipt["clips"]), checked


def characteristics(number):
    tags = []
    if number.startswith("0"):
        tags.append("leading_zero")
    if len(set(number)) < len(number):
        tags.append("repeat")
    if any(a == b for a, b in pairwise(number)):
        tags.append("adjacent")
    return tags


def number_errors(rows, votes):
    """Analyze both expressions of every number without treating them as independent messages."""
    cells = defaultdict(dict)
    labels = {}
    for name, r in rows.items():
        labels[r["pair"], r["side"]] = r["facts"][KEYS["number"]]
        readings = [x for x, _ in votes[name]]
        tally = Counter(x for x in readings if x is not None)
        answer = next((v for v, n in tally.items() if n >= 2), None)
        group = cells[r["mode"], r["pair"], r["side"]]
        if r["take"] in group or len(readings) != 3:
            raise ValueError("Invalid number reader coverage")
        group[r["take"]] = (r, answer, readings.count(None))
    groups = defaultdict(
        lambda: Counter(
            messages=0,
            clips=0,
            judgments=0,
            abstained=0,
            exact=0,
            no_majority=0,
            other_side=0,
            wrong_length=0,
            other_error=0,
            both_correct=0,
            both_wrong=0,
            same_wrong_answer=0,
        )
    )
    for (mode, pair, side), takes in cells.items():
        if set(takes) != {1, 2}:
            raise ValueError("Expected both recordings of each number")
        number = labels[pair, side]
        opposite = labels[pair, "B" if side == "A" else "A"]
        first = next(i for i, (x, y) in enumerate(zip(number, opposite, strict=True), 1) if x != y)
        keys = [
            "all",
            mode,
            f"{takes[1][0]['dimension']}-{len(number)}",
            f"position-{first}",
            *characteristics(number),
        ]
        a, b = (takes[t][1] for t in (1, 2))
        for key in keys:
            table = groups[key]
            table.update(
                messages=1,
                both_correct=int(a == b == number),
                both_wrong=int(a != number and b != number),
                same_wrong_answer=int(a is not None and a == b and a != number),
            )
            for _, answer, abstained in takes.values():
                if answer is None:
                    status = "no_majority"
                elif answer == number:
                    status = "exact"
                elif answer == opposite:
                    status = "other_side"
                elif len(answer) != len(number):
                    status = "wrong_length"
                else:
                    status = "other_error"
                table.update(clips=1, judgments=3, abstained=abstained)
                table[status] += 1
    return dict(sorted(groups.items()))
