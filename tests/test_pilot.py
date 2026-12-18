"""Strictly disposable material-review and number-error fixtures."""

import json
import tempfile
import unittest
from pathlib import Path

from m2m.adjudication import FORM, decisions
from m2m.pilot import number_errors


class TestPilot(unittest.TestCase):
    def test_separate_overlapping_groups_and_different_independent_takes(self):
        rows = {}
        votes = {}
        for side, number, answers in (("A", "011", ("101", "101")), ("B", "101", (None, "11"))):
            for take, answer in enumerate(answers, 1):
                name = side + str(take)
                rows[name] = {
                    "mode": "sign",
                    "pair": "one",
                    "take": take,
                    "side": side,
                    "dimension": "order",
                    "facts": {"号码": number},
                }
                votes[name] = [(answer, False)] * 2 + [(None, False)]
        stats = number_errors(rows, votes)
        self.assertEqual(stats["sign"], stats["order-3"])
        self.assertEqual(stats["repeat"], stats["position-1"])
        self.assertEqual(stats["leading_zero"], stats["adjacent"])
        self.assertEqual(stats["adjacent"]["clips"], 2)
        self.assertEqual(stats["all"]["same_wrong_answer"], 1)
        self.assertEqual(stats["all"]["both_wrong"], 2)
        self.assertEqual(stats["all"]["other_side"], 2)
        self.assertEqual(stats["all"]["no_majority"], 1)
        self.assertEqual(stats["all"]["wrong_length"], 1)
        self.assertEqual(stats["all"]["abstained"], 6)
        self.assertNotIn("011", json.dumps(stats))
        del rows["A2"]
        with self.assertRaisesRegex(ValueError, "both recordings"):
            number_errors(rows, votes)

    def test_review_choices_bound_to_round_and_unresolved_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "review.json"
            doc = {
                "version": FORM,
                "round": "this",
                "decisions": {"id": {"reason": "ambiguity", "action": "consult"}},
            }
            file.write_text(json.dumps(doc))
            self.assertEqual(decisions(file, "this", {"id"}), doc["decisions"])
            for key, issues in (("other", {"id"}), ("this", set())):
                with self.assertRaises(ValueError):
                    decisions(file, key, issues)
            for change in ({"reason": None}, {"action": "alter score"}, {"notes": "not allowed"}):
                doc["decisions"]["id"] = {"reason": "ambiguity", "action": "consult", **change}
                file.write_text(json.dumps(doc))
                with self.assertRaises(ValueError):
                    decisions(file, "this", {"id"})
