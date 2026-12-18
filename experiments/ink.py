"""Stroke-based controls. No task metadata, transcript lists or timing in either decoder."""

import json
import math
from collections import defaultdict
from itertools import groupby, pairwise
from statistics import mean

from m2m.catalog import ROOT
from m2m.motion import normalized

SAMPLES = 8


def bridge(points):
    """Renderer-specific post-hoc fix. Synthetic lifts last several frames."""
    output = list(points)
    missing = []
    for i in range(1, len(points) - 1):
        a, b = points[i - 1], points[i + 1]
        if points[i] is None and a is not None and b is not None and math.dist(a, b) <= 16:
            output[i] = tuple((x + y) / 2 for x, y in zip(a, b, strict=True))
            missing.append(i)
    return output, missing


def resample(points):
    """Follow a stroke in space. Stationary repetitions do not increase its length."""
    if not points:
        raise ValueError("Empty stroke")
    length = [0.0]
    for a, b in pairwise(points):
        length.append(length[-1] + math.dist(a, b))
    if length[-1] == 0:
        return [points[0]] * SAMPLES
    output = []
    edge = 1
    for j in range(SAMPLES):
        target = j * length[-1] / (SAMPLES - 1)
        while edge < len(points) - 1 and length[edge] < target:
            edge += 1
        delta = length[edge] - length[edge - 1]
        t = (target - length[edge - 1]) / delta if delta else 0
        a, b = points[edge - 1], points[edge]
        output.append(tuple(v + (w - v) * t for v, w in zip(a, b, strict=True)))
    return output


def strokes(points):
    return [
        resample(list(group))
        for contact, group in groupby(points, key=lambda p: p is not None)
        if contact
    ]


def centered(lines):
    """Return a flat vector with the same centroid in both coordinate systems."""
    points = [p for line in lines for p in line]
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    return [v for x, y in points for v in (x - cx, y - cy)]


def templates(training):
    library = defaultdict(list)
    for label, points in training:
        lines = strokes(points)
        if not lines:
            raise ValueError("Missing pen measurements in training")
        library[label].append((len(lines), normalized(centered(lines))))
    return dict(library)


def recognize(library, lines, *, counts_only=False):
    """Only training trajectories. No reliance on a specific dictionary or glyph scale."""
    if not lines:
        return None
    sample = normalized(centered(lines))
    scores = {}
    for label, examples in library.items():
        matches = [vector for count, vector in examples if count == len(lines)]
        if matches:
            scores[label] = (
                0 if counts_only else round(mean(math.sumprod(sample, v) for v in matches), 8)
            )
    if not scores:
        return None
    best = max(scores.values())
    tied = [k for k, score in scores.items() if score == best]
    return tied[0] if len(tied) == 1 else None


def dictionary():
    """Full public glyph inventory. Use only medians, in the renderer's coordinate units."""
    data = json.loads((ROOT / "data/strokes/medians.json").read_text())["medians"]
    bank = defaultdict(list)
    for char, paths in data.items():
        lines = [resample([(x * 0.066, -y * 0.066) for x, y in stroke]) for stroke in paths]
        vector = centered(lines)
        bank[len(lines)].append((char, vector, math.sumprod(vector, vector)))
    return dict(bank)


def transcribe(bank, lines):
    """Best segmentation into characters. A tie between complete sequences abstains."""
    # An entry stores cost and the unique best prefix, or None for an ambiguous prefix.
    best = [(0.0, "")]
    for end in range(1, len(lines) + 1):
        cost, text = math.inf, None
        for width, templates in bank.items():
            start = end - width
            if start < 0 or best[start][0] >= cost:
                continue
            sample = centered(lines[start:end])
            ss = math.sumprod(sample, sample)
            base, prefix = best[start]
            for char, ref, rr in templates:
                cross = math.sumprod(sample, ref)
                scale = min(1.20, max(0.75, cross / rr)) if rr else 1
                error = max(0.0, ss + scale * scale * rr - 2 * scale * cross)
                # Equal stroke weights. Each proposed boundary costs 9 pixel².
                candidate = round(base + error / SAMPLES + 9, 6)
                if candidate < cost:
                    cost, text = candidate, (None if prefix is None else prefix + char)
                elif candidate == cost:
                    text = None
        best.append((cost, text))
    return best[-1][1] or None


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from m2m import kinematics, trace

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--unmarked", action="store_true", help="Use shadow contact detection")
    parser.add_argument("--bridge", action="store_true", help="Interpolate isolated dropouts")
    args = parser.parse_args()
    tracker = kinematics.detect if args.unmarked else trace.detect
    points = [[round(v * 10) / 10 for v in p] if p else None for p in tracker(args.video)]
    repaired = []
    if args.bridge:
        points, repaired = bridge(points)
    print(
        json.dumps(
            {"text": transcribe(dictionary(), strokes(points)), "bridged": repaired},
            ensure_ascii=False,
        )
    )
