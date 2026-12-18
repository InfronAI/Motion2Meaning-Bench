"""A tiny, disposable three-mode sentence study. Never substitute these patterns for participants."""

import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from m2m.blind import _cases, _filename, make_packs, summarize_readers
from m2m.catalog import PAIRS, dump, load, messages, plan, read_index, schedule
from m2m.field import FORM, field_kit, intake
from m2m.message_reading import choice, parse
from m2m.panel import CHECKS, coordinate
from tests.test_field import entry, example_file
from tests.test_panel import write_roster


def fixture(root, *, jump=False):
    pairs = root / "pairs.jsonl"
    dump(pairs, [next(item for item in load(PAIRS) if item["id"] == "n01")])
    catalog, folder, output = root / "plan", root / "recordings", root / "built"
    items = messages(pairs)
    plan(items, catalog)
    kit = field_kit(catalog, root / "kit", pairs=pairs)
    folder.mkdir()
    reviews = {}
    for i, row in enumerate(schedule(items)):
        path = folder / (row["clip"] + ".mp4")
        if i == 0 and jump:
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-nostdin",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=0x808080:s=320x320:r=25:d=0.8",
                    "-vf",
                    "drawbox=color=0x898989:t=fill:enable='gte(n,10)'",
                    "-threads",
                    "1",
                    "-c:v",
                    "libx264",
                    str(path),
                ],
                check=True,
            )
        else:
            example_file(path, f"0x{(i * 91771) % 16777216:06x}")
        reviews[row["clip"]] = entry(row, path.read_bytes())
    doc = {"version": FORM, "plan": kit["plan_sha256"], "split": "dev", "entries": reviews}
    form = root / "form.json"
    form.write_text(json.dumps(doc))
    intake(catalog, [folder], [form], output=output, pairs=pairs)
    return {"message_suite": output / "suite/dev", "pairs": pairs}


class TestMessages(unittest.TestCase):
    def test_reading_accepts_aliases_rejects_an_inferred_affirmative(self):
        full = parse(
            {
                "text": "周三下午五点开会",
                "facts": {"事项": "会议", "否定": "0", "时间": "下午五点", "星期": "周三"},
            }
        )
        self.assertEqual(dict(choice(full)), {"事项": "开会", "星期": "3", "时间": "17:00"})
        for bad in (
            1,
            "开会",
            {},
            {"text": "", "facts": {"事项": "开会", "否定": "0"}},
            {"text": "开会", "facts": {"事项": "开会"}},
            {"text": "开会", "facts": {"否定": "1"}},
            {"text": "开会", "facts": {"事项": "开会", "否定": False}},
            {"text": "开会", "facts": {"事项": "开会", "否定": "0", "标识": "不允许"}},
        ):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                parse(bad)

    def test_private_long_messages_and_majority(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = fixture(root)
            suite = args["message_suite"]
            study = root / "study"
            for invalid in (
                {"message_suite": suite},
                {"message_suite": suite, "number_suite": suite},
                {"message_suite": Path("tasks/dev")},
                {"number_suite": suite},
            ):
                with self.assertRaises(ValueError):
                    _cases("dev", **invalid)
            with self.assertRaises(ValueError):
                _cases("test", **args)
            stat = make_packs(study, "dev", **args)
            self.assertEqual((stat["packets"], stat["judgments"]), (18, 36))
            before = coordinate(study, init=True, desk=True, **args)
            self.assertFalse(before["ready"])
            with (study / "roster.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            for i, row in enumerate(rows):
                row.update(reader=f"test{i}", **dict.fromkeys(CHECKS, "yes"))
            write_roster(study, rows)
            inbox = root / "incoming"
            inbox.mkdir()
            labels = {r["name"]: r for r in read_index(suite)}
            manifest = json.loads((study / "coordinator.json").read_text())
            for packet in manifest["packets"]:
                page = (study / (_filename(packet) + ".html")).read_text()
                self.assertNotIn("@@", page)
                self.assertNotIn("请别开灯", page)
                self.assertNotIn("n01", page.split("const {items,packet}=")[0])
                self.assertNotIn('"target":', page)
                answers = {}
                for code, name in packet["items"].items():
                    row = labels[name]
                    self.assertNotIn(name, page)
                    facts = {**row["facts"], "事项": "打开", "对象": "电灯"}
                    value = {"text": row["text"], "facts": facts}
                    if row["mode"] == "lip" and row["take"] == 1 and row["side"] == "A":
                        # Three different whole answers; a majority for each individual
                        # field may not be pooled into a fabricated majority answer.
                        if packet["slot"] == 1:
                            facts["对象"] = "窗"
                        elif packet["slot"] == 2:
                            facts["事项"] = "关"
                    if row["mode"] == "sign" and row["take"] == 2 and row["side"] == "B":
                        value = None
                    answers[code] = {"value": value, "note": "sensitive note"}
                doc = {"packet": packet["id"], "answers": answers}
                (inbox / (packet["id"] + ".json")).write_text(json.dumps(doc))
            rows[0]["reader"] = "LIP-DEV-01"
            write_roster(study, rows)
            args.update(audit_plan=root / "plan")
            with self.assertRaisesRegex(ValueError, "assignment and consent"):
                coordinate(study, inbox=inbox, adjudicate=True, **args)
            clash = coordinate(study, adjudicate=True, **args)
            self.assertEqual(clash["received"], 0)
            self.assertIn("also_recorded", clash["packets"][0]["issues"])
            self.assertNotIn("analysis", clash)
            self.assertFalse((study / "adjudicate.html").exists())
            rows[0]["reader"] = "corrected"
            write_roster(study, rows)
            result = coordinate(study, inbox=inbox, desk=True, adjudicate=True, **args)
            self.assertEqual(result["adjudication"]["issues"], 12)
            self.assertIn("low_motion", (study / "adjudicate.html").read_text())
            self.assertNotIn("sensitive note", (study / "adjudicate.html").read_text())
            del args["audit_plan"]
            self.assertTrue(result["ready"])
            output = result["analysis"]["messages"]
            dim = output["by_dimension"]["negation"]
            self.assertEqual((dim["majority_target_hits"], dim["majority_facts_hits"]), (11, 10))
            self.assertEqual(dim["abstained"], 3)
            self.assertEqual(output["by_mode"]["lip"]["outcomes"]["undecided"], 1)
            self.assertEqual(output["majority"]["three_way"]["exact"], 2)
            self.assertEqual(output["majority"]["six_of_six"]["exact"], 0)
            self.assertEqual(output["transcription"]["write"]["exact"], 12)
            self.assertNotIn("sign", output["transcription"])
            self.assertEqual(
                summarize_readers(study, **args)["messages"]["majority"], output["majority"]
            )
            private = (study / "panel.html").read_text()
            for secret in ("请别开灯", "sensitive note", "test12", "电灯"):
                self.assertNotIn(secret, private)
