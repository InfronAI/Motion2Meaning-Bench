"""Supplementary tie sensitivity and repeatability, with no hypothetical completion scored."""
from m2m.provenance import receipt_digest


import json
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path

from experiments.core_probe import CHINESE
from experiments.video_inputs import CONDITIONS, FAMILIES, MODELS, sha
from m2m.scenes import WORD_BANK

PLAN = Path(__file__).with_name("video-checks.md")
CHECKSUM = "3d994bf1aa578c983acd4d1bbb089a49bee92c96902578d22e48f6fc3cafe142"
ERRORS = ("exact", "first", "later", "early_stop", "extra_digit")


def branch(data, reference):
    """After the first divergent decision there is no observation of the alternative path."""
    if data["forced"]:
        raise ValueError("The tie bound applies only to free recognition")
    answer = json.loads(data["raw"])["text"]
    alphabet = CHINESE if data["family"] == "digits" else WORD_BANK
    error = "exact"
    for i, (chosen, wanted) in enumerate(zip_longest(answer, reference)):
        if chosen == wanted:
            continue
        if wanted is None:
            error = "extra_digit"
        elif chosen is None:
            error = "early_stop"
        else:
            error = "later" if i else "first"
        axis = len(alphabet) if wanted is None else alphabet.index(wanted)
        scores = data["logits"][i]
        return error, False, scores[axis] == max(scores)
    return error, all(s.count(max(s)) == 1 for s in data["logits"]), True


def bounds(entries):
    pairs = defaultdict(dict)
    errors = Counter()
    low = high = 0
    for case, data in entries:
        error, certain, possible = branch(data, case["text"])
        errors[error] += 1
        low += certain
        high += possible
        bucket = pairs[case["pair"], case["mode"]]
        if case["side"] in bucket:
            raise ValueError("Duplicate side in tie bound")
        bucket[case["side"]] = (certain, error == "exact", possible)
    if not pairs or any(s.keys() != {"A", "B"} for s in pairs.values()):
        raise ValueError("Incomplete tie bound")
    actual = [sum(s["A"][i] and s["B"][i] for s in pairs.values()) for i in range(3)]
    return {
        "n": len(entries),
        "pairs": len(pairs),
        "outcomes": {e: errors[e] for e in ERRORS},
        "single_bounds": [low, errors["exact"], high],
        "pair_bounds": actual,
    }


def repeatability(entries):
    """Count repeats after a group's first call. Never group by a flattened tensor alone."""
    duplicates = {}
    seen = {}
    groups = {"repeat": Counter(), "prefix": Counter()}
    for _, r in entries:
        pref = r["forced"]
        same = (r["family"], r["prompt_sha256"], tuple(r["shape"]), r["rgb_sha256"], pref)
        previous = duplicates.get(same)
        if previous is not None:
            item = groups["repeat"]
            item["n"] += 1
            item["raw_different"] += previous["raw"] != r["raw"]
            item["logits_different"] += previous["logits"] != r["logits"]
        else:
            duplicates[same] = r
        k = r["name"], r["condition"]
        if not pref:
            seen[k] = r
        elif json.loads(seen[k]["raw"])["text"].startswith(pref):
            item = groups["prefix"]
            item["n"] += 1
            item["raw_different"] += seen[k]["raw"] != r["raw"]
            item["logits_different"] += seen[k]["logits"][len(pref) :] != r["logits"]
    return {
        kind: {k: c[k] for k in ("n", "raw_different", "logits_different")}
        for kind, c in groups.items()
    }


def evaluate(stream):
    if receipt_digest(PLAN) != CHECKSUM:
        raise ValueError("Changed tie-check protocol")
    result = {"protocol_sha256": CHECKSUM}
    for m in MODELS:
        entries = [(row, d) for model, row, d, _ in stream if m == model]
        result[m] = {"consistency": repeatability(entries)}
        for cond in CONDITIONS:
            free = [(r, d) for r, d in entries if d["condition"] == cond and not d["forced"]]
            result[m][cond] = {
                "all": bounds(free),
                **{f: bounds([(r, d) for r, d in free if d["family"] == f]) for f in FAMILIES},
            }
    return result
