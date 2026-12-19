import base64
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

from m2m.audit import compare_points, probe
from m2m.build import check
from m2m.catalog import ROOT, messages, read_index
from m2m.diagnostics import analyze
from m2m.grade import score
from m2m.native import BoardAgent, GestureLeftControl, TraceAgent, TraceExamples
from m2m.prompts import examples_prompt, model_prompt, replay_prompt
from m2m.synthetic import controlled_motion, matched_lengths, motion
from m2m.trace import detect
from m2m.web import cached_points


class MatchedTest(unittest.TestCase):
    def test_alignment_durations_and_cache(self):
        seen = set()
        clips = cached_points()
        differences = []
        for split, n in (("dev", 12), ("test", 36)):
            a = read_index(ROOT / "tasks" / split)
            suite = ROOT / "tasks-controlled" / split
            b = read_index(suite)
            self.assertEqual(check(suite), n)

            def common(row):
                return {k: v for k, v in row.items() if k not in ("sha256", "name", "profile")}

            self.assertCountEqual([common(r) for r in a], [common(r) for r in b])
            lengths = matched_lengths(b)
            for root, rows in (("tasks", a), ("tasks-controlled", b)):
                path = ROOT / "reports/audit" / f"{root}-{split}.json"
                stats = json.loads(path.read_text())
                self.assertEqual(stats["contact_errors"], 0)
                self.assertLess(stats["max_error_px"], 2)
                if root == "tasks-controlled":
                    self.assertEqual(stats["pairs_with_different_lengths"], 0)
                else:
                    differences.append(stats["pairs_with_different_lengths"])
                for r in rows:
                    video = ROOT / root / split / r["name"] / "environment/input.mp4"
                    self.assertNotIn(r["sha256"], seen)
                    seen.add(r["sha256"])
                    counts = stats["clips"][r["name"]]
                    self.assertEqual(counts["sha256"], r["sha256"])
                    self.assertEqual(counts["strokes"], counts["detected_strokes"])
                    self.assertEqual(len(clips[r["sha256"]]), counts["frames"])
                    self.assertEqual(sum(map(bool, clips[r["sha256"]])), counts["contacts"])
                    if root == "tasks-controlled":
                        self.assertEqual(r["profile"], "matched-v1")
                        self.assertEqual(counts["frames"], lengths[r["pair"]])
                        self.assertEqual(probe(video)["fps"], 30)
        self.assertEqual(sum(differences), 21)
        for family in ("tasks-digits", "tasks-words"):
            for split in ("dev", "test"):
                details = ROOT / "reports/audit" / f"{family}-{split}.json"
                audit = json.loads(details.read_text())["clips"]
                for r in read_index(ROOT / family / split):
                    if r["mode"] != "write":
                        self.assertNotIn(r["sha256"], clips)
                        continue
                    seen.add(r["sha256"])
                    counts = audit[r["name"]]
                    self.assertEqual(counts["strokes"], counts["detected_strokes"])
                    self.assertEqual(len(clips[r["sha256"]]), counts["frames"])
                    self.assertEqual(sum(map(bool, clips[r["sha256"]])), counts["contacts"])
        self.assertEqual(len(seen), 144)
        self.assertEqual(seen, clips.keys())

    def test_longest_controlled_clip_and_detector(self):
        suite = ROOT / "tasks-controlled/test"
        rows = read_index(suite)
        lengths = matched_lengths(rows)
        r = max(rows, key=lambda item: lengths[item["pair"]])
        n = lengths[r["pair"]]
        video = suite / r["name"] / "environment/input.mp4"
        points = list(detect(video))
        self.assertEqual(len(points), n)
        self.assertEqual(
            cached_points()[r["sha256"]],
            [[round(x * 10) for x in p] if p else None for p in points],
        )
        ref = list(controlled_motion(r["text"], r["pair"], n))
        self.assertEqual(ref, list(controlled_motion(r["text"], r["pair"], n)))
        actual = compare_points(ref, points)
        self.assertEqual(actual["contact_errors"], 0)
        self.assertEqual(actual["strokes"], actual["detected_strokes"])
        self.assertLess(actual["mean_error_px"], 1)
        with self.assertRaisesRegex(ValueError, "shorten"):
            list(controlled_motion(r["text"], r["pair"], len(list(motion(r["text"]))) - 1))


class DiagnosticTest(unittest.TestCase):
    def test_text_only_diagnostic_does_not_override_reward(self):
        row = messages()[0]
        expected = row["text"]
        for raw, failure, match in [
            ("", "empty", None),
            ("```json\n{}\n```", "fenced", None),
            ("[]", "shape", None),
            (f'{{"text":"{expected}","facts":{{"事项":"打印","事项":"打印"}}}}', "duplicate", True),
            (f'{{"text":"{expected}","text":"{expected}","facts":{{}}}}', "duplicate", None),
            (f'{{"text":"{expected}","facts":{{"数量、单位":"12"}}}}', "unknown_keys", True),
            (f'{{"text":"{expected}","facts":[]}}', "facts", True),
            (f'{{"text":"{expected}","facts":{{"事项":[]}}}}', "slot", True),
            ('{"text":"","facts":{}}', "text", None),
        ]:
            original = score(row, raw.encode())
            info = analyze(dict(row, mode="write"), {"answer": raw, "metrics": original})
            self.assertEqual((info["failure"], info["text_match"]), (failure, match))
            self.assertFalse(original["exact"])
            self.assertFalse(original["text_exact"])
        raw = json.dumps({"text": expected, "facts": row["facts"]}, ensure_ascii=False)
        valid = {"answer": raw, "metrics": score(row, raw.encode())}
        self.assertTrue(analyze(dict(row, mode="write"), valid)["text_match"])
        self.assertIsNone(analyze(dict(row, mode="sign"), valid)["text_match"])


class TraceAgentTest(unittest.IsolatedAsyncioTestCase):
    async def test_board_dispatch_and_replay_for_every_distinct_public_instruction(self):
        from m2m.scenes import BY_FAMILY

        checked = set()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for family in BY_FAMILY:
                for split in ("dev", "test"):
                    folder = ROOT / family / split
                    for row in read_index(folder):
                        instruction = (folder / row["name"] / "instruction.md").read_text()
                        classes = [BoardAgent]
                        if family == "tasks-gesture" and split == "dev":
                            classes.append(GestureLeftControl)
                        for cls in classes:
                            synthetic = row["stimulus"] == "synthetic"
                            key = (cls, instruction, synthetic)
                            if key in checked:
                                continue
                            checked.add(key)
                            with self.subTest(agent=cls.name(), family=family, mode=row["mode"]):
                                env = AsyncMock()
                                env.exec.return_value = SimpleNamespace(
                                    return_code=0, stdout='{"frames":12}'
                                )
                                agent = cls(
                                    logs_dir=dest, model_name="sample", skip_model_parsing=True
                                )
                                prompt, kind, mime, path, metadata = await agent.media(
                                    model_prompt(instruction), env, dest
                                )
                                basename = "trace" if synthetic else "board"
                                script = "trace.py" if synthetic else "storyboard.py"
                                self.assertEqual(
                                    env.upload_file.await_args.kwargs["source_path"].name, script
                                )
                                self.assertIn(
                                    "/app/" + script, env.exec.await_args.kwargs["command"]
                                )
                                self.assertEqual(
                                    (kind, mime, path.name),
                                    ("image_url", "image/png", basename + ".png"),
                                )
                                self.assertEqual(prompt, replay_prompt(cls.name(), instruction))
                                self.assertEqual(metadata[basename]["frames"], 12)
                                self.assertEqual(metadata["image_requests"], 1)
                                env.download_file.assert_awaited_once_with(
                                    source_path="/app/" + path.name, target_path=path
                                )

    async def test_in_sandbox_then_one_inline_image_request(self):
        image = b"test-image"
        for cls in (TraceAgent, TraceExamples):
            with tempfile.TemporaryDirectory() as tmp:
                env = AsyncMock()
                dest = Path(tmp)
                runtime = cls(logs_dir=dest, model_name="sample", skip_model_parsing=True)
                ctx = AgentContext()
                endpoint = "http://127.0.0.1:12345/v1/chat/completions"
                env.exec.return_value = SimpleNamespace(
                    return_code=0, stdout='{"frames":45,"strokes":3}'
                )

                async def download(source_path, target_path):
                    self.assertEqual(source_path, "/app/trace.png")
                    target_path.write_bytes(image)

                env.download_file.side_effect = download
                reply = httpx.Response(
                    200,
                    request=httpx.Request("POST", endpoint),
                    json={
                        "choices": [{"message": {"content": "arbitrary raw result"}}],
                        "m2m": {"sampled_frames": 1, "runtime": "fixture", "unrelated": "unused"},
                    },
                )
                task = next((ROOT / "tasks/dev").glob("m2m-*/instruction.md")).read_text()
                with (
                    patch.dict(os.environ, M2M_ENDPOINT=endpoint),
                    patch.object(
                        httpx.AsyncClient, "post", new_callable=AsyncMock, return_value=reply
                    ) as post,
                ):
                    await runtime.setup(env)
                    await runtime.run(task, env, ctx)
                post.assert_awaited_once()
                content = post.call_args.kwargs["json"]["messages"][0]["content"]
                self.assertEqual(
                    content[0]["image_url"]["url"],
                    "data:image/png;base64," + base64.b64encode(image).decode(),
                )
                self.assertEqual(content[1]["text"], replay_prompt(cls.name(), task))
                self.assertNotIn("File delivery", content[1]["text"])
                self.assertEqual(ctx.metadata["media_sha256"], hashlib.sha256(image).hexdigest())
                self.assertNotIn("unrelated", ctx.metadata["inference"])
                self.assertEqual(ctx.metadata["image_requests"], 1)
                self.assertEqual(ctx.metadata["trace"]["frames"], 45)
                env.exec.assert_awaited_once()
                self.assertEqual(
                    env.upload_file.await_args_list[-1].kwargs["target_path"],
                    "/app/output/answer.json",
                )
                with self.assertRaisesRegex(ValueError, "synthetic"):
                    await runtime.media("Mandarin lip reading", env, dest)
        for row in messages():
            self.assertNotIn(row["text"], examples_prompt())
