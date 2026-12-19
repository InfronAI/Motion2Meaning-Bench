"""Crossed design, clustered inference, output grammar and reader study regression tests."""

import itertools
import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from experiments.analyze_core import grade
from experiments.core_probe import encode_answer, vocabulary
from m2m.blind import _pair_support, make_packs, summarize_readers
from m2m.catalog import MODES, ROOT, read_index
from m2m.content import content_interval, content_keys, paired_content, source_blocks
from m2m.crossed import _histogram, crossed


def example(n, aligned=True):
    rows = []
    for i, side, mode in itertools.product(range(n), "AB", MODES):
        hit = (i < n // 2) ^ (not aligned and mode == "sign")
        rows.append(
            {
                "pair": str(i),
                "take": 1,
                "mode": mode,
                "side": side,
                "valid": 1,
                "exact": int(hit),
                "split": "test",
                "profile": "words-v1",
                "dimension": "test",
                "facts": {"词义": str(i) + side},
                "rules": {"slots": ["词义"]},
            }
        )
    return rows


class AlignmentTest(unittest.TestCase):
    def test_shared_recording_blocks_are_transitive_not_independent_samples(self):
        rows = read_index(ROOT / "tasks-digits/test")
        blocks, linked = source_blocks(rows)
        self.assertEqual(
            linked,
            {
                "fact_contrasts": 12,
                "components": 1,
                "component_sizes": [12],
                "shared_recordings": 12,
            },
        )
        self.assertEqual(len(set(blocks.values())), 1)
        self.assertEqual(source_blocks(list(reversed(rows))), (blocks, linked))
        self.assertEqual(
            content_interval([dict(r, exact=0) for r in rows])["source_linkage"], linked
        )
        self.assertEqual(source_blocks(read_index(ROOT / "tasks-words/test"))[1]["components"], 6)

    def test_same_margins_and_pair_totals_can_mask_different_alignment(self):
        a, b = crossed(example(4)), crossed(example(4, False))
        self.assertEqual(a["by_mode"], b["by_mode"])
        self.assertEqual(a["three_way"]["exact"], 4)
        self.assertEqual(b["three_way"]["exact"], 0)
        self.assertEqual(a["six_of_six"]["exact"], 2)
        self.assertEqual(b["six_of_six"]["exact"], 0)
        self.assertEqual(a["alignment"]["sign"]["distribution"], {"0": 4, "2": 16, "4": 4})
        self.assertAlmostEqual(a["alignment"]["sign"]["p_two_sided"], 1 / 3)
        self.assertEqual(a["alignment"]["sign"]["expected"], 2)
        self.assertEqual(a, crossed(list(reversed(example(4)))))

    def test_dynamic_program_matches_brute_force(self):
        rng = random.Random(17)
        for n in range(1, 8):
            mat = [[rng.randrange(5) for _ in range(n)] for _ in range(n)]
            brute = Counter(
                sum(mat[i][j] for i, j in enumerate(perm))
                for perm in itertools.permutations(range(n))
            )
            self.assertEqual(_histogram(mat), brute)

    def test_repeated_takes_move_together(self):
        rows = example(4)
        report = crossed(rows + [dict(r, take=2) for r in rows])
        self.assertEqual(report["permutations_per_mode"], 24)
        self.assertEqual(report["alignment"]["lip"]["distribution"], {"0": 4, "4": 16, "8": 4})

    def test_floor_missing_inconsistent_and_invalid(self):
        rows = example(4)
        for r in rows:
            if r["mode"] == "lip":
                r.update(valid=0, exact=0)
        result = crossed(rows)
        self.assertEqual(result["three_way"], {"exact": 0, "valid": 0, "n": 8, "ceiling": 0})
        for m in MODES:
            self.assertIsNone(result["alignment"][m]["p_two_sided"])
            self.assertEqual(result["alignment"][m]["status"], "constant_null")
        self.assertEqual(
            crossed(example(1))["alignment"]["write"]["status"], "no_exchangeable_pairs"
        )
        for bad in (
            [],
            rows[:-1],
            rows + [rows[0]],
            [dict(rows[0], exact=1), *rows[1:]],
            [dict(rows[0], facts={"词义": "wrong"}), *rows[1:]],
        ):
            with self.assertRaises(ValueError):
                crossed(bad)

    def test_real_exchangeability(self):
        for family, count in (("words", 2), ("digits", 1296)):
            cases = read_index(ROOT / f"tasks-{family}/test")
            oracle = crossed([dict(r, valid=1, exact=1) for r in cases])
            self.assertEqual(oracle["permutations_per_mode"], count)
            self.assertEqual(oracle["three_way"]["exact"], len(cases) // 3)
            self.assertIsNone(oracle["alignment"]["sign"]["p_two_sided"])

    def test_fact_cluster_and_exact_sign_flip(self):
        rows = read_index(ROOT / "tasks-csl-sparse/test")
        labels = content_keys(rows)
        self.assertEqual(len(labels), 36)
        self.assertEqual(len(set(labels.values())), 12)
        ci = content_interval([dict(r, exact=1) for r in rows])
        self.assertEqual((ci["clusters"], ci["units"]), (12, 72))
        a = {(pid,): 0 for pid in labels}
        b = dict.fromkeys(a, 1)
        test = paired_content(a, b, labels)
        self.assertAlmostEqual(test["sign_flip_p_two_sided"], 2 / 4096)
        self.assertEqual(test["delta_bootstrap_95"], [1, 1])
        self.assertIsNone(paired_content(a, a, labels)["sign_flip_p_two_sided"])

    def test_grammar_uses_the_public_bank_including_out_of_split_choices(self):
        self.assertEqual(len(set(vocabulary("digits"))), 11110)
        self.assertEqual(len(set(vocabulary("words"))), 16)
        self.assertEqual(json.loads(encode_answer("digits", "零零七"))["facts"]["number"], "007")
        for invalid in ("", "01", "一 二", "号码是一", "一二三四五"):
            self.assertEqual(encode_answer("digits", invalid), "")
        case = read_index(ROOT / "tasks-digits/dev")[0]
        self.assertEqual(grade(case, "board-text", case["text"])["exact"], 1)
        self.assertEqual(grade(case, "board", case["text"])["valid"], 0)


class ReaderTest(unittest.TestCase):
    def test_every_three_reader_pattern_and_intersection_across_takes(self):
        """Six binary decisions. Check assignment by slot even if B arrives in reverse order."""
        blocks = {}
        for i, mask in enumerate(itertools.product((False, True), repeat=6)):
            for mode in MODES:
                blocks[mode, i, 1] = {
                    "A": ("a", dict(enumerate(mask[:3], 1))),
                    "B": ("b", dict(reversed(list(enumerate(mask[3:], 1))))),
                }
                correct = {1: True, 2: True, 3: True}
                blocks[mode, i, 2] = {"A": ("aa", correct), "B": ("bb", correct)}
        report = _pair_support(blocks)
        first = [r for r in report["by_role"] if r["take"] == 1]
        for row in first:
            self.assertEqual(row["histogram"], [27, 27, 9, 1])
            self.assertEqual((row["per_side"], row["same_readers"]), (16, 10))
        self.assertEqual(len(report["different_majorities"]), 6 * 3)
        self.assertEqual({r["take"] for r in report["different_majorities"]}, {1})
        self.assertEqual(report["all_modes"], {"n": 128, "per_side": 80, "same_readers": 74})
        self.assertEqual(report["all_takes"], {"n": 64, "per_side": 16, "same_readers": 10})
        del blocks["lip", 0, 1]["A"][1][2]
        with self.assertRaisesRegex(ValueError, "reader slots"):
            _pair_support(blocks)

    def test_reader_support_keeps_modes_and_takes_separate(self):
        blocks = {}
        for take, mode in itertools.product((1, 2), MODES):
            left = {1: True, 2: True, 3: False}
            right = left if (take, mode) != (1, "sign") else {1: False, 2: True, 3: True}
            blocks[mode, "p", take] = {"A": ("a", left), "B": ("b", right)}
        report = _pair_support(blocks)
        self.assertEqual(report["by_mode"]["lip"]["histogram"], [0, 0, 2, 0])
        self.assertEqual(report["by_mode"]["sign"]["histogram"], [0, 1, 1, 0])
        self.assertEqual(report["all_modes"], {"n": 2, "per_side": 2, "same_readers": 1})
        self.assertEqual(report["all_takes"], {"n": 1, "per_side": 1, "same_readers": 0})
        self.assertEqual(
            report["different_majorities"], [{"mode": "sign", "take": 1, "tasks": ["a", "b"]}]
        )
        with self.assertRaisesRegex(ValueError, "all three"):
            _pair_support({key: pair for key, pair in blocks.items() if key[0] != "write"})
        del blocks["lip", "p", 1]["A"]
        with self.assertRaisesRegex(ValueError, "both sides"):
            _pair_support(blocks)

    def test_blind_packets_and_consensus(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "study"
            self.assertEqual(make_packs(folder, "dev")["judgments"], 108)
            with self.assertRaises(ValueError):
                make_packs(folder, "dev")
            manifest = json.loads((folder / "coordinator.json").read_text())
            self.assertEqual(len(manifest["packets"]), 18)
            self.assertFalse(summarize_readers(folder)["complete"])
            for p in manifest["packets"]:
                f, m, slot = p["family"], p["mode"], p["slot"]
                page = (folder / f"{f}-{m}-{slot}.html").read_text()
                self.assertNotIn("m2m-", page)
                self.assertNotIn('"facts"', page)
                self.assertNotIn('"pair"', page)
                self.assertNotIn("@@", page)
                self.assertEqual(page.count('"mp4":'), len(p["items"]))
                cases = {r["name"]: r for r in read_index(ROOT / f"tasks-{f}/dev")}
                answers = {}
                for code, name in p["items"].items():
                    r = cases[name]
                    self.assertIn(code, page)
                    value = None if slot == 1 else r["facts"][r["target"]]
                    answers[code] = {"value": value, "note": "private"}
                doc = {"packet": p["id"], "answers": answers}
                path = folder / "responses" / (p["id"] + ".json")
                path.write_text(json.dumps(doc))
            report = summarize_readers(folder)
            self.assertTrue(report["complete"])
            self.assertNotIn("private", json.dumps(report))
            self.assertEqual(report["words"]["majority"]["three_way"]["exact"], 4)
            self.assertEqual(report["digits"]["individual"]["sign"]["unreadable"], 8)
            self.assertEqual(report["digits"]["individual"]["sign"]["agreements"], 8)
            self.assertEqual(report["digits"]["individual"]["sign"]["correct_pairs"], 8)
            for a in answers.values():
                a["value"] = None
            path.write_text(json.dumps(doc))
            report = summarize_readers(folder)
            self.assertEqual(report["digits"]["majority"]["three_way"]["exact"], 0)
            self.assertEqual(report["digits"]["individual"]["sign"]["no_majority"], 8)
            for invalid in (
                dict(doc, packet="unexpected"),
                dict(doc, answers={}),
                dict(doc, answers={key: {"value": "wrong", "note": ""} for key in answers}),
            ):
                path.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    summarize_readers(folder)
            path.write_text(json.dumps(doc))
            (folder / "responses/copy.json").write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                summarize_readers(folder)

class EnglishTaskTests(unittest.TestCase):
    def test_published_instructions_and_reference_answers(self):
        from m2m.grade import score
        from m2m.prompts import model_prompt
        from m2m.scenes import response_guide

        count = 0
        for index in ROOT.glob("tasks*/*/index.jsonl"):
            for row in read_index(index.parent):
                directory = index.parent / row["name"]
                instruction = (directory / "instruction.md").read_text()
                self.assertNotRegex(instruction, r"[\u3400-\u9fff]")
                guide, = (directory / "environment").glob("response-*.json")
                self.assertIn(f"/app/{guide.name}", instruction)
                expected = response_guide(guide.stem.removeprefix("response-"))
                self.assertEqual(json.loads(guide.read_text()), json.loads(json.dumps(expected)))
                self.assertNotIn("/app/response-", model_prompt(instruction))
                answer = (directory / "solution/reference.json").read_bytes()
                self.assertEqual(score(row, answer)["exact"], 1)
                count += 1
        self.assertEqual(count, 720)
