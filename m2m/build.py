"""Compile a catalog and video inputs to independent, portable Harbor tasks."""

import hashlib
import itertools
import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from .catalog import (
    KINEMATIC_PROFILES,
    ROOT,
    approved,
    check_coverage,
    dump,
    messages,
    read_index,
    schedule,
)
from .grade import english_facts, score
from .numbers import PROFILE as NUMBER_PROFILE
from .numbers import instruction as number_instruction
from .scenes import credits, scene_prompt, response_guide

TEMPLATES = ROOT / "m2m/templates"
PROMPTS = {
    "lip": "Lip-read this silent Mandarin clip and transcribe it verbatim.",
    "write": "Read the hand and pen motion and transcribe the inkless writing in Simplified Chinese.",
    "sign": "Translate the natural Chinese Sign Language message into fluent Simplified Chinese. Paraphrases are allowed.",
    "synthetic": "Read the synthetic inkless writing from left to right, then top to bottom. The orange ring means pen down and gray means pen up.",
    "kinematic": "Read the unmarked synthetic inkless writing from left to right, then top to bottom. Infer pen contact from motion, pauses, turns and the gap between the pen and its shadow.",
}


def timeline(video):
    """Presentation times relative to the first real video frame, in microseconds."""
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "V:0",
            "-show_entries",
            "frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(video),
        ]
    )
    frames = json.loads(raw).get("frames", [])
    if len(frames) < 2 or any("best_effort_timestamp_time" not in f for f in frames):
        raise ValueError("Need at least two timed video frames")
    times = [round(Fraction(f["best_effort_timestamp_time"]) * 1_000_000) for f in frames]
    if any(a >= b for a, b in itertools.pairwise(times)):
        raise ValueError("Video frame timestamps are not strictly increasing")
    return [t - times[0] for t in times]


def transcode(source, dest):
    """Keep each visual frame and its presentation time. Do not pad a slow camera to pass QA."""
    original = timeline(source)
    if (len(original) - 1) * 1_000_000 < 20 * (original[-1] - 1):
        rate = (len(original) - 1) * 1_000_000 / original[-1]
        raise ValueError(f"Source timing gives {rate:.2f} fps. Record again at 20 fps or more")
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            str(source),
            "-map",
            "0:V:0",
            "-an",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-vf",
            "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-fps_mode",
            "passthrough",
            "-enc_time_base",
            "1:90000",
            "-bf",
            "0",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            str(dest),
        ],
        check=True,
    )
    result = timeline(dest)
    # One video-clock tick is about 11 microseconds. Allow rounding at both endpoints.
    if len(result) != len(original) or any(
        abs(a - b) > 24 for a, b in zip(original, result, strict=True)
    ):
        raise ValueError("Frame count or timing changed during normalization")
    return result


def inspect_video(video, *, frame_sequence=False):
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-of",
            "json",
            "-show_streams",
            "-show_chapters",
            "-show_format",
            str(video),
        ],
        capture_output=True,
        check=True,
    )
    info = json.loads(result.stdout)
    streams = info["streams"]
    if len(streams) != 1 or streams[0]["codec_name"] != "h264" or info.get("chapters"):
        raise ValueError(f"Expected one H.264 video stream without other tracks: {video}")
    s = streams[0]
    try:
        rate = Fraction(s["avg_frame_rate"])
    except (ZeroDivisionError, ValueError) as exc:
        raise ValueError("Unusable average frame rate") from exc
    geometry = (s["width"], s["height"])
    valid_media = (
        (geometry == (256, 256) and rate == Fraction(5, 2))
        if frame_sequence
        else (rate >= 20 and min(geometry) >= 320)
    )
    if (
        s["codec_type"] != "video"
        or s["disposition"]["attached_pic"]
        or int(s.get("nb_frames", 0)) < 2
        or not valid_media
    ):
        raise ValueError(f"Bad frame count, resolution or frame rate: {video}")
    for obj in (info["format"], s):
        tags = set(obj.get("tags", {}))
        if tags - {
            "major_brand",
            "minor_version",
            "compatible_brands",
            "encoder",
            "language",
            "handler_name",
            "vendor_id",
        }:
            raise ValueError(f"Unexpected media metadata in {video}: {tags}")
    with video.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def task_files(row):
    mode, source, name = row["mode"], row["source"], row["name"]
    gold = {key: row[key] for key in ("text", "facts", "target")}
    reference = {key: row[key] for key in ("text", "facts")}
    reference["facts"] = english_facts(reference["facts"])
    manifest = (TEMPLATES / "task.toml.in").read_text().format(name=name, mode=mode, source=source)
    if source == "public" or row.get("profile") == NUMBER_PROFILE:
        task, example = scene_prompt(row) if source == "public" else number_instruction(mode)
        instruction = (TEMPLATES / "scene.md").read_text().format(task=task, example=example)
        gold["rules"] = row["rules"]
        verifier = ROOT / "m2m/grade.py"
        manifest = manifest.replace("a Mandarin message", "a message").replace(
            '"zh"', '"en"' if row["profile"] == "grid-v1" else '"zh"'
        )
    else:
        kind = (
            "kinematic"
            if row.get("profile") in KINEMATIC_PROFILES
            else ("synthetic" if source == "synthetic" else mode)
        )
        task = PROMPTS[kind]
        example = "message"
        instruction = (TEMPLATES / "instruction.md").read_text().format(task=task, example=example)
        # The original Harbor digests are part of the v0.2 evidence chain.
        verifier = TEMPLATES / "tests/grade_v2.py"
    guide = f"response-{example}.json"
    dockerfile = (TEMPLATES / "environment/Dockerfile").read_text()
    files = {
        f"environment/{guide}": json.dumps(response_guide(example), ensure_ascii=False, indent=2) + "\n",
        "task.toml": manifest,
        "instruction.md": instruction,
        "environment/Dockerfile": dockerfile + f"COPY {guide} /app/{guide}\n",
        "tests/test.sh": (TEMPLATES / "tests/test.sh").read_text(),
        "tests/language.json": (ROOT / "m2m/language.json").read_text(),
        "tests/grade.py": verifier.read_text(),
        "tests/gold.json": json.dumps(gold, ensure_ascii=False) + "\n",
        "solution/solve.sh": (TEMPLATES / "solution/solve.sh").read_text(),
        "solution/reference.json": json.dumps(reference, ensure_ascii=False) + "\n",
    }
    if source == "public":
        files["solution/SOURCES.md"] = credits(row)
    return files


def package(row, video, root):
    digest = inspect_video(video, frame_sequence=row.get("stimulus") == "frames")
    name = f"m2m-{digest[:16]}"
    directory = root / row["split"] / name
    record = {
        key: row[key]
        for key in (
            "pair",
            "side",
            "dimension",
            "mode",
            "take",
            "split",
            "source",
            "coverage",
            "target",
            "text",
            "facts",
        )
    }
    record.update(name=name, sha256=digest)
    if "profile" in row and row["source"] != "public":
        record["profile"] = row["profile"]
    if row.get("profile") == NUMBER_PROFILE:
        record["rules"] = row["rules"]
    if row["source"] == "public":
        record.update({k: row[k] for k in ("profile", "stimulus", "clips", "rules")})
        if "view" in row:
            record.update({k: row[k] for k in ("signer", "view")})
    if directory.exists():
        raise ValueError(f"Duplicate video in {row['split']}: {name}")
    directory.mkdir(parents=True)
    for relative, content in task_files(record).items():
        file = directory / relative
        file.parent.mkdir(exist_ok=True)
        file.write_text(content, encoding="utf-8")
        if file.suffix == ".sh":
            file.chmod(0o755)
    video.replace(directory / "environment/input.mp4")
    return record


def finish_splits(root, records, items):
    """Check uniqueness and intended coverage before publishing a staged collection."""
    if len({r["name"] for r in records}) != len(records):
        raise ValueError("Duplicate video across splits")
    for split in {r["split"] for r in records}:
        subset = [r for r in records if r["split"] == split]
        dump(root / split / "index.jsonl", sorted(subset, key=lambda x: x["name"]))
        check_coverage(read_index(root / split), items)


def build(
    items,
    output,
    recordings=None,
    review=None,
    only_mode=None,
    *,
    controlled=False,
    kinematic=False,
    dev_only=False,
):
    """Stage the entire release. Never leave an incomplete set in the destination."""
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    if (controlled or kinematic) and recordings is not None:
        raise ValueError("Cannot retime or restyle human recordings")
    if recordings is not None:
        rows = schedule(items, only_mode)
        approved(rows, review, dev_only=dev_only)
        if dev_only:
            rows = [r for r in rows if r["split"] == "dev"]
            if not rows:
                raise ValueError("No development recordings")
        missing = [r["clip"] for r in rows if not (recordings / (r["clip"] + ".mp4")).is_file()]
        if missing:
            raise ValueError(f"{len(missing)} missing clips, first: {missing[0]}.mp4")
        source, coverage = "human", only_mode or "all"
    else:
        from .synthetic import controlled_motion, matched_lengths, render

        lengths = matched_lengths(items) if controlled else {}

        rows = [dict(mode="write", take=1, **msg) for msg in items]
        source, coverage = "synthetic", "write"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp)
        video = root / "video.mp4"
        records = []
        for row in rows:
            if recordings is None:
                path = None
                if controlled:
                    path = controlled_motion(row["text"], row["pair"], lengths[row["pair"]])
                render(row["text"], video, trajectory=path, marker=not kinematic)
            else:
                transcode(recordings / (row["clip"] + ".mp4"), video)
            staged = dict(row, source=source, coverage=coverage)
            if kinematic:
                staged["profile"] = "kinematic-matched-v1" if controlled else "kinematic-v1"
            elif controlled:
                staged["profile"] = "matched-v1"
            records.append(package(staged, video, root))
        finish_splits(root, records, items)
        root.rename(output)
    return len(records)


def check(suite, pairs=None):
    from harbor.models.task.task import Task

    rows = read_index(suite)
    if pairs is not None:
        check_coverage(rows, messages(pairs))
    for row in rows:
        directory = suite / row["name"]
        task = Task(directory)
        if task.name != f"motion2meaning/{directory.name}":
            raise ValueError(f"Unexpected Harbor package: {task.name}")
        digest = inspect_video(
            directory / "environment/input.mp4", frame_sequence=row.get("stimulus") == "frames"
        )
        if row["sha256"] != digest or row["name"] != f"m2m-{digest[:16]}":
            raise ValueError(f"Video checksum mismatch: {task.name}")
        expected = task_files(row)
        files = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
        if files != {*expected, "environment/input.mp4"}:
            raise ValueError(f"Unexpected or missing task file: {task.name}")
        for relative, content in expected.items():
            if (directory / relative).read_text(encoding="utf-8") != content:
                raise ValueError(f"Out-of-date {relative} in {task.name}")
        if score(row, expected["solution/reference.json"].encode())["exact"] != 1:
            raise ValueError(f"Broken oracle: {task.name}")
    return len(rows)
