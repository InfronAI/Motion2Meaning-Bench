"""Model-free audit of every matched video/image call, including all greedy decisions."""
from m2m.provenance import receipt_digest


import json
import math
import re
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from experiments.core_probe import CHINESE, encode_answer
from experiments.video_inputs import (
    CAP,
    CONDITIONS,
    CONFIG,
    COUNT,
    FAMILIES,
    MODELS,
    PROTOCOL,
    SIZES,
    design,
    sha,
)
from m2m.catalog import ROOT
from m2m.grade import _unique
from m2m.scenes import WORD_BANK

PATH = ROOT / "reports/video"
SPEC = Path(__file__).with_name("video-axes.json")
AXES = json.loads(SPEC.read_text(), object_pairs_hook=_unique)
FROZEN = {
    PROTOCOL: "69bba0d701ea238c2782ddb288f3f08b1ec84882c6eebf519b564beff1c14cc1",
    CONFIG: "6e2d0e20a386bb9e9ef51536af08476b0113b43d756cf232122d5f28b1c3d9f6",
    SPEC: "042f6202714f329200f5abcefffa601821feea39108f6af2770f9a96468d3a37",
    SPEC.with_name(
        "video_inputs.py"
    ): "e8d6dc5e493f0de90d3ced05bfac5ee21f1860297405c117970e6d353f62f70d",
    SPEC.with_name(
        "video_mlx.py"
    ): "6ed649362d0d128dd72765931e49c1b1228adf12202591cde87c73f5906a725c",
}
USAGE = ("visual_tokens", "prompt_tokens", "completion_tokens")
HASHES = ("prompt_ids_sha256", "pixels_sha256")
OUTPUTS = {"raw", "generation_seconds", "logits", *USAGE, *HASHES}


def numeric(x):
    return type(x) in (int, float) and math.isfinite(x)


def trace(record):
    """Return the number of tied greedy choices. Verify STOP and forced-path handling."""
    family = record["family"]
    alphabet = WORD_BANK if family == "words" else CHINESE
    raw = record["raw"]
    if not isinstance(raw, str):
        raise TypeError("Missing transcript")
    obj = json.loads(raw, object_pairs_hook=_unique)
    word = obj.get("text") if isinstance(obj, dict) else None
    prefix = record["forced"]
    if (
        not isinstance(word, str)
        or not word.startswith(prefix)
        or raw != encode_answer(family, word, archived=True)
        or (prefix and family != "digits")
    ):
        raise ValueError("Invalid or inconsistent constrained answer")
    picks = [alphabet.index(c) for c in word[len(prefix) :]]
    # STOP competes against all ten digits after digit 1, 2 and 3.
    # After position 4 the closing token is the only legal next token.
    if family == "digits" and len(word) < 4:
        picks.append(len(alphabet))
    scores = record["logits"]
    if not picks or not isinstance(scores, list) or len(scores) != len(picks):
        raise ValueError("Missing or extra unconstrained decision")
    ties = 0
    for i, (pick, row) in enumerate(zip(picks, scores, strict=True), start=len(prefix)):
        if (
            not isinstance(row, list)
            or len(row) != len(alphabet) + int(i > 0)
            or not all(numeric(v) for v in row)
            or row[pick] != max(row)
        ):
            raise ValueError("Invalid greedy path or logits")
        ties += row.count(row[pick]) > 1
    # Exhaustively checked both pinned tokenizers, including the deterministic facts and EOS.
    expected = 13 if family == "words" else 10 + 2 * len(word)
    if record["completion_tokens"] != expected:
        raise ValueError("Unexpected generation length")
    return ties


def check(record, request, model):
    spec = MODELS[model]
    expected = dict(
        request,
        model=spec["model"],
        revision=spec["revision"],
        protocol_sha256=FROZEN[PROTOCOL],
        axis=AXES[model][request["family"]],
        runtime="mlx-vlm@0.8.5",
        sampled_frames=COUNT if len(request["shape"]) == 4 else 1,
    )
    if not isinstance(record, dict) or record.keys() != expected.keys() | OUTPUTS:
        raise ValueError("Unexpected matched-inference schema")
    # JSON comparison keeps booleans, floats and integers distinct at every depth.
    if json.dumps({k: record[k] for k in expected}, allow_nan=False) != json.dumps(expected):
        raise ValueError("Unexpected model, input, protocol, token axis or frame count")
    if (
        any(type(record[k]) is not int or record[k] <= 0 for k in USAGE)
        or record["completion_tokens"] > CAP
        or record["visual_tokens"] >= record["prompt_tokens"]
        or not numeric(record["generation_seconds"])
        or record["generation_seconds"] <= 0
        or any(
            not isinstance(record[k], str) or not re.fullmatch("[a-f0-9]{64}", record[k])
            for k in HASHES
        )
    ):
        raise ValueError("Invalid inference receipt")
    return trace(record)


def consistent(cache, model, record):
    # Prefix forcing happens after prompt and image processing. It must not change either.
    shape = tuple(record["shape"])
    evidence = {
        (model, "pixels", shape, record["rgb_sha256"]): record["pixels_sha256"],
        (model, "text", shape, record["prompt_sha256"]): (
            record["prompt_ids_sha256"],
            record["prompt_tokens"],
            record["visual_tokens"],
        ),
    }
    if any(cache.setdefault(k, v) != v for k, v in evidence.items()):
        raise ValueError("Inconsistent processor evidence for identical inputs")


def records(split, folder=PATH):
    """Order both streams by regenerated requests. A partial, reordered or stale log fails."""
    if any(receipt_digest(f) != expected for f, expected in FROZEN.items()):
        raise ValueError("Changed protocol or original inference implementation")
    with ExitStack() as stack:
        streams, cache = {}, {}
        for model in MODELS:
            for family in FAMILIES:
                path = folder / f"{model}-{split}-{family}.jsonl"
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"Missing regular inference log {path.name}")
                streams[model, family] = stack.enter_context(path.open(encoding="utf-8"))
        n = Counter()
        for request, _, _, case in design(split, archived=True):
            group = request["family"]
            n[bool(request["forced"])] += 1
            for model in MODELS:
                line = next(streams[model, group], None)
                if line is None:
                    raise ValueError(f"Missing {model} response for {case['name']}")
                data = json.loads(line, object_pairs_hook=_unique)
                ties = check(data, request, model)
                consistent(cache, model, data)
                yield model, case, data, ties
        if any(stream.read() for stream in streams.values()):
            raise ValueError("Unexpected extra inference output")
        if [n[k] for k in (False, True)] != [v * len(CONDITIONS) for v in SIZES[split]]:
            raise ValueError("Incomplete matched design")
