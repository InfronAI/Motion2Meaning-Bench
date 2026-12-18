"""Check synthetic videos against the renderer, independently of Harbor rewards."""

import itertools
import json
import math
import subprocess
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import mean

from .catalog import KINEMATIC_PROFILES, MATCHED_PROFILES, read_index
from .kinematics import detect as detect_kinematic
from .synthetic import FPS, controlled_motion, matched_lengths, motion
from .trace import detect


def probe(video):
    data = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=avg_frame_rate,nb_frames,width,height",
            "-of",
            "json",
            str(video),
        ],
        capture_output=True,
        check=True,
    )
    (stream,) = json.loads(data.stdout)["streams"]
    return {
        "frames": int(stream["nb_frames"]),
        "fps": float(Fraction(stream["avg_frame_rate"])),
        "width": stream["width"],
        "height": stream["height"],
    }


def compare_points(reference, detected):
    distances, errors = [], 0
    source_strokes = found_strokes = frames = 0
    down = found = False
    for ((x, y), lift), point in zip(reference, detected, strict=True):
        frames += 1
        source_strokes += not down and lift == 0
        found_strokes += not found and point is not None
        down, found = lift == 0, point is not None
        if down != found:
            errors += 1
        if down and found:
            distances.append(math.dist((x, y), point))
    if not distances:
        raise ValueError("No stylus contacts found")
    return {
        "frames": frames,
        "contacts": len(distances),
        "strokes": source_strokes,
        "detected_strokes": found_strokes,
        "contact_errors": errors,
        "mean_error_px": round(mean(distances), 4),
        "max_error_px": round(max(distances), 4),
    }


def audit(suite):
    rows = read_index(suite)
    if rows[0]["source"] == "public":
        return audit_public(suite, rows)
    if rows[0]["source"] == "human":
        # Use the same decode and duration checks without attributing private recordings
        # to a public asset or attempting to track a synthetic stylus.
        return audit_public(
            suite,
            [
                dict(r, profile=r.get("profile", "standard"), clips=[], stimulus="recording")
                for r in rows
            ],
        )
    profile = rows[0].get("profile", "standard")
    controlled = profile in MATCHED_PROFILES
    tracker = detect_kinematic if profile in KINEMATIC_PROFILES else detect
    lengths = matched_lengths(rows) if controlled else {}
    durations = defaultdict(set)
    clips = {}
    for r in rows:
        pair = r["pair"]
        raw = list(motion(r["text"]))
        reference = raw
        if controlled:
            reference = list(controlled_motion(r["text"], pair, lengths[pair]))

            def transitions(path):
                return [on for on, _ in itertools.groupby(lift == 0 for _, lift in path)]

            if transitions(raw) != transitions(reference):
                raise ValueError(f"Lost contact transitions in {r['name']}")
        file = suite / r["name"] / "environment/input.mp4"
        media = probe(file)
        if media != {"frames": len(reference), "fps": FPS, "width": 640, "height": 360}:
            raise ValueError(f"Unexpected geometry, timing or duration: {r['name']}")
        result = compare_points(reference, tracker(file))
        durations[pair].add(result["frames"])
        clips[r["name"]] = dict(result, sha256=r["sha256"])
    different = sum(len(values) != 1 for values in durations.values())
    if different and controlled:
        raise ValueError("Duration mismatch within a controlled pair")
    n = sum(c["contacts"] for c in clips.values())
    return {
        "profile": profile,
        "split": rows[0]["split"],
        "pairs": len(durations),
        "pairs_with_different_lengths": different,
        "frames": sum(c["frames"] for c in clips.values()),
        "contacts": n,
        "contact_errors": sum(c["contact_errors"] for c in clips.values()),
        "mean_error_px": round(
            sum(c["contacts"] * c["mean_error_px"] for c in clips.values()) / n, 4
        ),
        "max_error_px": max(c["max_error_px"] for c in clips.values()),
        "clips": clips,
    }


def audit_public(suite, rows):
    """Verify the delivered media, complete decode, source inventory and timing."""
    from .build import inspect_video
    from .compile_scenes import centered_motion
    from .scenes import assets, expected_timing

    clips, lengths = {}, defaultdict(set)
    sources = assets()
    for row in rows:
        key = row["name"]
        path = suite / key / "environment/input.mp4"
        if inspect_video(path, frame_sequence=row["stimulus"] == "frames") != row["sha256"]:
            raise ValueError(f"Video changed: {key}")
        media = probe(path)
        if row["clips"] and expected_timing(sources[k] for k in row["clips"]) != (
            media["frames"],
            media["fps"],
        ):
            raise ValueError(f"Frame count or cadence changed: {key}")
        if row["stimulus"] == "synthetic":
            points = list(detect(path))
            contact = compare_points(list(centered_motion(row["text"])), points)
            if contact["contact_errors"] or contact["frames"] != media["frames"]:
                raise ValueError(f"Stroke mismatch: {key}")
            media.update(contact)
        else:
            count = subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-count_frames",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=nb_read_frames",
                    "-of",
                    "csv=p=0",
                    str(path),
                ],
                text=True,
            )
            if int(count) != media["frames"]:
                raise ValueError(f"Incomplete decode: {key}")
        lengths[row["pair"], row["take"], row["mode"]].add(media["frames"] / media["fps"])
        clips[key] = dict(media, sha256=row["sha256"])
    return {
        "profile": rows[0]["profile"],
        "split": rows[0]["split"],
        "pairs": len(lengths),
        "pairs_with_different_lengths": sum(len(group) > 1 for group in lengths.values()),
        "frames": sum(item["frames"] for item in clips.values()),
        "source_clips": len({key for row in rows for key in row["clips"]}),
        "stimuli": dict(Counter(row["stimulus"] for row in rows)),
        "clips": clips,
    }
