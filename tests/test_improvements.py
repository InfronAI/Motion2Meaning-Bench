"""Tests for statistical CIs, McNemar comparison, decoupled diagnostics, kinematic writing and multi-turn ReAct agent."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from harbor.models.agent.context import AgentContext

from experiments.run import plan_jobs
from experiments.serve_cuda import decode_request as cuda_decode_request
from m2m.agentic import (
    AntigravityNative,
    AntigravityReAct,
    SandboxReActAgent,
    schema_from_instruction,
    validate_candidate_answer,
)
from m2m.audit import audit
from m2m.build import build, check
from m2m.catalog import ROOT, messages, read_index
from m2m.dashboard import Library
from m2m.diagnostics import analyze, diagnostic_summary
from m2m.grade import score
from m2m.report import public_metadata
from m2m.scenes import BY_FAMILY
from m2m.stats import (
    clopper_pearson_ci,
    cluster_bootstrap_ci,
    compare_runs,
    mcnemar_exact,
    wilson_ci,
)
from m2m.trace import detect as detect_orange_marker


class StatsAndComparisonTest(unittest.TestCase):
    def test_exact_mcnemar_decimal_ties_are_platform_independent(self):
        # 2 * (1 + 8 + 28) / 256 = 0.2890625 rounds to the nearest even last digit.
        for a, b in [(2, 6), (6, 2), (4, 4), (0, 8)]:
            left = [1] * a + [0] * b + [1, 0]
            right = [0] * a + [1] * b + [1, 0]
            value = mcnemar_exact(left, right, resamples=100)["mcnemar_p_two_sided"]
            self.assertEqual(value, {0: 0.007812, 2: 0.289062, 4: 1.0}[min(a, b)])

    def test_binomial_and_cluster_bootstrap_intervals(self):
        self.assertEqual(clopper_pearson_ci(0, 18)[0], 0.0)
        self.assertGreater(clopper_pearson_ci(0, 18)[1], 0.15)
        self.assertEqual(clopper_pearson_ci(18, 18)[1], 1.0)
        lo, hi = clopper_pearson_ci(7, 18)
        w_lo, w_hi = wilson_ci(7, 18)
        self.assertTrue(0.15 < lo < 7 / 18 < hi < 0.66)
        self.assertTrue(0.18 < w_lo < 7 / 18 < w_hi < 0.62)
        boot = cluster_bootstrap_ci([[1, 1], [0, 0], [1, 0], [0, 0]], resamples=500, seed=7)
        self.assertEqual(boot[" cluster"] if " cluster" in boot else boot["clusters"], 4)
        self.assertEqual(boot["units"], 8)
        self.assertAlmostEqual(boot["estimate"], 3 / 8)
        self.assertEqual(
            boot, cluster_bootstrap_ci([[1, 1], [0, 0], [1, 0], [0, 0]], resamples=500, seed=7)
        )

    def test_mcnemar_exact_and_published_run_comparison(self):
        res = mcnemar_exact([0] * 6 + [1] * 4, [1] * 6 + [1] * 4)
        self.assertEqual((res["left_only"], res["right_only"], res["both"]), (0, 6, 4))
        self.assertAlmostEqual(res["mcnemar_p_two_sided"], 2 * (0.5**6), places=6)
        self.assertGreater(res["delta"], 0)
        tied = mcnemar_exact([1, 0, 1, 0], [1, 0, 1, 0])
        self.assertEqual(tied["mcnemar_p_two_sided"], 1.0)

        lib = Library(jobs=None)
        same_cohort = compare_runs(lib, "qwen3vl-trace-test", "qwen3vl-examples-test")
        self.assertEqual(same_cohort["pair"]["n"], 18)
        self.assertEqual(same_cohort["pair"]["left_only"], 1)
        self.assertEqual(same_cohort["pair"]["right_only"], 5)
        self.assertEqual(same_cohort["pair"]["both"], 2)

        cross_render = compare_runs(lib, "qwen3vl-examples-test", "qwen3vl-matched-examples-test")
        self.assertEqual(cross_render["pair"]["n"], 18)
        self.assertNotIn("all_cells", cross_render)
        core = compare_runs(lib, "qwen3vl-words-native-test", "qwen3vl-words-board-test")
        self.assertEqual(core["all_cells"]["n"], 6)
        self.assertEqual(core["all_cells"]["neither"], 6)
        self.assertNotEqual(cross_render["left_suite"], cross_render["right_suite"])
        with self.assertRaises(ValueError):
            compare_runs(lib, "qwen3vl-lip-native-test", "qwen3vl-sign-native-test")


class DecoupledDiagnosticsTest(unittest.TestCase):
    def test_text_only_cer_and_fence_recovery_without_changing_rewards(self):
        row = dict(messages()[0], mode="write")
        bad_facts = json.dumps(
            {"text": row["text"], "facts": {"未定义字段": "12"}}, ensure_ascii=False
        )
        fenced_good = (
            "```json\n"
            + json.dumps({"text": row["text"], "facts": row["facts"]}, ensure_ascii=False)
            + "\n```"
        )
        t1 = {"name": "a", "answer": bad_facts, "metrics": score(row, bad_facts.encode())}
        t2 = {"name": "b", "answer": fenced_good, "metrics": score(row, fenced_good.encode())}
        self.assertEqual(t1["metrics"]["valid"], 0)
        self.assertEqual(t1["metrics"]["edits"], len(row["text"]))
        self.assertEqual(t2["metrics"]["valid"], 0)
        a2 = analyze(row, t2)
        self.assertEqual((a2["failure"], a2["text_match"]), ("fenced", None))
        self.assertTrue(a2["fence_recoverable"])
        self.assertTrue(a2["fence_exact"])

        cases = {"a": row, "b": row}
        summary = diagnostic_summary(cases, [t1, t2])
        # "a" has 0 text edits (readable JSON text), "b" is fenced so raw JSON parse fails (deletion in strict JSON parser),
        # yielding 50% text_only_cer on the pair, while single "a" has 0.0 text_only_cer.
        single_summary = diagnostic_summary({"a": row}, [t1])
        self.assertEqual(single_summary["text_only_cer"], 0.0)
        self.assertEqual(summary["fenced_recoverable_valid"], 1)
        self.assertEqual(summary["fenced_recoverable_exact"], 1)


class KinematicWritingTest(unittest.TestCase):
    def test_markerless_kinematic_build_and_shadow_parallax_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "kinematic"
            self.assertEqual(build(messages()[:2], out, kinematic=True), 2)
            self.assertEqual(check(out / "dev"), 2)
            rows = read_index(out / "dev")
            self.assertEqual({r["profile"] for r in rows}, {"kinematic-v1"})
            for r in rows:
                video = out / "dev" / r["name"] / "environment/input.mp4"
                # Confirm the orange chrominance marker is completely absent.
                self.assertEqual(sum(p is not None for p in detect_orange_marker(video)), 0)
            report = audit(out / "dev")
            self.assertEqual(report["profile"], "kinematic-v1")
            self.assertEqual(report["contact_errors"], 0)
            for clip in report["clips"].values():
                self.assertEqual(clip["strokes"], clip["detected_strokes"])
                self.assertLess(clip["mean_error_px"], 2.5)


class AgenticAndCudaTest(unittest.IsolatedAsyncioTestCase):
    def test_public_instruction_schemas_cover_every_suite(self):
        for family in ("tasks", "tasks-controlled", *BY_FAMILY):
            row = read_index(ROOT / family / "dev")[0]
            instruction = (ROOT / family / "dev" / row["name"] / "instruction.md").read_text()
            schema = schema_from_instruction(instruction)
            self.assertEqual(schema["required"], ["text", "facts"])
            valid = {"text": row["text"], "facts": {k: str(v) for k, v in row["facts"].items()}}
            self.assertIsNone(validate_candidate_answer(valid, instruction))
            self.assertIsNotNone(
                validate_candidate_answer(
                    {"text": row["text"], "facts": {"未知键": "1"}}, instruction
                )
            )

    def test_cuda_request_decoder_and_react_plan(self):
        plan = plan_jobs(["tasks-gesture", "tasks"], ["react"], ["dev"], "try")
        self.assertEqual(plan[0], ("react", Path("tasks-gesture/dev"), "try-gesture-react-dev"))
        self.assertEqual(plan[1], ("react", Path("tasks/dev"), "try-react-dev"))
        payload = {
            "model": "Qwen/Qwen2.5-VL-7B-Instruct",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/png;base64,aGVsbG8="},
                        },
                        {"type": "text", "text": "hello"},
                    ],
                }
            ],
        }
        self.assertEqual(
            cuda_decode_request(payload, "Qwen/Qwen2.5-VL-7B-Instruct"),
            (".png", b"hello", "hello"),
        )

    async def test_sandbox_react_multi_turn_exec_and_schema_self_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            agent = SandboxReActAgent(
                logs_dir=dest, model_name="frontier-vlm", skip_model_parsing=True
            )
            ctx = AgentContext()
            env = AsyncMock()
            exec_outputs = [
                SimpleNamespace(
                    return_code=0,
                    stdout='{"width":640,"height":360,"fps":30.0,"frames":40,"duration_sec":1.333,"active_frame_range":[5,35],"peak_motion_frame":18}',
                    stderr="",
                ),
                SimpleNamespace(
                    return_code=0, stdout='{"frames":40,"tiles":16,"columns":4}', stderr=""
                ),
                SimpleNamespace(return_code=0, stdout="", stderr=""),  # rm -f /app/obs.png
                SimpleNamespace(return_code=0, stdout="dx=+112.4 dy=-2.1", stderr=""),
                SimpleNamespace(return_code=0, stdout="", stderr=""),  # test -s /app/obs.png
            ]
            env.exec.side_effect = exec_outputs

            async def fake_download(source_path, target_path):
                target_path.write_bytes(b"png-bytes-" + source_path.encode())

            uploaded = {}

            async def fake_upload(source_path, target_path):
                uploaded[target_path] = Path(source_path).read_text(encoding="utf-8")

            env.download_file.side_effect = fake_download
            env.upload_file.side_effect = fake_upload

            endpoint = "http://127.0.0.1:9999/v1/chat/completions"
            turns = [
                {
                    "thought": "Measure horizontal palm displacement",
                    "action": "python",
                    "code": "print('dx=+112.4')",
                },
                {
                    "thought": "Try submitting with wrong slot name first",
                    "action": "submit",
                    "answer": {"text": "双指向右滑动", "facts": {"错误键": "右"}},
                },
                {
                    "thought": "Fix schema slots and submit",
                    "action": "submit",
                    "answer": {"text": "双指向右滑动", "facts": {"动作": "双指滑动", "方向": "右"}},
                },
            ]
            responses = [
                httpx.Response(
                    200,
                    request=httpx.Request("POST", endpoint),
                    json={
                        "choices": [{"message": {"content": json.dumps(step, ensure_ascii=False)}}],
                        "usage": {"prompt_tokens": 100, "completion_tokens": 30},
                    },
                )
                for step in turns
            ]
            instruction = next(
                (ROOT / "tasks-gesture/dev").glob("m2m-*/instruction.md")
            ).read_text()
            with (
                patch.dict(os.environ, M2M_ENDPOINT=endpoint, M2M_JSON_SCHEMA="1"),
                patch.object(
                    httpx.AsyncClient, "post", new_callable=AsyncMock, side_effect=responses
                ) as post,
            ):
                await agent.setup(env)
                await agent.run(instruction, env, ctx)

            self.assertEqual(post.await_count, 3)
            self.assertEqual(ctx.n_input_tokens, 300)
            self.assertEqual(ctx.n_output_tokens, 90)
            self.assertEqual(ctx.metadata["image_requests"], 2)
            self.assertEqual(
                ctx.metadata["react"], {"turns": 3, "exec_calls": 3, "schema_retries": 1}
            )
            self.assertEqual(
                public_metadata(ctx.metadata)["react"],
                {"turns": 3, "exec_calls": 3, "schema_retries": 1},
            )
            submitted = json.loads(uploaded["/app/output/answer.json"])
            self.assertEqual(submitted["facts"], {"动作": "双指滑动", "方向": "右"})

    async def test_antigravity_native_and_react_stage_isolated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            native = AntigravityNative(
                logs_dir=dest, model_name="gemini-4-carbon-high", skip_model_parsing=True
            )
            ctx = AgentContext()
            env = AsyncMock()
            video_bytes = b"silent-h264-clip"

            async def download_video(source_path, target_path):
                self.assertEqual(source_path, "/app/input.mp4")
                self.assertNotIn(str(ROOT), str(target_path))
                target_path.write_bytes(video_bytes)

            uploaded = {}

            async def upload_file(source_path, target_path):
                uploaded[target_path] = Path(source_path).read_text(encoding="utf-8")

            env.download_file.side_effect = download_video
            env.upload_file.side_effect = upload_file
            fake_agy_out = {
                "structured_output": {"text": "猫", "facts": {"词义": "猫"}},
                "usage": {"input_tokens": 1200, "output_tokens": 40},
            }
            instruction = next((ROOT / "tasks-words/dev").glob("m2m-*/instruction.md")).read_text()
            with (
                patch("m2m.agentic._agy_binary", return_value="/usr/local/bin/agy"),
                patch("m2m.agentic._agy_version", return_value="agy-test"),
                patch(
                    "m2m.agentic.run_agy_sandboxed",
                    new_callable=AsyncMock,
                    return_value=fake_agy_out,
                ) as agy_call,
            ):
                await native.setup(env)
                await native.run(instruction, env, ctx)

            work_dir = agy_call.await_args.args[0]
            self.assertNotIn(str(ROOT), str(work_dir))
            self.assertEqual(ctx.metadata["video_requests"], 1)
            self.assertEqual(ctx.metadata["media_sha256"], hashlib.sha256(video_bytes).hexdigest())
            self.assertEqual(
                json.loads(uploaded["/app/output/answer.json"])["facts"], {"词义": "猫"}
            )
            self.assertEqual(AntigravityReAct.name(), "m2m-react")
