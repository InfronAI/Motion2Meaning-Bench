import json
import unittest
from types import SimpleNamespace

from m2m.catalog import ROOT
from m2m.dashboard import Library
from m2m.leaderboard import leaderboard
from m2m.tables import markdown, tables


class LeaderboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = Library(jobs=None).refresh()

    def test_full_results_only_and_separate_tracks_per_cohort(self):
        result = leaderboard(SimpleNamespace(refresh=lambda: self.data))
        self.assertFalse(result["issues"])
        self.assertEqual(result["metric"], "pair.accuracy")
        expected = {(r["suite"], r["track"]) for r in self.data["runs"] if r["eligible"]}
        self.assertEqual({(b["suite"], b["track"]) for b in result["boards"]}, expected)
        self.assertEqual(len(result["boards"]), len(expected))
        reported = set()
        jobs = {r["id"]: r for r in self.data["runs"]}
        for board in result["boards"]:
            self.assertIn(board["track"], ("native", "agent", "supervised"))
            previous = 1
            for row in board["rows"]:
                job = jobs[row["id"]]
                self.assertNotIn(row["id"], reported)
                reported.add(row["id"])
                self.assertEqual(board["suite"], job["suite"])
                self.assertEqual(board["track"], job["track"])
                self.assertTrue(job["eligible"])
                self.assertEqual(row["overall"], job["report"]["overall"])
                self.assertEqual(row["verified_artifacts"], job["total"])
                pair = row["overall"]["pair"]
                self.assertEqual(row["correct_pairs"] / pair["n"], pair["accuracy"])
                self.assertLessEqual(pair["accuracy"], previous)
                previous = pair["accuracy"]
        self.assertEqual(reported, {k for k, r in jobs.items() if r["eligible"]})
        self.assertEqual(set(jobs) - reported, {r["id"] for r in result["excluded"]})

    def test_repeated_runs_are_kept_with_tied_ranks(self):
        data = self.data
        first = next(r for r in data["runs"] if r["id"] == "qwen3vl-examples-test")
        second = next(r for r in data["runs"] if r["id"] == "qwen3vl-trace-test")
        repeated = dict(first, id="replicate")
        fake = SimpleNamespace(refresh=lambda: dict(data, runs=[first, second, repeated]))
        (board,) = leaderboard(fake)["boards"]
        self.assertEqual([r["rank"] for r in board["rows"]], [1, 1, 3])
        self.assertEqual(board["rows"][-1]["id"], second["id"])

    def test_markdown_matches_scored_runs_and_keeps_splits_separate(self):
        board = leaderboard(SimpleNamespace(refresh=lambda: self.data))
        counts = json.loads((ROOT / "reports/inventory.json").read_text())
        test = tables(board, counts)
        dev = tables(board, counts, "dev")
        self.assertIn("[Native](runs/qwen3vl-lip-native-test.json)", test["Lip reading and transcription"])
        self.assertIn("0/32 | 155.2% | 17/32", test["Lip reading and transcription"])
        self.assertIn("0/24 | 23/24 | 1/24 | 0/24", test["Three ways to express the same message"])
        self.assertIn("8/30 | 5/30 | 3/30", test["Sign language and camera angle"])
        self.assertIn("2/30 | 3/30 | 11/30", test["Development-set supervision"])
        self.assertIn("10.0% | 17.8% | 33/60", test["Duration control"])
        self.assertNotIn("-dev.json", markdown(test, "test"))
        self.assertNotIn("-test.json", markdown(dev, "dev"))
        self.assertNotIn("Duration control", dev)
        self.assertNotIn("Development-set supervision", dev)
        with self.assertRaises(ValueError):
            tables(dict(board, issues=["damaged snapshot"]), counts)
