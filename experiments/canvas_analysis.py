"""Reconstruct the fixed-canvas controls, audit their linkage and count paired changes."""

from m2m.grade import KEYS
import json
from collections import Counter
from contextlib import ExitStack

from experiments import canvas
from experiments import video_analysis as video
from experiments import video_receipts as receipts
from experiments.video_inputs import MODELS, sha
from m2m.catalog import ROOT
from m2m.grade import _unique

PATH = ROOT / "reports/canvas"
REPORT = ROOT / "reports/canvas.json"
REPLAY = ("raw", "logits", *receipts.HASHES, *receipts.USAGE)


def statistics(rows):
    return {
        **video.hits(rows),
        "length_hits": sum(len(r["text"]) == len(r["prediction"]) for r in rows),
        "output_lengths": dict(sorted(Counter(str(len(r["prediction"])) for r in rows).items())),
        "total_tokens": {key: sum(r[key] for r in rows) for key in receipts.USAGE},
        "ties": sum(r["ties"] for r in rows),
    }


def summarize(experiment, differences):
    result = {"replay_differences": dict(differences)}
    for kind, rows in experiment.items():
        result[kind] = {
            **statistics(rows),
            "by_length": {
                str(n): statistics([r for r in rows if len(r["text"]) == n])
                for n in sorted({len(r["text"]) for r in rows})
            },
        }
    result["vs_replay"] = {
        k: video.compare(experiment["replay"], experiment[k]) for k in canvas.CONDITIONS[1:]
    }
    return result


def previous(split, original, expected):
    result = {}
    for model in MODELS:
        filename = f"{model}-{split}-digits.jsonl"
        path = original / filename
        if path.resolve() != path or sha(path.read_bytes()) != expected[filename]:
            raise ValueError("Unexpected earlier evidence")
        rows = [json.loads(s, object_pairs_hook=_unique) for s in path.read_text().splitlines()]
        result[model] = {
            r["name"]: r for r in rows if not r["forced"] and r["condition"] == "board"
        }
    return result


def analyze(split, streams, earlier, cache):
    tables = {m: {k: [] for k in canvas.CONDITIONS} for m in MODELS}
    differences = {m: Counter(dict.fromkeys(REPLAY, 0)) for m in MODELS}
    clips = {}
    widths = {}
    prompts = set()
    for req, _, _, row, box in canvas.design(split, archived=True):
        kind, name = req["condition"], req["name"]
        prompts.add(req["prompt_sha256"])
        widths[name] = (box[2] - box[0], len(row["text"]))
        clip = clips.setdefault(name, {"box": list(box), "answers": {}})
        for model, stream in streams.items():
            item = json.loads(next(stream, ""), object_pairs_hook=_unique)
            ties = receipts.check(item, req, model)
            receipts.consistent(cache, model, item)
            if kind == "replay":
                old = earlier[model][name]
                if any(
                    old[k] != req[k]
                    for k in ("rgb_sha256", "prompt_sha256", "shape", "video_sha256")
                ):
                    raise ValueError("Replay does not use the earlier raw input")
                differences[model].update({k: item[k] != old[k] for k in REPLAY})
            scored = video.grade(row, kind, item["raw"])
            prediction = scored["prediction"]
            if not scored["valid"] or scored["exact"] != int(prediction == row["facts"][KEYS["number"]]):
                raise ValueError("Strict canvas grading differs from direct comparison")
            scored.update(ties=ties, **{k: item[k] for k in receipts.USAGE})
            tables[model][kind].append(scored)
            clip["answers"].setdefault(model, {})[kind] = prediction
    if len(prompts) != 1 or len(clips) != canvas.SIZES[split]:
        raise ValueError("Inconsistent canvas prompts or coverage")
    return {
        **{m: summarize(tables[m], differences[m]) for m in MODELS},
        "clips": clips,
    }, widths


def evaluate(folder=PATH):
    matched = json.loads(video.REPORT.read_text(), object_pairs_hook=_unique)
    files = {m: folder / f"{m}.jsonl" for m in MODELS}
    if {p.name for p in folder.iterdir() if p.name != ".DS_Store"} != {
        f.name for f in files.values()
    } or any(not p.is_file() or p.resolve() != p for p in files.values()):
        raise ValueError("Expected only two regular canvas logs")
    ret = {
        "plan_sha256": canvas.PLAN_SHA,
        "size": list(canvas.SIZE),
        "logs": {p.name: sha(p.read_bytes()) for p in files.values()},
    }
    widths, cache = {}, {}
    with ExitStack() as stack:
        streams = {m: stack.enter_context(f.open(encoding="utf-8")) for m, f in files.items()}
        for part in canvas.SIZES:
            earlier = previous(part, receipts.PATH, matched["logs"])
            ret[part], widths[part] = analyze(part, streams, earlier, cache)
        if any(f.read() for f in streams.values()):
            raise ValueError("Unexpected additional canvas evidence")
    ret["span_only"] = video.lengths(widths["dev"], widths["test"])
    return ret


def verify():
    data = evaluate()
    if video.serialize(data) != REPORT.read_text():
        raise ValueError("Changed fixed-canvas results")
    return data


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, help="Rescore raw control logs to standard output")
    args = parser.parse_args()
    if args.logs is None:
        d = verify()
        print("Canvas inputs and scores verified", {s: len(d[s]["clips"]) for s in canvas.SIZES})
    else:
        print(video.serialize(evaluate(args.logs)), end="")
