"""Marker-free physical shadow-parallax stylus tracker. Runs standalone inside Harbor."""

import argparse
import json
import math
import subprocess
from itertools import accumulate
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 640, 360
DARK = [255 if y < 94 else 0 for y in range(256)]
# Below this far-minus-near shadow luminance difference, the pen barrel rests on
# the paper plane (lift == 0). Lifted frames shift and blur the shadow downward-right.
SHADOW_GAP_MAX = 25.0


def contact(frame, *, adaptive=False):
    """Estimate pen-down contact from rigid barrel outline and cast-shadow parallax.

    Unlike trace.py, this uses only grayscale luminance (no Cr orange marker).
    """
    luma = Image.frombytes("L", (W, H), frame)
    if adaptive:
        # A dark barrel covers a small but stable number of pixels. Estimate
        # its intensity and the paper level by ranks, ignoring isolated noise.
        levels = list(accumulate(luma.histogram()))
        barrel = next(i for i, n in enumerate(levels) if n >= 256)
        paper = next(i for i, n in enumerate(levels) if n >= W * H * 0.9)
        if paper - barrel < 40:
            return None
        # Nominal development-frame levels are 43 (barrel) and 249 (paper).
        luma = luma.point(lambda v: (v - barrel) * (206 / (paper - barrel)) + 43)
    mask = luma.point(DARK)
    bbox = mask.getbbox()
    if not bbox:
        return None
    if adaptive:
        x0, y0, x1, y1 = bbox
        height = y1 - y0
        if not (56 <= x1 - x0 <= 86 and 60 <= height <= 78):
            return None
        top = mask.crop((x0, y0, x1, y0 + height // 3)).getbbox()
        bottom = mask.crop((x0, y1 - height // 3, x1, y1)).getbbox()
        mirrored = top[0] < bottom[0]
        if mirrored:
            luma = luma.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            bbox = (W - x1, y0, W - x0, y1)
        frame = luma.tobytes()
    tx, ty = bbox[0] + 7, bbox[3] - 7
    near = []
    far = []
    for t in range(6, 46, 3):
        sx0 = round(tx + 4 + t * 0.72 + 6)
        sy0 = round(ty + 5 - t * 0.65 + 6)
        sx4 = round(tx + 8 + t * 0.72 + 8)
        sy4 = round(ty + 9 - t * 0.65 + 8)
        if 14 < sx0 < W - 14 and 12 < sy0 < H - 12 and 14 < sx4 < W - 14 and 12 < sy4 < H - 12:
            near.append(frame[sy0 * W + sx0])
            far.append(frame[sy4 * W + sx4])
    if len(near) < 4:
        return None
    gap = (sum(far) - sum(near)) / len(near)
    if gap >= SHADOW_GAP_MAX or (adaptive and gap < 5):
        return None
    if adaptive:
        # Blurring erodes the dark mask near the bright tip. Compensate
        # along the barrel direction for the loss relative to its 73 px span.
        loss = max(0, 73 - height)
        x = tx - loss * 0.72 / 0.65
        y = ty - 1 + loss
        return (W - 1 - x if mirrored else x, float(y))
    return (float(bbox[0] + 7), float(bbox[3] - 8))


def frames(video):
    """Decode grayscale frames only; chrominance channels are discarded."""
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
        "gray",
        "-f",
        "rawvideo",
        "-",
    ]
    size = W * H
    with subprocess.Popen(command, stdout=subprocess.PIPE) as decoder:
        while raw := decoder.stdout.read(size):
            if len(raw) != size:
                raise ValueError("Truncated grayscale frame")
            yield raw
        if decoder.wait():
            raise RuntimeError("FFmpeg failed to decode the video")


def detect(video, *, adaptive=False):
    for raw in frames(video):
        yield contact(raw, adaptive=adaptive)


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--adaptive", action="store_true", help="Experimental grayscale calibration"
    )
    args = parser.parse_args()
    print(json.dumps(draw_trace(detect(args.video, adaptive=args.adaptive), args.output)))
