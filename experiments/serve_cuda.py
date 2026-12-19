"""Cross-platform Linux/CUDA/CPU inference server for HuggingFace Video-VLMs.

Implements the same stateless single-turn /v1/chat/completions contract and
m2m visual-token verification metadata as serve_mlx.py, using PyTorch and
Transformers (for example Qwen/Qwen3-VL-2B-Instruct or Qwen/Qwen2.5-VL-7B-Instruct).
"""

import argparse
import base64
import importlib.metadata
import json
import os
import tempfile
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

MIME = {"video_url": ("video/mp4", ".mp4"), "image_url": ("image/png", ".png")}


def decode_request(data, expected_model):
    if not isinstance(data, dict) or data.get("response_format") is not None:
        raise ValueError("Local single-turn servers do not implement response_format")
    if (
        data.get("model") != expected_model
        or data.get("n", 1) != 1
        or data.get("temperature", 0) != 0
    ):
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


def video_options(processor, path, fps, limit, backend="processor"):
    vp = getattr(processor, "video_processor", None)
    if vp is None or not hasattr(vp, "max_frames"):
        raise ValueError("A video processor supporting max_frames is required")
    # Some processors use the instance limit instead of the sample_frames keyword.
    vp.max_frames = limit
    if backend == "processor":
        return {"videos": [str(path)], "fps": float(fps), "do_sample_frames": True}
    if backend != "pyav":
        raise ValueError("Unknown decoder")
    from transformers.video_utils import load_video

    def sample(metadata, **kwargs):
        return vp.sample_frames(metadata=metadata, fps=float(fps))

    # Decode only selected frames into RGB. Preserve the source timestamps for
    # the video token template, and never sample a second time.
    frames, metadata = load_video(str(path), backend="pyav", sample_indices_fn=sample)
    if len(frames) != len(metadata.frames_indices) or not 1 <= len(frames) <= limit:
        raise ValueError("Decoder did not return all requested frames within budget")
    return {"videos": [frames], "video_metadata": [metadata], "do_sample_frames": False}


def observed_frames(inputs, processor, limit):
    if "video_grid_thw" not in inputs:
        raise ValueError("Cannot verify temporal sampling without video_grid_thw")
    patch = processor.video_processor.temporal_patch_size
    frames = int(inputs["video_grid_thw"][0][0].item()) * int(patch)
    if not 1 <= frames <= limit:
        raise ValueError(f"Unexpected sampled frame count {frames} for limit {limit}")
    return frames


def preprocess(processor, path, text, fps, max_frames, backend, config=None):
    video = path.suffix.lower() == ".mp4"
    content = [
        (
            {"type": "video", "video": str(path), "fps": float(fps), "max_frames": max_frames}
            if video
            else {"type": "image", "image": str(path)}
        ),
        {"type": "text", "text": text},
    ]
    messages = [{"role": "user", "content": content}]
    rendered = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    kwargs = {"text": [rendered], "return_tensors": "pt", "padding": True}
    if video:
        kwargs.update(video_options(processor, path, fps, max_frames, backend))
    else:
        from PIL import Image

        with Image.open(path) as img:
            kwargs["images"] = [img.convert("RGB")]
    inputs = processor(**kwargs)
    token_id = getattr(processor, "video_token_id" if video else "image_token_id", None) or getattr(
        config, "video_token_id" if video else "image_token_id", None
    )
    pixels = inputs.get("pixel_values_videos" if video else "pixel_values")
    if token_id is None or pixels is None or not pixels.numel():
        raise RuntimeError("Visual input missing pixels or token ID")
    visual_tokens = int((inputs["input_ids"] == token_id).sum().item())
    if visual_tokens <= 0:
        raise RuntimeError("Model did not consume visual tokens")
    sampled_frames = observed_frames(inputs, processor, max_frames) if video else 1
    return inputs, visual_tokens, sampled_frames


def prepare(
    model_id,
    revision,
    device="cuda",
    dtype_name="bfloat16",
    fps=8,
    max_frames=32,
    max_tokens=256,
    backend="processor",
):
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor

    dtype = getattr(torch, dtype_name)
    processor = AutoProcessor.from_pretrained(model_id, revision=revision, trust_remote_code=False)
    model = AutoModelForImageTextToText.from_pretrained(
        model_id,
        revision=revision,
        dtype=dtype,
        device_map=device,
        trust_remote_code=False,
    )
    model.eval()
    decoder = f"pyav@{importlib.metadata.version('av')}" if backend == "pyav" else backend
    resolved_rev = getattr(model.config, "_commit_hash", None) or revision or "local"

    def infer(path, text):
        video = path.suffix == ".mp4"
        inputs, visual_tokens, sampled_frames = preprocess(
            processor, path, text, fps, max_frames, backend, model.config
        )
        inputs = inputs.to(model.device)
        torch.manual_seed(0)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(0)
        with torch.inference_mode():
            out_ids = model.generate(**inputs, do_sample=False, max_new_tokens=max_tokens)
        prompt_len = int(inputs["input_ids"].shape[1])
        gen_ids = out_ids[:, prompt_len:]
        answer = processor.batch_decode(gen_ids, skip_special_tokens=True)[0]
        return {
            "model": model_id,
            "choices": [{"message": {"role": "assistant", "content": answer}}],
            "usage": {
                "prompt_tokens": prompt_len,
                "completion_tokens": int(gen_ids.shape[1]),
            },
            "m2m": {
                "revision": str(resolved_rev),
                "runtime": f"transformers@{importlib.metadata.version('transformers')}+torch@{torch.__version__}+{decoder}",
                "visual_tokens": visual_tokens,
                "sampled_frames": sampled_frames,
                "max_tokens": max_tokens,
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
            suffix, blob, prompt = decode_request(
                json.loads(self.rfile.read(size)), self.server.model_id
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.send_error(400)
        start = time.monotonic()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / ("input" + suffix)
                file.write_bytes(blob)
                result = self.server.infer(file, prompt)
        except (RuntimeError, ValueError, TypeError, OSError, KeyError, IndexError, ImportError):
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="HuggingFace repo ID or local directory")
    parser.add_argument("--revision", default=None, help="Pinned Git commit SHA on HuggingFace")
    parser.add_argument("--device", default="auto", help="Device map, e.g. auto, cuda:0, cpu")
    parser.add_argument("--dtype", default="bfloat16", choices=("bfloat16", "float16", "float32"))
    parser.add_argument("--port", type=int, default=18721)
    parser.add_argument("--fps", type=int, default=8)
    parser.add_argument("--max-frames", type=int, default=32)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--video-backend", choices=("processor", "pyav"), default="processor")
    parser.add_argument(
        "--check-input", type=Path, help="Check an MP4 or PNG without loading model weights"
    )
    args = parser.parse_args()
    if args.fps < 1 or args.max_frames < 4 or args.max_frames % 2:
        parser.error("Use positive FPS and an even frame limit of at least 4")
    if not 1 <= args.port <= 65535 or args.max_tokens < 1:
        parser.error("Expected a valid port and a positive generation limit")
    if args.check_input:
        if (
            args.check_input.suffix.lower() not in (".mp4", ".png")
            or not args.check_input.is_file()
        ):
            parser.error("Expected an existing MP4 or PNG")
        from transformers import AutoProcessor

        processor = AutoProcessor.from_pretrained(
            args.model, revision=args.revision, trust_remote_code=False
        )
        inputs, tokens, frames = preprocess(
            processor,
            args.check_input,
            "Read the content aloud.",
            args.fps,
            args.max_frames,
            args.video_backend,
        )
        print(
            json.dumps(
                {
                    "processor": type(processor).__name__,
                    "backend": args.video_backend,
                    "visual_tokens": tokens,
                    "sampled_frames": frames,
                    "prompt_tokens": int(inputs["input_ids"].shape[1]),
                }
            )
        )
        return
    infer = prepare(
        args.model,
        args.revision,
        device=args.device,
        dtype_name=args.dtype,
        fps=args.fps,
        max_frames=args.max_frames,
        max_tokens=args.max_tokens,
        backend=args.video_backend,
    )
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.model_id = args.model
        server.infer = infer
        print(f"Ready on 127.0.0.1:{args.port} ({args.model})", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
