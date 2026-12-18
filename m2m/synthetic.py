"""Deterministic motion-only stylus stimuli for engineering tests, not human video."""

import hashlib
import itertools
import json
import math
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter

from .catalog import ROOT

SIZE = (640, 360)
FPS = 30


def motion(text, *, medians=None):
    """Traverse stroke medians by arc length. Lift and ease between strokes."""
    strokes = medians
    if strokes is None:
        strokes = json.loads((ROOT / "data/strokes/medians.json").read_text())["medians"]
    last = None
    for index, char in enumerate(text):
        if char not in strokes:
            raise ValueError(f"No synthetic stroke data for {char!r}")
        # Fixed field of view. Wrap long phrases onto successive baselines.
        x0, y0 = 28 + 72 * (index % 8), 73 + 94 * (index // 8)
        if y0 + 72 >= SIZE[1]:
            raise ValueError("Synthetic writer supports up to 24 characters")
        for j, stroke in enumerate(strokes[char]):
            points = [(x0 + x * 0.066, y0 + (900 - y) * 0.066) for x, y in stroke]
            first = points[0]
            if last is None:
                yield from [(first, 4)] * 8
            else:
                frames = (5 if j else 9) + int(math.dist(first, last) / 24)
                for k in range(1, frames):
                    t = k / frames
                    u = t * t * (3 - 2 * t)
                    point = tuple(a + (b - a) * u for a, b in zip(last, first))
                    yield point, round(4 * math.sin(math.pi * t))
            yield first, 0
            for a, b in itertools.pairwise(points):
                frames = max(1, round(math.dist(a, b) / 5))
                for k in range(1, frames + 1):
                    yield tuple(x + (y - x) * k / frames for x, y in zip(a, b)), 0
            last = points[-1]
    yield from [(last, 4)] * 8


@lru_cache(maxsize=10)
def stylus(lift, *, marker=True):
    # Oblique barrel with an opaque collar, specular edge and height-dependent shadow.
    scale = 3
    size = (120 * scale, 120 * scale)
    layer = Image.new("RGBA", size)

    def draw_line(image, start, end, width, color, dx=0, dy=0):
        def point(t):
            return ((22 + dx + t * 0.72) * scale, (87 + dy - t * 0.65) * scale)

        pen = ImageDraw.Draw(image)
        pen.line([point(start), point(end)], fill=color, width=width * scale)
        for t in (start, end):
            x, y = point(t)
            r = width * scale / 2
            pen.ellipse((x - r, y - r, x + r, y + r), fill=color)

    draw_line(layer, 0, 88, 16, (20, 34, 47, 75), 4 + lift, 5 + lift)
    layer = layer.filter(ImageFilter.GaussianBlur((2 + lift * 0.7) * scale))
    draw_line(layer, 0, 88, 15, "#152F42")
    draw_line(layer, 1, 88, 11, "#285675", -1, -1)
    draw_line(layer, 8, 85, 2, "#81BBD2", -3, -3)
    draw_line(layer, 83, 86, 15, "#E7A851")
    draw_line(layer, 87, 90, 14, "#143246")
    draw_line(layer, 2, 17, 17, "#142936")
    draw_line(layer, 2, 14, 12, "#344855", -2, -2)
    draw_line(layer, 0, 0, 12, "#ECA54A" if (marker and lift == 0) else "#CCD4D0")
    return layer.resize((120, 120), Image.Resampling.LANCZOS)


def matched_lengths(items):
    """Round the longer member up to a second, with the same budget for both sides."""
    lengths = {}
    for item in items:
        frames = sum(1 for _ in motion(item["text"]))
        pair = item["pair"]
        lengths[pair] = max(lengths.get(pair, 0), math.ceil(frames / FPS) * FPS)
    return lengths


def controlled_motion(text, pair, frames):
    """Share a small affine change across a pair. Stretch time, never trim a stroke."""
    path = list(motion(text))
    if frames < len(path):
        raise ValueError("Cannot shorten a trajectory without dropping source frames")
    seed = hashlib.sha256(("m2m-matched-v1-" + pair).encode()).digest()
    dx, dy = seed[0] % 17 - 8, seed[1] % 23 - 11
    scale = 0.88 + seed[2] / 255 * 0.11
    slant = (seed[3] / 255 - 0.5) * 0.14
    drift = (seed[4] / 255 - 0.5) * 0.06
    for i in range(frames):
        pos = i * (len(path) - 1) / (frames - 1)
        j = int(pos)
        a, lift = path[j]
        b, next_lift = path[min(j + 1, len(path) - 1)]
        # A contact endpoint stays on its stroke at a lift transition.
        if lift == next_lift:
            x, y = (v + (w - v) * (pos - j) for v, w in zip(a, b))
        else:
            (x, y), lift = path[round(pos)]
        x, y = (
            320 + (x - 320) * scale + slant * (y - 180) + dx,
            180 + (y - 180) * scale + drift * (x - 320) + dy,
        )
        if not (9 < x < SIZE[0] - 9 and 10 < y < SIZE[1] - 9):
            raise ValueError(f"Stylus outside view for {pair}")
        yield (x, y), lift


def render(text, dest, *, trajectory=None, marker=True):
    background = Image.new("RGB", SIZE, "#EAE9E3")
    draw = ImageDraw.Draw(background)
    draw.rounded_rectangle((12, 10, 627, 349), 10, fill="#FAF9F4", outline="#D7D8D3")
    for x in range(28, 624, 18):
        for y in range(26, 342, 18):
            draw.ellipse((x, y, x + 1, y + 1), fill="#DBE2E0")
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "640x360",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-map_metadata",
        "-1",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "veryfast",
        "-threads",
        "1",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        str(dest),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for (x, y), lift in motion(text) if trajectory is None else trajectory:
            frame = background.copy()
            sprite = stylus(lift, marker=marker)
            frame.paste(sprite, (round(x) - 22, round(y) - 87 - lift), sprite)
            encoder.stdin.write(frame.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("Synthetic video encoding failed")
