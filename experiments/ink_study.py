"""Post-hoc synthetic writing probes. Predictions from paths, scoring from labels."""

import argparse
import gzip
import json
import random
from collections import defaultdict
from pathlib import Path

from experiments import conditions, ink, replication, transfer, transfer_data
from experiments.core_tables import table
from m2m import kinematics, trace
from m2m.build import check
from m2m.catalog import PAIRS, ROOT, messages, read_index
from m2m.grade import _unique, distance
from m2m.web import cached_points

OBS = ROOT / "reports/ink-points.json.gz"
REPORT = ROOT / "reports/ink.json"
TABLE = ROOT / "reports/ink.md"
PROFILES = ("standard", "matched-v1", "kinematic-v1", "kinematic-matched-v1")
TITLES = ("Mark", "Time-aligned", "Unlabeled", "Unlabeled isochronous")
SPLITS = ("dev", "test")


def pixels(path, sha, *, marker=False):
    if path.is_symlink() or transfer_data.digest(path) != sha:
        raise ValueError("Unexpected stylus video")
    detect = trace.detect if marker else kinematics.detect
    return [[round(v * 10) for v in p] if p is not None else None for p in detect(path)]


def capture(folders):
    """Only unmarked renders and development templates need an additional cache."""
    extra = {}
    for r in transfer_data.read():
        if r["mode"] == "write":
            extra[r["sha256"]] = pixels(transfer_data.video(r), r["sha256"])
    runs = {}
    for profile, folder in zip(PROFILES[2:], folders, strict=True):
        rows = []
        for split in SPLITS:
            suite = folder / split
            check(suite, PAIRS)
            for r in read_index(suite):
                if r["profile"] != profile:
                    raise ValueError("Expected the matching marker-free render")
                extra[r["sha256"]] = pixels(
                    suite / r["name"] / "environment/input.mp4", r["sha256"]
                )
                rows.append({k: r[k] for k in ("split", "pair", "side", "sha256")})
        runs[profile] = rows
    return {"runs": runs, "points": extra}


def load(path=OBS):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        data = json.load(stream, object_pairs_hook=_unique)
    expected = {(r["pair"], r["side"], r["split"]) for r in messages()}
    keys = {r["sha256"] for r in transfer_data.read() if r["mode"] == "write"}
    if set(data) != {"runs", "points"} or set(data["runs"]) != set(PROFILES[2:]):
        raise ValueError("Unexpected ink measurements")
    for rows in data["runs"].values():
        if (
            len(rows) != len(expected)
            or {(r["pair"], r["side"], r["split"]) for r in rows} != expected
        ):
            raise ValueError("Incomplete rendering")
        keys.update(r["sha256"] for r in rows)
    if len(keys) != 160 or data["points"].keys() != keys:
        raise ValueError("Wrong ink input inventory")
    for sha, paths in data["points"].items():
        if (
            len(sha) != 64
            or len(bytes.fromhex(sha)) != 32
            or not any(paths)
            or any(
                p is not None
                and (
                    len(p) != 2
                    or any(
                        type(x) is not int or not 0 <= x < w
                        for x, w in zip(p, (6400, 3600), strict=True)
                    )
                )
                for p in paths
            )
        ):
            raise ValueError("Invalid pixel observations")
    return data


def decoded(cache, sha):
    return [None if p is None else (p[0] / 10, p[1] / 10) for p in cache[sha]]


def score(trials):
    answers = trials[0]["predictions"].keys()
    if not answers or any(r["predictions"].keys() != answers for r in trials):
        raise ValueError("Unequal ink methods")
    summary = {}
    for method in answers:
        pairs = defaultdict(dict)
        hits = edits = letters = 0
        for r in trials:
            guess = r["predictions"][method]
            correct = guess == r["text"]
            sides = pairs[r.get("actor"), r["pair"]]
            if r["side"] in sides:
                raise ValueError("Repeated ink case")
            sides[r["side"]] = correct
            hits += correct
            edits += distance(r["text"], guess or "")
            letters += len(r["text"])
        if any(v.keys() != {"A", "B"} for v in pairs.values()):
            raise ValueError("Incomplete ink pairs")
        summary[method] = {
            "exact": hits,
            "n": len(trials),
            "exact_pairs": sum(all(v.values()) for v in pairs.values()),
            "pairs": len(pairs),
            "edits": edits,
            "chars": letters,
        }
    return {"summary": summary, "trials": trials}


def word_study(data):
    train = [
        (r["text"], decoded(data["points"], r["sha256"]))
        for r in transfer_data.read()
        if r["mode"] == "write"
    ]
    if len(train) != 64:
        raise ValueError("Expected four examples of each word")
    library = ink.templates(train)
    old, _ = replication.cohort(replication.trials())
    aligned = conditions.align(old, conditions.trials())
    groups = {"uniform": [], "retimed": [], "both": []}
    for left, right in aligned:
        if left["mode"] != "write":
            continue
        joint = {}
        for group, r in zip(("uniform", "retimed"), (left, right), strict=True):
            points = decoded(cached_points(True), r["sha256"])
            lines = ink.strokes(points)
            pred = {
                "frame": r["answers"]["specialized"]["full"],
                "count": ink.recognize(library, lines, counts_only=True),
                "arc": ink.recognize(library, lines),
                "reverse": ink.recognize(library, lines[::-1]),
            }
            row = {k: r[k] for k in ("text", "actor", "pair", "side")}
            groups[group].append(dict(row, sha256=r["sha256"], predictions=pred))
            joint = {k: v if group == "uniform" or v == joint[k] else None for k, v in pred.items()}
        groups["both"].append(dict(row, predictions=joint))
    return {k: score(v) for k, v in groups.items()}


def sequences(data):
    bank = ink.dictionary()
    if sum(map(len, bank.values())) != 120:
        raise ValueError("Unexpected public glyph dictionary")
    labels = {(r["pair"], r["side"]): r["text"] for r in messages()}
    results = {}
    for i, profile in enumerate(PROFILES):
        results[profile] = {}
        for split in SPLITS:
            if i < 2:
                rows = read_index(ROOT / ("tasks" if i == 0 else "tasks-controlled") / split)
                points = cached_points()
            else:
                rows = [r for r in data["runs"][profile] if r["split"] == split]
                points = data["points"]
            output = []
            for r in sorted(rows, key=lambda v: (v["pair"], v["side"])):
                path = decoded(points, r["sha256"])
                lines = ink.strokes(path)
                order = list(lines)
                random.Random(20261218).shuffle(order)
                predictions = {
                    "arc": ink.transcribe(bank, lines),
                    "shuffle": ink.transcribe(bank, order),
                }
                repaired, positions = ink.bridge(path)
                predictions["bridge"] = (
                    ink.transcribe(bank, ink.strokes(repaired)) if positions else predictions["arc"]
                )
                output.append(
                    {
                        "sha256": r["sha256"],
                        "pair": r["pair"],
                        "side": r["side"],
                        "text": labels[r["pair"], r["side"]],
                        "predictions": predictions,
                        "bridged": positions,
                    }
                )
            results[profile][split] = score(output)
    return results


def evaluate(path=OBS):
    data = load(path)
    return {
        "status": "post_hoc",
        "protocol_sha256": transfer_data.digest(Path(__file__).with_name("ink-protocol.md")),
        "decoder_sha256": transfer_data.digest(Path(ink.__file__)),
        "measurements_sha256": transfer.fingerprint(data),
        "words": word_study(data),
        "messages": sequences(data),
    }


def render(results):
    words = []
    methods = {
        "frame": "Frame-wise template",
        "count": "Number of strokes only",
        "arc": "Equal arc length",
        "reverse": "Stroke-by-stroke equal arc length · reverse pen order",
    }
    for group, label in (("uniform", "Uniform"), ("retimed", "Variable speed"), ("both", "Both conditions are correct")):
        for method, title in methods.items():
            item = results["words"][group]["summary"][method]
            words.append(
                [
                    label,
                    title,
                    f"{item['exact']}/{item['n']}",
                    f"{item['exact_pairs']}/{item['pairs']}",
                ]
            )
    sentences = []
    for split in SPLITS:
        for profile, title in zip(PROFILES, TITLES, strict=True):
            for method, name in (("arc", "Original sequence"), ("shuffle", "Shuffle pen order"), ("bridge", "Post-frame interpolation")):
                value = results["messages"][profile][split]["summary"][method]
                sentences.append(
                    [
                        split,
                        title,
                        name,
                        f"{value['exact']}/{value['n']}",
                        f"{value['exact_pairs']}/{value['pairs']}",
                        f"{value['edits']}/{value['chars']}",
                    ]
                )
    return (
        "\n\n".join(
            [
                "# Inkless writing, timing and character reuse",
                (
                    "[Post-hoc diagnosis protocol](../experiments/ink-protocol.md) · [Individual predictions](ink.json) · "
                    "[Method](../experiments/ink.py) · [Original conditions and replication](transfer.md)."
                    " Generated by `python -m experiments.ink_study tables`. This diagnostic assumes the rendering process is known. "
                    "It does not change the original scores or enter the Harbor leaderboard."
                ),
                "## Given 16 characters, compare two rhythms",
                (
                    "Train on P1–P4 and test on P5 and P6. Columns show correct answers and totals. Ties earn no credit. Equal arc length matching compares only templates with the same stroke count, so the stroke-count baseline matters. Reversal changes stroke order but preserves the direction of each stroke."
                ),
                table(["Rhythm", "Method", "Character", "A/B Both correct"], words),
                "## Given a mid-line dictionary of 120 characters, restore the full sentence",
                (
                    "The dictionary uses the known canvas scale. It contains no sentence templates, message lengths, target fields or split information. Sample each stroke at equal distances along its path and use dynamic programming to infer character boundaries and the sequence jointly. Edit counts use the full transcript and reference length. Both A and B must be transcribed correctly for paired credit. Each rendering uses the same 48 messages."
                ),
                table(["Split", "Render", "Sequence", "Correct sentence", "Pair accuracy", "Edit count/character count"], sentences),
                (
                    "Interpolation is a separate post hoc control. Under the unmarked, duration-matched condition, the original algorithm missed one sentence in each split. A single missing contact frame split a stroke in two in both cases. The added rule interpolates isolated gaps only when adjacent contact points are within 16 pixels. True lifts last multiple frames in this renderer. Human writers may lift the pen briefly, so this assumption need not hold."
                ),
                (
                    "The videos and dictionary share the same [stroke medians](../data/strokes/README.md). This measures how well a known synthetic process can be decoded. It does not establish message comprehension or recognition of human pen motion. Only transcription is evaluated here, without fact extraction."
                ),
            ]
        )
        + "\n"
    )


def verify(folders=None):
    results = evaluate()
    if transfer.line(results) != transfer.line(
        json.loads(REPORT.read_text(), object_pairs_hook=_unique)
    ):
        raise ValueError("Ink outcomes disagree with recorded pixel paths")
    if render(results) != TABLE.read_text():
        raise ValueError("Regenerate the ink tables")
    if folders is not None:
        if capture(folders) != load():
            raise ValueError("New pixel extraction differs from the archived paths")
        for folder in ("tasks", "tasks-controlled"):
            for split in SPLITS:
                suite = ROOT / folder / split
                for r in read_index(suite):
                    points = pixels(
                        suite / r["name"] / "environment/input.mp4", r["sha256"], marker=True
                    )
                    if points != cached_points()[r["sha256"]]:
                        raise ValueError("Marker track mismatch")
        for dataset, rows in transfer_data.datasets():
            for r in rows:
                if r["mode"] != "write" or r["split"] not in ("replication", "conditions"):
                    continue
                if (
                    pixels(transfer_data.video(r, dataset), r["sha256"])
                    != cached_points(True)[r["sha256"]]
                ):
                    raise ValueError("Held-out pen track mismatch")
    print("Verified ink controls on 64 word clips and 192 sentence renderings", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    write = cmd.add_parser("capture")
    write.add_argument("unmarked", type=Path)
    write.add_argument("matched", type=Path)
    write.add_argument("output", type=Path)
    cmd.add_parser("score").add_argument("--input", type=Path, default=OBS)
    cmd.add_parser("tables")
    cmd.add_parser("verify").add_argument(
        "--pixels", type=Path, nargs=2, metavar=("UNMARKED", "MATCHED")
    )
    args = parser.parse_args()
    if args.command == "capture":
        raw = transfer.line(capture([args.unmarked, args.matched])).encode()
        with args.output.open("xb") as out:
            out.write(gzip.compress(raw, mtime=0))
    elif args.command == "score":
        print(json.dumps(evaluate(args.input), ensure_ascii=False, allow_nan=False, indent=2))
    elif args.command == "tables":
        print(render(evaluate()), end="")
    else:
        verify(args.pixels)
