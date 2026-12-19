"""Unranked counterbalanced two-option test. The model sees both candidate texts."""

import argparse
import json
import math
import tempfile
import time
from collections import Counter, defaultdict
from functools import partial
from pathlib import Path

from experiments.core_probe import requests, sha
from experiments.serve_mlx import MODEL, REVISION, prepare, verify_weights
from m2m.provenance import records
from m2m.catalog import ROOT, read_index
from m2m.grade import _unique

CONDITIONS = ("board", "blank", "shuffle")
ORDERS = ("ascending", "descending")


def design(split, tmp, *, archived=False):
    """Give both sides of a pair precisely the same two prompts, independently."""
    cases = {}
    bank = defaultdict(set)
    for family in ("words", "digits"):
        for row in read_index(ROOT / f"tasks-{family}" / split):
            cases[row["name"]] = row
            bank[family, row["pair"]].add(row["text"])
    for req, path, prompt in requests(split, tmp, archived=archived):
        c = req["condition"].removesuffix("-json")
        if c not in CONDITIONS:
            continue
        case = cases[req["name"]]
        options = sorted(bank[req["family"], case["pair"]])
        if len(options) != 2:
            raise ValueError("Expected two different alternatives")
        prefix = prompt.partition("\n\n")[0]
        for order in ORDERS:
            x, y = options if order == ORDERS[0] else reversed(options)
            query = (
                records("control-evidence.json")["choice"].format(prefix=prefix, x=x, y=y)
                if archived else
                f"{prefix}\n\nWhich option matches the image?\nA. {x}\nB. {y}\nReply with A or B only."
            )
            record = dict(
                req, condition=c, order=order, choices=[x, y], prompt_sha256=sha(query.encode())
            )
            yield record, path, query, case


def constrain(tokenizer, *, receipt):
    """Save first-step logits before masking. Only A/B followed by EOS are possible."""
    import mlx.core as mx

    letters = [tokenizer.encode(s, add_special_tokens=False) for s in "AB"]
    if not all(len(s) == 1 for s in letters) or letters[0] == letters[1]:
        raise ValueError("Expected single, distinct A and B tokens")
    indices = [s[0] for s in letters]
    receipt["token_ids"] = indices

    def mask(tokens, logits):
        first = "logits" not in receipt
        ids = mx.array(indices if first else [tokenizer.eos_token_id])
        selected = logits[:, ids]
        if first:
            receipt["logits"] = selected[0].astype(mx.float32).tolist()
        output = mx.full(logits.shape, -float("inf"), dtype=logits.dtype)
        output[:, ids] = selected
        return output

    return mask


def run(split, path, weights):
    if path.exists():
        raise ValueError("Use a fresh output file")
    verify_weights(weights)
    infer = prepare(weights.resolve(), fps=8, max_frames=32)
    with tempfile.TemporaryDirectory() as tmp, path.open("x", encoding="utf-8") as stream:
        for i, (entry, image, prompt, _) in enumerate(design(split, Path(tmp)), 1):
            receipt = {}
            start = time.monotonic()
            reply = infer(image, prompt, constraint=partial(constrain, receipt=receipt))
            entry.update(
                **receipt,
                model=MODEL,
                revision=REVISION,
                inference=reply["m2m"],
                usage=reply["usage"],
                seconds=round(time.monotonic() - start, 3),
                raw=reply["choices"][0]["message"]["content"],
            )
            check_call(entry)
            print(json.dumps(entry, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
            print(i, entry["condition"], entry["order"], entry["seconds"], flush=True)


def check_call(record):
    logits, ids = record["logits"], record["token_ids"]
    meta = record["inference"]
    if (
        record["model"] != MODEL
        or record["revision"] != REVISION
        or meta["revision"] != REVISION
        or meta["runtime"] != "mlx-vlm@0.8.5"
        or meta["sampled_frames"] != 1
        or meta["max_tokens"] != 256
        or not 0 < meta["visual_tokens"] <= record["usage"]["prompt_tokens"]
        or not 1 <= record["usage"]["completion_tokens"] <= 2
        or len(ids) != 2
        or len(set(ids)) != 2
        or not all(type(i) is int and i >= 0 for i in ids)
        or len(logits) != 2
        or not all(math.isfinite(x) for x in logits)
        or not math.isfinite(record["seconds"])
        or record["seconds"] < 0
        or record["raw"] not in ("A", "B")
        or logits["AB".index(record["raw"])] != max(logits)
    ):
        raise ValueError("Invalid A/B prediction or model receipt")


def per_clip(text, calls):
    """Positive margins favor the correct text. Logit ties never count as strict hits."""
    if [r["order"] for r in calls] != list(ORDERS) or calls[0]["choices"] != calls[1]["choices"][
        ::-1
    ]:
        raise ValueError("Both option orders required")
    margins = []
    for c in calls:
        i = c["choices"].index(text)
        margins.append(c["logits"][i] - c["logits"][1 - i])
    return {
        "strict": int(min(margins) > 0),
        "stable": int(margins[0] * margins[1] > 0),
        "first_token_ties": sum(m == 0 for m in margins),
        "correct_margin": sum(margins) / 2,
    }


def summarize(groups):
    """Separate robust per-clip choices from relative two-clip matching."""
    summary = {}
    for (mode, pair), sides in sorted(groups.items()):
        if set(sides) != {"A", "B"}:
            raise ValueError("Missing side")
        a, b = sides["A"], sides["B"]
        delta = a["correct_margin"] + b["correct_margin"]
        counts = summary.setdefault(mode, Counter())
        counts.update(
            clips=2,
            pairs=1,
            stable=a["stable"] + b["stable"],
            strict_clips=a["strict"] + b["strict"],
            strict_pairs=a["strict"] * b["strict"],
            first_token_ties=a["first_token_ties"] + b["first_token_ties"],
            matched=int(delta > 0),
            reversed=int(delta < 0),
            tied=int(delta == 0),
        )
    return summary


def evaluate(split, path):
    from experiments.analyze_core import check_fields

    prompts = {}
    result = {
        "split": split,
        "model": MODEL,
        "revision": REVISION,
        "raw_sha256": sha(path.read_bytes()),
        "requests": 0,
        "inference_ms": 0,
    }
    tokens = Counter()
    clips = defaultdict(list)
    cases = {}
    pair_prompts = {}
    token_ids = set()
    with tempfile.TemporaryDirectory() as tmp, path.open(encoding="utf-8") as stream:
        for request, _, prompt, case in design(split, Path(tmp), archived=True):
            raw = next(stream, None)
            if raw is None:
                raise ValueError("Missing two-option call")
            record = json.loads(raw, object_pairs_hook=_unique)
            if any(record[k] != v for k, v in request.items()):
                raise ValueError("Wrong counterbalanced request")
            check_fields(record, request, choice=True)
            check_call(record)
            token_ids.add(tuple(record["token_ids"]))
            family, condition, name = (record[k] for k in ("family", "condition", "name"))
            key = (family, condition, case["mode"], case["pair"], record["order"])
            if pair_prompts.setdefault(key, prompt) != prompt:
                raise ValueError("Unequal candidate prompts within an A/B pair")
            prompts[record["prompt_sha256"]] = prompt
            cases[name] = case
            clips[family, condition, name].append(record)
            result["requests"] += 1
            result["inference_ms"] += round(record["seconds"] * 1000)
            tokens.update(record["usage"])
        if stream.read().strip() or len(token_ids) != 1:
            raise ValueError("Unexpected two-option call or inconsistent tokenizer")
    groups = defaultdict(lambda: defaultdict(dict))
    for (family, condition, name), calls in clips.items():
        case = cases[name]
        clip = per_clip(case["text"], calls)
        sides = groups[family, condition][case["mode"], case["pair"]]
        if case["side"] in sides:
            raise ValueError("Duplicate clip")
        sides[case["side"]] = clip
        result.setdefault(family, {}).setdefault(condition, {}).setdefault("trials", {})[name] = (
            clip
        )
    for (family, condition), pairs in groups.items():
        result[family][condition]["by_mode"] = summarize(pairs)
    result.update(prompts=prompts, tokens=dict(tokens), token_ids=list(token_ids.pop()))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split", choices=("dev", "test"))
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--record", type=Path, help="Run MLX, writing to a new JSONL file")
    group.add_argument(
        "--input", type=Path, help="Re-score this JSONL instead of the public archive"
    )
    cli.add_argument("--weights", type=Path, default=ROOT / "build/weights")
    args = cli.parse_args()
    if args.record:
        run(args.split, args.record, args.weights)
    else:
        path = args.input or ROOT / "reports/core" / f"choice-{args.split}.jsonl"
        print(json.dumps(evaluate(args.split, path), indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
