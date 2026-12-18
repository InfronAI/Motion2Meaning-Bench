"""Two independent MLX image-model runs on frozen board and blank controls."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import tempfile
import time
from pathlib import Path

from experiments.core_probe import constrain, requests
from m2m.catalog import ROOT

WEIGHTS = json.loads(Path(__file__).with_name("panel_weights.json").read_text())
CONDITIONS = ("board-json", "blank-json")


def verify(model, download=False):
    config = WEIGHTS[model]
    folder = ROOT / "build" / config["model"].split("/")[-1]
    if download:
        from huggingface_hub import snapshot_download

        snapshot_download(
            config["model"],
            revision=config["revision"],
            local_dir=folder,
            allow_patterns=list(config["files"]),
        )
    for filename, expected in config["files"].items():
        with (folder / filename).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Changed model asset: {filename}")
    if {p.name for p in folder.iterdir() if p.is_file()} != set(config["files"]):
        raise ValueError("Unexpected files in model directory")
    return folder


def prepare(folder):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import mlx.core as mx
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template
    from mlx_vlm.utils import prepare_inputs, should_add_special_tokens

    model, processor = load(str(folder), trust_remote_code=False)
    mx.set_cache_limit(128 * 1024 * 1024)
    token_id = model.config.image_token_id

    def infer(path, text, family):
        prompt = apply_chat_template(processor, model.config, text, num_images=1)
        inputs = prepare_inputs(
            processor,
            prompts=prompt,
            images=[str(path)],
            image_token_index=token_id,
            add_special_tokens=should_add_special_tokens(model.config.model_type, processor),
        )
        visual = int((inputs["input_ids"] == token_id).sum().item())
        if not visual or inputs.get("pixel_values") is None:
            raise ValueError("Missing image tokens or pixels")
        inputs["mask"] = inputs.pop("attention_mask", None)
        mx.random.seed(0)
        generation = generate(
            model,
            processor,
            prompt,
            **inputs,
            temperature=0.0,
            max_tokens=256,
            verbose=False,
            logits_processors=[constrain(processor.tokenizer, family)],
        )
        return {
            "raw": generation.text,
            "usage": {
                "prompt_tokens": generation.prompt_tokens,
                "completion_tokens": generation.generation_tokens,
            },
            "inference": {
                "visual_tokens": visual,
                "max_tokens": 256,
                "sampled_frames": 1,
                "runtime": "mlx-vlm@" + importlib.metadata.version("mlx-vlm"),
            },
        }

    return infer


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=WEIGHTS)
    cli.add_argument("split", choices=("dev", "test"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--download", action="store_true")
    args = cli.parse_args()
    config = WEIGHTS[args.model]
    folder = verify(args.model, args.download)
    infer = prepare(folder)
    with tempfile.TemporaryDirectory() as tmp, args.output.open("x", encoding="utf-8") as stream:
        for request, path, prompt in requests(args.split, Path(tmp)):
            if request["condition"] not in CONDITIONS:
                continue
            start = time.monotonic()
            result = infer(path, prompt, request["family"])
            result["inference"]["revision"] = config["revision"]
            result.update(
                request,
                seconds=round(time.monotonic() - start, 3),
                model=config["model"],
                revision=config["revision"],
            )
            print(json.dumps(result, ensure_ascii=False), file=stream, flush=True)
            print(request["name"], request["condition"], result["seconds"], flush=True)


if __name__ == "__main__":
    main()
