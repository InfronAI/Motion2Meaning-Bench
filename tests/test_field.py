"""Review and ingest only disposable programmatic test patterns."""

import hashlib
import itertools
import json
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from m2m.build import inspect_video, timeline, transcode
from m2m.catalog import CHECKS, PAIRS, load, messages, plan, read_index, schedule
from m2m.field import FORM, _inspect, field_kit, intake, recheck
from m2m.numbers import make_plan, read_plan


def example_file(path, color, *, audio=False):
    video = ["-f", "lavfi", "-i", f"color=c={color}:s=320x320:r=25:d=0.32"]
    if audio:
        video.extend(["-f", "lavfi", "-i", "sine=frequency=330:duration=0.32", "-c:a", "aac"])
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        *video,
        "-threads",
        "1",
        "-c:v",
        "libx264" if path.suffix != ".webm" else "libvpx",
        "-metadata",
        "comment=internal-only",
        str(path),
    ]
    subprocess.run(cmd, check=True)


def entry(row, data):
    return dict(
        participant=row["actor"],
        sha256=hashlib.sha256(data).hexdigest(),
        **dict.fromkeys(CHECKS, "yes"),
    )


class FieldTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = self.root / "plan"
        self.folder = self.root / "raw"
        self.folder.mkdir()
        self.file = self.root / "decision.json"
        self.output = self.root / "returned"

    def test_variable_timing_is_preserved_and_slow_input_is_not_padded(self):
        source = self.folder / "uneven.mp4"
        dest = self.folder / "normalized.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "color=s=320x320:r=50:d=1",
                "-vf",
                "select='not(between(n,10,23))'",
                "-fps_mode",
                "passthrough",
                "-bf",
                "0",
                "-threads",
                "1",
                "-c:v",
                "libx264",
                str(source),
            ],
            check=True,
        )
        before = timeline(source)
        times = transcode(source, dest)
        self.assertEqual(len(times), 36)
        self.assertEqual(before, times)
        self.assertEqual(max(b - a for a, b in itertools.pairwise(times)), 300_000)
        stats = _inspect(dest, {}, "test", Counter())
        self.assertIn("long_gap", stats["flags"])
        self.assertEqual(stats["max_gap_us"], 300_000)
        inspect_video(dest)
        other = self.folder / "slow.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "color=s=320x320:r=16:d=1",
                "-threads",
                "1",
                "-c:v",
                "libx264",
                str(other),
            ],
            check=True,
        )
        with self.assertRaisesRegex(ValueError, "16.00 fps"):
            transcode(other, self.folder / "refused.mp4")
        self.assertFalse((self.folder / "refused.mp4").exists())

    def test_split_specific_intake_does_not_publish_holdouts(self):
        make_plan(self.plan)
        rows = schedule(read_plan(self.plan))
        split = self.root / "kit"
        initial = field_kit(self.plan, split)
        self.assertEqual((initial["roles"], initial["planned"]), (6, 96))
        self.assertNotIn("lip-test", (split / "index.html").read_text())
        review = (split / "review.html").read_text()
        self.assertEqual(
            {r["clip"] for r in rows if r["clip"] in review},
            {r["clip"] for r in rows if r["split"] == "dev"},
        )
        self.assertNotIn("@@", review)

        for card in (split / "record").iterdir():
            page = card.read_text()
            self.assertEqual(
                {r["clip"] for r in rows if r["clip"] in page},
                {r["clip"] for r in rows if r["actor"] == card.stem},
            )
            self.assertIn("audio:false", page)
            self.assertNotIn('"facts"', page)
            self.assertNotIn("continuous-", page)
            self.assertNotIn("@@", page)
        with self.assertRaises(ValueError):
            field_kit(self.plan, split)
        with self.assertRaises(ValueError):
            field_kit(self.plan, self.root / "empty", split="other")
        other = field_kit(self.plan, self.root / "other", split="test")
        self.assertEqual(other["planned"], 288)
        self.assertNotEqual(initial["plan_sha256"], other["plan_sha256"])

    def test_no_consent_or_declined_clip_is_not_read(self):
        make_plan(self.plan)
        rows = schedule(read_plan(self.plan))
        handout = field_kit(self.plan, self.root / "kit")
        first = rows[0]
        e = entry(first, b"unreadable")
        decision = {
            "version": FORM,
            "split": "dev",
            "plan": handout["plan_sha256"],
            "entries": {first["clip"]: e},
        }
        path = self.folder / (first["clip"] + ".mp4")
        path.write_bytes(b"bytes-that-should-not-be-read")
        for field in CHECKS:
            e[field] = "no"
            self.file.write_text(json.dumps(decision))
            with (
                patch("m2m.field.shutil.copyfile") as cp,
                patch("m2m.field.transcode") as transcode,
            ):
                report = intake(self.plan, [self.folder], [self.file])
                self.assertEqual(report["checked"], 0)
                self.assertFalse(report["complete"])
                cp.assert_not_called()
                transcode.assert_not_called()
            e[field] = "yes"
        self.file.write_text(json.dumps(decision))
        with self.assertRaisesRegex(ValueError, "changed since review"):
            intake(self.plan, [self.folder], [self.file])
        with self.assertRaisesRegex(ValueError, "every recording"):
            intake(self.plan, [self.folder], [self.file], output=self.output)
        self.assertFalse(self.output.exists())
        with self.assertRaisesRegex(ValueError, "duplicate"):
            intake(self.plan, [self.folder], [self.file, self.file])
        with self.assertRaisesRegex(ValueError, "more than once"):
            intake(self.plan, [self.folder, self.folder], [self.file])
        decision["split"] = "test"
        self.file.write_text(json.dumps(decision))
        with self.assertRaisesRegex(ValueError, "split"):
            intake(self.plan, [self.folder], [self.file])
        decision["split"] = "dev"
        decision["plan"] = "0" * 64
        self.file.write_text(json.dumps(decision))
        with self.assertRaisesRegex(ValueError, "plan"):
            intake(self.plan, [self.folder], [self.file])

    def test_page_verification_is_read_only_and_isolated_by_split(self):
        make_plan(self.plan)
        ctx = self.root / "kit"
        with self.assertRaisesRegex(ValueError, "directories"):
            field_kit(self.plan, ctx, verify=True)
        self.assertFalse(ctx.exists())
        initial = field_kit(self.plan, ctx)
        card = next((ctx / "record").iterdir())
        original = card.read_bytes()
        when = card.stat().st_mtime_ns
        (ctx / ".DS_Store").write_bytes(b"ignored")
        self.assertEqual(field_kit(self.plan, ctx, verify=True), dict(initial, verified=True))
        self.assertEqual(card.stat().st_mtime_ns, when)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            field_kit(self.plan, ctx, verify=True, split="test")
        extra = ctx / "record" / "extra.html"
        extra.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            field_kit(self.plan, ctx, verify=True)
        extra.unlink()
        card.write_bytes(original.replace(b"audio:false", b"audio: true"))
        with self.assertRaisesRegex(ValueError, "Changed"):
            field_kit(self.plan, ctx, verify=True)
        self.assertIn(b"audio: true", card.read_bytes())
        card.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            field_kit(self.plan, ctx, verify=True)
        real = self.root / "real"
        real.write_bytes(original)
        card.symlink_to(real)
        with self.assertRaisesRegex(ValueError, "linked"):
            field_kit(self.plan, ctx, verify=True)

    def test_replay_and_mutation_checks(self):
        pairs = self.root / "sample.jsonl"
        pairs.write_text("\n".join(PAIRS.read_text().splitlines()[:2]) + "\n")
        plan(messages(pairs), self.plan, "write")
        info = field_kit(self.plan, self.root / "kit", pairs=pairs)
        doc = {"version": FORM, "split": "dev", "plan": info["plan_sha256"], "entries": {}}
        rows = load(self.plan / "schedule.jsonl")
        paths = []
        for i, r in enumerate(row for row in rows if row["split"] == "dev"):
            suffix = [".mp4", ".webm", ".mov"][i % 3]
            path = self.folder / (r["clip"] + suffix)
            example_file(path, f"0x{(i * 170171) % 16777216:06x}", audio=i == 0)
            paths.append(path)
            doc["entries"][r["clip"]] = entry(r, path.read_bytes())
        self.file.write_text(json.dumps(doc))
        before = intake(self.plan, [self.folder], [self.file], pairs=pairs)
        self.assertTrue(before["complete"])
        self.assertEqual(before["warnings"]["low_motion"], 6)
        result = intake(self.plan, [self.folder], [self.file], output=self.output, pairs=pairs)
        self.assertEqual(result["checked"], 6)
        self.assertEqual(
            {f.name for f in self.output.iterdir()}, {"suite", "review.csv", "receipt.json"}
        )
        self.assertFalse((self.output / "suite/test").exists())
        self.assertNotIn("write-test", (self.output / "review.csv").read_text())
        with self.assertRaisesRegex(ValueError, "new dedicated"):
            intake(self.plan, [self.folder], [self.file], output=self.output, pairs=pairs)
        for row in read_index(self.output / "suite/dev"):
            self.assertNotIn("participant", row)
            self.assertNotIn("clip", row)
        quick = recheck(self.plan, self.output, pairs=pairs)
        self.assertFalse(quick["source_replay"])
        self.assertFalse(quick["externally_checked"])
        full = recheck(
            self.plan,
            self.output,
            pairs=pairs,
            folders=[self.folder],
            decisions=[self.file],
            expected=result["receipt_sha256"],
        )
        self.assertTrue(full["source_replay"])
        self.assertTrue(full["externally_checked"])
        with self.assertRaisesRegex(ValueError, "external checksum"):
            recheck(self.plan, self.output, pairs=pairs, expected="1" * 64)
        paths[0].write_bytes(b"replaced after approval")
        with self.assertRaisesRegex(ValueError, "Changed source"):
            recheck(
                self.plan, self.output, pairs=pairs, folders=[self.folder], decisions=[self.file]
            )
        path = self.output / "receipt.json"
        receipt = json.loads(path.read_text())
        receipt["summary"]["checked"] = 5
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "Receipt differs"):
            recheck(self.plan, self.output, pairs=pairs)

    def test_separation_and_cohort(self):
        plan(messages(), self.plan)
        dev = field_kit(self.plan, self.root / "dev")
        test = field_kit(self.plan, self.root / "test", split="test")
        self.assertEqual((dev["roles"], dev["planned"]), (9, 84))
        self.assertEqual((test["roles"], test["planned"]), (6, 216))
        rows = load(self.plan / "schedule.jsonl")
        for split, form in [("dev", dev), ("test", test)]:
            r = next(r for r in rows if r["split"] == split)
            doc = {
                "version": FORM,
                "plan": form["plan_sha256"],
                "split": split,
                "entries": {
                    r["clip"]: dict(
                        entry(r, b"content"), participant="SAME" if split == "dev" else "same"
                    )
                },
            }
            (self.root / (split + ".json")).write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "Participant conflict: split"):
            intake(
                self.plan,
                [self.folder],
                [self.root / "dev.json", self.root / "test.json"],
                include_test=True,
            )
