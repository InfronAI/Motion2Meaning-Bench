import json
import unittest
from typing import ClassVar

from m2m.diagnostics import analyze, diagnostic_summary
from m2m.grade import score
from m2m.report import public_metadata


def trial(name, facts, row):
    raw = json.dumps({"text": row["text"], "facts": facts}, ensure_ascii=False)
    return {"name": name, "answer": raw, "metrics": score(row, raw.encode())}


class DiagnosticsTest(unittest.TestCase):
    row: ClassVar = {
        "mode": "write",
        "text": "在东门见面",
        "facts": {"事项": "见面", "方向": "东", "地点": "门"},
        "target": "方向",
    }

    def test_field_breakdown_uses_verifier_normalization(self):
        ok = trial("a", {"事项": "会面", "地点": "东门", "否定": False}, self.row)
        bad = trial("b", {"事项": "见面", "方向": "西", "对象": "小李"}, self.row)
        invalid = trial("c", {"事项": "见面", "城市": "台北"}, self.row)
        self.assertEqual(analyze(self.row, ok)["fields"], dict.fromkeys(self.row["facts"], "match"))
        self.assertEqual(
            analyze(self.row, bad)["fields"],
            {"事项": "match", "方向": "wrong", "地点": "missing", "对象": "extra"},
        )
        self.assertEqual(analyze(self.row, invalid)["fields"], {})
        result = diagnostic_summary(dict.fromkeys("abcd", self.row), [ok, bad, invalid])
        self.assertEqual(result["graded_facts"], 2)
        self.assertEqual(result["text_only_accuracy"], 3 / 4)
        self.assertEqual(result["format_failures"], {"unknown_keys": 1})
        self.assertEqual(result["fact_fields"]["事项"]["match"], 2)
        self.assertEqual(
            result["fact_fields"]["方向"], {"match": 1, "wrong": 1, "missing": 0, "extra": 0}
        )
        self.assertEqual(result["fact_fields"]["对象"]["extra"], 1)
        self.assertEqual(result["fact_fields"]["地点"]["missing"], 1)

    def test_three_way_text_diagnostics_exclude_sign_but_count_facts(self):
        row = dict(self.row, mode="sign")
        result = diagnostic_summary({"x": row}, [trial("x", row["facts"], row)])
        self.assertIsNone(result["text_only_accuracy"])
        self.assertEqual(result["graded_facts"], 1)
        self.assertEqual(result["fact_fields"]["方向"]["match"], 1)

    def test_unrelated_agents_may_use_other_metadata_conventions(self):
        empty = {"trace": {}, "inference": {}}
        self.assertEqual(public_metadata("custom"), empty)
        self.assertEqual(public_metadata({"trace": [], "inference": "text"}), empty)

    def test_only_numbers_and_valid_media_hashes_can_be_observations(self):
        metadata = public_metadata(
            {
                "video_requests": True,
                "media_sha256": "z" * 64,
                "prompt_sha256": "abcdef12" * 8,
                "trace": {"strokes": -1, "frames": "22"},
                "inference": {
                    "revision": "test",
                    "max_tokens": 256,
                    "sampled_frames": "unavailable",
                },
            }
        )
        self.assertEqual(
            metadata,
            {
                "trace": {},
                "inference": {"revision": "test", "max_tokens": 256},
                "prompt_sha256": "abcdef12" * 8,
            },
        )


class PairReadingTest(unittest.TestCase):
    @staticmethod
    def pair(target="方向", tags=("左", "右")):
        return {
            side: {
                "pair": "p01",
                "side": side,
                "mode": "gesture",
                "take": 1,
                "text": "动作",
                "facts": {target: value},
                "target": target,
                "rules": {"slots": [target]},
            }
            for side, value in zip("AB", tags, strict=True)
        }

    def test_repeated_and_reversed_answers_are_distinct_from_format_errors(self):
        from m2m.diagnostics import contrast_diagnostics

        cases = self.pair()

        def response(name, value):
            return trial(name, {"方向": value} if value else {}, cases[name])

        for x, y, outcome, pattern in [
            ("左", "右", "both", "correct_order"),
            ("左", "左", "a_only", "same"),
            ("右", "右", "b_only", "same"),
            ("右", "左", "neither", "swapped"),
            ("上", "下", "neither", "other"),
            ("", "右", "b_only", "absent"),
        ]:
            counts, tags = contrast_diagnostics(cases, [response("A", x), response("B", y)])
            self.assertEqual(tags["A"], {"peer": "B", "outcome": outcome, "pattern": pattern})
            self.assertEqual(counts["outcomes"][outcome], 1)
            self.assertEqual(sum(counts["outcomes"].values()), 1)
            self.assertEqual(counts["target_patterns"][pattern], 1)
            self.assertEqual(counts["comparable_targets"], int(bool(x)))
        for attempts, kind in [
            ([response("A", "左")], "unavailable"),
            ([response("A", "左"), {"name": "B", "error": "timeout"}], "unavailable"),
            ([response("A", "左"), trial("B", "右", cases["B"])], "invalid"),
        ]:
            counts, tags = contrast_diagnostics(cases, attempts)
            self.assertEqual(counts["outcomes"][kind], 1)
            self.assertEqual(counts["comparable_targets"], 0)
            self.assertIsNone(tags["B"]["pattern"])
        with self.assertRaises(ValueError):
            contrast_diagnostics({"A": cases["A"]}, [])

    def test_aliases_are_consistent_and_omitted_negation_is_positive(self):
        from m2m.diagnostics import contrast_diagnostics

        cases = self.pair("词义", ("喝", "吃饭"))
        cases["A"]["rules"]["aliases"] = {"词义": {"喝水": "喝"}}
        group = [trial(k, {"词义": "喝水"}, r) for k, r in cases.items()]
        counts, _ = contrast_diagnostics(cases, group)
        self.assertEqual(counts["target_patterns"]["same"], 1)
        self.assertEqual(counts["outcomes"]["a_only"], 1)
        yes = dict(DiagnosticsTest.row, pair="n01", side="A", take=1, target="否定")
        no = dict(yes, side="B", facts={**yes["facts"], "否定": 1})
        counts, _ = contrast_diagnostics(
            {"A": yes, "B": no}, [trial("A", yes["facts"], yes), trial("B", no["facts"], no)]
        )
        self.assertEqual(counts["target_patterns"]["correct_order"], 1)

    def test_mirrored_control_rewrites_only_the_example_and_cannot_rank(self):
        from m2m.catalog import ROOT
        from m2m.prompts import left_control, replay_prompt
        from m2m.report import track_for

        name = "m2m-board-left-control"
        self.assertEqual(track_for(name, "a-real-model"), "control")
        prompts = list((ROOT / "tasks-gesture" / "dev").glob("*/instruction.md"))
        self.assertEqual(len(prompts), 12)
        for file in prompts:
            original = replay_prompt("m2m-board", file.read_text())
            changed = replay_prompt(name, file.read_text())
            diffs = [(a, b) for a, b in zip(original, changed, strict=True) if a != b]
            self.assertEqual(diffs, [("右", "左"), ("右", "左")])
        with self.assertRaises(ValueError):
            left_control("其他场景")


class ExampleControlTest(unittest.TestCase):
    def setUp(self):
        from m2m.catalog import ROOT
        from m2m.diagnostics import GESTURE_RUNS
        from m2m.prompts import replay_prompt

        instruction = next((ROOT / "tasks-gesture/dev").glob("*/instruction.md")).read_text()
        settings = {
            "model": "vision",
            "revision": "frozen",
            "runtime": "mlx",
            "version": "1",
            "complete": True,
            "coverage": "gesture",
            "split": "dev",
        }

        def record(control):
            agent = "m2m-board-left-control" if control else "m2m-board"
            key = "left" if control else "right"
            values = {"a": "右", "b": "右", "c": "右", "d": "左", "e": "左", "f": "上"}
            if control:
                values.update(b="左", c=None, d="右", e=None, f="下")
            entries = [
                {
                    "name": name,
                    "digest": name,
                    "verified_image": True,
                    "reference": {"方向": "上"},
                    "metrics": {"valid": not (name == "e" and control)},
                    "facts": {"方向": value} if value else {},
                    "metadata": {
                        "prompt_sha256": key,
                        "media_sha256": name,
                        "inference": {"max_tokens": 256},
                    },
                }
                for name, value in values.items()
            ]
            return {
                "id": GESTURE_RUNS[control],
                "agent": agent,
                "suite": "cohort",
                "state": "finished",
                "eligible": not control,
                "reasons": ["control"] if control else [],
                "planned": list(values),
                "report": dict(settings),
                "trials": entries[::-1] if control else entries,
                "prompts": {key: replay_prompt(agent, instruction)},
            }

        self.pair = record(False), record(True)

    def test_matched_by_name_and_nonempty_predictions(self):
        from m2m.diagnostics import gesture_example

        result = gesture_example(*self.pair)
        self.assertEqual((result["n"], result["comparable"]), (6, 4))
        self.assertEqual(
            result["changes"],
            {
                "same": 1,
                "right_to_left": 1,
                "left_to_right": 1,
                "absent": 1,
                "invalid": 1,
                "other": 1,
            },
        )
        self.assertEqual(result["rows"][1]["name"], "b")
        self.assertEqual(result["rows"][1]["mirrored"], "左")

    def test_refuses_unpaired_or_mismatched_inputs(self):
        from copy import deepcopy

        from m2m.diagnostics import gesture_example

        edits = (
            lambda r: r["report"].update(split="test"),
            lambda r: r["report"].update(revision="changed"),
            lambda r: r.update(eligible=True),
            lambda r: r["trials"].pop(),
            lambda r: r["trials"][0].update(verified_image=False),
            lambda r: r["trials"][0]["metadata"].update(media_sha256="different"),
            lambda r: r["trials"][0]["metadata"]["inference"].update(max_tokens=64),
            lambda r: r["prompts"].update(left=r["prompts"]["left"] + " "),
        )
        for i, edit in enumerate(edits):
            a, b = deepcopy(self.pair)
            edit(b)
            with self.subTest(i=i), self.assertRaises(ValueError):
                gesture_example(a, b)
