import json
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from experiments.choice import design, evaluate, per_clip, summarize


def clip(first, second):
    return per_clip(
        "甲",
        [
            {"choices": ["甲", "乙"], "order": "ascending", "logits": first},
            {"choices": ["乙", "甲"], "order": "descending", "logits": second},
        ],
    )


class ChoiceTest(unittest.TestCase):
    def test_fixed_letters_content_ties_and_hits(self):
        fixed_letter = clip([2, 0], [2, 0])
        self.assertEqual(fixed_letter["stable"], 0)
        self.assertEqual(fixed_letter["correct_margin"], 0)
        correct = clip([1, 0], [0, 1])
        wrong = clip([0, 1], [1, 0])
        self.assertEqual((correct["stable"], correct["strict"]), (1, 1))
        self.assertEqual((wrong["stable"], wrong["strict"]), (1, 0))
        tied = clip([1, 1], [0, 1])
        self.assertEqual((tied["stable"], tied["strict"], tied["first_token_ties"]), (0, 0, 1))
        stats = summarize(
            {
                ("lip", "p1"): {"A": correct, "B": wrong},
                ("lip", "p2"): {"A": correct, "B": correct},
                ("lip", "p3"): {"A": wrong, "B": wrong},
            }
        )["lip"]
        self.assertEqual((stats["matched"], stats["tied"], stats["reversed"]), (1, 1, 1))
        self.assertEqual(stats["strict_pairs"], 1)

    def test_relative_matching_need_not_yield_a_correct_pair(self):
        # Both clips favor the same content, but by different amounts.
        stats = summarize({("sign", "p"): {"A": clip([2, 0], [0, 2]), "B": clip([0, 1], [1, 0])}})[
            "sign"
        ]
        self.assertEqual((stats["matched"], stats["strict_pairs"]), (1, 0))
        with self.assertRaises(ValueError):
            summarize({("sign", "p"): {"A": clip([2, 0], [0, 2])}})
        with self.assertRaises(ValueError):
            per_clip("猫", [])

    def test_prompt_symmetry_and_incomplete_file(self):
        with tempfile.TemporaryDirectory() as folder:
            pairs = defaultdict(list)
            tmp = Path(folder)
            for row, _, prompt, case in design("dev", tmp):
                key = (case["pair"], case["mode"], row["condition"], row["order"])
                pairs[key].append(prompt)
                self.assertIn(case["text"], row["choices"])
                self.assertNotIn(case["name"], prompt)
                self.assertNotIn(case["pair"], prompt)
                self.assertNotIn("facts", prompt)
            self.assertEqual(len(pairs), 96)
            self.assertTrue(all(len(p) == 2 and p[0] == p[1] for p in pairs.values()))
            f = tmp / "calls.jsonl"
            f.write_text("")
            with self.assertRaisesRegex(ValueError, "Missing"):
                evaluate("dev", f)
            f.write_text(json.dumps(dict(row, order="wrong")))
            with self.assertRaisesRegex(ValueError, "Wrong"):
                evaluate("dev", f)
