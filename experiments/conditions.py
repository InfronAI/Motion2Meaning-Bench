"""Paired normal/whisper, pen timing and sign view checks with frozen classifiers."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from experiments import replication, transfer
from experiments.transfer_data import ALTERED, digest, read, video
from m2m.catalog import MODES, ROOT
from m2m.grade import _unique

RAW = ROOT / "reports/conditions-scores.jsonl"
REPORT = ROOT / "reports/conditions.json"
PRIMARY = ("specialized", "extended_temporal")


def header():
    with replication.RAW.open() as stream:
        old = json.loads(next(stream), object_pairs_hook=_unique)
    models = old.pop("models")
    if old != replication.header():
        raise ValueError("Unexpected original replication header")
    return {
        "models": models,
        "original_scores_sha256": digest(replication.RAW),
        "index_sha256": digest(ALTERED / "index.jsonl"),
        "protocol_sha256": digest(Path(__file__).with_name("conditions-protocol.md")),
    }


def records():
    models = replication.fit(read())
    stamp = header()
    for mode, (dev, extended, specialist) in models.items():
        if stamp["models"][mode] != {
            "original": {k: transfer.fingerprint(v) for k, v in dev.items()},
            "extended": transfer.fingerprint(extended),
            "specialized": transfer.fingerprint(specialist),
        }:
            raise ValueError("This model does not match the first replication")
    yield stamp
    for r in read(altered=True):
        scores, count = replication.predict(models, r["mode"], video(r, ALTERED))
        if r["frames"] != count:
            raise ValueError("Unexpected frame count")
        yield {"sha256": r["sha256"], "scores": scores}


def trials(raw=RAW):
    lines = iter(json.loads(s, object_pairs_hook=_unique) for s in raw.read_text().splitlines())
    if next(lines, None) != header():
        raise ValueError("Changed paired condition study")
    return transfer.score_cases(read(altered=True), lines, replication.METHODS)


def align(original, changed):
    """Every old video must have a unique, correct counterpart, regardless of row order."""
    remaining = {r["sha256"]: r for r in original}
    if not remaining or len(remaining) != len(original):
        raise ValueError("Duplicate or missing original video")
    result = []
    for r in changed:
        old = remaining.pop(r["original_sha256"], None)
        if (
            not old
            or old["sha256"] == r["sha256"]
            or any(old[k] != r[k] for k in ("mode", "actor", "pair", "side", "dimension", "text"))
        ):
            raise ValueError("Unmatched condition")
        result.append((old, r))
    if remaining:
        raise ValueError("Missing paired outcome")
    return result


def transitions(pairs, method, scope):
    """Count stable successes separately from repeated errors and tied decisions."""
    rows = defaultdict(list)
    for a, b in pairs:
        x, y = (r["answers"][method][scope] for r in (a, b))
        correct = a["text"]
        rows[a["mode"], a["actor"]].append(
            (a["pair"], x == correct, y == correct, x is not None and x == y)
        )

    def stats(group):
        by_pair = defaultdict(list)
        for pair, left, right, _ in group:
            by_pair[pair].append(left and right)
        if any(len(v) != 2 for v in by_pair.values()):
            raise ValueError("Incomplete A/B under the two conditions")
        return {
            "n": len(group),
            "both": sum(x and y for _, x, y, _ in group),
            "lost": sum(x and not y for _, x, y, _ in group),
            "gained": sum(y and not x for _, x, y, _ in group),
            "neither": sum(not x and not y for _, x, y, _ in group),
            "same": sum(equal for _, _, _, equal in group),
            "same_wrong": sum(equal and not x for _, x, _, equal in group),
            "paired": sum(map(all, by_pair.values())),
            "pairs": len(by_pair),
        }

    actors = {m: {a: stats(v) for (k, a), v in rows.items() if k == m} for m in MODES}
    totals = {
        m: {k: sum(v[k] for v in group.values()) for k in next(iter(group.values()))}
        for m, group in actors.items()
    }
    return {"by_mode": totals, "by_actor": actors}


def compare(pairs, method, scope):
    result = transitions(pairs, method, scope)
    joint = {}
    for config in ("original", *MODES, "changed", "both"):
        cases = []
        for a, b in pairs:
            if config == "both":
                # A robust hit requires correct labels in both conditions. An abstention
                # and an incorrect answer both count as failure. Do not score ties twice.
                hits = all(r["answers"][method][scope] == r["text"] for r in (a, b))
                cases.append(dict(a, answers={method: {scope: a["text"] if hits else None}}))
            else:
                cases.append(b if config in (a["mode"], "changed") else a)
        stats = transfer.summarize(cases, method, scope, replication.BALANCED)
        joint[config] = {
            k: {f: stats[k][f] for f in ("exact", "n", "by_content")} for k in ("three", "six")
        }
        if config == "both":
            joint[config]["combinations"] = stats["combinations"]
            for mode, mode_stats in result["by_mode"].items():
                if (
                    stats["by_mode"][mode]["exact"] != mode_stats["both"]
                    or stats["by_mode"][mode]["exact_pairs"] != mode_stats["paired"]
                ):
                    raise ValueError("Disagreement between robust and individual outcomes")
    return dict(result, joint=joint)


def evaluate(raw=RAW):
    old, people = replication.cohort(replication.trials())
    new = trials(raw)
    pairs = align(old, new)
    return {
        "score_sha256": digest(raw),
        "test": len(new),
        "results": {
            scope: {m: transfer.summarize(new, m, scope, people) for m in replication.METHODS}
            for scope in ("full", "options")
        },
        "changes": {
            scope: {m: compare(pairs, m, scope) for m in PRIMARY} for scope in ("full", "options")
        },
    }


def verify(refit=False):
    result = evaluate()
    if transfer.line(json.loads(REPORT.read_text(), object_pairs_hook=_unique)) != transfer.line(
        result
    ):
        raise ValueError("Outdated condition report")
    if refit:
        for i, (row, line) in enumerate(zip(records(), RAW.read_text().splitlines(), strict=True)):
            if transfer.line(row) != line:
                raise ValueError(f"Condition refit disagrees at record {i}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("predict").add_argument("output", type=Path)
    commands.add_parser("score").add_argument("--input", type=Path, default=RAW)
    commands.add_parser("verify").add_argument("--refit", action="store_true")
    args = parser.parse_args()
    if args.command == "predict":
        with args.output.open("x", encoding="utf-8") as stream:
            for record in records():
                print(transfer.line(record), file=stream, flush=True)
    elif args.command == "score":
        print(
            json.dumps(
                evaluate(args.input), ensure_ascii=False, allow_nan=False, separators=(",", ":")
            )
        )
    else:
        report = verify(args.refit)
        print(f"Verified {report['test']} paired changes")
