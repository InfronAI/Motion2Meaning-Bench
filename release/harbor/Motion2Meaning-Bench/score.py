"""Summarize a complete Harbor run, keeping development and test separate."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


def summarize(rows, wins):
    if len(rows) != len(wins) or {r["task_id"] for r in rows} != wins.keys():
        raise ValueError("Expected one result per task")
    pairs = defaultdict(dict)
    messages = defaultdict(dict)
    for r in rows:
        correct = wins[r["task_id"]]
        pairs[r["family"], r["pair"], r["take"], r["mode"]][r["side"]] = correct
        if r["family"] in ("words", "digits"):
            messages[r["family"], r["pair"], r["side"]][r["mode"]] = correct
    if len(pairs) * 2 != len(rows) or any(set(x) != {"A", "B"} for x in pairs.values()):
        raise ValueError("Broken pair in catalog")
    if any(set(x) != {"lip", "write", "sign"} for x in messages.values()):
        raise ValueError("Missing channel in catalog")

    def count(values):
        return {"correct": sum(values), "total": len(values)}

    result = {
        "clips": count(wins.values()),
        "pairs": count([all(x.values()) for x in pairs.values()]),
    }
    if messages:
        result["three_way_messages"] = count([all(x.values()) for x in messages.values()])
    return result


def report(catalog, job, split):
    with catalog.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if Counter(r["split"] for r in rows) != {"dev": 196, "test": 524}:
        raise ValueError("Unexpected catalog size")
    ids = {r["task_id"] for r in rows}
    wins = {}
    failed = set()
    for trial in sorted(job.glob("*/result.json")):
        obj = json.loads(trial.read_bytes())
        name = obj["task_name"]
        task = name.removeprefix("infronai/")
        if task not in ids or task in wins:
            raise ValueError(f"Unknown or repeated trial {name}. Use one attempt per task.")
        if obj.get("exception_info") is not None or obj.get("reward_valid") is False:
            failed.add(task)
            wins[task] = 0
        else:
            reward = obj["verifier_result"]["rewards"]["reward"]
            if type(reward) not in (float, int) or reward not in (0, 1):
                raise ValueError(f"Expected a binary reward for {name}")
            wins[task] = int(reward)
    output = {}
    for part in ("dev", "test"):
        if split and split != part:
            continue
        selected = [r for r in rows if r["split"] == part]
        chosen = {r["task_id"] for r in selected}
        missing = chosen - wins.keys()
        if missing:
            raise ValueError(f"Missing {len(missing)} {part} trials. Require a complete split.")
        output[part] = summarize(selected, {k: wins[k] for k in chosen})
        output[part]["failed_trials_included_as_zero"] = len(chosen & failed)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path, help="One Harbor job directory with trial subdirectories")
    parser.add_argument("--split", choices=("dev", "test"), help="Require only this split")
    args = parser.parse_args()
    print(
        json.dumps(report(Path(__file__).with_name("catalog.csv"), args.job, args.split), indent=2)
    )
