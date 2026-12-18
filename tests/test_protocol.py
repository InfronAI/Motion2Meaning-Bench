import csv
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from m2m.catalog import CHECKS, MODES, PAIRS, ROOT, approved, dump, load, messages, plan, schedule
from m2m.grade import MAX_BYTES, canonical, characters, distance, score, verify
from m2m.report import aggregate, sanity


def encode(row):
    return json.dumps({k: row[k] for k in ("text", "facts")}, ensure_ascii=False).encode()


def fill_review(directory):
    sheet = directory / "review.csv"
    with sheet.open(encoding="utf-8-sig", newline="") as stream:
        reviews = list(csv.DictReader(stream))
    for entry in reviews:
        entry.update({key: "yes" for key in CHECKS}, participant=entry["actor"])
    save_review(sheet, reviews)
    return reviews


def save_review(sheet, reviews):
    with sheet.open("w", encoding="utf-8", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=reviews[0])
        out.writeheader()
        out.writerows(reviews)


class CatalogTest(unittest.TestCase):
    def test_pilot_balanced_and_frozen(self):
        items = messages()
        self.assertEqual(items, load(ROOT / "data/pilot/messages.jsonl"))
        self.assertEqual(len(items), 48)
        self.assertEqual(
            Counter(m["dimension"] for m in items).most_common(),
            [
                (d, 8)
                for d in ("quantity", "time", "direction", "negation", "correction", "location")
            ],
        )
        rows = schedule(items)
        self.assertEqual(rows, load(ROOT / "data/pilot/schedule.jsonl"))
        self.assertEqual(Counter(r["mode"] for r in rows), {m: 100 for m in MODES})
        self.assertEqual(len({r["clip"] for r in rows}), 300)
        self.assertEqual(Counter(r["split"] for r in rows), {"dev": 84, "test": 216})
        for key in ("actor", "pair", "text"):
            dev = {r[key] for r in rows if r["split"] == "dev"}
            self.assertTrue(dev.isdisjoint({r[key] for r in rows if r["split"] == "test"}))

    def test_canonical_duplicates_rejected(self):
        pair = load(PAIRS)[0]
        pair["variants"][1][1] = "十二"
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "invalid.jsonl"
            dump(file, [pair])
            with self.assertRaisesRegex(ValueError, "one normalized"):
                messages(file)

    def test_review_gate_and_isolation(self):
        items = messages()
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            plan(items, directory)
            sheet = directory / "review.csv"
            with self.assertRaisesRegex(ValueError, "Missing participant"):
                approved(schedule(items), sheet)
            reviews = fill_review(directory)
            before = sheet.read_bytes()
            plan(items, directory)
            self.assertEqual(sheet.read_bytes(), before)
            approved(schedule(items), sheet)
            for record in reviews:
                if record["actor"] == "write-test-01":
                    record["participant"] = "LIP-dev-01"
            save_review(sheet, reviews)
            with self.assertRaisesRegex(ValueError, "both dev and test"):
                approved(schedule(items), sheet)
            reviews = fill_review(directory)
            reviews[0]["visual_ok"] = "no"
            save_review(sheet, reviews)
            with self.assertRaisesRegex(ValueError, "review"):
                approved(schedule(items), sheet)


class GradingTest(unittest.TestCase):
    def test_all_references_and_contrasts(self):
        items = messages()
        for a, b in zip(items[::2], items[1::2], strict=True):
            for target, other in ((a, b), (b, a)):
                perfect = score(target, encode(target))
                self.assertEqual(
                    (perfect["exact"], perfect["target_hit"], perfect["edits"]), (1, 1, 0)
                )
                miss = score(target, encode(other))
                self.assertEqual((miss["exact"], miss["target_hit"]), (0, 0))

    def test_semantics_independent_of_wording(self):
        gold = next(m for m in messages() if m["pair"] == "c01")
        other = {
            "text": "周三的会推迟两小时",
            "facts": {
                "事项": "会议",
                "原时间": "下午三点",
                "时间": "１７：００",
                "星期": "星期三",
                "否定": False,
            },
        }
        result = score(gold, encode(other))
        self.assertEqual(result["exact"], 1)
        self.assertGreater(result["edits"], 0)
        other["facts"]["时间"] = "15:00"
        self.assertEqual(score(gold, encode(other))["exact"], 0)
        self.assertEqual(canonical({"地点": "东门"}), {"地点": "门", "方向": "东"})
        self.assertEqual(
            canonical({"数量": "二十", "星期": "礼拜天", "时间": "上午九点一刻"}),
            {"数量": "20", "星期": "7", "时间": "09:15"},
        )
        self.assertEqual(distance(characters("Ａ，Ｂ C！"), "abc"), 0)
        self.assertEqual(distance("时间", "日期和时间"), 3)

    def test_missing_wrong_extra_and_malformed(self):
        row = messages()[0]
        for raw in (
            b"",
            b"null",
            b"[]",
            b"{}",
            b"{",
            b"\xff",
            b"x" * (MAX_BYTES + 1),
            b'{"text":"a","text":"b","facts":{}}',
            b'{"text":"hey","facts":{"fake":"5"}}',
            encode(dict(row, text=" ")),
            encode(dict(row, facts={"事项": ["打印"]})),
        ):
            result = score(row, raw)
            self.assertEqual(
                (result["exact"], result["valid"], result["edits"]), (0, 0, len(row["text"]))
            )
        extra = dict(row, facts={**row["facts"], "地点": "公园"})
        self.assertEqual(score(row, encode(extra))["exact"], 0)
        self.assertEqual(score(row, encode(dict(row, facts={"事项": "打印"})))["exact"], 0)

    def test_verifier_replaces_stale_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            gold, sub = directory / "gold", directory / "answer"
            gold.write_text(json.dumps(messages()[0]))
            sub.write_bytes(encode(messages()[0]))
            verify(gold, sub, directory)
            self.assertEqual((directory / "reward.txt").read_text(), "1\n")
            sub.unlink()
            verify(gold, sub, directory)
            self.assertEqual((directory / "reward.txt").read_text(), "0\n")


class MetricsTest(unittest.TestCase):
    def test_always_a(self):
        results = sanity(schedule(messages()))
        self.assertEqual(results["accuracy"], 0.5)
        self.assertEqual(results["pair"], {"n": 150, "accuracy": 0})
        self.assertEqual(results["three_way"], {"n": 100, "accuracy": 0.5})

    def test_pair_and_triad_grouping(self):
        rows = schedule(messages()[:2])
        # One failure in nine paired trials and six matched triplets.
        scored = [
            dict(r, source="human", coverage="all", **score(r, encode(r) if i else b""))
            for i, r in enumerate(rows)
        ]
        result = aggregate(scored)
        self.assertEqual(result["overall"]["pair"]["accuracy"], 8 / 9)
        self.assertEqual(result["overall"]["three_way"]["accuracy"], 5 / 6)
        self.assertIsNone(result["by_mode"]["sign"]["cer"])
        self.assertIsNone(result["by_mode"]["write"]["three_way"])
        with self.assertRaises(ValueError):
            aggregate(scored[:-1])
        scored[0]["source"] = "synthetic"
        with self.assertRaises(ValueError):
            aggregate(scored)
