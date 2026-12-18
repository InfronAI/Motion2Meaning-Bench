"""Adapter receipts, frame budgets and backwards compatibility of archived runs."""

import asyncio
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from experiments import serve_cuda, serve_mlx
from m2m.agentic import _step, run_agy_sandboxed
from m2m.catalog import ROOT, read_index
from m2m.observations import ADAPTER_VERSION, checked_calls, fingerprint, observed, trial_protocol
from m2m.report import public_metadata, summarize_run


class TurnRecordingTests(unittest.TestCase):
    def test_calls_are_canonical_digests_and_only_public_fields_are_copied(self):
        request = {"prompt": "private prompt", "model": "example"}
        call = observed("http", request, "raw answer", True)
        self.assertEqual(call["request_sha256"], fingerprint(dict(reversed(request.items()))))
        public = public_metadata({"api_key": "hidden", "calls": [call]})
        for secret in ("hidden", "raw answer", "private prompt"):
            self.assertNotIn(secret, json.dumps(public))
        for change in (
            {"prompt": "hidden"},
            {"request_sha256": "bad"},
            {"schema_requested": 1},
            {"transport": "unknown"},
            {"action": "secret"},
            {"exit_code": True},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                public_metadata({"calls": [dict(call, **change)]})
        for calls in ([], [call] * 4, [call, dict(call, schema_requested=False)]):
            with self.assertRaises(ValueError):
                checked_calls(calls)

    def test_react_observations_are_consistent_with_tool_use(self):
        call = observed("agy", "query", "reply", True)
        tool = dict(
            call,
            action="python",
            code_sha256=fingerprint("redacted"),
            exit_code=0,
            image_sha256=fingerprint("image"),
            observation_sha256=fingerprint("output"),
        )
        trial = {
            "agent": "m2m-react",
            "version": ADAPTER_VERSION,
            "metadata": {
                "calls": [tool, dict(call, action="submit")],
                "react": {"turns": 2, "exec_calls": 3},
                "image_requests": 2,
            },
        }
        self.assertEqual(trial_protocol(trial), ("agy", True))
        for change in (
            {"image_requests": 1},
            {"react": {"turns": 1}},
            {"calls": [dict(call, action="python"), dict(call, action="submit")]},
            {"calls": [dict(tool, action="submit"), dict(call, action="submit")]},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial_protocol(dict(trial, metadata=dict(trial["metadata"], **change)))

    def test_reject_mixed_or_unaccounted_new_runs_and_over_budget_samples(self):
        rows = read_index(ROOT / "tasks-words/dev")
        trials = json.loads((ROOT / "reports/runs/qwen3vl-words-native-dev.json").read_text())[
            "run"
        ]["trials"]
        self.assertTrue(summarize_run(rows, trials, "suite")["complete"])
        for trial in trials:
            trial["version"] = ADAPTER_VERSION
            trial["metadata"]["calls"] = [observed("http", {}, trial["answer"], False)]
        self.assertTrue(summarize_run(rows, trials, "suite")["complete"])
        for what in ("missing", "wrong_answer", "added_call", "exceeded", "unobserved", "mixed"):
            sample = deepcopy(trials)
            meta = sample[-1]["metadata"]
            if what == "missing":
                del meta["calls"]
            elif what == "wrong_answer":
                sample[-1]["answer"] += " "
            elif what == "added_call":
                meta["calls"] *= 2
            elif what == "exceeded":
                meta["inference"]["sampled_frames"] = 33
            elif what == "unobserved":
                del meta["inference"]["sampled_frames"]
            else:
                meta["calls"][0]["schema_requested"] = True
            with self.subTest(what=what), self.assertRaises(ValueError):
                summarize_run(rows, sample, "suite")

    def test_local_servers_never_silently_ignore_schema_requests(self):
        for decoder, args in (
            (serve_mlx.decode_request, ()),
            (serve_cuda.decode_request, ("model",)),
        ):
            with self.assertRaisesRegex(ValueError, "response_format"):
                decoder({"response_format": {"type": "json_schema"}}, *args)

    def test_cuda_sampling_limit_is_applied_then_checked(self):
        proc = SimpleNamespace(
            video_processor=SimpleNamespace(max_frames=64, temporal_patch_size=2)
        )
        options = serve_cuda.video_options(proc, "test.mp4", 8, 32)
        self.assertTrue(options["do_sample_frames"])
        self.assertEqual(proc.video_processor.max_frames, 32)
        for steps in (0, 16, 17):
            inputs = {"video_grid_thw": [[SimpleNamespace(item=lambda steps=steps: steps)]]}
            if steps == 16:
                self.assertEqual(serve_cuda.observed_frames(inputs, proc, 32), 32)
            else:
                with self.assertRaises(ValueError):
                    serve_cuda.observed_frames(inputs, proc, 32)
        with self.assertRaises(ValueError):
            serve_cuda.observed_frames({}, proc, 32)
        with self.assertRaises(ValueError):
            serve_cuda.video_options(SimpleNamespace(), "test.mp4", 8, 32)

    def test_pyav_keeps_timestamps_and_samples_only_once(self):
        metadata = SimpleNamespace(frames_indices=[0, 4, 8, 12])
        sampler = Mock(return_value=metadata.frames_indices)
        video = SimpleNamespace(sample_frames=sampler, max_frames=64)
        proc = SimpleNamespace(video_processor=video)
        frames = [object()] * 4

        def load(path, *, backend, sample_indices_fn):
            self.assertEqual((path, backend, video.max_frames), ("clip.mp4", "pyav", 4))
            self.assertEqual(sample_indices_fn(metadata), metadata.frames_indices)
            return frames, metadata

        with patch.dict(
            "sys.modules", {"transformers.video_utils": SimpleNamespace(load_video=load)}
        ):
            args = serve_cuda.video_options(proc, "clip.mp4", 2, 4, "pyav")
            sampler.assert_called_once_with(metadata=metadata, fps=2.0)
            self.assertFalse(args["do_sample_frames"])
            self.assertIs(args["video_metadata"][0], metadata)
            self.assertIs(args["videos"][0], frames)
            frames.pop()
            with self.assertRaisesRegex(ValueError, "frames"):
                serve_cuda.video_options(proc, "clip.mp4", 2, 4, "pyav")
            frames.extend([None, None])
            metadata.frames_indices.append(16)
            with self.assertRaisesRegex(ValueError, "frames"):
                serve_cuda.video_options(proc, "clip.mp4", 2, 4, "pyav")

    def test_malformed_action_consumes_a_turn(self):
        for raw in ("", "invalid", "[]", "0", "null", "not {json}"):
            self.assertEqual(_step(raw), {})
        self.assertEqual(_step('{"action":"submit"}'), {"action": "submit"})


class TimeoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_kill_cleanup_and_do_not_retry(self):
        for error in (TimeoutError, asyncio.CancelledError):
            proc = Mock(returncode=None)
            proc.communicate = AsyncMock(side_effect=[error(), (b"", b"")])
            with (
                tempfile.TemporaryDirectory() as tmp,
                patch("m2m.agentic._agy_binary", return_value="agy"),
                patch(
                    "m2m.agentic.asyncio.create_subprocess_exec",
                    new_callable=AsyncMock,
                    return_value=proc,
                ) as start,
            ):
                with self.assertRaises(error):
                    await run_agy_sandboxed(tmp, "test", "query", schema={"type": "object"})
                start.assert_awaited_once()
                proc.kill.assert_called_once()
                self.assertEqual(proc.communicate.await_count, 2)
                self.assertFalse((Path(tmp) / "_schema.json").exists())
