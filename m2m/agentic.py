"""Multi-turn interactive sandbox visual agent and isolated Antigravity CLI adapters."""

import asyncio
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import httpx
from harbor.agents.base import BaseAgent

from .grade import KEYS, SLOTS, characters, english_facts
from .native import BoardAgent
from .observations import ADAPTER_VERSION, fingerprint, observed
from .prompts import model_prompt, stylus_tool

PROBE_SCRIPT = """
import json, re, subprocess
from pathlib import Path

video = Path("/app/input.mp4")
info = subprocess.run(
    ["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video)],
    capture_output=True, text=True
).stderr
res_match = re.search(r"Video:.*?,\\s*(\\d{2,5})x(\\d{2,5})", info)
fps_match = re.search(r"(\\d+(?:\\.\\d+)?)\\s*fps", info)
w = int(res_match.group(1)) if res_match else 0
h = int(res_match.group(2)) if res_match else 0
fps = round(float(fps_match.group(1)), 3) if fps_match else 0.0

raw = subprocess.check_output([
    "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i", str(video),
    "-vf", "scale=64:64,format=gray", "-fps_mode", "passthrough",
    "-frames:v", "901", "-f", "rawvideo", "pipe:1"
])
step = 64 * 64
frames = len(raw) // step
diffs = []
for i in range(1, frames):
    a = raw[(i - 1) * step : i * step]
    b = raw[i * step : (i + 1) * step]
    diffs.append(round(sum(abs(x - y) for x, y in zip(a, b)) / step, 3))

active = [i for i, d in enumerate(diffs, 1) if d > (max(diffs) * 0.25 if diffs else 0)]
peak = max(range(1, frames), key=lambda i: diffs[i - 1]) if diffs else 0
print(json.dumps({
    "width": w,
    "height": h,
    "fps": fps,
    "frames": frames,
    "duration_sec": round(frames / fps, 3) if fps else None,
    "active_frame_range": [active[0], active[-1]] if active else [0, max(0, frames - 1)],
    "peak_motion_frame": peak,
}))
"""


def schema_from_instruction(instruction):
    """Derive the allowed JSON schema solely from the public task instruction."""
    required_slots = None
    allowed_slots = None
    for fields in ("action, color, letter and digit", "action and direction", "number", "action", "meaning"):
        if f"Use only {fields} in facts" in instruction:
            required_slots = allowed_slots = fields.replace(" and ", ", ").split(", ")
            break
    if allowed_slots is None:
        allowed_slots = sorted(k for k, v in KEYS.items() if v in SLOTS)
        required_slots = ["event"]
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["text", "facts"],
        "properties": {
            "text": {"type": "string", "minLength": 1, "maxLength": 512},
            "facts": {
                "type": "object",
                "additionalProperties": False,
                "required": required_slots,
                "properties": {
                    slot: {"type": "string", "minLength": 1, "maxLength": 64}
                    for slot in allowed_slots
                },
            },
        },
    }


def react_step_schema(instruction):
    """Structured schema for one interactive ReAct step."""
    ans_schema = schema_from_instruction(instruction)
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["action"],
        "properties": {
            "action": {"type": "string", "enum": ["python", "submit"]},
            "code": {"type": "string"},
            "answer": ans_schema,
        },
    }


def validate_candidate_answer(answer, instruction):
    """Pre-check candidate JSON structure against public instruction slots."""
    if not isinstance(answer, dict) or set(answer) != {"text", "facts"}:
        return 'Answer must be a JSON object with exact top-level keys "text" and "facts".'
    text = answer.get("text")
    if not isinstance(text, str) or not 0 < len(text) <= 512:
        return '"text" must be a non-empty string up to 512 characters.'
    cleaned = characters(text)
    if not cleaned or not any(c.isalnum() for c in cleaned):
        return '"text" must contain at least one alphanumeric/Chinese character.'
    facts = answer.get("facts")
    if not isinstance(facts, dict):
        return '"facts" must be a JSON object mapping slot names to string values.'
    if facts.keys() <= set(KEYS.values()):
        facts = english_facts(facts)
    spec = schema_from_instruction(instruction)["properties"]["facts"]
    allowed = set(spec["properties"])
    required = set(spec["required"])
    extra = sorted(set(facts) - allowed)
    if extra:
        return f"Unsupported facts keys {extra}; allowed keys: {sorted(allowed)}."
    missing = sorted(required - set(facts))
    if missing:
        return f"Missing required facts keys: {missing}."
    for k, v in facts.items():
        if type(v) not in (str, int) or not 0 < len(str(v).strip()) <= 64:
            return f'Slot "{k}" must be a non-empty string (<= 64 chars).'
    return None


def _extract_json_object(raw):
    text = (raw or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _step(raw):
    """Malformed model output consumes a turn, just like an unknown action."""
    try:
        item = _extract_json_object(raw)
    except ValueError:
        return {}
    return item if isinstance(item, dict) else {}


def _agy_binary():
    path = os.environ.get("M2M_AGY_BIN") or shutil.which("agy")
    if not path:
        raise FileNotFoundError("agy CLI not found on PATH; set M2M_AGY_BIN or install agy")
    return path


def _agy_version():
    try:
        out = subprocess.check_output([_agy_binary(), "--version"], text=True, timeout=10).strip()
        return out.splitlines()[0][:80] if out else "agy"
    except (OSError, subprocess.SubprocessError):
        return "agy"


_LOOP_LOCKS = {}


def _agy_gate():
    limit = max(1, int(os.environ.get("M2M_AGY_CONCURRENCY", "1")))
    loop = asyncio.get_running_loop()
    key = (id(loop), limit)
    if key not in _LOOP_LOCKS:
        _LOOP_LOCKS[key] = asyncio.Semaphore(limit)
    return _LOOP_LOCKS[key]


async def run_agy_sandboxed(work_dir, model, prompt, *, schema=None, effort=None, timeout=120):
    """Invoke agy in an isolated temporary directory outside the benchmark workspace."""
    work_dir = Path(work_dir).resolve()
    cli_model = model.split("/")[-1] if model else None
    if not cli_model:
        raise ValueError("Pass -m MODEL (for example gemini-4-carbon-high) for agy inference")
    base_cmd = [
        _agy_binary(),
        "--sandbox",
        "--add-dir",
        str(work_dir),
        "--dangerously-skip-permissions",
        "--disable-slash-commands",
        "--model",
        cli_model,
        "--output-format",
        "json",
        "--print-timeout",
        f"{max(30, timeout - 10)}s",
    ]
    chosen_effort = effort or os.environ.get("M2M_EFFORT")
    if chosen_effort:
        base_cmd += ["--effort", chosen_effort]
    schema_file = None
    if schema is not None:
        schema_file = work_dir / "_schema.json"
        schema_file.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        base_cmd += ["--json-schema", str(schema_file)]
    cmd = [*base_cmd, f"--print={prompt}"]
    # A timeout can already have incurred an inference. Never silently resubmit.
    try:
        async with _agy_gate():
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(work_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except (TimeoutError, asyncio.CancelledError):
                if proc.returncode is None:
                    proc.kill()
                await proc.communicate()
                raise
        if proc.returncode != 0:
            raise RuntimeError(f"agy exited with {proc.returncode}")
        return json.loads(stdout.decode("utf-8"))
    finally:
        if schema_file is not None:
            schema_file.unlink(missing_ok=True)


class AntigravityNative(BaseAgent):
    """Native-track Harbor adapter using local agy CLI on isolated /tmp media."""

    @staticmethod
    def name():
        return "m2m-native"

    def version(self):
        return ADAPTER_VERSION

    async def setup(self, environment):
        if not self.model_name:
            raise ValueError("Pass -m MODEL (for example gemini-4-carbon-high)")
        _agy_binary()

    async def run(self, instruction, environment, context):
        task_text = model_prompt(instruction)
        use_schema = os.environ.get("M2M_JSON_SCHEMA") == "1"
        schema = schema_from_instruction(instruction) if use_schema else None
        with tempfile.TemporaryDirectory(prefix="m2m_agy_native_") as directory:
            tmp = Path(directory).resolve()
            video = tmp / "input.mp4"
            await environment.download_file(source_path="/app/input.mp4", target_path=video)
            media_sha = hashlib.sha256(video.read_bytes()).hexdigest()
            prompt_sha = hashlib.sha256(task_text.encode()).hexdigest()
            agy_prompt = (
                f"You are being evaluated on a single isolated silent video at absolute path {video}\n"
                f"Call read_file once on {video} to inspect the video directly. "
                "Do NOT run shell commands or access any other path. Keep reasoning brief and decisive.\n\n"
                + task_text
            )
            data = await run_agy_sandboxed(tmp, self.model_name, agy_prompt, schema=schema)
            usage = data.get("usage") or {}
            context.n_input_tokens = usage.get("input_tokens")
            context.n_output_tokens = usage.get("output_tokens")
            context.metadata = {
                "video_requests": 1,
                "prompt_sha256": prompt_sha,
                "media_sha256": media_sha,
                "inference": {"runtime": _agy_version()},
            }
            if "structured_output" in data and isinstance(data["structured_output"], dict):
                content = json.dumps(
                    data["structured_output"], ensure_ascii=False, separators=(",", ":")
                )
            else:
                content = (data.get("response") or "").strip()
            context.metadata["calls"] = [
                observed(
                    "agy",
                    {"prompt": agy_prompt, "schema": schema, "model": self.model_name},
                    content,
                    use_schema,
                )
            ]
            out = tmp / "answer.json"
            out.write_text(content, encoding="utf-8")
            await environment.upload_file(source_path=out, target_path="/app/output/answer.json")


class AntigravityBoard(BoardAgent):
    """Isolated contact-sheet / trace Harbor adapter using local agy CLI."""

    def version(self):
        return ADAPTER_VERSION

    async def setup(self, environment):
        if not self.model_name:
            raise ValueError("Pass -m MODEL (for example gemini-4-carbon-high)")
        _agy_binary()

    async def run(self, instruction, environment, context):
        base_prompt = model_prompt(instruction)
        use_schema = os.environ.get("M2M_JSON_SCHEMA") == "1"
        schema = schema_from_instruction(instruction) if use_schema else None
        with tempfile.TemporaryDirectory(prefix="m2m_agy_board_") as directory:
            tmp = Path(directory).resolve()
            prompt, _, _, image, metadata = await self.media(base_prompt, environment, tmp)
            image = image.resolve()
            metadata["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
            metadata["media_sha256"] = hashlib.sha256(image.read_bytes()).hexdigest()
            agy_prompt = (
                f"Inspect the extracted image using read_file on {image}\n"
                "Do NOT run shell commands or access any other files.\n\n" + prompt
            )
            data = await run_agy_sandboxed(tmp, self.model_name, agy_prompt, schema=schema)
            usage = data.get("usage") or {}
            context.n_input_tokens = usage.get("input_tokens")
            context.n_output_tokens = usage.get("output_tokens")
            metadata["inference"] = {"runtime": _agy_version()}
            context.metadata = metadata
            if "structured_output" in data and isinstance(data["structured_output"], dict):
                content = json.dumps(
                    data["structured_output"], ensure_ascii=False, separators=(",", ":")
                )
            else:
                content = (data.get("response") or "").strip()
            context.metadata["calls"] = [
                observed(
                    "agy",
                    {"prompt": agy_prompt, "schema": schema, "model": self.model_name},
                    content,
                    use_schema,
                )
            ]
            out = tmp / "answer.json"
            out.write_text(content, encoding="utf-8")
            await environment.upload_file(source_path=out, target_path="/app/output/answer.json")


class SandboxReActAgent(BaseAgent):
    """True multi-turn interactive visual agent executing Python/FFmpeg inside Harbor /app."""

    MAX_TURNS = 3

    @staticmethod
    def name():
        return "m2m-react"

    def version(self):
        return ADAPTER_VERSION

    async def setup(self, environment):
        if not self.model_name or not os.environ.get("M2M_ENDPOINT"):
            raise ValueError("Set M2M_ENDPOINT and pass -m MODEL for SandboxReActAgent")

    async def _prepare_sandbox(self, instruction, environment, tmp):
        here = Path(__file__).parent
        for tool in ("storyboard.py", "trace.py", "kinematics.py"):
            await environment.upload_file(source_path=here / tool, target_path=f"/app/{tool}")
        probe_file = tmp / "_probe.py"
        probe_file.write_text(PROBE_SCRIPT, encoding="utf-8")
        await environment.upload_file(source_path=probe_file, target_path="/app/_probe.py")
        probe_res = await environment.exec(command="python3 -I /app/_probe.py", timeout_sec=45)
        if probe_res.return_code:
            raise RuntimeError(f"Video probe failed: {probe_res.stderr}")
        probe_info = json.loads(probe_res.stdout)

        prompt_body = model_prompt(instruction)
        init_tool = stylus_tool(prompt_body) or "storyboard.py"
        init_res = await environment.exec(
            command=f"python3 -I /app/{init_tool} /app/input.mp4 /app/obs_0.png",
            timeout_sec=45,
        )
        if init_res.return_code:
            raise RuntimeError(f"Initial {init_tool} failed: {init_res.stderr}")
        obs_0 = tmp / "obs_0.png"
        await environment.download_file(source_path="/app/obs_0.png", target_path=obs_0)
        return prompt_body, probe_info, init_tool, json.loads(init_res.stdout), obs_0

    def _system_instructions(self, prompt_body, probe_info, init_tool, init_stats):
        return (
            "You are a multi-turn visual agent analyzing a silent video in a sandbox.\n"
            f"Video metadata: {json.dumps(probe_info, ensure_ascii=False)}\n"
            f"Initial {init_tool} output: {json.dumps(init_stats, ensure_ascii=False)}\n\n"
            "Each turn, return one JSON object with action and the corresponding code or answer.\n"
            '1) To inspect details, set action="python". In code, analyze /app/input.mp4 using only '
            "the Python standard library, PIL and ffmpeg. You can crop mouths or hands, sample more "
            "frames, track hand position or area, or render stroke segments. Save /app/obs.png to see "
            "it on the next turn.\n"
            '2) When ready, set action="submit" and provide answer as {"text": ..., "facts": {...}}.\n'
            f"You have at most {self.MAX_TURNS} turns. Submit on the last turn.\n\n"
            "Task requirements\n" + prompt_body
        )

    async def _query_turn(self, messages, images, instruction, tmp, turn):
        endpoint = httpx.URL(os.environ["M2M_ENDPOINT"])
        local = endpoint.host in {"localhost", "127.0.0.1", "::1"}
        key = os.environ.get("M2M_API_KEY")
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": 0,
            "n": 1,
        }
        if os.environ.get("M2M_JSON_SCHEMA") == "1":
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "m2m_react_step",
                    "strict": False,
                    "schema": react_step_schema(instruction),
                },
            }
        async with httpx.AsyncClient(timeout=240, trust_env=not local) as client:
            response = await client.post(endpoint, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        raw = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage") or {}
        return (
            observed("http", payload, raw, "response_format" in payload),
            _step(raw),
            raw,
            usage.get("prompt_tokens") or 0,
            usage.get("completion_tokens") or 0,
            usage.get("cost_usd"),
            data.get("m2m") if isinstance(data.get("m2m"), dict) else None,
        )

    async def run(self, instruction, environment, context):
        with tempfile.TemporaryDirectory(prefix="m2m_react_") as directory:
            tmp = Path(directory)
            prompt_body, probe_info, init_tool, init_stats, obs_0 = await self._prepare_sandbox(
                instruction, environment, tmp
            )
            first_prompt = self._system_instructions(prompt_body, probe_info, init_tool, init_stats)
            prompt_sha = hashlib.sha256(first_prompt.encode()).hexdigest()
            media_sha = hashlib.sha256(obs_0.read_bytes()).hexdigest()

            def img_part(path):
                b64 = base64.b64encode(path.read_bytes()).decode("ascii")
                return {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}

            messages = [
                {
                    "role": "user",
                    "content": [img_part(obs_0), {"type": "text", "text": first_prompt}],
                }
            ]
            images = [obs_0]
            in_tokens = out_tokens = 0
            total_cost = 0.0
            complete_cost = True
            calls = []
            exec_calls = 2  # probe + initial visual tool
            image_requests = 1
            schema_retries = 0
            turns = 0
            final_answer = None
            runtime_info = None

            for turn in range(1, self.MAX_TURNS + 1):
                turns = turn
                event, step_obj, raw_reply, pt, ct, cost, m2m_meta = await self._query_turn(
                    messages, images, instruction, tmp, turn
                )
                in_tokens += pt
                out_tokens += ct
                if cost is not None:
                    total_cost += cost
                else:
                    complete_cost = False
                if m2m_meta:
                    runtime_info = m2m_meta
                messages.append({"role": "assistant", "content": raw_reply})

                action = step_obj.get("action")
                event["action"] = action if action in ("python", "submit") else "invalid"
                calls.append(event)
                if action == "submit":
                    candidate = step_obj.get("answer")
                    err = validate_candidate_answer(candidate, instruction)
                    if err is None:
                        final_answer = candidate
                        break
                    schema_retries += 1
                    if turn == self.MAX_TURNS:
                        final_answer = candidate if isinstance(candidate, dict) else {}
                        break
                    messages.append(
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"Invalid submission format. {err} Correct it and submit again.",
                                }
                            ],
                        }
                    )
                    continue

                if action == "python" and turn < self.MAX_TURNS:
                    code = step_obj.get("code")
                    if not isinstance(code, str):
                        code = ""
                    script_local = tmp / f"step_{turn}.py"
                    script_local.write_text(code, encoding="utf-8")
                    await environment.upload_file(
                        source_path=script_local, target_path=f"/app/step_{turn}.py"
                    )
                    await environment.exec(command="rm -f /app/obs.png", timeout_sec=10)
                    res = await environment.exec(
                        command=f"python3 -I /app/step_{turn}.py", timeout_sec=45
                    )
                    exec_calls += 1
                    event["code_sha256"] = fingerprint(code)
                    event["exit_code"] = res.return_code
                    obs_text = (
                        f"return_code={res.return_code}\n"
                        f"stdout:\n{(res.stdout or '')[:3000]}\n"
                        f"stderr:\n{(res.stderr or '')[:1000]}"
                    )
                    if turn + 1 == self.MAX_TURNS:
                        obs_text += '\nFinal turn. Use action="submit" and provide the final answer.'
                    check_img = await environment.exec(
                        command="test -s /app/obs.png", timeout_sec=10
                    )
                    parts = []
                    if check_img.return_code == 0:
                        obs_next = tmp / f"obs_{turn}.png"
                        await environment.download_file(
                            source_path="/app/obs.png", target_path=obs_next
                        )
                        event["image_sha256"] = hashlib.sha256(obs_next.read_bytes()).hexdigest()
                        images.append(obs_next)
                        parts.append(img_part(obs_next))
                        image_requests += 1
                    event["observation_sha256"] = fingerprint(obs_text)
                    parts.append({"type": "text", "text": obs_text})
                    messages.append({"role": "user", "content": parts})
                else:
                    schema_retries += 1
                    messages.append(
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": 'Final turn or invalid action. Use action="submit" now and provide a valid answer.',
                                }
                            ],
                        }
                    )

            context.n_input_tokens = in_tokens or None
            context.n_output_tokens = out_tokens or None
            context.cost_usd = total_cost if complete_cost else None
            meta = {
                "image_requests": image_requests,
                "calls": calls,
                "prompt_sha256": prompt_sha,
                "media_sha256": media_sha,
                "react": {
                    "turns": turns,
                    "exec_calls": exec_calls,
                    "schema_retries": schema_retries,
                },
            }
            if runtime_info:
                meta["inference"] = {
                    k: runtime_info[k]
                    for k in ("revision", "runtime", "visual_tokens", "max_tokens")
                    if k in runtime_info
                }
            context.metadata = meta
            rendered = (
                json.dumps(final_answer, ensure_ascii=False, separators=(",", ":"))
                if final_answer is not None
                else ""
            )
            out_file = tmp / "answer.json"
            out_file.write_text(rendered, encoding="utf-8")
            await environment.upload_file(
                source_path=out_file, target_path="/app/output/answer.json"
            )


class AntigravityReAct(SandboxReActAgent):
    """Multi-turn Harbor SandboxReActAgent backed by local sandboxed agy CLI."""

    async def setup(self, environment):
        if not self.model_name:
            raise ValueError("Pass -m MODEL (for example gemini-4-carbon-high)")
        _agy_binary()

    async def _query_turn(self, messages, images, instruction, tmp, turn):
        # Stage only obs_*.png files inside an isolated child subfolder so agy
        # cannot see helper scripts or previous temporary files.
        view_dir = (tmp / f"view_{turn}").resolve()
        view_dir.mkdir(exist_ok=True)
        visible_paths = []
        for img in images:
            target = (view_dir / img.name).resolve()
            shutil.copyfile(img, target)
            visible_paths.append(str(target))

        transcript = []
        for idx, msg in enumerate(messages):
            role = msg["role"].upper()
            if isinstance(msg["content"], str):
                transcript.append(f"[{role} turn]\n{msg['content']}")
            else:
                texts = [p["text"] for p in msg["content"] if p.get("type") == "text"]
                transcript.append(f"[{role} turn {(idx // 2) + 1}]\n" + "\n".join(texts))

        agy_prompt = (
            f"Available visual observation files (absolute paths): {', '.join(visible_paths)}\n"
            f"Call read_file on {visible_paths[-1]} to inspect the latest observation visually. "
            "Keep reasoning concise. Do NOT execute local shell commands; if you want Python/FFmpeg analysis on /app/input.mp4 inside the task container, "
            'return ONLY one raw JSON object: {"action":"python","code":"..."} '
            'or {"action":"submit","answer":{"text":"...","facts":{...}}}.\n\n'
            + "\n\n---\n\n".join(transcript)
        )
        use_schema = os.environ.get("M2M_JSON_SCHEMA") == "1"
        schema = react_step_schema(instruction) if use_schema else None
        data = await run_agy_sandboxed(view_dir, self.model_name, agy_prompt, schema=schema)
        structured = data.get("structured_output")
        raw = (
            json.dumps(structured, ensure_ascii=False)
            if isinstance(structured, dict)
            else data.get("response") or ""
        )
        step_obj = _step(raw)
        usage = data.get("usage") or {}
        return (
            observed(
                "agy",
                {"prompt": agy_prompt, "schema": schema, "model": self.model_name},
                raw,
                use_schema,
            ),
            step_obj,
            raw,
            usage.get("input_tokens") or 0,
            usage.get("output_tokens") or 0,
            None,
            {"runtime": _agy_version()},
        )
