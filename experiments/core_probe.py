"""Offline diagnostic only. The MLX worker receives one unnamed input and its public prompt."""

import argparse
import hashlib
import itertools
import json
import random
import tempfile
import time
from functools import lru_cache, partial
from pathlib import Path

from PIL import Image

from experiments.serve_mlx import MODEL, REVISION, prepare, verify_weights
from m2m.catalog import ROOT, read_index
from m2m.prompts import board_prompt, model_prompt
from m2m.scenes import WORD_BANK
from m2m.storyboard import COLUMNS, COUNT, GUTTER, TILE

CHINESE = "零一二三四五六七八九"
ARABIC = "0123456789"
CONDITIONS = ("board-json", "board-text", "blank-json", "middle-json", "shuffle-json", "video-json")


def encode_answer(family, text):
    if family == "words":
        if text not in WORD_BANK:
            return ""
        facts = {"词义": text}
    elif family == "digits":
        if not 1 <= len(text) <= 4 or any(c not in CHINESE for c in text):
            return ""
        facts = {"号码": text.translate(str.maketrans(CHINESE, ARABIC))}
    else:
        raise ValueError(family)
    return json.dumps({"text": text, "facts": facts}, ensure_ascii=False, separators=(",", ":"))


def vocabulary(family):
    if family == "words":
        yield from WORD_BANK
    elif family == "digits":
        for size in range(1, 5):
            for seq in itertools.product(CHINESE, repeat=size):
                yield "".join(seq)
    else:
        raise ValueError(family)


@lru_cache(maxsize=2)
def grammar(tokenizer, family):
    # No test labels, per-item lengths, or split-specific alphabets.
    root = {}
    for text in vocabulary(family):
        node = root
        for token in tokenizer.encode(encode_answer(family, text), add_special_tokens=False):
            node = node.setdefault(token, {})
        node[tokenizer.eos_token_id] = {}
    return root


def constrain(tokenizer, family):
    import mlx.core as mx

    node = grammar(tokenizer, family)
    start = None

    def mask(tokens, logits):
        nonlocal start, node
        if start is None:
            start = tokens.size
        elif tokens.size > start and node:
            node = node[tokens[-1].item()]
        # MLX computes one speculative step after the terminal token.
        ids = mx.array(list(node) or [tokenizer.eos_token_id])
        output = mx.full(logits.shape, -float("inf"), dtype=logits.dtype)
        output[:, ids] = logits[:, ids]
        return output

    return mask


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def tile_order(condition):
    order = list(range(COUNT))
    if condition == "middle-json":
        return [COUNT // 2] * COUNT
    if condition == "shuffle-json":
        random.Random(20261218).shuffle(order)
        return order
    raise ValueError(condition)


def transform(source, condition, output):
    if condition == "blank-json":
        image = Image.new("RGB", (908, 684), "white")
    elif condition in ("middle-json", "shuffle-json"):
        with Image.open(source) as board:
            board = board.convert("RGB")
        w, h = TILE
        if board.size != ((w + GUTTER) * COLUMNS - GUTTER, (h + GUTTER) * COLUMNS - GUTTER):
            raise ValueError("Expected a 4x4 board")
        image = Image.new("RGB", board.size, "white")
        coords = [(i % COLUMNS * (w + GUTTER), i // COLUMNS * (h + GUTTER)) for i in range(COUNT)]
        for dest, i in zip(coords, tile_order(condition), strict=True):
            x, y = coords[i]
            image.paste(board.crop((x, y, x + w, y + h)), dest)
    else:
        raise ValueError(condition)
    image.save(output, format="PNG", compress_level=0)


def requests(split, tmp):
    for family in ("words", "digits"):
        suite = ROOT / f"tasks-{family}" / split
        archive = ROOT / "reports/runs" / f"qwen3vl-{family}-board-{split}.json"
        trials = {
            t["name"]: t["metadata"] for t in json.loads(archive.read_text())["run"]["trials"]
        }
        for case in read_index(suite):
            name = case["name"]
            directory = suite / name
            base = model_prompt((directory / "instruction.md").read_text())
            board = board_prompt(base)
            digest = trials[name]["media_sha256"]
            image = ROOT / "reports/inputs" / (digest + ".png")
            video = directory / "environment/input.mp4"
            if (
                sha(image.read_bytes()) != digest
                or sha(video.read_bytes()) != case["sha256"]
                or sha(board.encode()) != trials[name]["prompt_sha256"]
            ):
                raise ValueError(f"Source mismatch for {name}")
            for condition in CONDITIONS:
                prompt = board
                path = tmp / "input.png"
                if condition == "video-json":
                    path = tmp / "input.mp4"
                    path.write_bytes(video.read_bytes())
                    prompt = base
                elif condition.startswith("board-"):
                    path.write_bytes(image.read_bytes())
                    if condition == "board-text":
                        ending = (
                            "只输出词表中的一个字。"
                            if family == "words"
                            else "只输出连续中文数字。"
                        )
                        prompt = board.split("text 填" if family == "words" else "text 逐位")[0]
                        prompt += ending + "不要解释，不要标点，不要其他字符。"
                elif case["mode"] == "write" and condition != "blank-json":
                    continue  # Reconstructed traces have no temporal tiles.
                else:
                    transform(image, condition, path)
                yield (
                    {
                        "name": name,
                        "condition": condition,
                        "family": family,
                        "media_sha256": sha(path.read_bytes()),
                        "prompt_sha256": sha(prompt.encode()),
                    },
                    path,
                    prompt,
                )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split", choices=("dev", "test"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--weights", type=Path, default=ROOT / "build/weights")
    args = cli.parse_args()
    if args.output.exists():
        cli.error("Use a fresh output file")
    verify_weights(args.weights)
    infer = prepare(args.weights.resolve(), fps=8, max_frames=32)
    with tempfile.TemporaryDirectory() as tmp, args.output.open("x", encoding="utf-8") as stream:
        for n, (entry, path, prompt) in enumerate(requests(args.split, Path(tmp)), 1):
            constraint = None
            if entry["condition"].endswith("-json"):
                constraint = partial(constrain, family=entry["family"])
            start = time.monotonic()
            response = infer(path, prompt, constraint=constraint)
            entry.update(
                model=MODEL,
                revision=REVISION,
                inference=response["m2m"],
                usage=response["usage"],
                seconds=round(time.monotonic() - start, 3),
                raw=response["choices"][0]["message"]["content"],
            )
            print(json.dumps(entry, ensure_ascii=False), file=stream, flush=True)
            print(n, entry["name"], entry["condition"], entry["seconds"], flush=True)


if __name__ == "__main__":
    main()
