"""Pixel-only tool for the synthetic stylus experiments. Runs inside Harbor."""

import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 640, 360
DARK = [255 if y < 94 else 0 for y in range(256)]


def contact(frame):
    # The barrel is the only dark object. The lower end of its outline locates
    # the collar even when the decorative band at the other end is cropped.
    luma = Image.frombytes("L", (W, H), frame[: W * H])
    bbox = luma.point(DARK).getbbox()
    if not bbox:
        return None
    x, y = bbox[0] + 7, bbox[3] - 7
    cr = frame[W * H * 5 // 4 :]
    # Cr is higher on the orange contact indicator than on the grey lift one.
    on = []
    for j in range(max(0, y // 2 - 4), min(H // 2, y // 2 + 5)):
        for i in range(max(0, x // 2 - 4), min(W // 2, x // 2 + 5)):
            if cr[j * (W // 2) + i] >= 143:
                on.append((2 * i + 1, 2 * j + 1))
    if len(on) < 8:
        return None
    return tuple(sum(coord) / len(on) for coord in zip(*on))


def detect(video):
    command = [
        "ffmpeg",
        "-nostdin",
        "-threads",
        "1",
        "-v",
        "error",
        "-xerror",
        "-i",
        str(video),
        "-map",
        "0:v:0",
        "-vf",
        f"scale={W}:{H}",
        "-pix_fmt",
        "yuv420p",
        "-f",
        "rawvideo",
        "-",
    ]
    size = W * H * 3 // 2
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        while raw := decoder.stdout.read(size):
            if len(raw) != size:
                raise ValueError("Truncated frame")
            yield contact(raw)
        if decoder.wait():
            raise RuntimeError("FFmpeg failed to decode the video")


def draw_trace(points, dest):
    scale, radius = 3, 5
    mask = Image.new("L", (W * scale, H * scale), 0)
    draw = ImageDraw.Draw(mask)
    previous = None
    strokes = contacts = frames = 0
    for point in points:
        frames += 1
        if point is None:
            previous = None
            continue
        contacts += 1
        x, y = (round(v * scale) for v in point)
        if previous is None or math.dist((x, y), previous) > 24 * scale:
            strokes += 1
        else:
            draw.line((previous, (x, y)), fill=255, width=2 * radius)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
        previous = (x, y)
    if not frames:
        raise ValueError("Empty video")
    content = mask.crop(mask.getbbox()) if contacts else Image.new("L", (320, 160), 0)
    output = Image.new("L", (content.width + 96, content.height + 96), 255)
    output.paste(12, (48, 48, content.width + 48, content.height + 48), mask=content)
    output.thumbnail((1560, 900), Image.Resampling.LANCZOS)
    output.convert("RGB").save(dest)
    return {"frames": frames, "contact_frames": contacts, "strokes": strokes}


if __name__ == "__main__":
    print(json.dumps(draw_trace(detect(Path(sys.argv[1])), Path(sys.argv[2]))))
