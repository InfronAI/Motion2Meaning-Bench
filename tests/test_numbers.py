import csv
import json
import random
import tempfile
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from experiments import number_design as simulation
from experiments.reuse import match
from m2m import number_design as design
from m2m.blind import make_packs, summarize_readers
from m2m.build import build, task_files
from m2m.catalog import approved, collection_progress, schedule
from m2m.crossed import crossed
from m2m.grade import score
from m2m.numbers import _public, audit_plan, make_plan, read_plan, validate_index


class ContinuousTest(unittest.TestCase):
    def test_simulation_tables_use_the_published_endpoints(self):
        data = json.loads(simulation.REPORT.read_text())
        methods = [data["methods"][k] for k in simulation.METHODS]
        self.assertTrue(all(m["accepted"] == 1024 and not m["failed_draws"] for m in methods))
        text = simulation.REPORT.with_suffix(".md").read_text()
        tables = [block.splitlines()[2:] for block in text.split("\n\n") if block.startswith("|")]
        self.assertEqual([len(t) for t in tables], [8, 4, 3])
        counts = (
            ("dev", "all_positions"),
            ("dev", "no_leading_zero"),
            ("dev", "zero_both_lengths"),
            ("dev", "both_repeat_types_every_cell"),
            ("test", "both_repeat_types_every_cell"),
            (None, "any_shared_triple"),
            ("dev", "any_public_triple"),
            ("test", "any_public_triple"),
        )
        for line, (split, stat) in zip(tables[0], counts, strict=True):
            values = [f"{(m[split] if split else m)[stat]:,}" for m in methods]
            self.assertEqual(line.strip("| ").split(" | ")[1:], values)
        for i, line in enumerate(tables[1]):
            metrics = methods[max(0, i - 1)]["substitution_location"]["all"]
            key = "repeat" if i else "uniform"
            values = [metrics[length]["hit_rates"][key] for length in ("3", "4", "all")]
            self.assertEqual(line.strip("| ").split(" | ")[1:], [f"{v:.2%}" for v in values])
        for line, m in zip(tables[2], methods, strict=True):
            held = m["substitution_location"]["held"]
            values = [held["all"]["hit_rates"][k] for k in ("length", "shape", "shape_zero")]
            values.extend(held[n]["hit_rates"]["shape_zero"] for n in ("3", "4"))
            self.assertEqual(held["all"]["n"], 512 * 24)
            self.assertEqual(line.strip("| ").split(" | ")[1:], [f"{v:.2%}" for v in values])

    def test_balanced_catalog_and_independent_commitment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "plan"
            record = make_plan(out, balanced=True)
            sha = record["catalog_sha256"]
            audit = audit_plan(out, expected=sha, require_balanced=True)
            self.assertTrue(audit["balanced"] and audit["externally_checked"])
            self.assertEqual(audit["shared_triples"] + audit["public_triples"], 0)
            self.assertEqual(audit["verified_cards"], 12)
            rows = schedule(read_plan(out))
            for split, n in (("dev", 96), ("test", 288)):
                selected = [r for r in rows if r["split"] == split]
                validate_index(selected)
                self.assertEqual(len(selected), n)
            with self.assertRaisesRegex(ValueError, "external checksum"):
                audit_plan(out, expected="f" * 64)
            with self.assertRaisesRegex(ValueError, "new private"):
                make_plan(out, balanced=True)
            other = root / "original"
            make_plan(other)
            with self.assertRaisesRegex(ValueError, "balanced design"):
                audit_plan(other, require_balanced=True)
            with (
                patch.object(design, "generate", side_effect=ValueError("capacity")),
                self.assertRaisesRegex(ValueError, "capacity"),
            ):
                make_plan(root / "empty", balanced=True)
            self.assertFalse((root / "empty").exists())

    def test_strata_and_repeated_position_control_from_strings(self):
        public = _public()
        for seed in (1, 53, 3343, 3335, 9204):
            pairs = design.generate(random.Random(seed), public)
            self.assertTrue(design.meets_design(pairs, public))
            seen = {s[j : j + 3] for s in public for j in range(len(s) - 2)}
            for split, size in (("dev", 1), ("test", 3)):
                selected = [p for p in pairs if p["split"] == split]
                hist, first, repeated = Counter(), set(), Counter()
                for p in selected:
                    a, b = p["numbers"]
                    runs = {s[j : j + 3] for s in (a, b) for j in range(len(s) - 2)}
                    self.assertFalse(runs & seen)
                    seen.update(runs)
                    pos = next(j for j in range(len(a)) if a[j] != b[j])
                    first.add(pos)
                    for side in (a, b):
                        hist.update(side)
                        if len(set(side)) == len(side) - 1:
                            repeated[p["dimension"], len(side)] += 1
                            if p["dimension"] == "substitution" and side.count(side[pos]) == 1:
                                repeated["unaffected", len(side)] += 1
                self.assertEqual(
                    sorted(hist.values()), [5] * 4 + [6] * 6 if size == 1 else [16] * 2 + [17] * 8
                )
                self.assertEqual(first, set(range(4)))
                for cell in design.CELLS:
                    self.assertEqual(repeated[cell], 2 * size)
                self.assertEqual(repeated["unaffected", 3], 0 if size == 1 else 2)
                self.assertIn(repeated["unaffected", 4], (0,) if size == 1 else (2, 4))
            self.assertFalse(design.meets_design(pairs, public | {pairs[0]["numbers"][0]}))

    def test_design_diagnostics_use_one_side_and_separate_training_draws(self):
        train = {"dimension": "substitution", "numbers": ["101", "102"]}
        held = {"dimension": "substitution", "numbers": ["505", "585"]}
        result = simulation.cue_report([(True, [train]), (False, [held])])
        self.assertEqual(result["held"]["all"]["n"], 2)
        rates = result["held"]["all"]["hit_rates"]
        self.assertEqual(rates["repeat"], 0)
        self.assertEqual(rates["length"], 0)
        self.assertEqual(rates["shape"], 0)
        self.assertAlmostEqual(rates["shape_zero"], 1 / 6)
        self.assertEqual(simulation.guesses("005", 0, {})["shape"], Fraction(1, 3))
        self.assertEqual(simulation.guesses("0001", 1, {})["repeat"], Fraction(1, 3))
        self.assertEqual(simulation.guesses("1001", 3, {})["repeat"], Fraction(1, 4))
        for i in range(3):
            a = simulation.draw("stratified", i, _public())
            b = simulation.draw("controls", i, _public())
            self.assertEqual(a[:8], b[:8])
            self.assertFalse(design.meets_design(a, _public()))

    def test_cues_and_reader_packets_are_role_specific(self):
        import hashlib

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = root / "plan"
            make_plan(plan)
            rows = schedule(read_plan(plan))
            cards = list((plan / "cues").glob("*.html"))
            self.assertEqual(len(cards), 12)
            for card in cards:
                page = card.read_text()
                self.assertNotIn("continuous-", page)
                self.assertNotIn("participant", page)
                self.assertNotIn("@@DATA@@", page)
                self.assertEqual(
                    {r["clip"] for r in rows if r["clip"] in page},
                    {r["clip"] for r in rows if r["actor"] == card.stem},
                )
            study = root / "study"
            suite = root / "pilot"
            dev = [dict(r, name=r["clip"]) for r in rows if r["split"] == "dev"]
            for r in dev:
                file = suite / r["name"] / "environment/input.mp4"
                file.parent.mkdir(parents=True)
                file.write_bytes(r["name"].encode())
                r["sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
            with patch("m2m.blind.read_index", return_value=dev), patch("m2m.build.check") as check:
                with self.assertRaises(ValueError):
                    make_packs(study, "test", number_suite=suite)
                stats = make_packs(study, "dev", number_suite=suite)
                check.assert_called_once_with(suite)
                self.assertEqual((stats["packets"], stats["judgments"]), (18, 288))
                manifest = json.loads((study / "coordinator.json").read_text())
                by_name = {r["name"]: r for r in dev}
                for packet in manifest["packets"]:
                    name = "continuous-{mode}-take{take}-{slot}.html".format(**packet)
                    html = (study / name).read_text()
                    self.assertNotIn("orange", html)
                    self.assertNotIn('"facts"', html)
                    self.assertEqual(len(packet["items"]), 16)
                    self.assertEqual(
                        {by_name[k]["take"] for k in packet["items"].values()}, {packet["take"]}
                    )
                    answers = {
                        code: {"value": by_name[k]["facts"]["号码"], "note": ""}
                        for code, k in packet["items"].items()
                    }
                    doc = {"packet": packet["id"], "answers": answers}
                    (study / "responses" / (packet["id"] + ".json")).write_text(json.dumps(doc))
                report = summarize_readers(study, number_suite=suite)
                self.assertTrue(report["complete"])
                self.assertEqual(report["continuous"]["majority"]["six_of_six"]["exact"], 16)
                result = report["continuous"]
                self.assertEqual(result["individual_by_take"]["2"]["sign"]["correct"], 48)
                self.assertEqual(result["individual_by_take"]["1"]["lip"]["correct_pairs"], 24)
                self.assertEqual(result["individual"]["lip"]["correct_pairs"], 48)
                self.assertEqual(result["majority"]["paired_takes"]["all_cells"]["both"], 8)

    def test_paired_roles_match_the_same_number_and_contrast(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "plan"
            make_plan(folder)
            rows = [r for r in schedule(read_plan(folder)) if r["split"] == "dev"]
            pairs = sorted({r["pair"] for r in rows})
            # A single miss in each group, on different pairs. Another pair
            # is lost in both groups, but on different sides and modes.
            errors = {
                (pairs[0], "A", 1, "lip"),
                (pairs[1], "A", 2, "lip"),
                (pairs[2], "B", 1, "sign"),
                (pairs[2], "A", 2, "write"),
            }
            for r in rows:
                key = r["pair"], r["side"], r["take"], r["mode"]
                r.update(exact=int(key not in errors), valid=1)
            counts = crossed(rows)["paired_takes"]
            self.assertEqual(counts["three_way"]["both"], 12)
            self.assertEqual(counts["by_mode"]["lip"]["pairs"]["both"], 6)
            self.assertEqual(counts["by_mode"]["lip"]["messages"]["both"], 14)
            self.assertEqual(
                counts["all_cells"],
                {
                    "n": 8,
                    "first": 6,
                    "second": 6,
                    "both": 5,
                    "first_only": 1,
                    "second_only": 1,
                    "neither": 1,
                },
            )
            self.assertEqual(crossed(rows[::-1])["paired_takes"], counts)
            with self.assertRaisesRegex(ValueError, "both recording roles"):
                crossed([r for r in rows if r["take"] == 1])

    def test_private_coverage_counts_messages_once_and_checks_actual_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "plan"
            make_plan(folder)
            info = audit_plan(folder)
            self.assertEqual(info["verified_cards"], 12)
            for split, n in [("dev", 16), ("test", 48)]:
                counts = info["splits"][split]
                self.assertEqual(counts["messages"], n)
                self.assertEqual(sum(counts["digit_frequency"]), n * 7 // 2)
                self.assertEqual(sum(sum(c["first_difference"]) for c in counts["changes"]), n // 2)
                self.assertLessEqual(counts["adjacent_repeat"], counts["repeated_digit"])
                self.assertNotIn("numbers", counts)
            page = next((folder / "cues").glob("*.html"))
            page.write_text("stale")
            with self.assertRaisesRegex(ValueError, "card has changed"):
                audit_plan(folder)
            page.unlink()
            with self.assertRaisesRegex(ValueError, "Cue cards"):
                audit_plan(folder)

    def test_order_recovery_and_ties(self):
        templates = {"a": (1, 2), "b": (9, 8)}
        sequence = (1, 2, 9, 8)
        for condition in ("length", "unordered"):
            self.assertGreater(len(match(templates, sequence, condition)), 1)
        self.assertEqual(match(templates, sequence, "ordered"), [("a", "b")])
        self.assertEqual(match(templates, (1, 2, 1, 2), "ordered"), [("a", "a")])
        self.assertEqual(match(templates, (1,), "ordered"), [])

    def test_design_and_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "plan"
            totals = make_plan(p)
            with self.assertRaises(ValueError):
                make_plan(p)
            self.assertEqual((totals["dev"], totals["test"]), (96, 288))
            items = read_plan(p)
            self.assertEqual(len({i["text"] for i in items}), 64)
            rows = schedule(items)
            for split, permutations in [("dev", 16), ("test", 720**4)]:
                group = [dict(r, valid=1, exact=1) for r in rows if r["split"] == split]
                validate_index(group)
                self.assertEqual(crossed(group)["permutations_per_mode"], permutations)
                with self.assertRaises(ValueError):
                    validate_index(group[12:])
            for r in rows[:3]:
                files = task_files(dict(r, source="human", name="test"))
                self.assertNotIn(r["text"], files["instruction.md"])
                self.assertNotIn("orange", files["instruction.md"])
                self.assertNotIn("participant", str(files))
                self.assertNotIn("solution/SOURCES.md", files)
                gold = json.loads(files["tests/gold.json"])
                self.assertEqual(score(gold, files["solution/reference.json"].encode())["exact"], 1)
            self.assertEqual(collection_progress(p, p)["total"]["ready"], 0)
            with self.assertRaises(ValueError):
                build(items, p / "empty", p, p / "review.csv", dev_only=True)
            (p / "numbers.json").write_text("[]")
            with self.assertRaises(ValueError):
                read_plan(p)

    def test_dev_pilot_keeps_split_separation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "plan"
            make_plan(p)
            rows = schedule(read_plan(p))
            sheet = p / "review.csv"
            with sheet.open(encoding="utf-8-sig") as f:
                records = list(csv.DictReader(f))

            def save():
                with sheet.open("w", encoding="utf-8-sig", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=list(records[0]))
                    writer.writeheader()
                    writer.writerows(records)

            for r in records:
                if r["split"] == "dev":
                    r.update(
                        participant=r["actor"], consent="yes", visual_ok="yes", meaning_ok="yes"
                    )
            save()
            approved(rows, sheet, dev_only=True)
            with self.assertRaises(ValueError):
                approved(rows, sheet)
            next(r for r in records if r["split"] == "test")["participant"] = "lip-dev-01"
            save()
            with self.assertRaisesRegex(ValueError, "both dev and test"):
                approved(rows, sheet, dev_only=True)
