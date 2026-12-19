"""Shift only the horizontal position of an unchanged, verified, fixed-size tool image."""
from m2m.provenance import receipt_digest


import argparse
import json
from pathlib import Path

from PIL import Image

from experiments import canvas, video_mlx
from experiments.video_inputs import MODELS, PROTOCOL, sha
from experiments.video_receipts import FROZEN

PLAN = Path(__file__).with_name("placement-protocol.md")
PLAN_SHA = "d3f8be6948812ab25fee208672064a898680cf89cc0953fd8473cf9bb1943a61"
OFFSETS = (0, -1, 1, -16, 16)


def shift(pixels, x):
    image = Image.frombytes("RGB", canvas.SIZE, pixels)
    out = Image.new("RGB", canvas.SIZE, canvas.WHITE)
    out.paste(image, (x, 0))
    restored = Image.new("RGB", canvas.SIZE, canvas.WHITE)
    restored.paste(out, (-x, 0))
    if restored.tobytes() != pixels:
        raise ValueError("Shift would lose content")
    return out.tobytes()


def design(split, *, archived=False):
    if receipt_digest(PLAN) != PLAN_SHA:
        raise ValueError("Changed placement plan")
    code = receipt_digest(Path(__file__)) if archived else sha(Path(__file__).read_bytes())
    for req, rgb, prompt, row, _ in canvas.design(split, archived=archived):
        if req["condition"] != "padded":
            continue
        for x in OFFSETS:
            translated = shift(rgb, x)
            yield (
                dict(
                    req,
                    condition="translated",
                    rgb_sha256=sha(translated),
                    offset_x=x,
                    placement_plan_sha256=PLAN_SHA,
                    placement_implementation_sha256=code,
                ),
                translated,
                prompt,
                row,
            )


def run(model, folder, *, download=False):
    spec = MODELS[model]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{model}.jsonl"
    if path.exists() or path.is_symlink():
        raise FileExistsError("Expected a fresh location for this system")
    infer = video_mlx.prepare(video_mlx.weights(model, download))
    with path.open("x", encoding="utf-8") as stream:
        for split in canvas.SIZES:
            for n, (req, rgb, prompt, _) in enumerate(design(split), 1):
                log = dict(
                    req,
                    **infer(rgb, req["shape"], prompt, "digits", ""),
                    model=spec["model"],
                    revision=spec["revision"],
                    protocol_sha256=FROZEN[PROTOCOL],
                )
                print(json.dumps(log, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
                if n % 10 == 0:
                    print(model, split, n, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    run(args.model, args.folder, download=args.download)
