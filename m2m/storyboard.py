"""Portable in-sandbox temporal contact sheet. Requires only FFmpeg and Pillow."""

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

TILE = (224, 168)
COLUMNS = 4
COUNT = COLUMNS * COLUMNS
GUTTER = 4


def frame_indices(n):
    """Use the midpoint of each of 16 equal bins, including repeated short frames."""
    if n <= 0:
        raise ValueError("Expected at least one video frame")
    return [(2 * i + 1) * n // (2 * COUNT) for i in range(COUNT)]


def storyboard(source, output):
    w, h = TILE
    canvas = Image.new(
        "RGB", (COLUMNS * (w + GUTTER) - GUTTER, COLUMNS * (h + GUTTER) - GUTTER), "white"
    )
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-threads",
            "1",
            "-i",
            str(source),
            "-an",
            "-sn",
            "-map",
            "0:V:0",
            "-vf",
            (
                f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=white,format=rgb24"
            ),
            "-fps_mode",
            "passthrough",
            "-threads",
            "1",
            "-frames:v",
            "901",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    size = w * h * 3
    frames, tail = divmod(len(raw), size)
    if tail or frames > 900:
        raise ValueError("Expected a complete short video with at most 900 frames")
    for i, k in enumerate(frame_indices(frames)):
        tile = Image.frombytes("RGB", TILE, raw[k * size : (k + 1) * size])
        canvas.paste(tile, ((i % COLUMNS) * (w + GUTTER), (i // COLUMNS) * (h + GUTTER)))
    # One shared palette keeps colors consistent throughout the clip.
    canvas.quantize(colors=256, dither=Image.Dither.NONE).save(output, format="PNG")
    return {"frames": frames, "tiles": COUNT, "columns": COLUMNS}


if __name__ == "__main__":
    print(json.dumps(storyboard(Path(sys.argv[1]), Path(sys.argv[2]))))
