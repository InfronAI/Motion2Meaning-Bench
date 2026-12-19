"""Closed-vocabulary, held-out-person word study. No Harbor or VLM scores are changed."""

from m2m.grade import KEYS
import argparse
import hashlib
import json
import math
from collections import defaultdict
from itertools import product
from pathlib import Path

from experiments.transfer_data import FOLDER, PARTS, digest, read, video
from m2m import motion
from m2m.catalog import MODES, ROOT
from m2m.crossed import permutation_summary
from m2m.grade import _unique
from m2m.scenes import WORD_BANK

RAW = ROOT / "reports/transfer-scores.jsonl"
REPORT = ROOT / "reports/transfer.json"
METHODS = ("temporal", "pooled", "shuffle", "middle", "duration")
PEOPLE = PARTS["test"]


def fingerprint(value):
    return hashlib.sha256(line(value).encode()).hexdigest()


def line(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )


def header():
    return {
        "protocol_sha256": digest(Path(__file__).with_name("transfer-protocol.md")),
        "index_sha256": digest(FOLDER / "index.jsonl"),
        "algorithm_sha256": digest(Path(motion.__file__)),
        "vocabulary": list(WORD_BANK),
    }


def fit(rows, *, expanded=False):
    # Only the independent replication can train an additional model using
    # the initial test labels. Replication rows never enter either model.
    allowed = ("dev", "test") if expanded else ("dev",)
    if not rows or any(r["split"] not in allowed for r in rows):
        raise ValueError("A training item is outside the permitted split")
    samples = [motion.decode(video(r)) for r in rows]
    if [len(f) for f in samples] != [r["frames"] for r in rows]:
        raise ValueError("Unexpected training frame count")
    labels = [{KEYS["meaning"]: r["text"]} for r in rows]
    source = fingerprint([r["sha256"] for r in rows])
    models = {v: motion.fit(samples, labels, v, source) for v in ("pooled", "temporal")}
    for model in models.values():
        if [c[KEYS["meaning"]] for c in model["classes"]] != list(WORD_BANK):
            raise ValueError("Unexpected classifier class order")
    models["duration"] = [[r["frames"] for r in rows if r["text"] == word] for word in WORD_BANK]
    return models


def category_scores(model, frames):
    """Linear category scores, in the order of the public word bank."""
    vector = motion.features(frames, model["variant"])
    return [round(math.sumprod(w, vector) / motion.SCALE, 8) for w in model["weights"]]


def shuffled_frames(frames):
    n = len(frames)
    order = sorted(range(n), key=lambda i: hashlib.sha256(f"{n}:{i}".encode()).digest())
    return [frames[i] for i in order]


def predict(models, frames):
    """No test label, candidate list, actor, other trial or media name is required."""
    n = len(frames)
    shuffled = shuffled_frames(frames)
    pooled = category_scores(models["pooled"], frames)
    if pooled != category_scores(models["pooled"], shuffled):
        raise ValueError("Order-free baseline changed on shuffled frames")
    return {
        "temporal": category_scores(models["temporal"], frames),
        "pooled": pooled,
        "middle": category_scores(models["temporal"], [frames[n // 2]] * n),
        "shuffle": category_scores(models["temporal"], shuffled),
        "duration": [-min(abs(n - k) for k in lengths) for lengths in models["duration"]],
    }


def records(rows):
    models = {m: fit([r for r in rows if r["split"] == "dev" and r["mode"] == m]) for m in MODES}
    yield dict(
        header(),
        models={m: {k: fingerprint(v) for k, v in sub.items()} for m, sub in models.items()},
    )
    for r in rows:
        if r["split"] == "test":
            frames = motion.decode(video(r))
            if len(frames) != r["frames"]:
                raise ValueError("Unexpected test frame count")
            yield {"sha256": r["sha256"], "scores": predict(models[r["mode"]], frames)}


def winner(scores, candidates=WORD_BANK):
    best = max(scores[c] for c in candidates)
    tied = [word for word in candidates if scores[word] == best]
    return tied[0] if len(tied) == 1 else None


def trials(rows, raw):
    """Bind each prediction to its input before introducing the A/B candidates."""
    entries = iter(json.loads(s, object_pairs_hook=_unique) for s in raw.read_text().splitlines())
    stamp = next(entries)
    models = stamp.pop("models")
    if (
        stamp != header()
        or set(models) != set(MODES)
        or any(
            set(v) != {"temporal", "pooled", "duration"}
            or any(len(d) != 64 or len(bytes.fromhex(d)) != 32 for d in v.values())
            for v in models.values()
        )
    ):
        raise ValueError("Unexpected transfer model or protocol")
    return score_cases([r for r in rows if r["split"] == "test"], entries, METHODS)


def score_cases(cases, entries, methods):
    bank = defaultdict(set)
    for r in cases:
        bank[r["pair"]].add(r["text"])
    output = []
    for row, entry in zip(cases, entries, strict=True):
        if (
            set(entry) != {"sha256", "scores"}
            or entry["sha256"] != row["sha256"]
            or set(entry["scores"]) != set(methods)
        ):
            raise ValueError("Missing or unexpected scores")
        answers = {}
        for method, values in entry["scores"].items():
            if not isinstance(values, list) or any(
                type(x) not in (int, float) or not math.isfinite(x) for x in values
            ):
                raise ValueError("Expected finite classifier scores")
            scores = dict(zip(WORD_BANK, values, strict=True))
            answers[method] = {"full": winner(scores), "options": winner(scores, bank[row["pair"]])}
        output.append(dict(row, answers=answers))
    return output


def joint(hits, groups, people):
    """Compute joint hits without matching unrelated people by their row number."""
    words = [w for pairs in groups.values() for pair in pairs for w in pair]
    pairs = [p for ps in groups.values() for p in ps]
    if (
        len(words) != len(set(words))
        or len(words) != 2 * len(pairs)
        or any(len(p) != 2 for p in pairs)
    ):
        raise ValueError("Expected unique paired words")
    if set(hits) != {(m, a, w) for m in MODES for a in people[m] for w in words}:
        raise ValueError("Expected a complete participant by word matrix")

    # A given actor must get both words right to pass a pair.
    def count(m, items):
        return sum(all(hits[m, a, w] for w in items) for a in people[m])

    counts = {(m, t): count(m, t) for m in MODES for t in [*((w,) for w in words), *pairs]}

    def summary(six):
        def blocks(pair):
            return (pair,) if six else tuple((w,) for w in pair)

        def score(dest, source, mode):
            return sum(
                math.prod(counts[m, src if m == mode else dst] for m in MODES)
                for dst, src in zip(blocks(dest), blocks(source), strict=True)
            )

        observed = sum(score(pair, pair, None) for pair in pairs)
        alignment = {}
        for mode in MODES:
            matrices = [
                [[score(dst, src, mode) for src in ps] for dst in ps] for ps in groups.values()
            ]
            alignment[mode] = permutation_summary(matrices, observed)
        items = pairs if six else [(w,) for w in words]
        return {
            "exact": observed,
            "n": len(items) * math.prod(len(people[m]) for m in MODES),
            "by_content": {"".join(t): math.prod(counts[m, t] for m in MODES) for t in items},
            "alignment": alignment,
        }

    combinations = []
    for actors in product(*(people[m] for m in MODES)):
        triple = {w: all(hits[m, a, w] for m, a in zip(MODES, actors, strict=True)) for w in words}
        combinations.append(
            {
                "actors": dict(zip(MODES, actors, strict=True)),
                "three": sum(triple.values()),
                "six": sum(triple[a] and triple[b] for a, b in pairs),
            }
        )
    return {"three": summary(False), "six": summary(True), "combinations": combinations}


def summarize(samples, method, scope, people=PEOPLE):
    hits = {}
    by_actor = {m: {} for m in MODES}
    content = defaultdict(dict)
    for r in samples:
        mode, actor, word = r["mode"], r["actor"], r["text"]
        key = mode, actor, word
        if key in hits:
            raise ValueError("Duplicate transfer outcome")
        answer = r["answers"][method][scope]
        hits[key] = answer == word
        row = by_actor[mode].setdefault(
            actor, {"exact": 0, "n": 0, "ties": 0, "exact_pairs": 0, "pairs": 0}
        )
        row["n"] += 1
        row["exact"] += hits[key]
        row["ties"] += answer is None
        pair = content[r["dimension"], r["pair"]]
        if pair.setdefault(r["side"], word) != word:
            raise ValueError("Ambiguous pairing")
    groups = defaultdict(list)
    for (dimension, _), sides in sorted(content.items()):
        a, b = sides["A"], sides["B"]
        groups[dimension].append((a, b))
        for mode, actors in by_actor.items():
            for actor, stats in actors.items():
                stats["pairs"] += 1
                stats["exact_pairs"] += hits[mode, actor, a] and hits[mode, actor, b]
    totals = {
        m: {k: sum(t[k] for t in actors.values()) for k in next(iter(actors.values()))}
        for m, actors in by_actor.items()
    }
    return {"by_mode": totals, "by_actor": by_actor, **joint(hits, groups, people)}


def evaluate(raw=RAW):
    rows = read()
    samples = trials(rows, raw)
    return {
        "score_sha256": digest(raw),
        "clips": len(rows),
        "test": len(samples),
        "original_clips": sum("task" in r for r in rows),
        "results": {
            scope: {m: summarize(samples, m, scope) for m in METHODS}
            for scope in ("full", "options")
        },
    }


def verify(refit=False):
    result = evaluate()
    if line(json.loads(REPORT.read_text(), object_pairs_hook=_unique)) != line(result):
        raise ValueError("Outdated transfer summary")
    if refit:
        for i, (new, expected) in enumerate(
            zip(records(read()), RAW.read_text().splitlines(), strict=True)
        ):
            if line(new) != expected:
                raise ValueError(
                    f"Refit disagrees at record {i}, check Python, FFmpeg and Pillow versions"
                )
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    subs.add_parser("predict").add_argument("output", type=Path)
    subs.add_parser("score").add_argument("--input", type=Path, default=RAW)
    subs.add_parser("verify").add_argument("--refit", action="store_true")
    args = cli.parse_args()
    if args.command == "predict":
        with args.output.open("x", encoding="utf-8") as stream:
            for r in records(read()):
                print(line(r), file=stream, flush=True)
    elif args.command == "score":
        print(json.dumps(evaluate(args.input), indent=2, ensure_ascii=False, allow_nan=False))
    else:
        result = verify(args.refit)
        print(f"Verified {result['test']} word trials from {result['clips']} clips")


if __name__ == "__main__":
    main()
