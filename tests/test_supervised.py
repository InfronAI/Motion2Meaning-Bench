"""Small, deterministic checks for the dev-supervised comparison."""

import json
import math
import unittest
from copy import deepcopy

from m2m.catalog import ROOT
from m2m.dashboard import Suite
from m2m.motion import LEVELS, classify, features, fit, sha
from m2m.report import public_metadata, track_for
from m2m.supervised import AGENT, ALGORITHM, FAMILIES, STORE, certified, model_id


def sequence(values):
    return [(bytes((v, 255 - v)),) for v in values]


class TemporalFeaturesTest(unittest.TestCase):
    def test_frame_permutations_leave_the_pooled_vector_unchanged(self):
        frames = sequence([20, 40, 60, 80, 100, 120, 140, 160])
        permuted = frames[::2] + frames[1::2]
        for order in [permuted, frames[::-1]]:
            self.assertEqual(features(frames, "pooled"), features(order, "pooled"))
            self.assertNotEqual(features(frames, "temporal"), features(order, "temporal"))
        self.assertTrue(all(x == 0 for x in features(sequence([4] * 9), "temporal")))
        with self.assertRaises(ValueError):
            features(frames[:2], "temporal")

    def test_order_only_contrast(self):
        frames = sequence([10, 20, 50, 100, 150, 200, 230, 240])
        examples = [frames, frames[::-1]]
        labels = [{"词义": "向前"}, {"词义": "向后"}]
        for variant in LEVELS:
            model = fit(examples, labels, variant, "only-dev")
            results = [classify(model, s) for s in examples]
            if variant == "temporal":
                self.assertEqual([item["facts"] for item, _ in results], labels)
                self.assertGreater(min(stats["margin"] for _, stats in results), 0)
            else:
                self.assertEqual(results[0], results[1])
                self.assertAlmostEqual(results[0][1]["margin"], 0)
            model["version"] = "different"
            with self.assertRaisesRegex(ValueError, "do not match"):
                classify(model, frames)

    def test_metadata_is_idempotent_and_discloses_only_the_classifier_diagnostics(self):
        obs = {
            "classifier": {
                "classes": 10,
                "training_clips": 20,
                "frames": 12,
                "bins": 1,
                "features": 360,
                "margin": 0.183,
                "other": "not part of the report",
            },
            "unrelated": 1,
        }
        filtered = public_metadata(obs)
        self.assertEqual(filtered["classifier"]["margin"], 0.183)
        self.assertNotIn("other", filtered["classifier"])
        self.assertNotIn("unrelated", filtered)
        self.assertEqual(public_metadata(filtered), filtered)
        for bad in [-1, math.inf, math.nan]:
            self.assertNotIn(
                "margin", public_metadata({"classifier": {"margin": bad}})["classifier"]
            )


class SupervisedProvenanceTest(unittest.TestCase):
    def test_decisions_are_bound_to_dev_and_disjoint_from_open_evaluation(self):
        self.assertEqual(track_for(AGENT, "ridge-model"), "supervised")
        for family in FAMILIES:
            dev = Suite(ROOT / family / "dev")
            test = Suite(ROOT / family / "test")
            key = next(iter(test.cases))
            self.assertTrue(set(dev.cases).isdisjoint(test.cases))
            labels = {json.dumps(r["facts"], sort_keys=True) for r in dev.cases.values()}
            for variant, size in (("pooled", 360), ("temporal", 2520)):
                name = model_id(family, variant)
                file = STORE / (name + ".json")
                spec = json.loads(file.read_text())
                self.assertEqual(spec["development_cohort"], dev.id)
                self.assertEqual(spec["algorithm_sha256"], sha(ALGORITHM))
                self.assertEqual(
                    {json.dumps(label, sort_keys=True) for label in spec["classes"]}, labels
                )
                self.assertEqual(len(spec["weights"]), len(labels))
                self.assertEqual({len(w) for w in spec["weights"]}, {size})
                meta = {
                    "classifier": {
                        "frames": test.clips[key]["frames"],
                        "classes": len(labels),
                        "features": size,
                        "bins": LEVELS[variant][-1],
                        "training_clips": dev.info["n"],
                        "margin": 0.1,
                    },
                    "media_sha256": test.cases[key]["sha256"],
                    "inference": {"revision": sha(file), "runtime": "motion-ridge-1"},
                }
                trial = {"name": key, "metadata": meta}
                self.assertTrue(certified(name, test, [trial]))
                self.assertFalse(certified(name, dev, [trial]))
                for field, sub in (
                    ("inference", "revision"),
                    ("classifier", "frames"),
                    ("classifier", "bins"),
                    ("classifier", "training_clips"),
                ):
                    changed = deepcopy(trial)
                    changed["metadata"][field][sub] = None
                    self.assertFalse(certified(name, test, [changed]))
                self.assertFalse(certified(name, test, [{"name": key, "metadata": {}}]))
        self.assertFalse(certified("unknown", test, []))
