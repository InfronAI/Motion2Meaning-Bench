import base64
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.run import plan_jobs
from experiments.serve_mlx import MODEL, decode_request, model_files, verify_weights
from m2m.catalog import ROOT


class ExperimentTest(unittest.TestCase):
    def test_multi_scene_plan_keeps_names_and_checks_each_combination(self):
        plan = plan_jobs(["tasks", "tasks-controlled"], ["native", "examples"], ["test"], "check")
        self.assertEqual(plan[0], ("native", Path("tasks/test"), "check-native-test"))
        self.assertEqual(
            plan[-1], ("examples", Path("tasks-controlled/test"), "check-matched-examples-test")
        )
        for suites, agents in (
            (["tasks-lip", "tasks"], ["board"]),
            (["tasks", "tasks-sign"], ["trace"]),
            (["tasks-sign", "tasks-sign"], ["native"]),
            (["tasks-gesture", "tasks-lip"], ["example-left"]),
        ):
            with self.subTest(suites=suites), self.assertRaises(ValueError):
                plan_jobs(suites, agents, ["dev"], "check")

    def test_dry_run_counts_real_indexes_without_a_model(self):
        with TemporaryDirectory() as folder:
            out = subprocess.check_output(
                [
                    sys.executable,
                    ROOT / "experiments/run.py",
                    "--dry-run",
                    "--suite",
                    "tasks-lip",
                    "tasks-csl",
                    "--suite",
                    "tasks-sign",
                    "tasks-gesture",
                    "--agent",
                    "native",
                    "board",
                    "--split",
                    "dev",
                    "--prefix",
                    "pilot",
                ],
                cwd=folder,
            )
        plan = json.loads(out)
        self.assertEqual(plan["trials"], 112)
        self.assertEqual(len(plan["jobs"]), 8)
        self.assertEqual(plan["jobs"][0]["name"], "pilot-lip-native-dev")
        self.assertEqual(plan["jobs"][-1]["path"], "tasks-gesture/dev")
        self.assertEqual(plan["jobs"][-1]["agent"], "BoardAgent")

    def test_replay_covers_archived_gesture_and_digit_images_without_jobs(self):
        from m2m.dashboard import Library
        from scripts.replay_media import collect, published_inputs

        library = Library([ROOT / "tasks-gesture", ROOT / "tasks-digits"], jobs=None)
        requests = list(published_inputs(library))
        digests, methods = collect(requests)
        self.assertGreater(len(requests), len(digests))
        self.assertEqual(set(digests), set(library.tasks))
        self.assertEqual(list(methods.values()).count("trace"), 32)
        self.assertEqual(list(methods.values()).count("board"), 112)
        key, meta = requests[0]
        for changed in (
            dict(meta, media_sha256="different"),
            dict(meta, board=not meta.get("board")),
        ):
            with self.assertRaisesRegex(ValueError, "Inconsistent"):
                collect([(key, meta), (key, changed)])

    def test_exactly_one_user_turn_with_one_inline_clip_or_image(self):
        for key, mime, extension in (
            ("video_url", "video/mp4", ".mp4"),
            ("image_url", "image/png", ".png"),
        ):
            body = base64.b64encode(b"media").decode()
            media = {"type": key, key: {"url": f"data:{mime};base64,{body}"}}
            turn = {"role": "user", "content": [media, {"type": "text", "text": "test"}]}
            payload = {"messages": [turn], "model": MODEL}
            self.assertEqual(decode_request(payload), (extension, b"media", "test"))
            for changes in (
                {"model": "other"},
                {"temperature": 1},
                {"n": 2},
                {"messages": [turn, turn]},
            ):
                with self.assertRaises(ValueError):
                    decode_request(dict(payload, **changes))
            media[key]["url"] = "https://example.invalid/video.mp4"
            with self.assertRaises(ValueError):
                decode_request(payload)

    def test_model_manifest_is_pinned(self):
        expected = model_files()
        self.assertEqual(len(expected), 14)
        self.assertIn("video_preprocessor_config.json", expected)
        self.assertIn("model.safetensors", expected)
        self.assertIn("tokenizer.json", expected)
        with TemporaryDirectory() as tmp:
            for filename, digest in expected.items():
                self.assertEqual(Path(filename).name, filename)
                self.assertRegex(digest, r"^[a-f0-9]{64}$")
                (Path(tmp) / filename).write_text("different")
            with self.assertRaises(ValueError):
                verify_weights(Path(tmp))
