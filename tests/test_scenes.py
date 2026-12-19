"""Multi-scene controls. No model, Docker daemon or original recording download required."""

import json
import shutil
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from m2m.build import task_files
from m2m.catalog import ROOT, read_index
from m2m.compile_scenes import compile_scene, filters, frames_digest, locate
from m2m.dashboard import Library, Suite
from m2m.diagnostics import analyze
from m2m.grade import canonical, score
from m2m.inventory import duration_control, duration_controls, inventory
from m2m.offline import payload
from m2m.prompts import board_prompt, model_prompt, replay_prompt
from m2m.report import aggregate, sanity, summarize_run
from m2m.scenes import (
    BY_FAMILY,
    CSL_PROFILES,
    SCENES,
    WORD_BANK,
    assets,
    public_suite,
    scene_items,
    verify_catalog,
)
from m2m.storyboard import frame_indices, storyboard


def result(row, facts, text=None):
    item = {"text": row["text"] if text is None else text, "facts": facts}
    return score(row, json.dumps(item, ensure_ascii=False).encode())


class SceneCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = Library(jobs=None, snapshots=None)

    def test_duration_control_counts_classes_once_and_uses_seconds(self):
        def clip(word, frames, fps):
            return {"facts": {"词义": word}, "frames": frames, "fps": fps}

        # Two views of the cat character are both 2s long, and the other label is 4s long.
        dev = [clip("猫", 50, 25), clip("猫", 100, 50), clip("鸟", 10, 2.5)]
        test = [clip("猫", 15, 5), clip("鸟", 200, 50)]
        d = duration_control(dev, test)
        self.assertEqual(d["classes"], 2)
        self.assertEqual(d["tied_labels"], 1)
        self.assertEqual(d["uniform_accuracy"], 0.5)
        self.assertEqual(d["nearest_duration_accuracy"], 0.75)
        self.assertEqual(d, duration_control(reversed(dev), test))
        with self.assertRaisesRegex(ValueError, "vocabulary"):
            duration_control(dev, test[:1])

    def test_duration_controls_use_only_the_four_complete_public_shared_vocabularies(self):
        checks = self.lib.duration_controls
        self.assertEqual(
            set(checks), {"tasks-csl", "tasks-csl-sparse", "tasks-gesture", "tasks-syllables"}
        )
        self.assertEqual(checks["tasks-gesture"]["classes"], 12)
        self.assertEqual(checks["tasks-csl-sparse"]["tied_labels"], 141)
        self.assertEqual(checks["tasks-syllables"]["nearest_duration_accuracy"], 0.0625)
        self.assertEqual(
            duration_controls(s for s in self.lib.suites.values() if s.info["split"] == "test"), {}
        )

    def test_public_pair_counts_agree_with_scoring_across_recordings_and_modes(self):
        splits = self.lib.refresh()["suites"]
        self.assertEqual(sum(s["pairs"] for s in splits), 360)
        for s in splits:
            self.assertEqual(s["pairs"] * 2, s["n"])
            self.assertEqual(s["pairs"], s["audit"]["pairs"])
        for family, pair_ids, pairs in (
            ("tasks-words", 6, 18),
            ("tasks-csl", 15, 30),
            ("tasks-gesture", 6, 18),
        ):
            test = next(s for s in splits if s["family"] == family and s["split"] == "test")
            self.assertEqual((test["pair_ids"], test["pairs"]), (pair_ids, pairs))

    def test_catalog_inventory_is_frozen_and_scoped(self):
        report = inventory(self.lib)
        self.assertEqual(report, json.loads((ROOT / "reports/inventory.json").read_text()))
        self.assertEqual(report["tasks"], 720)
        self.assertEqual(report["by_mode"], {"write": 144, "lip": 176, "sign": 352, "gesture": 48})
        self.assertEqual(
            report["by_stimulus"],
            {"recording": 320, "frames": 208, "sequence": 48, "synthetic": 144},
        )
        self.assertEqual(report["distinct_originals"], 528)
        self.assertEqual(
            report["participant_split_checked"], ["csl", "gestures", "grid", "mandarin"]
        )
        self.assertEqual(report["participant_split_unverified"], ["tsl"])
        expected = {
            "tasks-lip": (16, 32),
            "tasks-syllables": (24, 24),
            "tasks-csl": (20, 60),
            "tasks-csl-sparse": (48, 144),
            "tasks-words": (12, 36),
            "tasks-sign": (8, 24),
            "tasks-gesture": (12, 36),
            "tasks-grid": (8, 24),
            "tasks-digits": (24, 72),
        }
        self.assertEqual(set(expected), set(BY_FAMILY))
        for family, sizes in expected.items():
            for split, n in zip(("dev", "test"), sizes, strict=True):
                item = report["catalog"][family][split]
                self.assertEqual(item["tasks"], n)
                self.assertEqual(item["ab_pairs"], n // 2)
                suite = self.lib.suites[item["cohort"]]
                self.assertTrue(public_suite(suite))
                self.assertEqual(suite.info["profile"], BY_FAMILY[family])

    def test_public_tasks_are_independent_and_their_prompts_do_not_depend_on_labels(self):
        prompts = {}
        for name, suite in self.lib.tasks.items():
            row = suite.cases[name]
            if row["source"] != "public":
                continue
            folder = suite.folder / name
            with self.subTest(name=name):
                expected = task_files(row)
                self.assertEqual(
                    {p.name for p in (folder / "environment").iterdir()},
                    {"Dockerfile", "input.mp4", next(k.split("/")[1] for k in expected if k.startswith("environment/response-"))},
                )
                for file, value in expected.items():
                    self.assertEqual((folder / file).read_text(), value)
                self.assertNotIn("SOURCES", expected["environment/Dockerfile"])
                self.assertNotIn("SOURCES", expected["instruction.md"])
                self.assertNotIn("http", expected["instruction.md"])
                self.assertNotIn("clips", expected["tests/gold.json"])
                self.assertNotIn("rules", suite.public_row(name))
                self.assertNotIn("clips", suite.public_row(name))
                self.assertEqual(
                    score(row, expected["solution/reference.json"].encode())["exact"], 1
                )
                key = (row["profile"], row["mode"])
                self.assertEqual(
                    prompts.setdefault(key, expected["instruction.md"]), expected["instruction.md"]
                )
                if row["mode"] != "write":
                    self.assertIn("https://", expected["solution/SOURCES.md"])
                    self.assertIn("CC BY", expected["solution/SOURCES.md"])
        self.assertEqual(len(prompts), 13)

    def test_all_splits_are_semantically_balanced(self):
        for profile in SCENES:
            rows = scene_items(profile)
            for split in ("dev", "test"):
                current = [r for r in rows if r["split"] == split]
                verify_catalog(current)
                with self.assertRaises(ValueError):
                    verify_catalog(current[2:])
                changed = deepcopy(current)
                changed[0]["clips"] = ["unrelated"]
                with self.assertRaises(ValueError):
                    verify_catalog(changed)
                changed = deepcopy(current)
                changed[0]["rules"]["slots"] = ["未知"]
                with self.assertRaises(ValueError):
                    verify_catalog(changed)
                paired = {r["pair"]: r for r in current if r["side"] == "A"}
                for item in current:
                    a = paired[item["pair"]]
                    hit = result(item, a["facts"], a["text"])
                    self.assertEqual(hit["exact"], int(item["side"] == "A"))
                    self.assertEqual(hit["target_hit"], hit["exact"])
                graded = [dict(r, **result(r, r["facts"])) for r in current]
                overall = aggregate(graded)["overall"]
                self.assertEqual(overall["pair"]["accuracy"], 1)
                if profile in ("tsl-v1", "gesture-v1", *CSL_PROFILES):
                    self.assertIsNone(overall["cer"])
                    self.assertIsNone(overall["text_accuracy"])
                else:
                    self.assertEqual(overall["cer"], 0)

    def test_board_uses_visible_stylus_evidence_in_both_three_way_suites(self):
        from m2m.prompts import uses_trace

        for family in ("tasks-words", "tasks-digits"):
            for row in read_index(ROOT / family / "dev"):
                prompt = model_prompt(task_files(row)["instruction.md"])
                self.assertEqual(uses_trace(prompt), row["mode"] == "write")
                result = board_prompt(prompt)
                if row["mode"] == "write":
                    self.assertIn("pen trace", result)
                    self.assertEqual("Chinese digits" in result, family == "tasks-digits")
                    self.assertNotIn("16 equally spaced", result)
                else:
                    self.assertIn("16 equally spaced", result)

    def test_mandarin_rhymes_are_paired_by_speaker_and_hold_out_test_people(self):
        from m2m.scenes import SYLLABLE_BANK, validate_syllables

        sources = assets()
        rows = scene_items("syllables-v1")
        self.assertEqual(len(rows), 48)
        for split in ("dev", "test"):
            for take in (1, 2):
                group = [r for r in rows if r["split"] == split and r["take"] == take]
                self.assertCountEqual((r["text"] for r in group), SYLLABLE_BANK.keys())
                for r in group:
                    x = sources[r["clips"][0]]
                    other = next(
                        t for t in group if t["pair"] == r["pair"] and t["side"] != r["side"]
                    )
                    y = sources[other["clips"][0]]
                    self.assertEqual(Path(x["path"]).parts[2], Path(y["path"]).parts[2])
                    a, b = x["phonetic"], y["phonetic"]
                    self.assertEqual((a[0], a[-1]), (b[0], b[-1]))
                    self.assertNotEqual(a[1:-1], b[1:-1])
        altered = deepcopy(rows)
        altered[0]["clips"] = altered[1]["clips"]
        with self.assertRaises(ValueError):
            validate_syllables(altered, sources)
        with self.assertRaises(ValueError):
            validate_syllables(rows[4:], sources)

    def test_shared_words_are_independent_of_the_mode_and_split(self):
        rows = [r for split in ("dev", "test") for r in read_index(ROOT / "tasks-words" / split)]
        self.assertEqual(len(set(WORD_BANK)), 16)
        original = assets()
        syllables = set()
        for word in WORD_BANK:
            subset = [r for r in rows if r["text"] == word]
            self.assertEqual(len(subset), 3)
            self.assertEqual(
                {r["mode"]: r["stimulus"] for r in subset},
                {"lip": "recording", "write": "synthetic", "sign": "frames"},
            )
            self.assertEqual(len({(r["pair"], r["side"], r["split"]) for r in subset}), 1)
            for row in subset:
                self.assertEqual(json.loads(task_files(row)["environment/response-word.json"])["vocabulary"], list(WORD_BANK))
                self.assertEqual(row["facts"], {"词义": word})
                for key in row["clips"]:
                    self.assertEqual(original[key]["word"], word)
                    if row["mode"] == "lip":
                        syllables.add(original[key]["phonetic"].rstrip("12345"))
        self.assertEqual(len(syllables), len(WORD_BANK))

    def test_two_views_have_disjoint_signers_and_use_the_declared_cadence(self):
        sources = assets()
        words = set()
        for profile in CSL_PROFILES:
            rows = scene_items(profile)
            dev = {r["text"] for r in rows if r["split"] == "dev"}
            test = {r["text"] for r in rows if r["split"] == "test"}
            self.assertEqual(dev, test)
            self.assertTrue(words.isdisjoint(dev))
            words.update(dev)
            for row in rows:
                asset = sources[row["clips"][0]]
                self.assertEqual(asset["word"], row["text"])
                self.assertEqual(row["view"], "front" if row["take"] == 1 else "left")
                self.assertEqual(row["signer"], asset["signer"])
                self.assertEqual(row["signer"] == "04", row["split"] == "dev")
            changed = deepcopy(rows)
            changed[1]["view"] = changed[0]["view"]
            with self.assertRaises(ValueError):
                verify_catalog([x for x in changed if x["split"] == "dev"])
        self.assertTrue(words.isdisjoint(WORD_BANK))
        full = Counter()
        for name, suite in self.lib.tasks.items():
            row = suite.cases[name]
            if row.get("profile") == "csl-v1" or row.get("stimulus") == "frames":
                asset = sources[row["clips"][0]]
                c = suite.clips[name]
                self.assertEqual(c["frames"], asset["frames"])
                if row["stimulus"] == "frames":
                    self.assertEqual((c["width"], c["height"], c["fps"]), (256, 256, 2.5))
                    self.assertEqual(filters(asset)[1], "5/2")
                else:
                    full[c["fps"]] += 1
                    self.assertEqual(c["fps"], asset["fps"])
                    self.assertEqual(filters(asset)[1], asset["fps"])
        self.assertEqual(full, {50: 74, 25: 6})
        with self.assertRaises(ValueError):
            filters({"dataset": "csl", "fps": 15})

    def test_frame_sequence_is_bound_to_order_and_file_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            images = [folder / f"{n:05}.jpg" for n in [1, 2]]
            for n, path in enumerate(images):
                path.write_bytes(bytes([n]))
            src = {
                "path": ".",
                "frames": 2,
                "sha256": frames_digest(folder, 2),
                "dataset": "csl_sparse",
            }
            self.assertEqual(locate(folder, src), folder.resolve())
            for n, path in enumerate(reversed(images)):
                path.write_bytes(bytes([n]))
            with self.assertRaisesRegex(ValueError, "checksum"):
                locate(folder, src)
            images[0].unlink()
            with self.assertRaisesRegex(ValueError, "Missing or unexpected frame"):
                locate(folder, src)

    def test_participant_reuse_and_repeated_media_are_detected(self):
        sources = assets()
        dev = next(a for a in sources.values() if "Fhy" in a["path"])
        test = next(a for a in sources.values() if "Fdx" in a["path"])
        test["path"] = test["path"].replace("Fdx", "Fhy")
        with patch("m2m.inventory.assets", return_value=sources):
            with self.assertRaisesRegex(ValueError, "Participant shared"):
                inventory(self.lib)
            test["sha256"] = dev["sha256"]
            with self.assertRaisesRegex(ValueError, "Duplicate or invalid"):
                inventory(self.lib)

    def test_altered_public_split_cannot_be_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "tasks-sign"
            directory = root / "dev"
            shutil.copytree(ROOT / "tasks-sign/dev", directory)
            subject = Suite(directory)
            self.assertTrue(public_suite(subject))
            name = next(iter(subject.cases))
            (directory / name / "instruction.md").write_text("changed")
            self.assertFalse(public_suite(Suite(directory)))
            with self.assertRaisesRegex(ValueError, "frozen public"):
                payload(Library([root], jobs=None, snapshots=None))

    def test_frozen_rebuild_and_wrong_or_incomplete_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "restored"
            original = ROOT / "tasks-sign"
            self.assertEqual(compile_scene("tasks-sign", out, packaged=original), 32)
            for split in ("dev", "test"):
                self.assertEqual(Suite(out / split).id, Suite(original / split).id)
            with self.assertRaises(FileExistsError):
                compile_scene("tasks-sign", out, packaged=original)
            with self.assertRaisesRegex(ValueError, "complete"):
                compile_scene("tasks-lip", root / "bad", packaged=original)
            with self.assertRaisesRegex(ValueError, "Missing original"):
                compile_scene("tasks-sign", root / "bad", originals=root)
            self.assertFalse((root / "bad").exists())
            source = next(iter(assets().values()))
            target = root / source["path"]
            target.parent.mkdir(parents=True)
            target.write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "checksum"):
                locate(root, source)
            shutil.copytree(original, root / "copy")
            row = read_index(root / "copy/dev")[0]
            (root / "copy/dev" / row["name"] / "environment/input.mp4").write_bytes(b"no video")
            with self.assertRaisesRegex(ValueError, "Packaged video checksum failed"):
                compile_scene("tasks-sign", root / "bad", packaged=root / "copy")
            self.assertFalse((root / "bad").exists())


class SceneScoringTest(unittest.TestCase):
    def test_numbers_preserve_zeros_order_and_repetition(self):
        row = next(r for r in scene_items("digits-v1") if r["text"] == "五一五")
        for n in ("515", "五一五", "５１５", 515):
            self.assertEqual(result(row, {"号码": n})["exact"], 1)
        for n in ("0515", "551", "15", "五百一十五", "5115"):
            self.assertEqual(result(row, {"号码": n})["exact"], 0)
        self.assertEqual(canonical({"号码": "〇一"}, row["rules"])["号码"], "01")
        self.assertFalse(result(row, {"号码": "515", "数字": "5"})["valid"])

    def test_sign_aliases_are_explicit_and_no_cer_is_used(self):
        row = next(r for r in scene_items("tsl-v1") if r["text"] == "拍手")
        answer = json.dumps({"text": "鼓掌", "facts": {"词义": "鼓掌"}}, ensure_ascii=False)
        metrics = score(row, answer.encode())
        self.assertEqual(metrics["exact"], 1)
        detail = analyze(row, {"answer": answer, "metrics": metrics})
        self.assertIsNone(detail["text_match"])
        self.assertEqual(detail["fields"], {"词义": "match"})
        self.assertEqual(result(row, {"词义": "双手碰到一起"})["exact"], 0)
        self.assertEqual(result(row, {"动作": "拍手"})["valid"], 0)

    def test_transcript_and_fact_metrics_are_separate(self):
        row = scene_items("mandarin-v1")[0]
        a = result(row, row["facts"], "不相关的转录")
        self.assertTrue(a["exact"])
        self.assertFalse(a["text_exact"])
        b = result(row, {"动作": "张嘴"})
        self.assertTrue(b["text_exact"])
        self.assertFalse(b["exact"])
        grid = scene_items("grid-v1")[0]
        self.assertTrue(result(grid, dict(grid["facts"], 数字="SIX"))["exact"])
        self.assertEqual(result(grid, {"数字": "6"})["target_hit"], 1)
        self.assertFalse(result(grid, {"数字": "6"})["exact"])
        gesture = scene_items("gesture-v1")[0]
        part = result(gesture, {"方向": gesture["facts"]["方向"]})
        self.assertTrue(part["target_hit"])
        self.assertFalse(part["exact"])

    def test_three_way_and_pair_denominators_are_not_interchangeable(self):
        rows = [r for r in scene_items("digits-v1") if r["split"] == "test"]
        self.assertEqual(Counter(r["mode"] for r in rows), {"lip": 24, "write": 24, "sign": 24})
        control = sanity(rows)
        self.assertEqual(control["accuracy"], 0.5)
        self.assertEqual(control["pair"], {"n": 36, "accuracy": 0})
        self.assertEqual(control["three_way"], {"n": 24, "accuracy": 0.5})
        graded = [dict(r, **result(r, {} if r["mode"] == "sign" else r["facts"])) for r in rows]
        agg = aggregate(graded)
        self.assertEqual(agg["overall"]["three_way"]["accuracy"], 0)
        self.assertEqual(agg["overall"]["pair"]["accuracy"], 2 / 3)
        self.assertIsNone(agg["by_mode"]["sign"]["cer"])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            aggregate(graded[:-1])

    def test_view_results_require_two_independent_correct_answers(self):
        for profile, n in (("csl-v1", 30), ("csl-sparse-v1", 72)):
            rows = [r for r in scene_items(profile) if r["split"] == "test"]
            self.assertEqual(sanity(rows)["two_view"], {"n": n, "accuracy": 0.5})
            graded = [
                dict(r, **result(r, r["facts"] if r["view"] == "front" else {})) for r in rows
            ]
            summary = aggregate(graded)
            self.assertEqual(summary["overall"]["two_view"], {"n": n, "accuracy": 0})
            self.assertEqual(summary["overall"]["pair"], {"n": n, "accuracy": 0.5})
            self.assertEqual(set(summary["by_signer"]), {"01", "02", "03"})
            self.assertEqual(summary["by_signer"]["01"]["two_view"]["n"], n // 3)
            self.assertEqual(summary["by_view"]["left"]["accuracy"], 0)
            self.assertEqual(summary["by_view"]["front"]["accuracy"], 1)
            self.assertNotIn("two_view", summary["by_view"]["front"])
            wrong = deepcopy(graded)
            wrong[0]["signer"] = "00"
            with self.assertRaisesRegex(ValueError, "incomplete"):
                aggregate(wrong)
            wrong = deepcopy(graded)
            wrong[0]["view"] = "left"
            with self.assertRaisesRegex(ValueError, "incomplete"):
                aggregate(wrong)

    def test_sampling_policy_is_bound_to_the_run(self):
        rows = read_index(ROOT / "tasks-sign/dev")
        policy = {"requested_fps": 8, "max_frames": 32}
        trials = [
            {
                "name": r["name"],
                "agent": "m2m-native",
                "version": "0.3.0",
                "provider": "local",
                "model": "test",
                "phases": {},
                "cost_usd": None,
                "metadata": {"inference": dict(policy)},
                "metrics": result(r, r["facts"]),
            }
            for r in rows
        ]
        self.assertEqual(summarize_run(rows, trials, "example")["sampling"], policy)
        trials[-1]["metadata"]["inference"]["requested_fps"] = 2
        with self.assertRaisesRegex(ValueError, "Mixed video sampling"):
            summarize_run(rows, trials, "example")

    def test_time_order_and_replayable_tool_input(self):
        self.assertEqual(frame_indices(32), list(range(1, 32, 2)))
        self.assertEqual(frame_indices(1), [0] * 16)
        with self.assertRaises(ValueError):
            frame_indices(0)
        for profile in SCENES:
            row = read_index(ROOT / SCENES[profile]["family"] / "dev")[0]
            instruction = task_files(row)["instruction.md"]
            self.assertEqual(
                replay_prompt("m2m-board", instruction), board_prompt(model_prompt(instruction))
            )
        video = next((ROOT / "tasks-gesture/dev").glob("*/environment/input.mp4"))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "input.png"
            stats = storyboard(video, target)
            self.assertGreater(stats["frames"], 16)
            self.assertEqual(stats["tiles"], 16)
            with Image.open(target) as sheet:
                self.assertEqual(sheet.size, (908, 684))
                self.assertEqual(sheet.format, "PNG")
