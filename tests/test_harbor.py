"""Integration checks use tiny generated fixtures, never human recordings."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from harbor.models.agent.context import AgentContext
from harbor.models.task.task import Task

from m2m.build import build, check, inspect_video
from m2m.catalog import ROOT, load, messages, plan, schedule
from m2m.grade import score
from m2m.native import NativeVideo
from m2m.report import report, task_digest
from tests.test_protocol import encode, fill_review


def fixture(path, color):
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=320x320:r=25",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            "0.32",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-metadata",
            "title=PRIVATE-CUE",
            str(path),
        ],
        check=True,
    )


class TasksTest(unittest.TestCase):
    def test_bundled_tasks(self):
        for split, n in (("dev", 12), ("test", 36)):
            suite = ROOT / "tasks" / split
            self.assertEqual(check(suite), n)
            items = load(suite / "index.jsonl")
            self.assertEqual(
                {i["text"] for i in items}, {m["text"] for m in messages() if m["split"] == split}
            )
            prompts = {(suite / i["name"] / "instruction.md").read_text() for i in items}
            self.assertEqual(len(prompts), 1)
            for item in items:
                self.assertNotIn(item["text"], next(iter(prompts)))

    def test_import_three_modes_and_scrub_metadata(self):
        # A single complete pair: 3 channels x 2 messages with one take each.
        rows = [dict(r, takes=1) for r in messages()[:2]]
        colors = ["red", "green", "blue", "cyan", "yellow", "magenta"]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            plan(rows, base)
            fill_review(base)
            output = base / "out"
            review = base / "review.csv"
            with self.assertRaisesRegex(ValueError, "missing clips"):
                build(rows, output, base, review)
            self.assertFalse(output.exists())
            for row, color in zip(schedule(rows), colors, strict=True):
                video = base / (row["clip"] + ".mp4")
                fixture(video, color)
                with self.assertRaises(ValueError):
                    inspect_video(video)
            self.assertEqual(build(rows, output, base, review), 6)
            self.assertEqual(check(output / "dev"), 6)
            for task in (output / "dev").glob("m2m-*"):
                self.assertNotIn(b"PRIVATE-CUE", (task / "environment/input.mp4").read_bytes())
                self.assertEqual(
                    {p.name for p in (task / "environment").iterdir()}, {"Dockerfile", "input.mp4", "response-message.json"}
                )
                self.assertEqual(Task(task).config.verifier.environment_mode, "separate")
            with self.assertRaises(FileExistsError):
                build(rows, output, base, review)

    def test_single_track_and_duplicate_clip(self):
        items = [dict(r, takes=1) for r in messages()[:2]]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            plan(items, base, "write")
            fill_review(base)
            a, b = schedule(items, "write")
            first = base / (a["clip"] + ".mp4")
            second = base / (b["clip"] + ".mp4")
            fixture(first, "black")
            second.write_bytes(first.read_bytes())
            args = (items, base / "out", base, base / "review.csv", "write")
            with self.assertRaisesRegex(ValueError, "Duplicate video"):
                build(*args)
            self.assertFalse((base / "out").exists())
            second.unlink()
            fixture(second, "white")
            self.assertEqual(build(*args), 2)
            self.assertEqual(check(base / "out/dev"), 2)

    def test_synthetic_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "synthetic"
            self.assertEqual(build(messages()[:2], out), 2)
            self.assertEqual(check(out / "dev"), 2)
            index = out / "dev/index.jsonl"
            saved = index.read_bytes()
            index.write_text(index.read_text().replace('"事项":"打印"', '"事项":"复印"'))
            with self.assertRaisesRegex(ValueError, "gold differ"):
                check(out / "dev")
            index.write_bytes(saved)
            clip = next((out / "dev").glob("m2m-*/environment/input.mp4"))
            clip.write_bytes(clip.read_bytes() + b"tampered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                check(out / "dev")


class ReportTest(unittest.TestCase):
    def test_partial_jobs_and_duplicates(self):
        suite = ROOT / "tasks/dev"
        row = load(suite / "index.jsonl")[0]
        task = Task(suite / row["name"])
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            trial = job / "sample"
            (trial / "verifier").mkdir(parents=True)
            result = {
                "task_name": task.name,
                "agent_info": {"name": "m2m-native", "version": "1", "model_info": {"name": "toy"}},
                "reward_valid": True,
                "verifier_result": {"rewards": {"reward": 1}},
                "agent_execution": {
                    "started_at": "2026-01-01T00:00:00",
                    "finished_at": "2026-01-01T00:00:03",
                },
                "agent_result": {"cost_usd": 0.01},
            }
            (trial / "result.json").write_text(json.dumps(result))
            (trial / "lock.json").write_text(
                json.dumps({"task": {"digest": task_digest(suite / row["name"])}})
            )
            (trial / "verifier/metrics.json").write_text(json.dumps(score(row, encode(row))))
            summary = report(suite, job)
            self.assertFalse(summary["complete"])
            self.assertEqual(summary["track"], "native")
            self.assertEqual(summary["overall"]["accuracy"], 1 / 12)
            self.assertEqual(summary["overall"]["pair"]["accuracy"], 0)
            self.assertIsNone(summary["overall"]["three_way"])
            self.assertEqual(summary["agent_seconds_mean"], 3)
            self.assertEqual(summary["cost_usd_observed"], 0.01)
            (job / "repeat").mkdir()
            (job / "repeat/result.json").write_text(json.dumps(result))
            with self.assertRaisesRegex(ValueError, "duplicate trial"):
                report(suite, job)


class NativeTest(unittest.IsolatedAsyncioTestCase):
    async def test_single_request_without_filesystem_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Synthetic identifiers do not require network-backed provider lookup.
            agent = NativeVideo(logs_dir=Path(tmp), model_name="toy", skip_model_parsing=True)
            context = AgentContext()
            env = AsyncMock()

            async def download(source_path, target_path):
                self.assertEqual(source_path, "/app/input.mp4")
                target_path.write_bytes(b"video")

            async def upload(source_path, target_path):
                self.assertEqual(target_path, "/app/output/answer.json")
                self.assertEqual(source_path.read_text(), "unmodified response")

            env.download_file.side_effect = download
            env.upload_file.side_effect = upload
            endpoint = "http://127.0.0.1:8000/v1/chat/completions"
            response = httpx.Response(
                200,
                request=httpx.Request("POST", endpoint),
                json={
                    "choices": [{"message": {"content": "unmodified response"}}],
                    "usage": {"prompt_tokens": 4, "completion_tokens": 5},
                },
            )
            with (
                patch.dict(os.environ, M2M_ENDPOINT=endpoint),
                patch.object(
                    httpx.AsyncClient, "post", new_callable=AsyncMock, return_value=response
                ) as post,
            ):
                await agent.setup(env)
                await agent.run("Video question\n## File delivery\nWrite to /app", env, context)
            post.assert_awaited_once()
            payload = post.call_args.kwargs["json"]
            parts = payload["messages"][0]["content"]
            self.assertEqual(parts[0]["video_url"]["url"], "data:video/mp4;base64,dmlkZW8=")
            self.assertEqual(parts[1]["text"], "Video question")
            self.assertNotIn("tools", payload)
            self.assertEqual(context.n_input_tokens, 4)
            self.assertIsNone(context.cost_usd)
            env.upload_file.assert_awaited_once()
