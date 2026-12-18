"""Internal validation of a transition review prompt, restricted to public benchmark material."""

import argparse
import json
import subprocess
import tempfile
from collections import Counter
from itertools import accumulate
from pathlib import Path

from experiments import newwords_data
from experiments.transfer import line
from experiments.transfer_data import digest, video
from m2m import screen
from m2m.build import inspect_video, transcode
from m2m.catalog import ROOT, read_index
from m2m.grade import _unique
from m2m.inventory import FAMILIES
from m2m.scenes import assets, expected_timing

PLAN = Path(__file__).with_name("screen-protocol.md")
PLAN_SHA = "b9ed6ba06fae36a13766baf5f790222df8c0dd75fbe313522a0888029899a1a3"
THRESHOLDS = (2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32)
SCORES = ROOT / "reports/screen-scores.jsonl"
REPORT = ROOT / "reports/screen.json"
NORMALIZED = ROOT / "reports/screen-intake-scores.jsonl"
INTAKE_REPORT = ROOT / "reports/screen-intake.json"
FIRST_REPORT = ROOT / "reports/screen-first.json"
FIRST_SCORES = ROOT / "reports/screen-first-scores.jsonl"


def design():
    if digest(PLAN) != PLAN_SHA:
        raise ValueError("Changed screen design")
    catalog = assets()
    for split in ("dev", "test"):
        for family in FAMILIES:
            folder = ROOT / family / split
            for r in read_index(folder):
                if r.get("stimulus") not in ("recording", "sequence"):
                    continue
                path = folder / r["name"] / "environment/input.mp4"
                parts = [catalog[c] for c in r["clips"]]
                edges = list(accumulate(expected_timing([part])[0] for part in parts))
                if (len(edges) > 1) != (r["stimulus"] == "sequence") or expected_timing(parts)[
                    0
                ] != edges[-1]:
                    raise ValueError("Unexpected splice geometry")
                yield (
                    path,
                    {
                        "split": split,
                        "mode": r["mode"],
                        "family": family,
                        "sha256": r["sha256"],
                        "frames": edges[-1],
                        "joins": edges[:-1],
                    },
                )
    for r in newwords_data.read():
        if r["mode"] == "lip":
            yield (
                video(r, newwords_data.DATA),
                {
                    "split": "newwords",
                    "mode": "lip",
                    "family": "newwords",
                    "sha256": r["sha256"],
                    "frames": r["frames"],
                    "joins": [],
                },
            )


def collect(output, *, normalize=False):
    with output.open("x", encoding="utf-8") as f, tempfile.TemporaryDirectory() as scratch:
        dest = Path(scratch) / "intake.mp4"
        for path, meta in design():
            if normalize:
                times = transcode(path, dest)
                inspect_video(dest)
                changes, _, _ = screen.decode(dest)
                if len(times) != meta["frames"]:
                    raise ValueError("Different frame count after intake")
                dest.unlink()
            else:
                changes, _, _ = screen.decode(path)
            if (
                len(changes) != meta["frames"] - 1
                or path.resolve() != path
                or digest(path) != meta["sha256"]
            ):
                raise ValueError("Missing or different input")
            print(line(dict(meta, changes=changes)), file=f, flush=True)


def read(path=SCORES, *, decode=False):
    rows = []
    with path.open(encoding="utf-8") as f:
        for raw, (video_path, meta) in zip(f, design(), strict=True):
            d = json.loads(raw, object_pairs_hook=_unique)
            changes = d.pop("changes")
            if (
                line(d) != line(meta)
                or len(changes) != meta["frames"] - 1
                or any(type(v) is not int or not 0 <= v <= 255 * screen.SIZE for v in changes)
                or video_path.resolve() != video_path
                or digest(video_path) != meta["sha256"]
            ):
                raise ValueError("Invalid screening record")
            if decode:
                decoded = (
                    first_pass(video_path) if path == FIRST_SCORES else screen.decode(video_path)[0]
                )
                if decoded != changes:
                    raise ValueError("Changed grayscale measurements for " + str(video_path))
            rows.append(dict(meta, changes=changes))
    if (
        Counter((r["split"], bool(r["joins"])) for r in rows)
        != {
            ("dev", False): 96,
            ("dev", True): 12,
            ("test", False): 224,
            ("test", True): 36,
            ("newwords", False): 118,
        }
        or sum(len(r["joins"]) for r in rows) != 80
        or len({r["sha256"] for r in rows}) != len(rows)
    ):
        raise ValueError("Changed screen sample")
    return rows


def first_pass(path):
    """Reproduce the first libswscale variant on its original FFmpeg build."""
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:V:0",
            "-an",
            "-sn",
            "-vf",
            "scale=32:24:flags=area+accurate_rnd+bitexact,format=gray",
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    n = screen.SIZE
    if len(data) < 2 * n or len(data) % n:
        raise ValueError("Incomplete first-pass stream")
    return [
        sum(abs(data[j] - data[j - n]) for j in range(i, i + n)) for i in range(n, len(data), n)
    ]


def tally(rows, threshold):
    singles = warnings = sequences = alerted = located = cuts = hits = elsewhere = 0
    for r in rows:
        cuts_in_row = set(r["joins"])
        alerts = screen.abrupt(r["changes"]) | screen.local(r["changes"], threshold)
        if cuts_in_row:
            sequences += 1
            alerted += bool(alerts)
            located += bool(alerts & cuts_in_row)
            cuts += len(cuts_in_row)
            hits += len(alerts & cuts_in_row)
            elsewhere += len(alerts - cuts_in_row)
        else:
            singles += 1
            warnings += bool(alerts)
    return {
        "single_clips": singles,
        "flagged_singles": warnings,
        "spliced_clips": sequences,
        "flagged_spliced": alerted,
        "located_spliced": located,
        "cuts": cuts,
        "exact_cuts": hits,
        "other_alerts_on_spliced": elsewhere,
    }


def select(controls):
    if not controls or any(r["split"] != "dev" or r["joins"] for r in controls):
        raise ValueError("Only development single-source clips may calibrate the screen")
    modes = sorted({r["mode"] for r in controls})
    candidates = []
    for t in THRESHOLDS:
        counts = {}
        ok = True
        for m in ["all", *modes]:
            seq = [r for r in controls if m == "all" or r["mode"] == m]
            n = tally(seq, t)["flagged_singles"]
            counts[m] = n
            ok &= 100 * n <= (2 if m == "all" else 5) * len(seq)
        candidates.append({"cutoff": t, "counts": counts, "eligible": ok})
    return next((r["cutoff"] for r in candidates if r["eligible"]), None), candidates


def evaluate(path=SCORES, *, decode=False):
    rows = read(path, decode=decode)
    t, choices = select([r for r in rows if r["split"] == "dev" and not r["joins"]])
    result = {
        "protocol_sha256": PLAN_SHA,
        "scores_sha256": digest(path),
        "threshold": t,
        "candidates": choices,
    }
    for split in ("dev", "test", "newwords"):
        group = [r for r in rows if r["split"] == split]
        result[split] = {}
        for policy, cutoff in (("baseline", None), ("combined", t)):
            result[split][policy] = {
                m: tally([r for r in group if m == "all" or r["mode"] == m], cutoff)
                for m in ["all", *sorted({r["mode"] for r in group})]
            }
    old = result["test"]["baseline"]["all"]
    test = result["test"]["combined"]["all"]
    result["eligible"] = bool(
        t is not None
        and test["flagged_singles"] * 20 <= test["single_clips"]
        and 4 * test["located_spliced"] >= test["spliced_clips"]
        and test["located_spliced"] > old["located_spliced"]
    )
    return result


def serialize(result):
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def normalized_report(path=NORMALIZED):
    """Post-hoc stability check with the intake encoder. Never select a new cutoff."""
    original = read()
    converted = read(path)

    def indices(row):
        return screen.abrupt(row["changes"]) | screen.local(row["changes"], screen.CUTOFF)

    changed = []
    for a, b in zip(original, converted, strict=True):
        old, new = indices(a), indices(b)
        if old != new:
            changed.append(
                {"sha256": a["sha256"], "removed": sorted(old - new), "added": sorted(new - old)}
            )
    return {
        "threshold": screen.CUTOFF,
        "scores_sha256": digest(path),
        "changes": changed,
        **{
            s: tally([r for r in converted if r["split"] == s], screen.CUTOFF)
            for s in ("dev", "test", "newwords")
        },
    }


def verify(*, decode=False, reencode=False, decode_first=False):
    # Keep the original libswscale scores for audit after seeing their results.
    # Only the BOX conversion is expected to work across the two FFmpeg builds.
    if FIRST_REPORT.read_text() != serialize(evaluate(FIRST_SCORES, decode=decode_first)):
        raise ValueError("Changed first-round screening results")
    obj = evaluate(decode=decode)
    if not obj["eligible"] or obj["threshold"] != screen.CUTOFF:
        raise ValueError("Intake threshold is not supported by the analysis")
    if REPORT.read_text() != serialize(obj):
        raise ValueError("Screen validation differs from report")
    if INTAKE_REPORT.read_text() != serialize(normalized_report()):
        raise ValueError("Changed intake stability check")
    if reencode:
        with tempfile.TemporaryDirectory() as tmp:
            other = Path(tmp) / "screen.jsonl"
            collect(other, normalize=True)
            if digest(other) != digest(NORMALIZED):
                raise ValueError("Re-encoding differs. Check the FFmpeg and x264 builds")
    return obj


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--decode", action="store_true")
    parser.add_argument(
        "--decode-first", action="store_true", help="Requires the same FFmpeg build"
    )
    parser.add_argument("--reencode", action="store_true")
    args = parser.parse_args()
    if args.collect:
        collect(args.collect, normalize=args.reencode)
        print(serialize((normalized_report if args.reencode else evaluate)(args.collect)), end="")
    else:
        print(
            "Screen validated",
            verify(decode=args.decode, reencode=args.reencode, decode_first=args.decode_first)[
                "test"
            ]["combined"]["all"],
        )
