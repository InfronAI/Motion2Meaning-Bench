"""Small, label-free visual measurements and supervised templates for the transfer study."""

import math
import subprocess
from decimal import Context, Decimal
from itertools import combinations
from statistics import mean

from PIL import Image, ImageChops, ImageFilter

from m2m import motion
from m2m.kinematics import detect
from m2m.scenes import WORD_BANK


def lip_frames(path):
    """Decode a fixed, participant-specific crop. No audio, timings or annotations."""
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-threads",
            "1",
            "-i",
            str(path),
            "-map",
            "0:V:0",
            "-an",
            "-sn",
            "-vf",
            "scale=120:80:flags=area+bitexact,format=rgb24",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            "301",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ]
    )
    size = 120 * 80 * 3
    n, tail = divmod(len(data), size)
    if tail or not 4 <= n <= 300:
        raise ValueError("Unexpected lip video frame count")
    return [
        Image.frombytes("RGB", (120, 80), data[i : i + size]) for i in range(0, len(data), size)
    ]


def chroma(image):
    return image.convert("L", (1.75, -3, 1.25, 48))


def mouth_center(frames):
    """Find a moving, reddish horizontal region with a weak central prior."""
    dark = light = frames[0].convert("L")
    for image in frames[1:]:
        luminance = image.convert("L")
        light = ImageChops.lighter(light, luminance)
        dark = ImageChops.darker(dark, luminance)
    span = ImageChops.subtract(light, dark)
    support = ImageChops.add(chroma(frames[0]), span, scale=1.5).filter(
        ImageFilter.BoxBlur((13, 6))
    )
    pixels = support.load()
    _, cx, cy = max(
        (pixels[x, y] * (1 - ((x - 60) / 70) ** 2 - ((y - 46) / 100) ** 2), x, y)
        for x in range(28, 93)
        for y in range(18, 72)
    )
    return cx, cy


def mouth_series(frames):
    x, y = mouth_center(frames)
    sequence = []
    for frame in frames:
        crop = frame.crop((x - 30, y - 17, x + 30, y + 17))
        sequence.append(
            tuple(
                layer.resize(size, Image.Resampling.BILINEAR).tobytes()
                for layer in (crop.convert("L"), chroma(crop))
                for size in ((5, 3), (10, 6))
            )
        )
    return sequence


def trim(sequence):
    """Remove quiet boundaries using departures from the first luminance frame."""
    distances = [math.dist(row[1], sequence[0][1]) for row in sequence]
    threshold = 0.3 * max(distances)
    active = [i for i, d in enumerate(distances) if d >= threshold]
    if active[-1] - active[0] < 5:
        return sequence
    return sequence[max(0, active[0] - 2) : active[-1] + 3]


def lip_template(sequence, channels=(0, 2), *, center="mean"):
    """Center spatial cells in time and normalize each channel's energy."""
    n = 16
    result = [[] for _ in range(n)]
    for key in channels:
        values = [x[key] for x in sequence]
        ref = (
            [sum(c) / len(c) for c in zip(*values, strict=True)] if center == "mean" else values[0]
        )
        selected = [values[round(i * (len(values) - 1) / (n - 1))] for i in range(n)]
        normalized = motion.normalized(
            [x - y for row in selected for x, y in zip(row, ref, strict=True)]
        )
        for j, dest in enumerate(result):
            dest.extend(normalized[j * len(ref) : (j + 1) * len(ref)])
    return [(v, math.sumprod(v, v)) for v in result]


def distance(a, b, band=4):
    """Squared Euclidean frame costs, with a bounded dynamic time warping path."""
    if not a or len(a) != len(b) or band < 0:
        raise ValueError("Incompatible sequences or DTW band")
    n = len(a)
    row = [0] + [math.inf] * n
    for i, (x, xx) in enumerate(a, 1):
        prev, row = row, [math.inf] * (n + 1)
        for j in range(max(1, i - band), min(n, i + band) + 1):
            y, yy = b[j - 1]
            cost = xx + yy - 2 * math.sumprod(x, y)
            row[j] = min(prev[j - 1], prev[j], row[j - 1]) + max(0, cost)
    return row[-1]


def _similarity(d, scale):
    # The platform libm exp differs in its last bit on macOS and Linux.
    # Use a fixed precision for this one operation before solving the system.
    return float(Context(prec=48).exp(Decimal.from_float(-d / scale)))


def fit_distances(matrix, labels):
    """Regularized linear system on exponential similarities. No PSD assumption."""
    scale = mean(matrix[i][j] for i, j in combinations(range(len(labels)), 2))
    if scale <= 0 or set(labels) != set(WORD_BANK):
        raise ValueError("Expected distinct training examples of every word")
    gram = [[_similarity(v, scale) for v in row] for row in matrix]
    targets = [[int(label == word) for word in WORD_BANK] for label in labels]
    return scale, motion.solve(gram, targets)


def distance_scores(weights, distances):
    scale, alpha = weights
    row = [_similarity(d, scale) for d in distances]
    return [round(math.sumprod(row, col), 8) for col in zip(*alpha, strict=True)]


def fit_lips(templates, labels):
    matrix = [[distance(a, b) for b in templates] for a in templates]
    return templates, fit_distances(matrix, labels)


def lip_scores(model, sequence):
    templates, weights = model
    template = lip_template(trim(sequence))
    return distance_scores(weights, [distance(template, ref) for ref in templates])


def pen_template(points):
    """Compare centered tip paths and contact schedules on a shared frame budget."""
    down = [p for p in points if p is not None]
    if not down:
        raise ValueError("No stylus measurements")
    cx, cy = map(mean, zip(*down, strict=True))
    shape = motion.normalized(
        [v for p in points for v in ((p[0] - cx, p[1] - cy) if p else (0, 0))]
    )
    schedule = motion.normalized([int(p is not None) for p in points])
    return shape + [v * 0.5 for v in schedule]


def fit_pen(paths, labels):
    if set(labels) != set(WORD_BANK):
        raise ValueError("Incomplete set of reference paths")
    model = {word: [] for word in WORD_BANK}
    for path, label in zip(paths, labels, strict=True):
        model[label].append(pen_template(list(detect(path))))
    return model


def pen_scores(model, points):
    vector = pen_template(points)
    return [round(mean(math.sumprod(vector, r) for r in model[word]), 8) for word in WORD_BANK]
