"""Read-only archive integrity, per-suite views, and prospective sensitivity."""

import json
import shutil
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from experiments.analyze_core import check_fields, checked_records, grade, sequences
from experiments.core_probe import tile_order
from experiments.planning import conditional_power, power
from m2m import evidence
from m2m.catalog import ROOT, read_index
from m2m.dashboard import Library
from scripts.verify_core import same, verify_batch


class DiagnosticArchiveTest(unittest.TestCase):
    def setUp(self):
        self.lib = Library([ROOT / "tasks-words/dev"], jobs=None)
        self.key = next(iter(self.lib.suites))

    def test_only_tokens_and_responses_from_the_requested_suite(self):
        self.assertEqual(evidence.available(self.lib), [self.key])
        panel = evidence.panel(self.lib, self.key)
        self.assertEqual(panel["inputs"].keys(), self.lib.tasks.keys())
        self.assertEqual(set(panel["models"]), {"qwen", "smol", "intern"})
        for entries in panel["models"].values():
            self.assertEqual(entries["board-json"]["trials"].keys(), self.lib.tasks.keys())
        self.assertEqual(len(panel["models"]["qwen"]["middle-json"]["trials"]), 8)
        self.assertEqual(
            panel["models"]["intern"]["blank-json"]["crossed"]["three_way"]["exact"], 1
        )
        ids = set(self.lib.tasks)
        for conditions in (panel["models"]["qwen"], panel["choice"] or {}):
            for c in conditions.values():
                self.assertTrue(c["trials"].keys() <= ids)
        with self.assertRaises(KeyError):
            evidence.panel(self.lib, "not-a-suite")
        no_snapshots = Library([ROOT / "tasks-words/dev"], jobs=None, snapshots=None)
        self.assertFalse(evidence.available(no_snapshots))
        for split, model in (("../test", "qwen"), ("dev", "../other")):
            with self.assertRaises(ValueError):
                evidence.file_pair(split, model)

    def test_mutated_or_incomplete_archives_are_refused(self):
        summary, raw = evidence.file_pair("dev", "qwen")
        with tempfile.TemporaryDirectory() as tmp, patch.object(evidence, "DIRECTORY", Path(tmp)):
            data = json.loads(summary.read_text())
            data["words"]["board-json"]["by_mode"]["lip"]["exact"] += 1
            (Path(tmp) / summary.name).write_text(json.dumps(data))
            file = Path(tmp) / raw.name
            shutil.copyfile(raw, file)
            with self.assertRaisesRegex(ValueError, "Stale"):
                evidence.panel(self.lib, self.key)
            record = json.loads(raw.read_text().splitlines()[0])
            file.write_text(json.dumps(record) + "\n")
            with self.assertRaisesRegex(ValueError, "Unexpected diagnostic archive"):
                evidence.panel(self.lib, self.key)
            with self.assertRaisesRegex(ValueError, "Missing response"):
                list(checked_records(file, "dev", {}))
            file.write_text(json.dumps(dict(record, secret="do not publish")) + "\n")
            with self.assertRaisesRegex(ValueError, "extra diagnostic fields"):
                list(checked_records(file, "dev", {}))
            file.unlink()
            file.symlink_to(raw)
            with self.assertRaisesRegex(ValueError, "local diagnostic file"):
                evidence.read_data(file)
        with self.assertRaises(ValueError):
            same({"calls": 0}, {"calls": False}, "example")
        with self.assertRaises(ValueError):
            check_fields(None, {})

    def test_reproduce_panel_without_model(self):
        result = verify_batch("dev", "smol")
        self.assertEqual(result["requests"], 72)
        self.assertEqual(result["words"]["board-json"]["crossed"]["six_of_six"]["n"], 2)
        self.assertEqual(sorted(tile_order("shuffle-json")), list(range(16)))
        self.assertEqual(tile_order("middle-json"), [8] * 16)

    def test_post_hoc_arabic_digit_sensitivity_does_not_repair_the_score(self):
        cases = [r for r in read_index(ROOT / "tasks-digits/dev") if r["mode"] == "lip"]
        rows = [grade(r, "board-text", " ".join(r["facts"]["号码"])) for r in cases]
        self.assertFalse(any(r["valid"] for r in rows))
        d = sequences(rows)
        self.assertEqual(d["edits"], d["reference_digits"])
        self.assertEqual(d["exact"], 0)
        self.assertEqual(d["relaxed_all_lengths"]["exact_pairs"], 4)
        for raw in ("12345", "12.3", "号码 12", "(12)", "①"):
            self.assertIsNone(grade(cases[0], "board-text", raw)["relaxed_digits"])


class PlanningTest(unittest.TestCase):
    def test_exact_rejection_probability_against_small_enumeration(self):
        self.assertEqual(conditional_power(5, 1), 0)
        self.assertEqual(conditional_power(6, 1), 1)
        self.assertEqual(conditional_power(6, 0.5), 1 / 32)
        # With six contrasts the only rejections are six changes in one direction.
        for d, r in product([0, 0.2, 0.7, 1], [0, 0.5, 0.75, 1]):
            self.assertAlmostEqual(power(6, d, r), (d * r) ** 6 + (d * (1 - r)) ** 6)
        self.assertLessEqual(power(48, 0.4, 0.5), 0.05)
        self.assertLess(power(80, 0.4, 0.75), 0.8)
        self.assertGreater(power(84, 0.4, 0.75), 0.8)
        with self.assertRaises(ValueError):
            power(-1, 0.2, 0.75)
