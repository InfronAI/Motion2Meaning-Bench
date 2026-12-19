"""Reconstruct every diagnostic request and re-score without MLX, GPU or model weights."""

from m2m.grade import KEYS
import argparse
import json
import math
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from experiments.core_probe import CONDITIONS, MODEL, REVISION, encode_answer, requests, sha
from experiments.panel import CONDITIONS as PANEL_CONDITIONS
from experiments.panel import WEIGHTS
from m2m.catalog import MODES, ROOT
from m2m.crossed import crossed
from m2m.dashboard import Library
from m2m.grade import DIGITS, _unique, canonical, distance, score
from m2m.report import joint

ARCHIVES = ("board", "native")


def check_fields(record, expected, *, choice=False):
    """Keep the public raw record format small and free of arbitrary worker metadata."""
    fields = {"model", "revision", "raw", "seconds", "usage", "inference"}
    if choice:
        fields.update(("logits", "token_ids"))
    if (
        not isinstance(record, dict)
        or record.keys() != fields | expected.keys()
        or any(record[k] != v for k, v in expected.items())
    ):
        raise ValueError("Unexpected request or extra diagnostic fields")
    fields = {"runtime", "revision", "max_tokens", "visual_tokens", "sampled_frames"}
    if record["condition"] == "video-json":
        fields.update(("requested_fps", "max_frames"))
    meta, usage = record["inference"], record["usage"]
    if (
        not isinstance(meta, dict)
        or meta.keys() != fields
        or not isinstance(usage, dict)
        or usage.keys() != {"prompt_tokens", "completion_tokens"}
        or any(type(v) is not int for v in usage.values())
        or any(type(meta[f]) is not int for f in fields - {"revision", "runtime"})
        or type(record["seconds"]) not in (int, float)
        or not isinstance(record["raw"], str)
    ):
        raise ValueError("Unexpected inference or token receipt")


def checked_records(path, split, prompts, model="qwen"):
    config = WEIGHTS.get(model, {"model": MODEL, "revision": REVISION})
    with tempfile.TemporaryDirectory() as tmp, path.open(encoding="utf-8") as stream:
        for expected, _, prompt in requests(split, Path(tmp), archived=True):
            if model != "qwen" and expected["condition"] not in PANEL_CONDITIONS:
                continue
            prompts[expected["prompt_sha256"]] = prompt
            line = next(stream, None)
            if line is None:
                raise ValueError(f"Missing response for {expected}")
            record = json.loads(line, object_pairs_hook=_unique)
            check_fields(record, expected)
            meta = record["inference"]
            video = expected["condition"] == "video-json"
            if (
                record["model"] != config["model"]
                or record["revision"] != config["revision"]
                or meta["runtime"] != "mlx-vlm@0.8.5"
                or meta["revision"] != config["revision"]
                or meta["max_tokens"] != 256
                or meta["visual_tokens"] <= 0
                or not 0 <= record["usage"]["completion_tokens"] <= 256
                or record["usage"]["prompt_tokens"] < meta["visual_tokens"]
                or not math.isfinite(record["seconds"])
                or record["seconds"] < 0
                or not isinstance(record["raw"], str)
                or (video and (meta["requested_fps"], meta["max_frames"]) != (8, 32))
                or not 1 <= meta["sampled_frames"] <= (32 if video else 1)
            ):
                raise ValueError(f"Unexpected model or sampling metadata at {expected}")
            yield record
        if stream.read().strip():
            raise ValueError("Unexpected extra inference records")


def grade(case, condition, raw):
    extra = {}
    if condition == "board-text":
        if case["profile"] == "digits-v1":
            # Post-hoc sensitivity only. Do not change the strict answer or any reward.
            digits = "".join(DIGITS.get(c, c) for c in raw if not c.isspace())
            extra["relaxed_digits"] = (
                digits
                if (1 <= len(digits) <= 4 and digits.isascii() and digits.isdigit())
                else None
            )
        raw = encode_answer(case["profile"].split("-")[0], raw.strip(), archived=True)
    metrics = score(case, raw.encode())
    prediction = None
    if metrics["valid"]:
        obj = json.loads(raw)
        prediction = canonical(obj["facts"], case["rules"]).get(case["target"])
    return dict(case, **metrics, prediction=prediction, **extra)


def sequences(rows):
    """Assess length and token errors on multi-digit messages, separately from singletons."""
    values = [
        (r["facts"][KEYS["number"]], r["prediction"] or "") for r in rows if len(r["facts"][KEYS["number"]]) > 1
    ]
    if not values:
        return None
    result = {
        "n": len(values),
        "exact": sum(ref == pred for ref, pred in values),
        "right_length": sum(
            pred.isascii() and pred.isdigit() and len(ref) == len(pred) for ref, pred in values
        ),
        "reference_digits": sum(len(ref) for ref, _ in values),
        "edits": sum(distance(ref, pred) for ref, pred in values),
    }
    if "relaxed_digits" in rows[0]:
        relaxed = [dict(r, exact=int(r["relaxed_digits"] == r["facts"][KEYS["number"]])) for r in rows]
        pairs = joint(relaxed, ("pair", "take", "mode"), ("side",), {("A",), ("B",)})
        result["relaxed_all_lengths"] = {
            "n": len(rows),
            "valid": sum(r["relaxed_digits"] is not None for r in rows),
            "exact": sum(r["exact"] for r in relaxed),
            "pairs": pairs["n"],
            "exact_pairs": round(pairs["accuracy"] * pairs["n"]),
        }
    return result


def summarize(rows):
    by_mode = {}
    for m in MODES:
        subset = [r for r in rows if r["mode"] == m]
        if not subset:
            continue
        counts = Counter(r["prediction"] for r in subset if r["prediction"] is not None)
        pairs = joint(subset, ("pair", "take", "mode"), ("side",), {("A",), ("B",)})
        by_mode[m] = {
            "n": len(subset),
            **{
                k: sum(r[k] for r in subset) for k in ("valid", "target_hit", "exact", "text_exact")
            },
            "pairs": pairs["n"],
            "exact_pairs": round(pairs["accuracy"] * pairs["n"]),
            "distinct_predictions": len(counts),
            "most_frequent": counts.most_common(1),
        }
        if subset[0]["profile"] == "digits-v1":
            by_mode[m]["multi_digit"] = sequences(subset)
    result = {"by_mode": by_mode}
    if set(by_mode) == set(MODES):
        result["crossed"] = crossed(rows)
    return result


def differences(baseline, treatment):
    before = {r["name"]: r for r in baseline}
    result = {}
    for mode in MODES:
        pairs = [(before[r["name"]], r) for r in treatment if r["mode"] == mode]
        if not pairs:
            continue
        comparable = [(x, y) for x, y in pairs if None not in (x["prediction"], y["prediction"])]
        result[mode] = {
            "n": len(pairs),
            "both_answered": len(comparable),
            "changed": sum(x["prediction"] != y["prediction"] for x, y in comparable),
            "lost": sum(x["exact"] and not y["exact"] for x, y in pairs),
            "gained": sum(y["exact"] and not x["exact"] for x, y in pairs),
        }
    return result


def evaluate(split, path, model="qwen"):
    if model not in ("qwen", *WEIGHTS):
        raise ValueError("Unknown panel model")
    conditions = CONDITIONS if model == "qwen" else PANEL_CONDITIONS
    suites = [ROOT / f"tasks-{f}" / split for f in ("words", "digits")]
    lib = Library(roots=suites, jobs=None)
    lib.refresh()
    results = defaultdict(lambda: defaultdict(list))
    prompts = {}
    for family in ("words", "digits"):
        for strategy in ARCHIVES if model == "qwen" else ():
            run = lib.run_detail(f"qwen3vl-{family}-{strategy}-{split}")
            if (
                not run["eligible"]
                or run["model"] != MODEL
                or run["report"]["revision"] != REVISION
            ):
                raise ValueError("Wrong comparison run")
            for t in run["trials"]:
                case = lib.tasks[t["name"]].cases[t["name"]]
                results[family][strategy].append(grade(case, strategy, t["answer"]))
    seconds = Counter()
    tokens = Counter()
    at_cap = Counter()
    for r in checked_records(path, split, prompts, model):
        name, condition = r["name"], r["condition"]
        case = lib.tasks[name].cases[name]
        results[r["family"]][condition].append(grade(case, condition, r["raw"]))
        seconds[condition] += round(r["seconds"] * 1000)
        at_cap[condition] += r["usage"]["completion_tokens"] == r["inference"]["max_tokens"]
        tokens.update(r["usage"])
    output = {
        "model": model,
        "raw_sha256": sha(path.read_bytes()),
        "split": split,
        "requests": sum(len(f[c]) for f in results.values() for c in conditions),
        "inference_ms": dict(seconds),
        "at_generation_cap": dict(at_cap),
        "tokens": dict(tokens),
        "prompts": prompts,
    }
    for family, entries in results.items():
        output[family] = {k: summarize(v) for k, v in entries.items()}
        for condition in conditions:
            before = {"board-json": "board", "video-json": "native"}.get(condition, "board-json")
            if before not in entries:
                continue
            output[family][condition]["comparison"] = {
                "from": before,
                "to": condition,
                "by_mode": differences(entries[before], entries[condition]),
            }
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split", choices=("dev", "test"))
    cli.add_argument("--input", type=Path)
    cli.add_argument("--model", choices=("qwen", *WEIGHTS), default="qwen")
    args = cli.parse_args()
    prefix = "" if args.model == "qwen" else args.model + "-"
    path = args.input or ROOT / "reports/core" / f"{prefix}{args.split}.jsonl"
    print(
        json.dumps(
            evaluate(args.split, path, args.model), ensure_ascii=False, indent=2, allow_nan=False
        )
    )


if __name__ == "__main__":
    main()
