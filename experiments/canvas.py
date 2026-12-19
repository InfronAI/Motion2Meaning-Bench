"""Fixed-canvas digit controls. This runner sends pixels and the original prompt only."""
from m2m.provenance import receipt_digest, archived_prompt


import argparse
import json
from pathlib import Path

from PIL import Image, ImageChops

from experiments import video_mlx
from experiments.video_inputs import MODELS, PROTOCOL, sha
from experiments.video_receipts import FROZEN
from m2m.catalog import ROOT, read_index
from m2m.prompts import board_prompt, model_prompt

PLAN = Path(__file__).with_name("canvas-protocol.md")
PLAN_SHA = "5fbd3730f11909f11737be867f1873d5a4d668990f394e17df028e8ca23b8956"
SIZES = {"dev": 8, "test": 24}
CONDITIONS = ("replay", "padded", "envelope", "blank")
SIZE = (1408, 448)
INK = (12, 12, 12)
WHITE = (255, 255, 255)


def variants(image):
    """No text labels or true digit count enter the control construction."""
    w, h = image.size
    if image.mode != "RGB" or w > SIZE[0] or h > SIZE[1]:
        raise ValueError("Expected a complete RGB trace fitting the canvas")
    tones = image.getcolors(2)
    if not tones or {rgb for _, rgb in tones} != {INK, WHITE}:
        raise ValueError("Unexpected trace palette")
    x, y = (SIZE[0] - w) // 2, (SIZE[1] - h) // 2
    blank = Image.new("RGB", SIZE, WHITE)
    padded = blank.copy()
    padded.paste(image, (x, y))
    box = ImageChops.difference(padded, blank).getbbox()
    envelope = blank.copy()
    envelope.paste(INK, box)
    return (image, padded, envelope, blank), box


def design(split, *, archived=False):
    if receipt_digest(PLAN) != PLAN_SHA or any(
        receipt_digest(f) != expected for f, expected in FROZEN.items()
    ):
        raise ValueError("Changed matched-video implementation or canvas plan")
    implementation = receipt_digest(Path(__file__)) if archived else sha(Path(__file__).read_bytes())
    folder = ROOT / "tasks-digits" / split
    logs = ROOT / "reports/runs" / f"qwen3vl-digits-board-{split}.json"
    trials = {t["name"]: t["metadata"] for t in json.loads(logs.read_text())["run"]["trials"]}
    rows = [r for r in read_index(folder) if r["mode"] == "write"]
    if len(rows) != SIZES[split]:
        raise ValueError("Wrong number of synthetic handwritten numbers")
    for row in rows:
        name = row["name"]
        info = trials[name]
        prompt = board_prompt(model_prompt((folder / name / "instruction.md").read_text()))
        original = archived_prompt(name, "board")
        if archived:
            prompt = original
        digest = info["media_sha256"]
        path = ROOT / "reports/inputs" / (digest + ".png")
        if (
            path.resolve() != path
            or sha(path.read_bytes()) != digest
            or sha(original.encode()) != info["prompt_sha256"]
            or sha((folder / name / "environment/input.mp4").read_bytes()) != row["sha256"]
        ):
            raise ValueError("Unexpected baseline image, prompt or video")
        with Image.open(path) as original:
            images, box = variants(original.convert("RGB"))
        for cond, image in zip(CONDITIONS, images, strict=True):
            rgb = image.tobytes()
            request = {
                "family": "digits",
                "name": name,
                "condition": cond,
                "video_sha256": row["sha256"],
                "rgb_sha256": sha(rgb),
                "shape": [image.height, image.width, 3],
                "indices": [],
                "prompt_sha256": sha(prompt.encode()),
                "forced": "",
                "canvas_plan_sha256": PLAN_SHA,
                "canvas_implementation_sha256": implementation,
                "source_png_sha256": digest,
            }
            yield request, rgb, prompt, row, box


def run(model, output, *, download=False):
    spec = MODELS[model]
    output.mkdir(parents=True, exist_ok=True)
    path = output / f"{model}.jsonl"
    if path.exists() or path.is_symlink():
        raise FileExistsError("Use an empty destination for this system")
    infer = video_mlx.prepare(video_mlx.weights(model, download))
    with path.open("x", encoding="utf-8") as stream:
        for split in SIZES:
            for n, (req, rgb, prompt, _, _) in enumerate(design(split), 1):
                result = infer(rgb, req["shape"], prompt, "digits", "")
                log = dict(
                    req,
                    **result,
                    model=spec["model"],
                    revision=spec["revision"],
                    protocol_sha256=FROZEN[PROTOCOL],
                )
                print(json.dumps(log, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
                if n % 8 == 0:
                    print(model, split, n, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    run(args.model, args.folder, download=args.download)
