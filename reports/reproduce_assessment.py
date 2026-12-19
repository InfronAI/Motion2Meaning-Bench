"""Offline, read-only checks underlying assessment.md. Run from a complete checkout."""

import hashlib
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from m2m import grade, motion, stats
from m2m.provenance import receipt_digest

REPEATS = 20
RUNS = ROOT / "reports/runs"


def input_hashes():
    files = (
        "reports/leaderboard.json",
        "reports/inventory.json",
        "m2m/motion.py",
        "m2m/stats.py",
        "m2m/grade.py",
    )
    return {f: receipt_digest(ROOT / f) for f in files}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def trials(run_id):
    data = load(RUNS / (run_id + ".json"))["run"]["trials"]
    return {item["name"]: item for item in data}


def groups(rows, fields, n):
    index = defaultdict(list)
    for i, row in enumerate(rows):
        index[tuple(row[k] for k in fields)].append(i)
    assert all(len(v) == n for v in index.values())
    return list(index.values())


def joint(flags, buckets):
    return [int(all(flags[i] for i in block)) for block in buckets]


def contrast(rows, block):
    return tuple(sorted(json.dumps(rows[i]["facts"], sort_keys=True) for i in block))


def compare(left, right, pairs):
    return {
        "clip": stats.mcnemar_exact(left, right),
        "pair": stats.mcnemar_exact(joint(left, pairs), joint(right, pairs)),
    }


def contrast_p(rows, pairs, left, right):
    # Conditional sign flip of *all* paired differences for the same unordered fact contrast.
    deltas = Counter()
    for pair in pairs:
        deltas[contrast(rows, pair)] += sum(right[i] - left[i] for i in pair)
    null = Counter({0: 1})
    for value in deltas.values():
        temp = Counter()
        for s, count in null.items():
            temp[s + value] += count
            temp[s - value] += count
        null = temp
    observed = abs(sum(deltas.values()))
    return sum(n for s, n in null.items() if abs(s) >= observed) / sum(null.values())


def replay(directory, rows, pairs):
    group = directory.parent.name.removeprefix("tasks-")
    ids = {k: f"ridge-{group}-{k}" for k in ("pooled", "temporal")}
    weights = {k: load(ROOT / f"data/classifiers/{v}.json") for k, v in ids.items()}
    archive = {k: trials(v + "-test") for k, v in ids.items()}
    hits = defaultdict(list)
    changes = Counter()
    reverse_labels = []
    for row in rows:
        frames = motion.decode(directory / row["name"] / "environment/input.mp4")
        base = {}
        for k in ids:
            pred = motion.classify(weights[k], frames)[0]
            assert pred == json.loads(archive[k][row["name"]]["answer"])
            base[k] = pred
            hits[k].append(grade.score(row, json.dumps(pred).encode())["exact"])
        rng = random.Random("m2m-review-1:" + row["name"])
        for i in range(-1, REPEATS):
            name = "reverse" if i < 0 else f"shuffle_{i}"
            seq = frames[::-1] if i < 0 else rng.sample(frames, len(frames))
            if i < 1:
                assert motion.classify(weights["pooled"], seq)[0] == base["pooled"]
            pred = motion.classify(weights["temporal"], seq)[0]
            if i == -1:
                reverse_labels.append(pred["facts"])
            changes[name] += pred != base["temporal"]
            hits[name].append(grade.score(row, json.dumps(pred).encode())["exact"])
    scores = {k: {"exact": sum(v), "pair": sum(joint(v, pairs))} for k, v in hits.items()}
    out = {k: scores[k] for k in ("pooled", "temporal", "reverse")}
    out["changes_when_reversed"] = changes["reverse"]
    strata = defaultdict(list)
    for i, r in enumerate(rows):
        if "signer" in r:
            strata["signer-" + r["signer"]].append(i)
            strata["view-" + r["view"]].append(i)
    for pair in pairs:
        key = " / ".join(sorted(rows[i]["text"] for i in pair))
        strata[key].extend(pair)
    out["slices"] = {
        key: {
            "n": len(indices),
            **{k: sum(hits[k][i] for i in indices) for k in ("pooled", "temporal", "reverse")},
        }
        for key, indices in sorted(strata.items())
    }
    if group == "gesture":
        matches = {
            i: reverse_labels[i] == rows[j]["facts"] for a, b in pairs for i, j in ((a, b), (b, a))
        }
        out["reversed_matches_opposite"] = sum(matches.values())
        out["reversed_matches_opposite_if_correct_before"] = sum(
            matches[i] for i, flag in enumerate(hits["temporal"]) if flag
        )
    out["shuffle"] = {
        metric: statistics.mean(scores[f"shuffle_{i}"][metric] for i in range(REPEATS))
        for metric in ("exact", "pair")
    }
    out["shuffles_detail"] = [scores[f"shuffle_{i}"] for i in range(REPEATS)]
    for a, b in [("pooled", "temporal"), ("temporal", "reverse")]:
        d = compare(hits[a], hits[b], pairs)
        d["clip_block_flip_p"] = contrast_p(rows, pairs, hits[a], hits[b])
        out[a + "_to_" + b] = d
    return out


def evaluate(directory):
    rows = list(map(json.loads, (directory / "index.jsonl").read_text().splitlines()))
    pairs = groups(rows, ("pair", "take", "mode"), 2)
    modes = sorted({r["mode"] for r in rows})
    triples = groups(rows, ("pair", "take", "side"), 3) if len(modes) == 3 else []
    result = {
        "n": len(rows),
        "pairs": len(pairs),
        "pair_ids": len({r["pair"] for r in rows}),
        "unique_fact_contrasts": len({contrast(rows, p) for p in pairs}),
        "unique_facts": len({json.dumps(r["facts"], sort_keys=True) for r in rows}),
        "three_way": len(triples),
        "correct_facts_filler_text": sum(
            grade.score(r, json.dumps({"text": "placeholder", "facts": r["facts"]}).encode())["exact"]
            for r in rows
        ),
    }
    family = directory.parent.name
    prefix = {"tasks": "", "tasks-controlled": "matched-"}.get(family, family[6:] + "-")
    if (RUNS / f"ridge-{prefix}temporal-test.json").is_file():
        result["ridge"] = replay(directory, rows, pairs)
    qwen = {}
    runs = {}
    for strategy in ("native", "examples", "trace") if modes == ["write"] else ("native", "board"):
        run = trials(f"qwen3vl-{prefix}{strategy}-test")
        assert set(run) == {r["name"] for r in rows}
        metrics = [run[r["name"]]["metrics"] for r in rows]
        exact, valid = ([m[k] for m in metrics] for k in ("exact", "valid"))
        runs[strategy] = exact
        details = {}
        for mode in modes:
            idx = [i for i, row in enumerate(rows) if row["mode"] == mode]
            blocks = [p for p in pairs if p[0] in idx]
            details[mode] = {
                "n": len(idx),
                "valid": sum(valid[i] for i in idx),
                "exact": sum(exact[i] for i in idx),
                "valid_pair": sum(joint(valid, blocks)),
                "exact_pair": sum(joint(exact, blocks)),
            }
        qwen[strategy] = {
            "n": len(rows),
            "valid": sum(valid),
            "exact": sum(exact),
            "valid_pair": sum(joint(valid, pairs)),
            "exact_pair": sum(joint(exact, pairs)),
            "valid_three_way": sum(joint(valid, triples)),
            "exact_three_way": sum(joint(exact, triples)),
            "by_mode": details,
        }
    if "trace" in runs:
        result["trace_to_examples"] = compare(runs["trace"], runs["examples"], pairs)
    result["qwen"] = qwen
    return result


def main():
    directories = sorted(ROOT.glob("tasks*/test"))
    suites = {p.parent.name: evaluate(p) for p in directories}
    unique = set()
    for path in directories:
        rows = list(map(json.loads, (path / "index.jsonl").read_text().splitlines()))
        for block in groups(rows, ("pair", "take", "mode"), 2):
            unique.add(contrast(rows, block))
    leaderboard = load(ROOT / "reports/leaderboard.json")
    boards = leaderboard["boards"]
    board_stats = {
        "boards": len(boards),
        "single_entry_boards": sum(len(b["rows"]) == 1 for b in boards),
        "rows_per_track": Counter(b["track"] for b in boards for _ in b["rows"]),
        "generative_models": sorted(
            {r["model"] for b in boards if b["track"] != "supervised" for r in b["rows"]}
        ),
        "excluded_runs": len(leaderboard["excluded"]),
    }
    summary = {}
    for strategy in ("native", "board"):
        counts = Counter()
        for data in suites.values():
            if "board" in data["qwen"]:
                for mode, values in data["qwen"][strategy]["by_mode"].items():
                    if mode != "write":
                        counts.update(values)
        summary[strategy] = counts
    print(
        json.dumps(
            {
                "inputs_sha256": input_hashes(),
                "boards": board_stats,
                "test_unordered_fact_contrasts": len(unique),
                "test_pairs": sum(data["pairs"] for data in suites.values()),
                "shuffle_repeats": REPEATS,
                "nonwriting_qwen": summary,
                "test": suites,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
