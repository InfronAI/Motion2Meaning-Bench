"""Closed-vocabulary motion baselines. This module also runs alone in /app.

The test container receives a linear decision matrix and the label vocabulary.
It has no access to training frames, source names, indices or reference answers.
"""

import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image

VERSION = "1"
LEVELS = {"pooled": (1,), "temporal": (1, 2, 4)}
GRIDS = (6, 12)
SIZE = 48
PENALTY = 0.25
SCALE = 100_000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(source):
    """Decode all frames in order. Exclude audio, timestamps and container metadata."""
    raw = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(source),
            "-map",
            "0:V:0",
            "-an",
            "-sn",
            "-vf",
            f"scale={SIZE}:{SIZE}:flags=area+bitexact,format=rgb24",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            "901",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    size = SIZE * SIZE * 3
    count, tail = divmod(len(raw), size)
    if tail or not 4 <= count <= 900:
        raise ValueError("Expected 4–900 complete video frames")
    channels = []
    for pos in range(0, len(raw), size):
        image = Image.frombytes("RGB", (SIZE, SIZE), raw[pos : pos + size])
        # A chroma channel separates hand motion from a neutral or green background.
        chroma = image.convert("L", (3.0, -1.5, -1.5, 0.0))
        channels.append(
            tuple(
                layer.resize((n, n), Image.Resampling.BILINEAR).tobytes()
                for layer in (chroma, image.convert("L"))
                for n in GRIDS
            )
        )
    return channels


def normalized(values):
    norm = math.sqrt(math.sumprod(values, values)) or 1
    return [v / norm for v in values]


def features(frames, variant):
    """Spatial motion energy, optionally augmented with signed temporal contrasts.

    Each block has unit length when nonzero. Integer accumulations make the
    pooled representation invariant to arbitrary reordering of the frames.
    """
    n = len(frames)
    if n < max(LEVELS[variant]):
        raise ValueError("Insufficient frames for the temporal pyramid")
    vector = []
    for channel in zip(*frames, strict=True):
        series = list(zip(*channel, strict=True))
        totals = list(map(sum, series))
        for bins in LEVELS[variant]:
            if bins == 1:
                block = [
                    math.sqrt(n * math.sumprod(f, f) - total * total)
                    for f, total in zip(series, totals, strict=True)
                ]
            else:
                block = []
                for j in range(bins):
                    start, stop = j * n // bins, (j + 1) * n // bins
                    block.extend(
                        sum(f[start:stop]) / (stop - start) - total / n
                        for f, total in zip(series, totals, strict=True)
                    )
            vector.extend(normalized(block))
    return normalized(vector)


def solve(gram, targets):
    """Solve (XXᵀ + λI)A = Y with partial pivoting for the small development set."""
    n = len(gram)
    a = [[*row, *labels] for row, labels in zip(gram, targets, strict=True)]
    for i in range(n):
        a[i][i] += PENALTY
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(a[k][i]))
        a[i], a[pivot] = a[pivot], a[i]
        scale = a[i][i]
        a[i] = [x / scale for x in a[i]]
        for k in range(n):
            if k == i:
                continue
            factor = a[k][i]
            a[k] = [x - factor * y for x, y in zip(a[k], a[i], strict=True)]
    return [row[n:] for row in a]


def fit(samples, labels, variant, source):
    """Fit all classes jointly. Publish W = XᵀA only, quantized to integers."""
    if not samples or len(samples) != len(labels):
        raise ValueError("Expected a non-empty training set with a label per clip")
    classes = sorted({json.dumps(d, ensure_ascii=False, sort_keys=True) for d in labels})
    vocabulary = [json.loads(s) for s in classes]
    x = [features(seq, variant) for seq in samples]
    y = [[int(label == value) for value in vocabulary] for label in labels]
    gram = [[math.sumprod(a, b) for b in x] for a in x]
    alpha = solve(gram, y)
    columns = list(zip(*x, strict=True))
    weights = [
        [round(math.sumprod(c, v) * SCALE) for c in columns] for v in zip(*alpha, strict=True)
    ]
    return {
        "version": VERSION,
        "algorithm_sha256": sha(Path(__file__)),
        "development_cohort": source,
        "training_clips": len(x),
        "variant": variant,
        "penalty": PENALTY,
        "classes": vocabulary,
        "weights": weights,
    }


def classify(model, frames):
    if model.get("version") != VERSION or model.get("algorithm_sha256") != sha(Path(__file__)):
        raise ValueError("Weights and feature extractor do not match")
    vector = features(frames, model["variant"])
    scores = [math.sumprod(w, vector) / SCALE for w in model["weights"]]
    if len(scores) != len(model["classes"]) or len(scores) < 2:
        raise ValueError("Expected one weight vector per class")
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    top, second = order[:2]
    label = model["classes"][top]
    text = "".join(label[k] for k in ("词义", "动作", "方向") if k in label)
    return {"text": text, "facts": label}, {
        "training_clips": model["training_clips"],
        "classes": len(scores),
        "frames": len(frames),
        "features": len(vector),
        "bins": LEVELS[model["variant"]][-1],
        "margin": round(scores[top] - scores[second], 6),
    }


def predict(video, weights):
    model = json.loads(weights.read_bytes())
    answer, stats = classify(model, decode(video))
    metadata = {
        "media_sha256": sha(video),
        "inference": {"revision": sha(weights), "runtime": "motion-ridge-" + VERSION},
        "classifier": stats,
    }
    return json.dumps(answer, ensure_ascii=False, separators=(",", ":")), metadata


if __name__ == "__main__":
    video, weights, out = map(Path, sys.argv[1:])
    answer, info = predict(video, weights)
    out.write_text(answer, encoding="utf-8")
    print(json.dumps(info))
