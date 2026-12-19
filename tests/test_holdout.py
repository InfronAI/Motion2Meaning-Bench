"""Published holdout only. Cross-check rates without using the reporting aggregator."""

import json
import unittest
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from itertools import product

from experiments import holdout, holdout_data, holdout_models, holdout_overlap, newwords_data
from experiments.newwords_models import METHODS
from experiments.transfer_data import digest


class FollowUpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = newwords_data.read()
        cls.new = holdout_data.read()

    def test_report_tables_follow_the_published_counts(self):
        """Check the displayed labels and all 162 numeric fields, including secondary controls."""
        single = json.loads(holdout.REPORT.read_text())
        joint = json.loads(holdout_overlap.REPORT.read_text())
        text = holdout.REPORT.with_suffix(".md").read_text()
        tables = [block.splitlines() for block in text.split("\n\n") if block.startswith("|")]
        self.assertEqual(len(tables), 3)
        actual = [line for table in tables for line in table[2:]]
        expected = []

        def fmt(value, signed=False):
            x = Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            return ("+" if signed and x > 0 else "") + format(x.normalize(), "f").replace("-", "−")

        def row(*cells):
            expected.append("| " + " | ".join(cells) + " |")

        modes = {"lip": "Lip reading", "sign": "Sign language"}
        for study, scope, title in (
            ("primary", "shared", "Ten classes, five shared characters"),
            ("primary", "without_e", "Ten classes, exclude e4 at scoring only"),
            ("drop_word", "shared", "Nine classes, four shared characters after retraining"),
            ("primary", "all", "Ten classes, all available characters in this modality"),
        ):
            for mode, label in modes.items():
                methods = single[study][mode][scope]["methods"]
                a, b = methods["original"], methods["balanced"]
                row(
                    title,
                    label,
                    f"{fmt(a['prior']['both'])} → {fmt(b['prior']['both'])} / {b['prior']['n']}",
                    f"{fmt(a['both'])} → {fmt(b['both'])} / {b['n']}",
                    fmt(b["delta_pp"], True),
                    " to ".join(fmt(v, True) for v in b["fit_range_pp"]),
                )

        names = {
            "original": "Original",
            "balanced": "Balanced mix",
            "duplicate": "Original twice",
            "combined": "Full mix",
            "changed": "Changed only",
        }
        for mode, label in modes.items():
            for method, name in names.items():
                r = single["primary"][mode]["shared"]["methods"][method]
                row(
                    label + " · " + name,
                    *(fmt(r[key]) for key in ("original", "changed", "both", "neither")),
                    " / ".join(fmt(r[key]) for key in ("kept", "gained", "lost")),
                )
        for lip, sign in product(("original", "balanced"), repeat=2):
            item = joint["primary"]["shared"]["methods"][f"{lip}-{sign}"]
            s = item["single"]
            row(
                names[lip],
                names[sign],
                fmt(s["observed"]),
                fmt(s["reordered"]),
                fmt(s["contributions"]["撸"]),
                fmt(s["drop_one"]["撸"]),
                fmt(item["pair"]["observed"]),
            )
        self.assertEqual(actual, expected)

    def test_complementary_people_and_media(self):
        rows = self.new
        self.assertEqual(Counter(r["mode"] for r in rows), {"lip": 48, "sign": 72})
        self.assertEqual(set(holdout_data.SHARED), set("嫩饿也耳撸"))
        for mode, words in (("lip", "也嫩我撸耳饿"), ("sign", "也嫩撸李柳耳肉门饿")):
            seen = {(r["actor"], r["text"], r["altered"]) for r in rows if r["mode"] == mode}
            self.assertEqual(
                seen,
                {
                    (p, w, a)
                    for p in holdout_data.PEOPLE[mode]
                    for w in words
                    for a in (True, False)
                },
            )
            self.assertFalse(
                {p for p, _, _ in seen} & {r["actor"] for r in self.old if r["mode"] == mode}
            )
        for key in ("sha256", "source_sha256"):
            self.assertFalse({r[key] for r in rows} & {r[key] for r in self.old})
        for changed in (
            {"actor": self.old[0]["actor"]},
            {"source_sha256": self.old[0]["source_sha256"]},
            {"sha256": self.old[0]["sha256"]},
        ):
            with self.assertRaisesRegex(ValueError, "Prior participant"):
                next(holdout_models.folds(self.old, [dict(rows[0], **changed), *rows[1:]]))

    def test_both_conditions_must_be_within_one_fit(self):
        def pair(first, second):
            return holdout.paired(
                [
                    {
                        "actor": "p",
                        "text": "耳",
                        "altered": bool(i),
                        "exact": v,
                        "prediction": "耳" if v else "李",
                        "status": "unique",
                    }
                    for i, v in enumerate((first, second))
                ],
                ["p"],
                ["耳"],
            )

        a, b = pair(True, False), pair(False, True)
        result = holdout.summarize(
            [("p", a, a), ("p", b, b)], {"p": pair(True, True)}, ["p"], ["耳"]
        )
        self.assertEqual(
            (result["original"], result["changed"], result["both"], result["lost"]),
            (0.5, 0.5, 0, 1),
        )
        self.assertEqual(result["delta_pp"], -100)
        with self.assertRaisesRegex(ValueError, "Unequal"):
            holdout.summarize([("p", a, a), ("p", b, b)], {"p": a, "q": b}, ["p"], ["耳"])

    def test_score_vectors_and_abstention_on_ties(self):
        row = self.new[0]

        def checked(scores, sha=row["sha256"]):
            return next(
                holdout_models.events(
                    [row["text"], "其"], [row], [{"sha256": sha, "scores": scores}]
                )
            )

        self.assertTrue(checked([0, -1])["exact"])
        self.assertFalse(checked([2, 2])["exact"])
        for invalid in ([True, 0], [2, 1.234567891], [float("nan"), 1], [2]):
            with self.assertRaises(ValueError):
                checked(invalid)
        with self.assertRaises(ValueError):
            checked([2, 0], "other")

    def test_joint_does_not_pool_different_people_or_fits(self):
        words = sorted("甲乙")
        together = [[set(words)]]
        for split in ([[{"甲"}, {"乙"}]], [[{"甲"}], [{"乙"}]]):
            out, _ = holdout_overlap.compare(split, together, words)
            self.assertEqual(out["pair"]["observed"], 0)
            self.assertEqual(out["single"]["observed"], len(split[0]))
        out, dist = holdout_overlap.compare([[{"甲"}]], [[{"甲"}]], words)
        self.assertEqual(dist[0], [1, 0])
        self.assertEqual(out["single"]["reordered"], 0.5)
        self.assertEqual(out["single"]["drop_one"], {"甲": 0, "乙": 1})
        with self.assertRaises(ValueError):
            holdout_overlap.compare(together, together, ["甲", "甲"])

    def test_joint_reversal_and_omission_in_published_runs(self):
        results = holdout_overlap.verify()
        for study, scope in holdout_overlap.STUDIES:
            block = results[study][scope]
            a = block["methods"]["balanced-original"]["single"]
            b = block["methods"]["balanced-balanced"]["single"]
            self.assertGreater(a["observed"], b["observed"])
            self.assertLess(a["drop_one"]["撸"], b["drop_one"]["撸"])
            self.assertEqual(a["n"], 16 * len(block["words"]))
            self.assertEqual(
                block["contrast"]["single"]["n_permutations"], 120 if a["n"] == 80 else 24
            )

    def test_recount_paired_hits_from_the_raw_vectors(self):
        summary = holdout.verify()
        fits = defaultdict(list)
        ref = {r["sha256"]: r for r in self.new}
        with holdout_models.SCORES.open() as stream:
            self.assertEqual(
                json.loads(next(stream))["index_sha256"], digest(holdout_data.DATA / "index.jsonl")
            )
            for record in map(json.loads, stream):
                both = Counter()
                for item in record["trials"]:
                    row = ref[item["sha256"]]
                    scores = item["scores"]
                    idx = record["axis"].index(row["text"])
                    if all(scores[idx] > x for i, x in enumerate(scores) if i != idx):
                        both[row["actor"], row["text"]] += 1
                fits[record["study"], record["mode"], record["method"]].append(
                    {key for key, v in both.items() if v == 2}
                )
        for (study, mode, method), sets in fits.items():
            for scope in ("all", "shared") + (("without_e",) if study == "primary" else ()):
                block = summary[study][mode][scope]
                self.assertEqual(list(block["methods"]), list(METHODS))
                value = block["methods"][method]
                count = sum(w in block["words"] for s in sets for _, w in s)
                self.assertEqual(value["both"], round(float(Fraction(count, len(sets))), 6))
                self.assertEqual(value["fits"], len(sets))
                self.assertEqual(value["n"], len(block["words"]) * 4)
                self.assertAlmostEqual(value["both"], value["kept"] + value["gained"], places=5)
                self.assertAlmostEqual(
                    value["kept"] + value["lost"], block["methods"]["original"]["both"], places=5
                )
                self.assertEqual(sum(value["fit_signs"].values()), len(sets))
        self.assertEqual(len(fits), 20)
