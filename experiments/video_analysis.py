"""Re-score public matched-input experiments. Never joins the official leaderboard."""

import json
from collections import Counter, defaultdict
from statistics import mean

from experiments import initial, video_checks
from experiments.analyze_core import grade, sequences
from experiments.core_probe import CHINESE
from experiments.video_inputs import (
    CONDITIONS,
    FAMILIES,
    MODELS,
    SIZES,
    sha,
    shared_prefix,
)
from experiments.video_receipts import FROZEN, PATH, USAGE, records
from m2m.catalog import MODES, ROOT
from m2m.content import content_keys, paired_content, source_blocks
from m2m.crossed import crossed
from m2m.scenes import WORD_BANK

REPORT = ROOT / "reports/video-summary.json"

COMPARISONS = (
    ("ordered", "shuffled"),
    ("ordered", "white-video"),
    ("board", "white-image"),
    ("ordered", "board"),
)


def contrast(left, right, a, b):
    """Take the very first differing character, offline. Never choose a better later step."""
    prefix = shared_prefix(left, right)
    digit = len(prefix)
    if a["forced"] != prefix or b["forced"] != prefix or a["family"] != b["family"]:
        raise ValueError("Mismatched prefix in the identification probe")
    axis = CHINESE if a["family"] == "digits" else WORD_BANK
    x, y = (axis.index(t[digit]) for t in (left, right))
    da, db = (r["logits"][0][x] - r["logits"][0][y] for r in (a, b))
    return {
        "prefix": prefix,
        "A": left[digit],
        "B": right[digit],
        "margin_a": da,
        "margin_b": db,
        "assignment": "right" if da > db else "reversed" if da < db else "tie",
        "individually_right": da > 0 > db,
        "individually_reversed": da < 0 < db,
        "individually_tied": da == 0 or db == 0,
    }


def identify(pairs):
    return {
        "pairs": len(pairs),
        **{k: sum(p["assignment"] == k for p in pairs) for k in ("right", "reversed", "tie")},
        **{
            k: sum(p[k] for p in pairs)
            for k in ("individually_right", "individually_reversed", "individually_tied")
        },
    }


def outcomes(rows):
    """Single-clip recognition, paired A/B recognition and relative evidence stay separate."""
    pairs = defaultdict(dict)
    for r in rows:
        pair = pairs[r["pair"], r["mode"]]
        if r["side"] in pair:
            raise ValueError("Duplicate A/B prediction")
        pair[r["side"]] = r
    if any(set(group) != {"A", "B"} for group in pairs.values()):
        raise ValueError("Missing side of matched contrast")
    return {key: int(all(v["exact"] for v in group.values())) for key, group in pairs.items()}


def hits(rows):
    predictions = Counter(r["prediction"] for r in rows)
    results = outcomes(rows)
    return {
        "n": len(rows),
        "valid": sum(r["valid"] for r in rows),
        "exact": sum(r["exact"] for r in rows),
        "pairs": len(results),
        "exact_pairs": sum(results.values()),
        "distinct": len(predictions),
        "most_frequent": dict(predictions.most_common(3)),
    }


def transition(left, right):
    if not left or left.keys() != right.keys():
        raise ValueError("Expected matched comparison")
    return {
        "n": len(left),
        "retained": sum(left[k] and right[k] for k in left),
        "lost": sum(left[k] and not right[k] for k in left),
        "gained": sum(right[k] and not left[k] for k in left),
        "neither": sum(not left[k] and not right[k] for k in left),
    }


def compare(rows, other):
    a, b = ({r["name"]: r["exact"] for r in group} for group in (rows, other))
    by_name = {r["name"]: r["prediction"] for r in rows}
    return {
        "individual": transition(a, b),
        "pairs": transition(outcomes(rows), outcomes(other)),
        "same_answer": sum(r["prediction"] == by_name[r["name"]] for r in other),
    }


def primary(qwen, gemma):
    """Flip all modes together; re-test with blocks linked by reused source recordings."""
    a, b = outcomes(qwen), outcomes(gemma)
    labels = content_keys(qwen)
    blocks, linkage = source_blocks(qwen, labels)
    return {
        "n": len(a),
        "qwen": sum(a.values()),
        "gemma": sum(b.values()),
        "delta_gemma_minus_qwen": round((sum(b.values()) - sum(a.values())) / len(a), 6),
        "matched": compare(qwen, gemma),
        "by_content": paired_content(a, b, labels),
        "by_source": paired_content(a, b, blocks),
        "linkage": linkage,
    }


def budget(entries):
    result = {
        "calls": len(entries),
        "decisions": sum(len(data["logits"]) for data, _ in entries),
        "tied_decisions": sum(ties for _, ties in entries),
        "calls_with_ties": sum(ties > 0 for _, ties in entries),
    }
    for key in USAGE:
        values = [data[key] for data, _ in entries]
        result[key] = {
            "min": min(values),
            "max": max(values),
            "total": sum(values),
            "mean": round(mean(values), 3),
        }
    return result


def lengths(dev, test):
    """Use only board width and development labels, retaining all equidistant neighbors."""
    rows = []
    for name, (width, n) in test.items():
        distance = min(abs(width - w) for w, _ in dev.values())
        keys = [k for k, (w, _) in dev.items() if abs(width - w) == distance]
        score = mean(int(dev[k][1] == n) for k in keys)
        rows.append(
            {
                "name": name,
                "width": width,
                "length": n,
                "nearest_dev": keys,
                "credit": score,
            }
        )
    prior = Counter(n for _, n in dev.values())
    top = [n for n, f in prior.items() if f == max(prior.values())]
    return {
        "n": len(test),
        "development": dev,
        "no_width_credit": sum(int(n in top) / len(top) for _, n in test.values()),
        "nearest_width_credit": sum(x["credit"] for x in rows),
        "examples": rows,
    }


def diagnostics(system, probes, costs):
    result = {}
    for cond, rows in system.items():
        signals = probes[cond]
        diagnostic = {
            "recognition": hits(rows),
            "paired_evidence": identify(signals),
            "cost": {k: budget(v) for k, v in costs[cond].items()},
        }
        for family in FAMILIES:
            sub = [r for r in rows if r["profile"] == family + "-v1"]
            subset = [p for p in signals if p["family"] == family]
            detail = {
                "recognition": hits(sub),
                "crossed": crossed(sub),
                "paired_evidence": identify(subset),
                "by_mode": {},
            }
            for mode in MODES:
                examples = [r for r in sub if r["mode"] == mode]
                by_mode = hits(examples)
                by_mode["paired_evidence"] = identify([p for p in subset if p["mode"] == mode])
                if family == "digits":
                    by_mode["multi_digit"] = sequences(examples)
                detail["by_mode"][mode] = by_mode
            if family == "digits":
                detail["by_prefix"] = {
                    group: identify([p for p in subset if bool(p["prefix"]) == forced])
                    for group, forced in (("empty", False), ("given", True))
                }
            diagnostic[family] = detail
        result[cond] = diagnostic
    diff = {}
    for left, right in COMPARISONS:
        a, b = system[left], system[right]
        diff[f"{left}_to_{right}"] = {
            "all": compare(a, b),
            **{
                m: compare([r for r in a if r["mode"] == m], [r for r in b if r["mode"] == m])
                for m in MODES
            },
        }
    return {"conditions": result, "changes": diff}


def analyze(stream):
    """Accept only the output of the input-and-response verifier."""
    stream = list(stream)
    calls = defaultdict(dict)
    sides = defaultdict(dict)
    systems = {m: {c: [] for c in CONDITIONS} for m in MODELS}
    costs = {m: defaultdict(lambda: defaultdict(list)) for m in MODELS}
    probes = {m: defaultdict(list) for m in MODELS}
    widths = {}
    for model, row, data, ties in stream:
        condition, name = data["condition"], row["name"]
        sides[row["pair"], row["mode"]][row["side"]] = row
        forced = data["forced"]
        costs[model][condition]["prefix" if forced else "recognition"].append((data, ties))
        calls[model, condition, name][forced] = data
        if forced:
            continue
        scored = grade(row, condition, data["raw"])
        if not scored["valid"] or scored["exact"] != scored["text_exact"]:
            raise ValueError("Strict and canonical outputs diverged")
        systems[model][condition].append(scored)
        if condition == "board" and row["mode"] == "write" and data["family"] == "digits":
            widths[name] = (data["shape"][1], len(row["text"]))
    for (pid, mode), group in sorted(sides.items()):
        left, right = group["A"], group["B"]
        x, y = left["text"], right["text"]
        prefix = shared_prefix(x, y)
        for model in MODELS:
            for cond in CONDITIONS:
                a, b = (calls[model, cond, r["name"]][prefix] for r in (left, right))
                pair = contrast(x, y, a, b)
                probes[model][cond].append(dict(pair, family=a["family"], pair=pid, mode=mode))
    summary = {
        "primary": primary(systems["qwen"]["ordered"], systems["gemma"]["ordered"]),
        **{m: diagnostics(systems[m], probes[m], costs[m]) for m in MODELS},
    }
    summary["supplement"] = {m: initial.analyze(m, systems[m]["ordered"], calls) for m in MODELS}
    summary["checks"] = video_checks.evaluate(stream)
    return summary, widths, probes


def evaluate(folder=PATH, *, capture=None):
    paths = [f"{m}-{s}-{f}.jsonl" for m in MODELS for s in SIZES for f in FAMILIES]
    if {p.name for p in folder.iterdir() if p.name != ".DS_Store"} != set(paths):
        raise ValueError("Expected only eight raw matched experiment files")
    result = {
        "sources": {p.name: h for p, h in FROZEN.items()},
        "logs": {p: sha((folder / p).read_bytes()) for p in paths},
    }
    widths = {}
    for split in SIZES:
        stream = list(records(split, folder))
        result[split], widths[split], probes = analyze(stream)
        if capture:
            capture(split, stream, probes)
    result["width_only"] = lengths(widths["dev"], widths["test"])
    return result


def serialize(result):
    return json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
