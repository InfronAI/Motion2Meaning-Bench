"""Verified equal-frame experiment for the local viewer. No private or adhoc material."""

import hashlib
import io
import json
from functools import lru_cache
from itertools import product

from .catalog import ROOT, read_index
from .dashboard import verified_image
from .grade import _unique
from .lab import _stamp, published
from .report import digest_of
from .provenance import receipt_digest

# Full regeneration by scripts/verify_video.py checks the same records independently.
# The interactive viewer accepts only these published files, never a new model run.
PUBLISHED = "cb5428c0fc13f2b4dd042c0f79fd43a7cacdfa22b57221c0e0769c951066df83"


def _files():
    from experiments import (
        canvas,
        canvas_analysis,
        initial,
        placement,
        placement_analysis,
        video_analysis,
        video_checks,
    )
    from experiments import video_inputs as inputs
    from experiments.video_receipts import FROZEN, PATH

    return (
        *FROZEN,
        initial.PLAN,
        video_checks.PLAN,
        video_analysis.REPORT,
        canvas.PLAN,
        canvas_analysis.REPORT,
        *(canvas_analysis.PATH / f"{m}.jsonl" for m in inputs.MODELS),
        placement.PLAN,
        placement_analysis.REPORT,
        *(placement_analysis.PATH / f"{m}.jsonl" for m in inputs.MODELS),
        *(
            PATH / f"{m}-{s}-{f}.jsonl"
            for m, s, f in product(inputs.MODELS, inputs.SIZES, inputs.FAMILIES)
        ),
        *(
            p
            for s, f in product(inputs.SIZES, inputs.FAMILIES)
            for p in (
                ROOT / f"tasks-{f}" / s / "index.jsonl",
                ROOT / "reports/audit" / f"tasks-{f}-{s}.json",
                ROOT / "reports/runs" / f"qwen3vl-{f}-board-{s}.json",
            )
        ),
    )


def available(library):
    return published(library, ("words-v1", "digits-v1")) and all(
        p.is_file() and p.resolve() == p for p in _files()
    )


def _details(split, stream, probes):
    from experiments.core_probe import CHINESE
    from experiments.video_inputs import FAMILIES
    from m2m.scenes import WORD_BANK

    boards = {}
    lengths = {}
    for f in FAMILIES:
        path = ROOT / "reports/runs" / f"qwen3vl-{f}-board-{split}.json"
        for trial in json.loads(path.read_text())["run"]["trials"]:
            boards[trial["name"]] = trial["metadata"]["media_sha256"]
        for name, meta in json.loads(
            (ROOT / "reports/audit" / f"tasks-{f}-{split}.json").read_text()
        )["clips"].items():
            lengths[name] = meta["frames"]
    clips = {}
    for model, row, log, ties in stream:
        name = row["name"]
        if name not in clips:
            sha = boards[name]
            if verified_image(sha) is None or row["split"] != split:
                raise ValueError("Mismatched matched-study metadata")
            clips[name] = dict(
                {k: row[k] for k in ("mode", "text", "pair", "side", "name", "sha256")},
                frames=lengths[name],
                image=sha,
                family=log["family"],
                calls={},
            )
        group = clips[name]["calls"].setdefault(log["condition"], {})
        calls = group.setdefault(model, {})
        calls["probe" if log["forced"] else "free"] = dict(
            {
                k: log[k]
                for k in (
                    "forced",
                    "logits",
                    "raw",
                    "visual_tokens",
                    "prompt_tokens",
                    "completion_tokens",
                    "prompt_sha256",
                    "rgb_sha256",
                    "pixels_sha256",
                    "indices",
                    "shape",
                )
            },
            ties=ties,
        )
    return {
        "clips": clips,
        "probes": probes,
        "alphabet": {"digits": list(CHINESE), "words": list(WORD_BANK)},
    }


def _fingerprint(paths):
    return digest_of(
        {p.relative_to(ROOT).as_posix(): receipt_digest(p) for p in paths}
    )


def _archived(split):
    """Read just the published calls. RGB is rebuilt and verified when the clip is opened."""
    from experiments.video_inputs import FAMILIES, MODELS
    from experiments.video_receipts import PATH, trace

    for family in FAMILIES:
        cases = {r["name"]: r for r in read_index(ROOT / f"tasks-{family}" / split)}
        streams = [(PATH / f"{m}-{split}-{family}.jsonl").read_bytes().splitlines() for m in MODELS]
        for lines in zip(*streams, strict=True):
            for model, line in zip(MODELS, lines, strict=True):
                log = json.loads(line, object_pairs_hook=_unique)
                yield model, cases[log["name"]], log, trace(log)


@lru_cache(maxsize=1)
def _load(stamp):
    from experiments import canvas_analysis, placement_analysis
    from experiments.video_analysis import REPORT, analyze
    from experiments.video_inputs import SIZES

    paths = _files()
    if _fingerprint(paths) != PUBLISHED:
        raise ValueError("Changed matched study. Rebuild and verify before display.")
    report = json.loads(REPORT.read_bytes(), object_pairs_hook=_unique)
    details = {}
    for split in SIZES:
        stream = list(_archived(split))
        summary, _, probes = analyze(stream)
        if digest_of(summary) != digest_of(report[split]):
            raise ValueError("Different matched inference results")
        details[split] = _details(split, stream, probes)
    canvas = json.loads(canvas_analysis.REPORT.read_bytes(), object_pairs_hook=_unique)
    placement = json.loads(placement_analysis.REPORT.read_bytes(), object_pairs_hook=_unique)
    if stamp != _stamp(paths):
        raise ValueError("Published files changed during loading")
    return {
        "report": report,
        "details": details,
        "canvas": canvas,
        "placement": placement,
    }


def load(library):
    if not available(library):
        raise KeyError("Both public word and number splits are required")
    return _load(_stamp(_files()))


def preview(library, name):
    """Derive a thumbnail atlas from the exact RGB frames, never by seeking in a browser."""
    suite = library.tasks[name]
    clip = load(library)["details"][suite.info["split"]]["clips"][name]
    call = clip["calls"]["ordered"]["qwen"]["free"]
    path = suite.video(name)
    if path.resolve() != path or hashlib.sha256(path.read_bytes()).hexdigest() != clip["sha256"]:
        raise ValueError("Changed matched input")
    return _atlas(path, clip["frames"], tuple(call["shape"]), call["rgb_sha256"])


@lru_cache(maxsize=12)
def _atlas(path, n, shape, expected):
    from PIL import Image

    from experiments.video_inputs import frames

    count, h, w, c = shape
    items = frames(path, {"frames": n, "width": w, "height": h})
    if (
        (count, c) != (16, 3)
        or len(items) != count
        or hashlib.sha256(b"".join(items)).hexdigest() != expected
    ):
        raise ValueError("Matched frame mismatch")
    width = min(240, w)
    height = round(h * width / w)
    sheet = Image.new("RGB", (4 * width, 4 * height))
    for i, blob in enumerate(items):
        im = Image.frombytes("RGB", (w, h), blob)
        sheet.paste(
            im.resize((width, height), Image.Resampling.LANCZOS),
            ((i % 4) * width, (i // 4) * height),
        )
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG", compress_level=3)
    return buffer.getvalue()
