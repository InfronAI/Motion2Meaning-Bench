"""Optional local inference service for the three Qwen3-VL configurations.

This supports only a single stateless user message and inline MP4 or PNG data.
Run with the separate MLX environment, never inside a task container.
"""

import argparse
import base64
import hashlib
import importlib.metadata
import json
import os
import tempfile
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MODEL = "mlx-community/Qwen3-VL-2B-Instruct-4bit"
REVISION = "9c4f5209e57b31f4b9dfba735de3fb983739c9cc"
MIME = {"video_url": ("video/mp4", ".mp4"), "image_url": ("image/png", ".png")}


def model_files():
    manifest = Path(__file__).with_name("weights.sha256").read_text().splitlines()
    return {name: sha for sha, name in (line.split() for line in manifest)}


def verify_weights(folder):
    """Check preprocessing configs and tokenizer assets as well as the tensor file."""
    for name, digest in model_files().items():
        with (folder / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Wrong {name}. Download {MODEL} revision {REVISION}.")


def decode_request(data):
    if not isinstance(data, dict) or data.get("response_format") is not None:
        raise ValueError("Local single-turn servers do not implement response_format")
    if data["model"] != MODEL or data.get("n", 1) != 1 or data.get("temperature", 0) != 0:
        raise ValueError("Expected the configured model, one sample, temperature zero")
    (message,) = data["messages"]
    if message["role"] != "user":
        raise ValueError("One user message required")
    media, prompt = message["content"]
    kind = media["type"]
    mime, extension = MIME[kind]
    prefix, encoded = media[kind]["url"].split(",", 1)
    if prefix != f"data:{mime};base64" or prompt["type"] != "text":
        raise ValueError("Only inline media and text are accepted")
    return extension, base64.b64decode(encoded, validate=True), prompt["text"]


def prepare(weights, fps=2, max_frames=32):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import mlx.core as mx
    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template
    from mlx_vlm.utils import prepare_inputs, should_add_special_tokens

    model, processor = load(str(weights), trust_remote_code=False)
    mx.set_cache_limit(256 * 1024 * 1024)

    def infer(path, text, *, constraint=None):
        video = path.suffix == ".mp4"
        source = [str(path)]
        template = {"video": source} if video else {"num_images": 1}
        prompt = apply_chat_template(processor, model.config, text, **template)
        # Use the model's own video processor. Verify that it consumed visual tokens.
        inputs = prepare_inputs(
            processor,
            prompts=prompt,
            images=None if video else source,
            videos=source if video else None,
            image_token_index=model.config.image_token_id,
            add_special_tokens=should_add_special_tokens(model.config.model_type, processor),
            **({"fps": float(fps), "max_frames": max_frames} if video else {}),
        )
        grid = inputs["video_grid_thw" if video else "image_grid_thw"].tolist()[0]
        token_id = processor.video_token_id if video else processor.image_token_id
        visual_tokens = int((inputs["input_ids"] == token_id).sum().item())
        if (
            not visual_tokens
            or inputs.get("pixel_values_videos" if video else "pixel_values") is None
        ):
            raise RuntimeError("Model did not receive the media")
        if video and not 1 <= grid[0] * processor.video_processor.temporal_patch_size <= max_frames:
            raise ValueError("Video processor exceeded the requested temporal budget")
        inputs["mask"] = inputs.pop("attention_mask", None)
        mx.random.seed(0)
        result = generate(
            model,
            processor,
            prompt,
            **inputs,
            temperature=0.0,
            max_tokens=256,
            verbose=False,
            **({"logits_processors": [constraint(processor.tokenizer)]} if constraint else {}),
        )
        return {
            "model": MODEL,
            "choices": [{"message": {"role": "assistant", "content": result.text}}],
            "usage": {
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.generation_tokens,
            },
            "m2m": {
                "revision": REVISION,
                "runtime": "mlx-vlm@" + importlib.metadata.version("mlx-vlm"),
                "visual_tokens": visual_tokens,
                "sampled_frames": grid[0] * processor.video_processor.temporal_patch_size
                if video
                else 1,
                "max_tokens": 256,
                **({"requested_fps": fps, "max_frames": max_frames} if video else {}),
            },
        }

    return infer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_error(404)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 128 * 1024 * 1024:
            return self.send_error(413)
        try:
            suffix, blob, prompt = decode_request(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.send_error(400)
        start = time.monotonic()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / ("input" + suffix)
                file.write_bytes(blob)
                result = self.server.infer(file, prompt)
        except (RuntimeError, ValueError, TypeError, OSError, KeyError, IndexError):
            traceback.print_exc()
            return self.send_error(500)
        body = json.dumps(result, ensure_ascii=False).encode()
        print(f"{suffix} {result['m2m']} {time.monotonic() - start:.2f}s", flush=True)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("weights", type=Path)
    parser.add_argument("--port", type=int, default=18721)
    parser.add_argument("--fps", type=int, default=2, help="Requested video sampling frequency")
    parser.add_argument("--max-frames", type=int, default=32)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Fetch the pinned Hugging Face revision before starting",
    )
    parser.add_argument("--check", action="store_true", help="Verify the 14 model assets and exit")
    args = parser.parse_args()
    if args.fps < 1 or args.max_frames < 4 or args.max_frames % 2:
        parser.error("Use positive FPS and an even frame limit of at least 4")
    if args.download:
        from huggingface_hub import snapshot_download

        snapshot_download(
            MODEL, revision=REVISION, local_dir=args.weights, allow_patterns=list(model_files())
        )
    verify_weights(args.weights)
    if args.check:
        print(f"Verified {MODEL}@{REVISION} ({len(model_files())} files)")
        return
    infer = prepare(args.weights.resolve(), args.fps, args.max_frames)
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.infer = infer
        print(f"Ready on 127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
