"""Isolated, repository-local MLX runner. Never expose paired alternatives to recognition."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import time
from pathlib import Path

from experiments.core_probe import CHINESE, encode_answer, vocabulary
from experiments.video_inputs import CAP, COUNT, FPS, MODELS, PROTOCOL, design, sha
from m2m.catalog import ROOT
from m2m.scenes import WORD_BANK


def weights(model, download):
    spec = MODELS[model]
    folder = ROOT / "build" / ("weights" if model == "qwen" else spec["model"].split("/")[-1])
    if download:
        from huggingface_hub import snapshot_download

        snapshot_download(
            spec["model"],
            revision=spec["revision"],
            local_dir=folder,
            allow_patterns=list(spec["files"]),
        )
    if {p.name for p in folder.iterdir() if p.is_file()} != spec["files"].keys():
        raise ValueError("Model folder does not match the frozen file list")
    for f, expected in spec["files"].items():
        with (folder / f).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Model file mismatch: {f}")
    return folder


def token_tree(tokenizer, family):
    alphabet = WORD_BANK if family == "words" else CHINESE

    def encode(text):
        return tokenizer.encode(text, add_special_tokens=False)

    head = '{"text":"'
    start = encode(head)
    chars = {c: encode(c) for c in alphabet}
    if not all(len(t) == 1 for t in chars.values()):
        raise ValueError("Each word or digit must occupy one token")
    ids = [t[0] for t in chars.values()]
    if len(set(ids)) != len(ids):
        raise ValueError("Character tokens collide")
    root = {}
    closers = set()
    for word in vocabulary(family):
        answer = encode_answer(family, word)
        tail = encode(answer[len(head) + len(word) :])
        closers.add(tail[0])
        tokens = start + [chars[c][0] for c in word] + tail
        if tokenizer.decode(tokens) != answer or len(tokens) + 1 > CAP:
            raise ValueError("The complete candidate must round-trip exactly")
        node = root
        for t in tokens:
            node = node.setdefault(t, {})
        node[tokenizer.eos_token_id] = {}
    if len(closers) != 1 or set(ids) & closers:
        raise ValueError("Expected one separate closing token")
    return root, ids + [closers.pop()]


def mask_processor(tree, alphabet, prefix, trace):
    import mlx.core as mx

    node, axis = tree
    forced = [axis[alphabet.index(c)] for c in prefix]
    start = None

    def restrict(tokens, logits):
        nonlocal start, node
        if start is None:
            start = tokens.size
        elif tokens.size > start and node:
            node = node[tokens[-1].item()]
        allowed = list(node)
        if len(node) > 1:
            if forced:
                candidate = forced.pop(0)
                if candidate not in node:
                    raise ValueError("Invalid prefix")
                allowed = [candidate]
            else:
                order = axis if len(node) == len(axis) else axis[:-1]
                if set(order) != node.keys():
                    raise ValueError("A digit or stop option is missing")
                trace.append(logits[0, mx.array(order)].astype(mx.float32).tolist())
        if not allowed:  # Extra speculative step after EOS.
            return logits
        ids = mx.array(allowed)
        out = mx.full(logits.shape, -float("inf"), dtype=logits.dtype)
        out[:, ids] = logits[:, ids]
        return out

    return restrict


def prepare(folder):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import mlx.core as mx
    import numpy as np
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template
    from mlx_vlm.utils import prepare_inputs, should_add_special_tokens
    from PIL import Image

    runtime = "mlx-vlm@" + importlib.metadata.version("mlx-vlm")
    if runtime != "mlx-vlm@0.8.5":
        raise ValueError("Use the recorded MLX environment")
    model, processor = load(str(folder.resolve()), trust_remote_code=False)
    mx.set_cache_limit(128 * 1024 * 1024)
    trees = {f: token_tree(processor.tokenizer, f) for f in ("words", "digits")}

    def infer(rgb, shape, instruction, family, prefix):
        video = len(shape) == 4
        raw = np.frombuffer(rgb, dtype=np.uint8).reshape(shape)
        if video:
            media = {"videos": [np.ascontiguousarray(raw.transpose(0, 3, 1, 2))], "fps": float(FPS)}
            template = {"video": ["input.mp4"]}
        else:
            media = {"images": [Image.fromarray(raw)]}
            template = {"num_images": 1}
        prompt = apply_chat_template(processor, model.config, instruction, **template)
        inputs = prepare_inputs(
            processor,
            prompts=prompt,
            image_token_index=model.config.image_token_id,
            add_special_tokens=should_add_special_tokens(model.config.model_type, processor),
            **media,
        )
        token = processor.video_token_id if video else model.config.image_token_id
        visual = int((inputs["input_ids"] == token).sum().item())
        tensor = inputs["pixel_values_videos" if video else "pixel_values"]
        frames = 1
        if video:
            if "video_grid_thw" in inputs:
                frames = (
                    inputs["video_grid_thw"].tolist()[0][0]
                    * processor.video_processor.temporal_patch_size
                )
            else:
                frames = inputs["num_frames_per_video"][0]
                if tensor.shape[1] != COUNT:
                    raise ValueError("Unexpected video tensor")
        if visual <= 0 or (video and frames != COUNT) or (not tensor.size):
            raise ValueError("Processor changed the frame budget or missed the image")
        inputs["mask"] = inputs.pop("attention_mask", None)
        mx.random.seed(0)
        trace = []
        tree = trees[family]
        mask = mask_processor(tree, WORD_BANK if family == "words" else CHINESE, prefix, trace)
        start = time.monotonic()
        result = generate(
            model,
            processor,
            prompt,
            **inputs,
            temperature=0.0,
            max_tokens=CAP,
            verbose=False,
            logits_processors=[mask],
        )
        elapsed = round(time.monotonic() - start, 4)
        word = json.loads(result.text)["text"]
        if result.text != encode_answer(family, word) or not word.startswith(prefix) or not trace:
            raise ValueError("Decoder produced an inconsistent receipt")
        return {
            "runtime": runtime,
            "sampled_frames": frames,
            "visual_tokens": visual,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.generation_tokens,
            "prompt_ids_sha256": sha(np.asarray(inputs["input_ids"].astype(mx.int32)).tobytes()),
            "pixels_sha256": sha(np.asarray(tensor.astype(mx.float32)).tobytes()),
            "raw": result.text,
            "axis": tree[1],
            "logits": trace,
            "generation_seconds": elapsed,
        }

    return infer


def run(model, split, part, output, download=False):
    spec = MODELS[model]
    path = output / f"{model}-{split}-{part}.jsonl"
    if path.exists():
        raise FileExistsError("A run is already present; keep its original file")
    protocol = sha(PROTOCOL.read_bytes())
    infer = prepare(weights(model, download))
    output.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as log:
        n = 0
        for request, rgb, prompt, _ in design(split):
            # Only the matched subset receives the (explicitly recorded) shared prefix.
            if request["family"] != part:
                continue
            result = infer(rgb, request["shape"], prompt, part, request["forced"])
            record = dict(
                request,
                **result,
                model=spec["model"],
                revision=spec["revision"],
                protocol_sha256=protocol,
            )
            print(json.dumps(record, ensure_ascii=False, allow_nan=False), file=log, flush=True)
            n += 1
            if n == 1 or n % 10 == 0:
                print(
                    model,
                    split,
                    part,
                    n,
                    request["condition"],
                    result["generation_seconds"],
                    flush=True,
                )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=MODELS)
    cli.add_argument("split", choices=("dev", "test"))
    cli.add_argument("family", choices=("words", "digits"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--download", action="store_true")
    args = cli.parse_args()
    run(args.model, args.split, args.family, args.output, args.download)


if __name__ == "__main__":
    main()
