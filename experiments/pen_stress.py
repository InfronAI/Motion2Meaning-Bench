"""Test shadow tracking on the equal-duration, unmarked synthetic writing set."""

import argparse
import hashlib
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path

import PIL
from PIL import Image

from m2m.catalog import messages, read_index
from m2m.kinematics import H, W, contact, frames
from m2m.synthetic import controlled_motion, matched_lengths

DIM = [round(x * 0.65) for x in range(256)]
FADE = [round(x * 0.60 + 80) for x in range(256)]
FLAT = [x if x <= 150 else 245 for x in range(256)]
CONDITIONS = ("clean", "mirror", "dim", "fade", "mirror_fade", "small", "flatten")


def variations(raw):
    """Fixed, post-decode pixel interventions. The detector never sees their names."""
    img = Image.frombytes("L", (W, H), raw)
    flip = Image.Transpose.FLIP_LEFT_RIGHT
    yield "clean", raw
    yield "mirror", img.transpose(flip).tobytes()
    yield "dim", img.point(DIM).tobytes()
    faded = img.point(FADE)
    yield "fade", faded.tobytes()
    yield "mirror_fade", faded.transpose(flip).tobytes()
    small = img.resize((W // 4, H // 4), Image.Resampling.BILINEAR)
    yield "small", small.resize((W, H), Image.Resampling.BILINEAR).tobytes()
    # Negative control. This also removes other bright detail, e.g. paper dots.
    yield "flatten", img.point(FLAT).tobytes()


@dataclass
class Counts:
    false_contact: int = 0
    missed_contact: int = 0
    within_2px: int = 0
    distance: float = 0

    def add(self, truth, prediction):
        if truth is None:
            self.false_contact += prediction is not None
        elif prediction is None:
            self.missed_contact += 1
        else:
            error = math.dist(truth, prediction)
            self.within_2px += error <= 2
            self.distance += error

    def result(self, down):
        paired = down - self.missed_contact
        return {
            "false_contact": self.false_contact,
            "missed_contact": self.missed_contact,
            "within_2px": self.within_2px,
            "mean_error_px_on_hits": round(self.distance / paired, 4) if paired else None,
        }


def measure(folder, *, stride=1):
    rows = read_index(folder)
    split = rows[0]["split"]
    expected = [m for m in messages() if m["split"] == split]
    if rows[0].get("profile") != "kinematic-matched-v1" or sorted(
        (r["text"], r["pair"], r["side"]) for r in rows
    ) != sorted((r["text"], r["pair"], r["side"]) for r in expected):
        raise ValueError("Expected the complete equal-duration unmarked writing split")
    lengths = matched_lengths(rows)
    counts = {c: {k: Counts() for k in ("fixed", "adaptive")} for c in CONDITIONS}
    total = down = 0
    for row in rows:
        video = folder / row["name"] / "environment/input.mp4"
        with video.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                raise ValueError(f"Changed video for {row['name']}")
        path = controlled_motion(row["text"], row["pair"], lengths[row["pair"]])
        for i, (raw, (point, lift)) in enumerate(zip(frames(video), path, strict=True)):
            if i % stride:
                continue
            total += 1
            down += lift == 0
            for label, pixels in variations(raw):
                x, y = point
                if label.startswith("mirror"):
                    x = W - 1 - x
                truth = None if lift else (x, y)
                for method, tally in counts[label].items():
                    tally.add(truth, contact(pixels, adaptive=method == "adaptive"))
    return {
        "split": split,
        "index_sha256": hashlib.sha256((folder / "index.jsonl").read_bytes()).hexdigest(),
        "clips": len(rows),
        "stride": stride,
        "frames": total,
        "true_contact": down,
        "conditions": {
            key: {k: v.result(down) for k, v in methods.items()} for key, methods in counts.items()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path, help="Output of m2m synth --controlled --kinematic")
    parser.add_argument("--split", choices=("dev", "test"), action="append")
    args = parser.parse_args()
    info = {
        "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[0],
        "pillow": PIL.__version__,
        "splits": {s: measure(args.suite / s) for s in args.split or ("dev", "test")},
    }
    print(json.dumps(info, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
