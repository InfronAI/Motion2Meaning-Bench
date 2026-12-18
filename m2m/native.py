"""One-shot raw-video and tool-assisted Harbor agents."""

import base64
import hashlib
import json
import os
import tempfile
from pathlib import Path

import httpx
from harbor.agents.base import BaseAgent

from .observations import ADAPTER_VERSION, observed
from .prompts import (
    board_prompt,
    examples_prompt,
    left_control,
    model_prompt,
    stylus_tool,
    trace_prompt,
    uses_trace,
)


class NativeVideo(BaseAgent):
    @staticmethod
    def name():
        return "m2m-native"

    def version(self):
        return ADAPTER_VERSION

    async def setup(self, environment):
        if not self.model_name or not os.environ.get("M2M_ENDPOINT"):
            raise ValueError("Set M2M_ENDPOINT and pass -m MODEL for inference")

    async def media(self, prompt, environment, tmp):
        video = tmp / "input.mp4"
        await environment.download_file(source_path="/app/input.mp4", target_path=video)
        return prompt, "video_url", "video/mp4", video, {"video_requests": 1}

    async def run(self, instruction, environment, context):
        prompt = model_prompt(instruction)
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            prompt, kind, mime, file, metadata = await self.media(prompt, environment, tmp)
            metadata["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
            metadata["media_sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
            url = f"data:{mime};base64," + base64.b64encode(file.read_bytes()).decode("ascii")
            payload = {
                "model": self.model_name,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": kind, kind: {"url": url}},
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
                "temperature": 0,
                "n": 1,
            }
            if os.environ.get("M2M_JSON_SCHEMA") == "1":
                from .agentic import schema_from_instruction

                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "m2m_answer",
                        "strict": False,
                        "schema": schema_from_instruction(instruction),
                    },
                }
            key = os.environ.get("M2M_API_KEY")
            headers = {"Authorization": f"Bearer {key}"} if key else {}
            endpoint = httpx.URL(os.environ["M2M_ENDPOINT"])
            local = endpoint.host in {"localhost", "127.0.0.1", "::1"}
            async with httpx.AsyncClient(timeout=240, trust_env=not local) as client:
                response = await client.post(endpoint, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
            usage = data.get("usage") or {}
            context.n_input_tokens = usage.get("prompt_tokens")
            context.n_output_tokens = usage.get("completion_tokens")
            context.cost_usd = usage.get("cost_usd")
            if isinstance(data.get("m2m"), dict):
                metadata["inference"] = {
                    k: data["m2m"][k]
                    for k in (
                        "revision",
                        "runtime",
                        "visual_tokens",
                        "sampled_frames",
                        "requested_fps",
                        "max_frames",
                        "max_tokens",
                    )
                    if k in data["m2m"]
                }
            content = data["choices"][0]["message"]["content"] or ""
            metadata["calls"] = [observed("http", payload, content, "response_format" in payload)]
            context.metadata = metadata
            answer = tmp / "answer.json"
            answer.write_text(content, encoding="utf-8")
            await environment.upload_file(source_path=answer, target_path="/app/output/answer.json")


class TraceAgent(NativeVideo):
    """Recover the trace inside the sandbox, then ask the same model to read it."""

    @staticmethod
    def name():
        return "m2m-trace"

    async def media(self, prompt, environment, tmp):
        # Single-character and digit tasks specify the visible pen marker.
        # The original long-message tracks instead declare synthetic writing.
        tool = stylus_tool(prompt)
        if tool is None:
            raise ValueError("The stylus tool is for the synthetic writing tasks only")
        await environment.upload_file(
            source_path=Path(__file__).with_name(tool), target_path=f"/app/{tool}"
        )
        result = await environment.exec(
            command=f"python3 -I /app/{tool} /app/input.mp4 /app/trace.png", timeout_sec=45
        )
        if result.return_code:
            raise RuntimeError(f"Could not extract the stylus trajectory: {result.stderr}")
        stats = json.loads(result.stdout)
        image = tmp / "trace.png"
        await environment.download_file(source_path="/app/trace.png", target_path=image)
        return (
            trace_prompt(prompt),
            "image_url",
            "image/png",
            image,
            {
                "image_requests": 1,
                "stylus_tool": tool,
                "trace": stats,
            },
        )


class TraceExamples(TraceAgent):
    """Same pixel extractor and one model call, with fixed, out-of-catalog examples."""

    @staticmethod
    def name():
        return "m2m-trace-examples"

    async def media(self, prompt, environment, tmp):
        _, kind, mime, image, metadata = await super().media(prompt, environment, tmp)
        prompt = examples_prompt()
        return prompt, kind, mime, image, metadata


class BoardAgent(TraceAgent):
    """One model call on a temporal contact sheet or the synthetic stylus trace."""

    @staticmethod
    def name():
        return "m2m-board"

    async def media(self, prompt, environment, tmp):
        if uses_trace(prompt):
            _, kind, mime, image, stats = await super().media(prompt, environment, tmp)
            return board_prompt(prompt), kind, mime, image, stats
        await environment.upload_file(
            source_path=Path(__file__).with_name("storyboard.py"), target_path="/app/storyboard.py"
        )
        result = await environment.exec(
            command="python3 -I /app/storyboard.py /app/input.mp4 /app/board.png", timeout_sec=45
        )
        if result.return_code:
            raise RuntimeError(f"Frame extraction failed: {result.stderr}")
        image = tmp / "board.png"
        await environment.download_file(source_path="/app/board.png", target_path=image)
        return (
            board_prompt(prompt),
            "image_url",
            "image/png",
            image,
            {"image_requests": 1, "board": json.loads(result.stdout)},
        )


class GestureLeftControl(BoardAgent):
    """Development-only diagnostic. Only the example direction is changed."""

    @staticmethod
    def name():
        return "m2m-board-left-control"

    async def media(self, prompt, environment, tmp):
        return await super().media(left_control(prompt), environment, tmp)
