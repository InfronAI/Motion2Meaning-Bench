"""Pixel-level regression tests for the optional marker-free writing variants."""

import math
import tempfile
import unittest
from pathlib import Path

from experiments.pen_stress import CONDITIONS, Counts, variations
from m2m.audit import audit
from m2m.build import build, check
from m2m.catalog import ROOT, messages, read_index
from m2m.kinematics import H, W, contact, frames
from m2m.prompts import stylus_tool
from m2m.report import public_metadata
from m2m.synthetic import controlled_motion, matched_lengths
from m2m.web import trajectory
from scripts.replay_media import collect


class PenTests(unittest.TestCase):
    def test_equal_duration_unmarked_pixels_and_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "both"
            self.assertEqual(build(messages()[:2], folder, controlled=True, kinematic=True), 2)
            suite = folder / "dev"
            self.assertEqual(check(suite), 2)
            data = audit(suite)
            self.assertEqual(data["profile"], "kinematic-matched-v1")
            self.assertEqual(data["pairs_with_different_lengths"], 0)
            self.assertLessEqual(data["contact_errors"], 2)
            self.assertLess(data["mean_error_px"], 1)
            rows = read_index(suite)
            r = rows[0]
            directory = suite / r["name"]
            instruction = (directory / "instruction.md").read_text()
            self.assertEqual(stylus_tool(instruction), "kinematics.py")
            path = directory / "environment/input.mp4"
            points = trajectory(path, r["sha256"], r["profile"])["points"]
            self.assertGreater(sum(p is not None for p in points), 20)
            self.assertTrue(all(p is None for p in trajectory(path, r["sha256"])["points"]))
            truth = controlled_motion(r["text"], r["pair"], matched_lengths(rows)[r["pair"]])
            sampled = 0
            for frame, ((x, y), lift) in zip(frames(path), truth, strict=True):
                if lift or sampled >= 5:
                    continue
                variants = dict(variations(frame))
                self.assertEqual(tuple(variants), CONDITIONS)
                for name in ("mirror", "fade", "mirror_fade"):
                    measured = contact(variants[name], adaptive=True)
                    expected = (W - 1 - x if name.startswith("mirror") else x, y)
                    self.assertIsNotNone(measured)
                    self.assertLess(math.dist(measured, expected), 2)
                self.assertIsNone(contact(variants["flatten"], adaptive=True))
                sampled += 1
            self.assertEqual(sampled, 5)

    def test_public_trace_routing_and_legacy_replay(self):
        for family in ("tasks", "tasks-controlled", "tasks-words", "tasks-digits"):
            path = ROOT / family / "dev"
            r = next(x for x in read_index(path) if x["mode"] == "write")
            self.assertEqual(
                stylus_tool((path / r["name"] / "instruction.md").read_text()), "trace.py"
            )
        self.assertIsNone(stylus_tool("Human inkless writing"))
        meta = {"media_sha256": "a" * 64, "image_requests": 1}
        new = public_metadata(dict(meta, stylus_tool="kinematics.py"))
        _, methods = collect(
            [("old", meta), ("new", new), ("movie", dict(meta, board={"tiles": 16}))]
        )
        self.assertEqual(methods, {"old": "trace", "new": "kinematic", "movie": "board"})
        for invalid in (dict(new, board=True), dict(meta, stylus_tool="other.py")):
            with self.assertRaises(ValueError):
                collect([("foo", invalid)])
        self.assertIsNone(contact(bytes(W * H), adaptive=True))
        self.assertIsNone(contact(bytes([255]) * W * H, adaptive=True))

    def test_misses_are_never_localization_successes(self):
        counts = Counts()
        for truth, found in [(None, (0, 0)), ((1, 0), None), ((0, 0), (2, 0)), ((1, 0), (4, 0))]:
            counts.add(truth, found)
        self.assertEqual(
            counts.result(3),
            {
                "false_contact": 1,
                "missed_contact": 1,
                "within_2px": 1,
                "mean_error_px_on_hits": 2.5,
            },
        )
        self.assertIsNone(Counts().result(0)["mean_error_px_on_hits"])
