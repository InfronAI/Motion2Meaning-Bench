"""Do not consult any reader files outside disposable test directories."""

import json
import random
import tempfile
import unittest
from pathlib import Path

from experiments import reading_order as experiment
from m2m import reading_order as order
from m2m.blind import _load, checked_study, make_packs, summarize_readers
from m2m.panel import coordinate


class OrderingTest(unittest.TestCase):
    def test_edge_counts_by_enumeration_and_unrestricted_symmetry(self):
        for n in range(2, 13, 2):
            for limit in range(1, min(3, n // 2) + 1):
                self.assertEqual(
                    experiment.pair_counts(n, limit), experiment.enumerate_counts(n, limit)
                )
            count, matrix = experiment.exact("shuffle", n)
            for i, row in enumerate(matrix):
                self.assertEqual(row[i], 0)
                self.assertEqual(set(row) - {0}, {count // (n - 1)})
        # An obligatory gap in a four-clip packet gives away the other position.
        self.assertEqual(experiment.pair_counts(4, 2)[0], 1)
        self.assertEqual(experiment.exact("spaced", 4)[0], 3)
        self.assertEqual(experiment.exact("half", 12)[0], 1)

    def test_side_precedence_and_spacing_at_each_size(self):
        rng = random.Random(75)
        for n in [2, 4, 6, 8, 10, 12, 16, 24, 36, 48, 60]:
            limit = 3 if n >= 12 else 2 if n >= 6 else 1
            seen = set()
            for _ in range(120):
                pages, attempts = order.triplet(n, rng)
                self.assertEqual(len(pages), 3)
                self.assertTrue(all(1 <= i <= 256 for i in attempts))
                for page in pages:
                    self.assertEqual(sorted(page), list(range(n)))
                for i in range(0, n, 2):
                    offsets = [p.index(i + 1) - p.index(i) for p in pages]
                    self.assertTrue(min(offsets) < 0 < max(offsets))
                    self.assertGreaterEqual(min(map(abs, offsets)), limit)
                    seen.add(tuple(k < 0 for k in offsets))
            self.assertEqual(len(seen), 6)

    def test_invalid_size_or_stuck_draws_fail_closed(self):
        class NoShuffle(random.Random):
            def shuffle(self, seq):
                pass

        for n in [0, 1, 11, -2]:
            with self.assertRaises(ValueError):
                order.triplet(n, random.Random(7))
        with self.assertRaisesRegex(ValueError, "No packets"):
            order.triplet(12, NoShuffle(22))
        rows = {"a": {"pair": "p", "side": "A"}}
        for names in ([], ["a"], ["a", "a"]):
            with self.assertRaises(ValueError):
                order.paired_names(rows, names)

    def test_legacy_and_spaced_packs_and_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            original = Path(temp) / "legacy"
            make_packs(original, "dev")
            old = coordinate(original, init=True)
            self.assertEqual(old["order"]["design"], "shuffle")
            self.assertEqual(old["study"], coordinate(original)["study"])
            study = Path(temp) / "spaced"
            self.assertEqual(make_packs(study, "dev", space_pairs=True)["judgments"], 108)
            initial = coordinate(study, init=True, desk=True)
            self.assertEqual(initial["order"]["design"], "spaced-v1")
            self.assertNotIn("analysis", initial)
            self.assertNotIn("by_order", initial)
            self.assertTrue(all(not r["same_first"] for r in initial["order"]["by_role"]))
            self.assertTrue(
                all(
                    r["min_distance"] >= 2
                    for r in initial["order"]["by_role"]
                    if r["family"] == "digits"
                )
            )
            path = study / "coordinator.json"
            manifest = _load(path)
            first = manifest["packets"][0]
            self.assertNotIn("spaced-v1", (study / "words-lip-1.html").read_text())
            self.assertFalse(summarize_readers(study)["complete"])
            del first["order"]
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "mixed"):
                checked_study(study)
            first["order"] = "spaced-v1"
            # Copy the order, keep all randomized item keys and complete coverage.
            for packet in manifest["packets"][1:3]:
                packet["items"] = dict(zip(packet["items"], first["items"].values(), strict=True))
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "direction"):
                checked_study(study)
            # Removing all tags does not turn this into the original roster.
            for packet in manifest["packets"]:
                del packet["order"]
            path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                coordinate(study)

    def test_equal_weight_per_clip_excludes_unanimous_order(self):
        # On the first pair the order varies. On the second, the easier side
        # always comes first. Raw counts and the same-clip comparison disagree.
        bank = {"A1": "猫", "B1": "鸟", "A2": "满", "B2": "软"}
        rows = {
            name: {
                "side": name[0],
                "pair": name[1],
                "profile": "words-v1",
                "target": "词义",
                "rules": {"slots": ["词义"]},
                "facts": {"词义": bank[name]},
            }
            for name in ["A1", "B1", "A2", "B2"]
        }
        cases = {"words": rows}
        packets = {
            i: {
                "family": "words",
                "mode": "sign",
                "take": 1,
                "id": i,
                "items": dict(enumerate(names)),
            }
            for i, names in enumerate(
                [
                    ["A1", "A2", "B1", "B2"],
                    ["A1", "A2", "B2", "B1"],
                    ["B1", "A2", "A1", "B2"],
                ]
            )
        }
        responses = {
            i: {k: (bank[k] if k in hits else None, False) for k in rows}
            for i, hits in enumerate([("A1", "A2"), ("B1", "A2"), ("A1", "A2")])
        }
        (summary,) = order.audit(cases, packets)["by_role"]
        self.assertEqual((summary["same_first"], summary["adjacent"]), (1, 1))
        (r,) = order.compare(cases, packets, responses)["words"]
        self.assertEqual((r["first_correct"], r["later_correct"], r["appearances"]), (4, 2, 6))
        self.assertEqual((r["comparable"], r["clips"]), (2, 4))
        self.assertEqual((r["first_rate"], r["later_rate"], r["delta_pp"]), (0.25, 0.75, 50))
        packets[2]["items"] = packets[0]["items"]
        (r,) = order.compare(cases, packets, responses)["words"]
        self.assertEqual(r["comparable"], 0)
        self.assertIsNone(r["delta_pp"])
        self.assertIsNone(r["first_rate"])
        self.assertIsNone(r["later_rate"])

    def test_report_pins_design_and_all_lengths(self):
        from hashlib import sha256

        report = json.loads(experiment.REPORT.read_text())
        self.assertEqual(
            report["protocol_sha256"], sha256(experiment.PLAN.read_bytes()).hexdigest()
        )
        self.assertEqual(report["triplets_per_cell"], 4096)
        self.assertEqual(list(map(int, report["sizes"])), list(experiment.SIZES))
        for key, group in report["sizes"].items():
            n = int(key)
            self.assertEqual(set(group), set(experiment.METHODS))
            self.assertEqual(group["half"]["best_mean"], 1)
            self.assertAlmostEqual(group["shuffle"]["best_mean"], 1 / (n - 1))
            s = group["spaced"]
            self.assertEqual(s["same_first"], 0)
            self.assertLess(s["best_max"], 1)
            self.assertEqual(s["appearances"], 3 * 4096 * n // 2)
            if n >= 6:
                self.assertEqual(s["adjacent"], 0)
            if n >= 12:
                self.assertEqual(s["one_between"], 0)
