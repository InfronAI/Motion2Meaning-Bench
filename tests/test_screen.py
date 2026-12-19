import io
import json
import tempfile
import unittest
from pathlib import Path

from experiments import screening
from m2m import screen
from m2m.field import recheck
from tests.test_message_reading import fixture


class ReviewScreenTest(unittest.TestCase):
    def test_raw_luma_mapping_truncation_and_integer_thresholds(self):
        stream = b"".join(b"P5\n32 24\n255\n" + bytes([v]) * screen.SIZE for v in [0, 16, 235, 255])
        data = list(screen._preview(io.BytesIO(stream)))
        self.assertEqual([set(v) for v in data], [{0}, {0}, {255}, {255}])
        for broken in (stream[:-1], b"P6\n", b"P5\n0 2\n255\n"):
            with self.assertRaises(ValueError):
                list(screen._preview(io.BytesIO(broken)))
        changes = [0] * 4 + [2 * screen.SIZE] + [0] * 4
        self.assertEqual(screen.relative(changes), {5: 4000})
        self.assertEqual(screen.local(changes, 4), {5})
        self.assertEqual(screen.abrupt(changes), set())
        self.assertEqual(screen.local(changes[1:], 4), set())
        changes[4] -= 1
        self.assertEqual(screen.relative(changes), {})
        self.assertEqual(screen.abrupt([35 * screen.SIZE - 1, 35 * screen.SIZE]), {2})
        self.assertEqual(screen.local([8 * screen.SIZE] * 15, 4), set())

    def test_moment_uses_real_frame_clock_and_merges_simultaneous_signals(self):
        changes = [0] * 4 + [45 * screen.SIZE] + [0] * 4
        times = [0, 100, 200, 300, 400, 300400, 300520, 300610, 300700, 300780]
        item = screen.inspect(changes, False, "hash", times, 4)
        self.assertEqual(
            item["moments"],
            [
                {
                    "frame": 6,
                    "before_us": 150400,
                    "at_us": 300400,
                    "after_us": 300460,
                    "flags": ["abrupt_change", "local_jump", "long_gap"],
                }
            ],
        )
        self.assertEqual(item["flags"], item["moments"][0]["flags"])
        with self.assertRaises(ValueError):
            screen.inspect(changes, False, "hash", times[:-1], 4)
        with self.assertRaises(ValueError):
            screen.inspect(changes, False, "hash", times[:-1] + [1], 4)

    def test_review_mentions_both_ends_without_leaking_other_clip_ids(self):
        clips = {
            "a": {"task": "t1", "flags": [], "moments": []},
            "b": {"task": "t2", "flags": ["matching_preview"], "moments": [], "similar_to": "a"},
            "c": {"task": "t3", "flags": [], "moments": []},
        }
        items = screen.review_items(clips)
        self.assertEqual(set(items), {"t1", "t2"})
        self.assertEqual(items["t1"], items["t2"])
        self.assertNotIn("similar_to", json.dumps(items))

    def test_published_controls_and_exact_not_nearby_cut_counts(self):
        with self.assertRaises(ValueError):
            screening.select([{"split": "test", "joins": []}])
        with self.assertRaises(ValueError):
            screening.select([{"split": "dev", "joins": [3]}])
        seq = [{"changes": [0] * 4 + [screen.SIZE * 12] + [0] * 4, "joins": [6]}]
        result = screening.tally(seq, 4)
        self.assertEqual(result["flagged_spliced"], 1)
        self.assertEqual(result["other_alerts_on_spliced"], 1)
        self.assertEqual(result["located_spliced"], 0)
        report = screening.verify()
        self.assertTrue(report["eligible"])
        self.assertEqual(report["threshold"], screen.CUTOFF)
        self.assertEqual(report["test"]["combined"]["all"]["exact_cuts"], 59)
        self.assertEqual(report["test"]["combined"]["all"]["flagged_singles"], 6)
        table = []
        for part, mode, label in (
            ("dev", "all", "Development total"),
            ("test", "lip", "Test lip reading"),
            ("test", "sign", "Test signs"),
            ("test", "gesture", "Test gestures"),
            ("test", "all", "Test total"),
            ("newwords", "lip", "New words: lip reading"),
        ):
            row = report[part]["combined"][mode]
            columns = [label, f"{row['flagged_singles']}/{row['single_clips']}"]
            if row["spliced_clips"]:
                columns.extend(
                    [
                        f"{row['located_spliced']}/{row['spliced_clips']}",
                        f"{row['exact_cuts']}/{row['cuts']}",
                        str(row["other_alerts_on_spliced"]),
                    ]
                )
            else:
                columns.extend(["None"] * 3)
            table.append("| " + " | ".join(columns) + " |")
        article = screening.REPORT.with_suffix(".md").read_text()
        self.assertEqual([line for line in article.splitlines() if line.startswith("|")][2:], table)

    def test_private_page_binds_only_verified_media_and_preserves_unrelated_files(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path)
            args = fixture(root, jump=True)
            desk = root / "review.html"
            group = root / "built"
            info = recheck(root / "plan", group, pairs=args["pairs"], desk=desk)
            self.assertEqual(info["screen"]["moments"], 1)
            doc = desk.read_text()
            self.assertNotIn("@@", doc)
            self.assertIn('"frame": 11', doc)
            self.assertIn('"at_us": 400000', doc)
            self.assertIn("built/suite/dev/", doc)
            self.assertNotIn("participant", doc)
            self.assertNotIn("recordings/", doc)
            self.assertNotIn(str(root), doc)
            self.assertEqual(desk.stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(ValueError, "Missing requested"):
                recheck(root / "plan", group, pairs=args["pairs"], desk=desk, split="test")
            self.assertEqual(desk.read_text(), doc)
            desk.write_text("unrelated")
            for page in [desk, group / "overwrite.html"]:
                with self.assertRaisesRegex(ValueError, "separate private"):
                    recheck(root / "plan", group, pairs=args["pairs"], desk=page)
            self.assertEqual(desk.read_text(), "unrelated")
            self.assertFalse((group / "overwrite.html").exists())

    def test_full_intake_can_only_view_the_requested_partition(self):
        from m2m.catalog import PAIRS, dump, load, messages, plan, schedule
        from m2m.field import FORM, field_kit, intake
        from tests.test_field import entry, example_file

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pairs = root / "pairs.jsonl"
            dump(pairs, [dict(row, takes=1) for row in load(PAIRS)[:2]])
            folder = root / "plan"
            items = messages(pairs)
            plan(items, folder, "write")
            forms = []
            folders = []
            rows = schedule(items, "write")
            for split in ("dev", "test"):
                kit = field_kit(folder, root / ("kit-" + split), split=split, pairs=pairs)
                sources = root / split
                sources.mkdir()
                entries = {}
                for i, r in enumerate(rows):
                    if r["split"] == split:
                        file = sources / (r["clip"] + ".mp4")
                        example_file(file, f"0x{(i * 813661) % 16777216:06x}")
                        entries[r["clip"]] = entry(r, file.read_bytes())
                form = root / (split + ".json")
                form.write_text(
                    json.dumps(
                        {
                            "version": FORM,
                            "plan": kit["plan_sha256"],
                            "split": split,
                            "entries": entries,
                        }
                    )
                )
                forms.append(form)
                folders.append(sources)
            out = root / "intake"
            dev = intake(folder, folders[:1], forms[:1], output=root / "pilot", pairs=pairs)
            prior = dev["receipt_sha256"]
            args = {"include_test": True, "pairs": pairs, "dev_expected": prior}
            with self.assertRaisesRegex(ValueError, "requires both"):
                intake(folder, folders[:1], forms[:1], pairs=pairs, dev_expected=prior)
            self.assertEqual(
                intake(folder, folders, forms, **args)["verified_dev_receipt_sha256"], prior
            )
            result = intake(folder, folders, forms, output=out, **args)
            self.assertEqual(result["verified_dev_receipt_sha256"], prior)
            saved = json.loads((out / "receipt.json").read_text())["clips"]
            desk = root / "inspection.html"
            with self.assertRaisesRegex(ValueError, "earlier receipt"):
                recheck(folder, out, pairs=pairs, desk=desk, dev_expected="b" * 64)
            self.assertFalse(desk.exists())
            changed = json.loads(forms[0].read_text())
            for item in changed["entries"].values():
                item["participant"] = "substitute"
            forms[0].write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "earlier receipt"):
                intake(folder, folders, forms, output=root / "other", **args)
            self.assertFalse((root / "other").exists())
            for split in ("test", "dev"):
                args = {} if split == "dev" else {"split": split}
                report = recheck(
                    folder,
                    out,
                    pairs=pairs,
                    expected=result["receipt_sha256"],
                    desk=desk,
                    dev_expected=prior,
                    **args,
                )
                self.assertEqual(report["verified_dev_receipt_sha256"], prior)
                self.assertEqual(report["screen"]["split"], split)
                content = desk.read_text()
                for row in rows:
                    present = row["split"] == split
                    self.assertEqual(row["clip"] in content, present)
                    self.assertEqual(saved[row["clip"]]["task"] in content, present)
                    self.assertEqual(("suite/" + row["split"] + "/") in content, present)
