"""Rebuild the exact frame sequences, images and prompts for shared-input diagnostics."""
from m2m.provenance import receipt_digest, archived_prompt


import hashlib
import json
import subprocess
from collections import defaultdict
from pathlib import Path

from PIL import Image

from experiments.core_probe import tile_order
from m2m.catalog import ROOT, read_index
from m2m.prompts import board_prompt, model_prompt
from m2m.storyboard import COUNT, frame_indices

CONFIG = Path(__file__).with_name("video-weights.json")
PROTOCOL = Path(__file__).with_name("video-protocol.md")
MODELS = json.loads(CONFIG.read_text())
CONDITIONS = ("ordered", "shuffled", "white-video", "board", "white-image")
FAMILIES = ("words", "digits")
FPS = 8
CAP = 64
SIZES = {"dev": (36, 12), "test": (108, 24)}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def frames(path, media):
    """Same 16 midpoint instants as the contact sheet, before any model preprocessing."""
    n, w, h = (media[k] for k in ("frames", "width", "height"))
    if not 1 <= n <= 300 or not (0 < w <= 640 and 0 < h <= 360):
        raise ValueError("Unrecognized input geometry or duration")
    times = frame_indices(n)
    unique = sorted(set(times))
    select = "+".join(f"eq(n\\,{i})" for i in unique)
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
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
            f"select={select},scale=iw:ih:flags=accurate_rnd+bitexact,format=rgb24",
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    size = w * h * 3
    if len(raw) != len(unique) * size:
        raise ValueError("Missing RGB frames")
    selected = {k: raw[i * size : (i + 1) * size] for i, k in enumerate(unique)}
    return [selected[k] for k in times]


def stimuli(folder, row, media, trial, *, archived=False):
    directory = folder / row["name"]
    path = directory / "environment/input.mp4"
    if sha(path.read_bytes()) != row["sha256"] or media["sha256"] != row["sha256"]:
        raise ValueError("Original video changed")
    prompt = model_prompt((directory / "instruction.md").read_text())
    if archived:
        prompt = archived_prompt(row["name"], "native")
    order = frame_indices(media["frames"])
    data = frames(path, media)
    shape = [COUNT, media["height"], media["width"], 3]
    for condition in CONDITIONS[:3]:
        perm = tile_order("shuffle-json") if condition == "shuffled" else list(range(COUNT))
        rgb = (
            b"\xff" * (len(data[0]) * COUNT)
            if condition == "white-video"
            else b"".join(data[i] for i in perm)
        )
        yield (
            condition,
            rgb,
            shape,
            ([] if condition == "white-video" else [order[i] for i in perm]),
            prompt,
        )
    image_id = trial["media_sha256"]
    image = ROOT / "reports/inputs" / (image_id + ".png")
    original = archived_prompt(row["name"], "board")
    prompt = original if archived else board_prompt(prompt)
    if sha(image.read_bytes()) != image_id or sha(original.encode()) != trial["prompt_sha256"]:
        raise ValueError("Different tool input or instruction")
    with Image.open(image) as source:
        pixels = source.convert("RGB")
    if row["mode"] != "write" and pixels.size != (908, 684):
        raise ValueError("Unexpected tool image size")
    shape = [pixels.height, pixels.width, 3]
    yield "board", pixels.tobytes(), shape, [], prompt
    yield "white-image", b"\xff" * (pixels.width * pixels.height * 3), shape, [], prompt


def shared_prefix(left, right):
    for i, (a, b) in enumerate(zip(left, right, strict=True)):
        if a != b:
            return left[:i]
    raise ValueError("The two sides need different texts")


def design(split, *, archived=False):
    if split not in SIZES:
        raise ValueError("Unknown split")
    for family in FAMILIES:
        folder = ROOT / f"tasks-{family}" / split
        audit = ROOT / "reports/audit" / f"tasks-{family}-{split}.json"
        media = json.loads(audit.read_text())["clips"]
        archive = ROOT / "reports/runs" / f"qwen3vl-{family}-board-{split}.json"
        trials = {
            r["name"]: r["metadata"] for r in json.loads(archive.read_text())["run"]["trials"]
        }
        rows = read_index(folder)
        groups = defaultdict(dict)
        for row in rows:
            groups[row["pair"]][row["side"]] = row["text"]
        prefixes = {p: shared_prefix(t["A"], t["B"]) for p, t in groups.items()}
        for row in rows:
            name = row["name"]
            for condition, rgb, shape, indices, prompt in stimuli(
                folder, row, media[name], trials[name], archived=archived
            ):
                base = {
                    "family": family,
                    "name": name,
                    "condition": condition,
                    "video_sha256": row["sha256"],
                    "rgb_sha256": sha(rgb),
                    "shape": shape,
                    "indices": indices,
                    "prompt_sha256": sha(prompt.encode()),
                }
                yield dict(base, forced=""), rgb, prompt, row
                prefix = prefixes[row["pair"]]
                if prefix:
                    # A new invocation. Only this separate sensitivity probe gets a prefix.
                    yield dict(base, forced=prefix), rgb, prompt, row
