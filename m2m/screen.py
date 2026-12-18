"""Non-gating video review signals. Indices are counts of frames preceding a transition."""

import hashlib
import subprocess
from itertools import pairwise

SIZE = 32 * 24
CUTOFF = 4  # Chosen only on single-source dev clips. See experiments/screen-protocol.md.


def _preview(pipe):
    """Read full-resolution, unscaled 8-bit Y from the PGM stream. Keep one frame in memory."""
    from PIL import Image

    # Converting YUV to gray in different libswscale versions changes rounding.
    # Use the same integer range curve everywhere after BOX resampling.
    lookup = bytes(min(255, max(0, ((i - 16) * 255 + 109) // 219)) for i in range(256))
    while header := pipe.readline(16):
        if header != b"P5\n":
            raise ValueError("Expected an 8-bit PGM frame")
        w, h = map(int, pipe.readline(32).split())
        if w < 1 or h < 1 or pipe.readline(16) != b"255\n":
            raise ValueError("Invalid frame size or luma depth")
        raw = pipe.read(w * h)
        if len(raw) != w * h:
            raise ValueError("Incomplete luma plane")
        gray = Image.frombytes("L", (w, h), raw)
        yield gray.resize((32, 24), Image.Resampling.BOX).tobytes().translate(lookup)


def decode(video):
    """One thumbnail per frame in the normalized YUV420p video, in presentation order."""
    command = [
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
        str(video),
        "-map",
        "0:V:0",
        "-an",
        "-sn",
        "-vf",
        "extractplanes=y",
        "-fps_mode",
        "passthrough",
        "-enc_time_base",
        "1:90000",
        "-threads",
        "1",
        "-c:v",
        "pgm",
        "-f",
        "image2pipe",
        "-",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        frames = list(_preview(proc.stdout))
        if proc.wait():
            raise subprocess.CalledProcessError(proc.returncode, command)
    if len(frames) < 2:
        raise ValueError("Incomplete decoded review video")
    changes = [sum(abs(a - b) for a, b in zip(x, y, strict=True)) for x, y in pairwise(frames)]
    clipped = any(sum(f) < 10 * SIZE or sum(f) > 245 * SIZE for f in frames)
    return changes, clipped, hashlib.sha256(b"".join(frames)).hexdigest()


def abrupt(changes):
    return {i for i, v in enumerate(changes, start=1) if v >= 35 * SIZE}


def relative(changes):
    """Thousandths of the ratio to local median, without a sample's own change."""
    result = {}
    for i in range(4, len(changes) - 4):
        if changes[i] >= 2 * SIZE:
            flank = sorted(changes[i - 4 : i] + changes[i + 1 : i + 5])
            twice_median = max(flank[3] + flank[4], SIZE)
            result[i + 1] = 2000 * changes[i] // twice_median
    return result


def local(changes, cutoff):
    if cutoff is None:
        return set()
    return {i for i, v in relative(changes).items() if v >= 1000 * cutoff}


def inspect(changes, clipped, preview, times, cutoff):
    if len(times) != len(changes) + 1 or not changes:
        raise ValueError("Frame and timestamp counts differ")
    jumps = abrupt(changes)
    outliers = local(changes, cutoff)
    gaps = [b - a for a, b in pairwise(times)]
    if times[0] != 0 or any(delta <= 0 for delta in gaps):
        raise ValueError("Expected the normalized presentation timeline")
    delayed = {i for i, d in enumerate(gaps, start=1) if d >= 250_000}
    marks = {"abrupt_change": jumps, "local_jump": outliers, "long_gap": delayed}
    flags = []
    if max(changes) < SIZE:
        flags.append("low_motion")
    if clipped:
        flags.append("dark_or_bright")
    flags.extend(k for k, v in marks.items() if v)
    moments = []
    for i in sorted(jumps | outliers | delayed):
        # Use frame interiors for seeking. A browser may round boundary times.
        moments.append(
            {
                "frame": i + 1,
                "before_us": (times[i - 1] + times[i]) // 2,
                "at_us": times[i],
                "after_us": (times[i] + times[i + 1]) // 2 if i + 1 < len(times) else times[i] + 1,
                "flags": [k for k, v in marks.items() if i in v],
            }
        )
    return {
        "frames": len(times),
        "preview_sha256": preview,
        "flags": flags,
        "moments": moments,
        "max_gap_us": max(gaps),
        "span_us": times[-1],
    }


def review_items(clips):
    """Include both ends of every possible duplicate, even if the earlier clip had no alert."""
    flags = {item["task"]: set(item["flags"]) for item in clips.values()}
    for item in clips.values():
        if "similar_to" in item:
            flags[clips[item["similar_to"]]["task"]].add("matching_preview")
    return {
        r["task"]: {"flags": sorted(flags[r["task"]]), "moments": r["moments"]}
        for r in clips.values()
        if flags[r["task"]]
    }


def write_desk(file, output, clips, rows, split, checksum):
    """Organizer-only review, referencing exclusively the verified, normalized split."""
    import json
    import os
    import tempfile
    from pathlib import Path
    from urllib.parse import quote

    marker = "<!doctype html>\n<!-- m2m private screen -->"
    if (
        file.suffix.lower() != ".html"
        or file.resolve().is_relative_to(output.resolve())
        or file.is_symlink()
        or (file.exists() and (not file.is_file() or not file.read_text().startswith(marker)))
    ):
        raise ValueError("Choose a separate private .html file outside the intake")
    chosen = [r for r in rows if r["split"] == split]
    if split not in ("dev", "test") or not chosen:
        raise ValueError("Missing requested screening split")
    issues = review_items(clips)
    page = []
    for row in chosen:
        record = clips[row["clip"]]
        key = record["task"]
        path = output / "suite" / split / key / "environment/input.mp4"
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing reviewed video")
        item = issues.get(key, {"flags": [], "moments": []})
        page.append(
            dict(
                item,
                mode=row["mode"],
                clip=row["clip"],
                take=row["take"],
                sha256=record["video_sha256"],
                frames=record["frames"],
                span_us=record["span_us"],
                url=quote(os.path.relpath(path.resolve(), file.parent.resolve())),
            )
        )
    page.sort(key=lambda r: (not r["moments"], not r["flags"], r["clip"]))
    serialized = json.dumps({"split": split, "digest": checksum, "clips": page}, ensure_ascii=True)
    templates = Path(__file__).with_name("templates")
    html = (
        (templates / "screen.html")
        .read_text()
        .replace("@@STYLE@@", (templates / "field.css").read_text())
        .replace("@@CONTROLS@@", (templates / "moments.js").read_text())
        .replace("@@DATA@@", serialized.replace("<", r"\u003c"))
    )
    if not html.startswith(marker):
        raise ValueError("Screen page template changed")
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=file.parent) as temp:
        stage = Path(temp) / "screen.html"
        stage.write_text(html, encoding="utf-8")
        stage.chmod(0o600)
        stage.replace(file)
    return {
        "split": split,
        "clips": len(page),
        "flagged": sum(bool(r["flags"]) for r in page),
        "moments": sum(len(r["moments"]) for r in page),
    }
