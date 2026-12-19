"""Audit repeated and translated image calls and require joint accuracy across shifts."""

from m2m.grade import KEYS
import argparse
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from experiments import canvas, canvas_analysis, placement
from experiments import video_analysis as video
from experiments import video_receipts as receipts
from experiments.video_inputs import MODELS, sha
from m2m.catalog import ROOT
from m2m.grade import _unique

PATH = ROOT / "reports/placement"
REPORT = ROOT / "reports/placement.json"


def stable(groups, positions):
    """Require the same labeled clips in each position. Count each clip or pair once."""
    sets = [{r["name"]: r for r in groups[x]} for x in positions]
    if any(
        len(a) != len(groups[x]) or a.keys() != sets[0].keys()
        for a, x in zip(sets, positions, strict=True)
    ):
        raise ValueError("Incomplete or duplicate offset")
    results = []
    flags = Counter()
    for key in sets[0]:
        entries = [a[key] for a in sets]
        same = len({r["prediction"] for r in entries}) == 1
        right = all(r["exact"] for r in entries)
        wrong = not any(r["exact"] for r in entries)
        flags.update(
            same_answer=int(same),
            changed=int(not same),
            always_right=int(right),
            always_wrong=int(wrong),
            mixed=int(not right and not wrong),
        )
        results.append(dict(entries[0], exact=int(right)))
    pairs = video.outcomes(results)
    return {
        "n": len(results),
        **flags,
        "pairs": len(pairs),
        "all_pairs_right": sum(pairs.values()),
        "positions": list(positions),
    }


def evaluate(folder=PATH):
    expected = json.loads(canvas_analysis.REPORT.read_text(), object_pairs_hook=_unique)["logs"]
    names = {m: f"{m}.jsonl" for m in MODELS}
    if {p.name for p in folder.iterdir() if p.name != ".DS_Store"} != set(names.values()):
        raise ValueError("Two offset logs are required")
    result = {"plan_sha256": placement.PLAN_SHA, "logs": {}}
    with ExitStack() as stack:
        streams, reference, cache = {}, {}, {}
        for m, filename in names.items():
            current, old = folder / filename, canvas_analysis.PATH / filename
            if (
                any(p.resolve() != p or not p.is_file() for p in (current, old))
                or sha(old.read_bytes()) != expected[filename]
            ):
                raise ValueError("Missing or changed image log")
            result["logs"][filename] = sha(current.read_bytes())
            streams[m] = stack.enter_context(current.open(encoding="utf-8"))
            reference[m] = {}
            for line in old.read_text().splitlines():
                log = json.loads(line, object_pairs_hook=_unique)
                if log["condition"] == "padded":
                    reference[m][log["name"]] = log
        for split, n in canvas.SIZES.items():
            counts = {m: {x: [] for x in placement.OFFSETS} for m in MODELS}
            replay = {m: Counter(dict.fromkeys(canvas_analysis.REPLAY, 0)) for m in MODELS}
            answers = {}
            for req, _, _, row in placement.design(split, archived=True):
                key, x = row["name"], req["offset_x"]
                for m, stream in streams.items():
                    log = json.loads(next(stream, ""), object_pairs_hook=_unique)
                    ties = receipts.check(log, req, m)
                    receipts.consistent(cache, m, log)
                    original = reference[m][key]
                    if any(
                        log[k] != original[k]
                        for k in (
                            "prompt_sha256",
                            "prompt_ids_sha256",
                            "prompt_tokens",
                            "visual_tokens",
                            "shape",
                            "source_png_sha256",
                        )
                    ):
                        raise ValueError("Changed presentation budget or source")
                    if x == 0:
                        if log["rgb_sha256"] != original["rgb_sha256"]:
                            raise ValueError("Different centered image")
                        replay[m].update({k: log[k] != original[k] for k in canvas_analysis.REPLAY})
                    scored = video.grade(row, "translated", log["raw"])
                    prediction = scored["prediction"]
                    if not scored["valid"] or scored["exact"] != int(
                        prediction == row["facts"][KEYS["number"]]
                    ):
                        raise ValueError("Offset grading differs from strict comparison")
                    scored.update(ties=ties, **{k: log[k] for k in receipts.USAGE})
                    counts[m][x].append(scored)
                    answers.setdefault(key, {}).setdefault(m, {})[str(x)] = prediction
            if len(answers) != n:
                raise ValueError("Unexpected placement coverage")
            result[split] = {
                "answers": answers,
                "center_qwen_to_gemma": video.compare(counts["qwen"][0], counts["gemma"][0]),
            }
            for m, groups in counts.items():
                result[split][m] = {
                    "replay_differences": dict(replay[m]),
                    "positions": {str(x): canvas_analysis.statistics(g) for x, g in groups.items()},
                    "vs_center": {
                        str(x): video.compare(groups[0], v) for x, v in groups.items() if x
                    },
                    "one_pixel": stable(groups, placement.OFFSETS[:3]),
                    "all": stable(groups, placement.OFFSETS),
                }
        if any(f.read() for f in streams.values()):
            raise ValueError("Extra placement call")
    return result


def verify():
    data = evaluate()
    if video.serialize(data) != REPORT.read_text():
        raise ValueError("Placement measurements differ from the released report")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, help="Rescore raw placement logs to standard output")
    args = parser.parse_args()
    if args.logs is None:
        d = verify()
        print(
            "Placement inputs and scores verified", {s: len(d[s]["answers"]) for s in canvas.SIZES}
        )
    else:
        print(video.serialize(evaluate(args.logs)), end="")
