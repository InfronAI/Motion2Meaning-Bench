"""Supplementary full-alphabet first-character evidence. No guessed continuation is scored."""
from m2m.provenance import receipt_digest


from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from experiments.core_probe import CHINESE
from experiments.video_inputs import FAMILIES, sha
from m2m.catalog import MODES
from m2m.scenes import WORD_BANK

PLAN = Path(__file__).with_name("initial-protocol.md")
CHECKSUM = "ac6a79b95cf9d4fa9efaae71ff7bfc6c03fe024492961fbd164f60606a77ef73"
CONTROLS = {"ordered": "white-video", "shuffled": "white-video", "board": "white-image"}


def first(data, control):
    """No reference string is accepted at the decoding boundary."""
    if (
        data["forced"]
        or control["forced"]
        or any(
            data[k] != control[k]
            for k in ("axis", "family", "name", "shape", "prompt_sha256", "model")
        )
        or control["condition"] != CONTROLS[data["condition"]]
    ):
        raise ValueError("Need an unforced, shape- and prompt-matched white control")
    raw, blank = data["logits"][0], control["logits"][0]
    axis = WORD_BANK if data["family"] == "words" else CHINESE
    if len(raw) != len(axis) or len(blank) != len(axis):
        raise ValueError("Expected scores for the whole initial alphabet")
    centered = [x - y for x, y in zip(raw, blank, strict=True)]
    return {
        k: dict(zip(axis, scores, strict=True))
        for k, scores in (("raw", raw), ("centered", centered))
    }


def evaluate_letters(scores, letter):
    top = max(scores.values())
    tied = sum(s == top for s in scores.values()) > 1
    value = scores[letter]
    comparisons = sum(
        (2 if value > s else int(value == s)) for k, s in scores.items() if k != letter
    )
    return (not tied and top == value, tied, Fraction(comparisons, 2 * (len(scores) - 1)))


def summarize(rows):
    hits = {"raw": {}, "centered": {}}
    pairs = defaultdict(dict)
    for row, scores in rows:
        letter = row["text"][0]
        key = row["name"]
        pairs[row["pair"], row["mode"]][row["side"]] = (key, letter)
        for method, values in scores.items():
            hits[method][key] = evaluate_letters(values, letter)
    distinct = []
    for sides in pairs.values():
        (a, left), (b, right) = sides["A"], sides["B"]
        if left != right:
            distinct.append((a, b))
    result = {"n": len(rows), "pairs_different_initial": len(distinct)}
    for method, items in hits.items():
        result[method] = {
            "correct": sum(v[0] for v in items.values()),
            "tied": sum(v[1] for v in items.values()),
            "average_pairwise_win": round(float(sum(v[2] for v in items.values()) / len(rows)), 6),
            "both_correct": sum(items[x][0] and items[y][0] for x, y in distinct),
        }
    raw, changed = hits.values()
    result["gained"] = sum(changed[k][0] and not raw[k][0] for k in raw)
    result["lost"] = sum(raw[k][0] and not changed[k][0] for k in raw)
    return result


def analyze(model, examples, lookup):
    if receipt_digest(PLAN) != CHECKSUM:
        raise ValueError("Unexpected initial-character analysis plan")
    result = {"protocol_sha256": CHECKSUM}
    for cond, white in CONTROLS.items():
        groups = defaultdict(list)
        for row in examples:
            k = row["name"]
            data = lookup[model, cond, k][""]
            scores = first(data, lookup[model, white, k][""])
            groups[data["family"]].append((row, scores))
        result[cond] = {
            f: {
                "all": summarize(groups[f]),
                **{m: summarize([(r, v) for r, v in groups[f] if r["mode"] == m]) for m in MODES},
            }
            for f in FAMILIES
        }
    return result
