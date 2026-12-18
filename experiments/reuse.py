"""Noncompetitive source-reuse audit. No semantic labels enter the matching function."""

import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from itertools import chain, product
from math import prod

from m2m.catalog import ROOT, read_index
from m2m.content import source_blocks
from m2m.inventory import FAMILIES


def brightness(path, sha):
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError("Changed digit media")
    # All v0.3 clips in these two groups are 8-bit 4:2:0. Extract Y without color conversion.
    # Y4M includes the plane size and per-frame boundaries, even in the minimal
    # Harbor image where ffprobe is unavailable.
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-threads",
            "1",
            "-i",
            str(path),
            "-an",
            "-vf",
            "extractplanes=y",
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            "-f",
            "yuv4mpegpipe",
            "pipe:1",
        ]
    )
    header, sep, frames = data.partition(b"\n")
    fields = header.split()
    if not sep or fields[:1] != [b"YUV4MPEG2"] or b"Cmono" not in fields:
        raise ValueError("Expected a single 8-bit luma stream")
    dimensions = {tag[:1]: int(tag[1:]) for tag in fields if tag.startswith((b"W", b"H"))}
    pixels = dimensions[b"W"] * dimensions[b"H"]
    marker = b"FRAME\n"
    stride = pixels + len(marker)
    if not frames or pixels <= 0 or len(frames) % stride:
        raise ValueError("Incomplete luma frames")
    values = []
    for start in range(0, len(frames), stride):
        if not frames.startswith(marker, start):
            raise ValueError("Invalid luma frame header")
        values.append(sum(frames[start + len(marker) : start + stride]))
    return tuple(values), pixels


def match(templates, query, condition):
    """Nearest concatenation. Never break ties by file name or candidate order."""
    if not templates or not all(templates.values()) or not query:
        raise ValueError("Expected nonempty frame sequences")
    if condition not in ("length", "unordered", "ordered"):
        raise ValueError(condition)
    observed = sorted(query) if condition == "unordered" else query
    best, winners = None, []
    for length in range(1, len(query) // min(map(len, templates.values())) + 1):
        for ids in product(templates, repeat=length):
            if sum(len(templates[i]) for i in ids) != len(query):
                continue
            cost = 0
            if condition != "length":
                frames = chain.from_iterable(templates[i] for i in ids)
                if condition == "unordered":
                    frames = sorted(frames)
                cost = sum(abs(x - y) for x, y in zip(observed, frames, strict=True))
            if best is None or cost < best:
                winners, best = [], cost
            if cost == best:
                winners.append(ids)
    return winners


def audit_mode(folder, rows):
    frames, source = {}, {}
    sizes = set()
    for row in rows:
        name = row["name"]
        frames[name], pixels = brightness(folder / name / "environment/input.mp4", row["sha256"])
        sizes.add(pixels)
        if row["stimulus"] == "recording":
            (source[name],) = row["clips"]
    if len(sizes) != 1 or len(set(source.values())) != len(source):
        raise ValueError("Incompatible reference recordings")
    templates = {name: frames[name] for name in source}
    records = []
    for row in rows:
        if row["stimulus"] != "sequence":
            continue
        query = frames[row["name"]]
        result = {}
        for condition in ("length", "unordered", "ordered"):
            winners = match(templates, query, condition)
            # Compare recording IDs only after completing the search.
            hits = sum([source[i] for i in ids] == row["clips"] for ids in winners)
            result[condition] = {
                "ties": len(winners),
                "unique_correct": int(bool(hits) and len(winners) == 1),
                "uniform_credit": hits / len(winners) if winners else 0,
                "retrieved": list(winners[0]) if len(winners) == 1 else None,
            }
        records.append({"name": row["name"], "pair": row["pair"], "frames": len(query), **result})
    summary = {}
    for condition in ("length", "unordered", "ordered"):
        pairs = defaultdict(list)
        for r in records:
            pairs[r["pair"]].append(r[condition]["unique_correct"])
        if not pairs or any(len(p) != 2 for p in pairs.values()):
            raise ValueError("Expected complete composite contrasts")
        summary[condition] = {
            "unique_correct": sum(r[condition]["unique_correct"] for r in records),
            "expected_correct_uniform_ties": round(
                sum(r[condition]["uniform_credit"] for r in records), 6
            ),
            "both_unique_correct": sum(prod(p) for p in pairs.values()),
            "n": len(records),
            "pairs": len(pairs),
        }
    return {"templates": len(templates), "summary": summary, "queries": records}


def audit():
    usage = defaultdict(Counter)
    result = {}
    for split in ("dev", "test"):
        for family in FAMILIES:
            folder = ROOT / family / split
            rows = read_index(folder)
            for row in rows:
                for clip in row.get("clips", []):
                    usage[clip][family, split] += 1
            if family == "tasks-digits":
                result[split] = {
                    mode: audit_mode(folder, [r for r in rows if r["mode"] == mode])
                    for mode in ("lip", "sign")
                }
                result[split]["source_linkage"] = source_blocks(rows)[1]
    result["source_ids"] = {
        "n": len(usage),
        "in_multiple_splits_or_families": sum(len(counter) > 1 for counter in usage.values()),
        "occurrences": dict(sorted(Counter(sum(c.values()) for c in usage.values()).items())),
    }
    return result


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
