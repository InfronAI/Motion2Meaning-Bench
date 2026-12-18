"""Disposable reader studies only. No responses from a human study are read here."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from m2m.blind import _filename, make_packs
from m2m.catalog import PAIRS, ROOT, read_index
from m2m.panel import CHECKS, FIELDS, _agreement, _dev_readers, _pair_overlap, coordinate


def write_roster(study, rows):
    with (study / "roster.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def make_returns(study, dest):
    packets = json.loads((study / "coordinator.json").read_text())["packets"]
    for packet in packets:
        family = packet["family"]
        cases = {r["name"]: r for r in read_index(ROOT / f"tasks-{family}/dev")}
        gold = {name: r["facts"][r["target"]] for name, r in cases.items()}
        other = {(r["pair"], r["side"]): gold[name] for name, r in cases.items()}
        answers = {}
        for key, name in packet["items"].items():
            row = cases[name]
            value = gold[name]
            if row["mode"] == "write" and packet["slot"] != 1:
                value = other[row["pair"], "A" if row["side"] == "B" else "B"]
            if row["mode"] == "sign" and packet["slot"] != 2:
                value = None
            answers[key] = {"value": value, "note": "do not reproduce this note"}
        path = dest / (_filename(packet) + ".JSON")
        path.write_text(json.dumps({"packet": packet["id"], "answers": answers}))


class TestPanel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.study = Path(tmp.name) / "study"
        self.inbox = Path(tmp.name) / "inbox"
        self.inbox.mkdir()
        make_packs(self.study, "dev")
        self.initial = coordinate(self.study, init=True, desk=True)
        with (self.study / "roster.csv").open(encoding="utf-8-sig", newline="") as stream:
            self.roster = list(csv.DictReader(stream))
        for i, row in enumerate(self.roster):
            row.update(reader=f"PrivateCode_{i}", **dict.fromkeys(CHECKS, "yes"))

    def test_first_run_mixing_and_tampering(self):
        self.assertFalse(self.initial["ready"])
        self.assertEqual((self.initial["verified_pages"], self.initial["expected"]), (18, 108))
        self.assertNotIn("analysis", self.initial)
        with self.assertRaises(FileExistsError):
            coordinate(self.study, init=True)
        path = self.study / "panel.html"
        self.assertNotIn("@@DATA@@", path.read_text())
        path.write_text("Keep my page")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            coordinate(self.study, desk=True)
        self.assertEqual(path.read_text(), "Keep my page")
        self.roster[0]["study"] = "other"
        write_roster(self.study, self.roster)
        with self.assertRaisesRegex(ValueError, "Roster"):
            coordinate(self.study)
        (self.study / "words-lip-1.html").write_text("changed")
        with self.assertRaisesRegex(ValueError, "altered"):
            coordinate(self.study)

    def test_overlap_counts_whole_pair_in_a_single_take(self):
        rows = {str(i): {"pair": "p", "side": "AB"[i % 2], "take": 1 + i // 2} for i in range(4)}
        a = dict(zip(rows, [True, False, True, True], strict=True))
        b = dict(zip(rows, [False, True, True, False], strict=True))
        self.assertEqual(
            _pair_overlap(rows, a, {"m": b})["m"],
            {"both": 0, "reader_only": 1, "model_only": 0, "neither": 1},
        )
        del a["0"]
        with self.assertRaisesRegex(ValueError, "Missing side"):
            _pair_overlap(rows, a, {"m": b})

    def test_conflicts_and_complete_model_crosscheck(self):
        make_returns(self.study, self.inbox)
        write_roster(self.study, self.roster)
        one = next(self.inbox.glob("*.JSON"))
        missing = one.with_suffix(".held")
        one.rename(missing)
        partial = coordinate(self.study, inbox=self.inbox)
        self.assertEqual(partial["received"], 17)
        self.assertNotIn("analysis", partial)
        with self.assertRaisesRegex(ValueError, "already"):
            coordinate(self.study, inbox=self.inbox)
        single = self.inbox / "new"
        single.mkdir()
        missing.rename(single / "reader.json")
        self.roster[4]["reader"] = self.roster[0]["reader"].lower()
        self.roster[6]["unexposed"] = "no"
        self.roster[7]["reader"] = "=not_an_alias"
        write_roster(self.study, self.roster)
        conflict = coordinate(self.study)
        self.assertEqual(conflict["received"], 17)
        self.assertNotIn("analysis", conflict)
        self.assertEqual(conflict["assigned"], 14)
        self.assertIn("repeated_reader", conflict["packets"][0]["issues"])
        self.assertIn("repeated_reader", conflict["packets"][4]["issues"])
        self.assertIn("unexposed", conflict["packets"][6]["issues"])
        self.assertIn("invalid_code", conflict["packets"][7]["issues"])
        self.roster[4]["reader"] = "replacement"
        self.roster[6]["unexposed"] = "yes"
        self.roster[7]["reader"] = "reader7"
        # The reader has disjoint content in words and digits.
        self.roster[9]["reader"] = self.roster[0]["reader"]
        write_roster(self.study, self.roster)
        result = coordinate(self.study, desk=True, inbox=single)
        self.assertEqual((result["readers"], result["judgments"]), (17, 108))
        self.assertTrue(result["ready"])
        for source in (json.dumps(result), (self.study / "panel.html").read_text()):
            self.assertNotIn("PrivateCode", source)
            self.assertNotIn("do not reproduce", source)
        for family, n in (("words", 4), ("digits", 8)):
            report = result["analysis"][family]
            modes = report["by_mode"]
            self.assertEqual(len(report["review"]), n * 3)
            self.assertEqual(modes["lip"]["outcomes"], {"unanimous": n})
            self.assertEqual(modes["sign"]["outcomes"], {"undecided": n})
            self.assertEqual(modes["write"]["outcomes"], {"other_side": n})
            self.assertEqual(modes["lip"]["agreement"]["fleiss_kappa"], 1.0)
            self.assertIsNone(modes["sign"]["agreement"]["fleiss_kappa"])
            for mode, data in modes.items():
                self.assertIn("qwen/video-json", data["overlap"])
                self.assertEqual(
                    {name for name in data["overlap"] if "/matched-" in name},
                    {
                        f"{model}/matched-{kind}"
                        for model in ("qwen", "gemma")
                        for kind in ("ordered", "board")
                    },
                )
                self.assertEqual(data["pair_overlap"].keys(), data["overlap"].keys())
                for pair in data["pair_overlap"].values():
                    self.assertEqual(sum(pair.values()), n // 2)
                for overlap in data["overlap"].values():
                    self.assertEqual(sum(overlap.values()), n)
                    self.assertEqual(
                        overlap["reader_only"] + overlap["both"], n if mode == "lip" else 0
                    )

    def test_inbox_requires_consent_for_this_batch_only(self):
        make_returns(self.study, self.inbox)
        with self.assertRaisesRegex(ValueError, "assignment and consent"):
            coordinate(self.study, inbox=self.inbox)
        self.roster[0]["consent"] = "no"
        write_roster(self.study, self.roster)
        blocked = self.roster[0]["packet"]
        with self.assertRaisesRegex(ValueError, "consent before import: " + blocked):
            coordinate(self.study, inbox=self.inbox)
        self.assertFalse(list((self.study / "responses").iterdir()))
        (self.inbox / (blocked + ".JSON")).rename(self.inbox / "not-imported")
        result = coordinate(self.study, inbox=self.inbox)
        self.assertEqual(result["received"], 17)
        self.assertFalse(result["ready"])
        self.assertNotIn("analysis", result)

    def test_malformed_batch_is_never_partly_imported(self):
        make_returns(self.study, self.inbox)
        bad = self.inbox / "wrong.json"
        bad.write_text('{"packet":"wrong","answers":{}}')
        with self.assertRaises(ValueError):
            coordinate(self.study, inbox=self.inbox)
        self.assertFalse(list((self.study / "responses").iterdir()))
        bad.unlink()
        bad.symlink_to(next(self.inbox.glob("*.JSON")))
        with self.assertRaises(ValueError):
            coordinate(self.study, inbox=self.inbox)
        self.assertFalse(list((self.study / "responses").iterdir()))

    def test_commitment_checks_roster_and_handouts_before_import(self):
        path = self.study / "assignment.json"
        with self.assertRaisesRegex(ValueError, "complete assignment"):
            coordinate(self.study, freeze=True)
        self.assertFalse(path.exists())
        write_roster(self.study, self.roster)
        first = coordinate(self.study, freeze=True, desk=True)
        sha = first["assignment"]["sha256"]
        record = json.loads(path.read_text())
        self.assertEqual(len(record["pages"]), 18)
        self.assertNotIn("PrivateCode", path.read_text())
        self.assertFalse(first["assignment"]["externally_checked"])
        with self.assertRaises(FileExistsError):
            coordinate(self.study, freeze=True)
        make_returns(self.study, self.inbox)
        with self.assertRaisesRegex(ValueError, "Assignment"):
            coordinate(self.study, inbox=self.inbox, assignment="bad")
        self.roster[0]["reader"] = "replacement"
        write_roster(self.study, self.roster)
        with self.assertRaisesRegex(ValueError, "Assignment"):
            coordinate(self.study, inbox=self.inbox)
        self.roster[0]["reader"] = "PrivateCode_0"
        write_roster(self.study, self.roster)
        saved = path.read_bytes()
        path.write_bytes(saved.replace(b".html", b".htmL"))
        with self.assertRaisesRegex(ValueError, "Assignment"):
            coordinate(self.study, inbox=self.inbox)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Assignment"):
            coordinate(self.study, assignment=sha, inbox=self.inbox)
        self.assertFalse(list((self.study / "responses").iterdir()))
        path.write_bytes(saved)
        done = coordinate(self.study, assignment=sha, inbox=self.inbox)
        self.assertTrue(done["assignment"]["externally_checked"])
        self.assertTrue(done["ready"])
        with self.assertRaisesRegex(ValueError, "before any returns"):
            coordinate(self.study, freeze=True)

    def test_agreement_excludes_abstention_and_zero_denominator(self):
        self.assertIsNone(_agreement([["o"] * 3])["fleiss_kappa"])
        self.assertEqual(
            _agreement([list("xxy"), list("xyy"), ["x", "x", None]]),
            {"all_readable": 2, "excluded": 1, "fleiss_kappa": -0.333333},
        )

    def test_prospective_checks_use_the_original_completed_dev_panel(self):
        with self.assertRaisesRegex(ValueError, "Only a test"):
            coordinate(self.study, dev_panel=(self.study, "a" * 64))
        self.assertNotIn("panel_sha256", self.initial)
        write_roster(self.study, self.roster)
        make_returns(self.study, self.inbox)
        coordinate(self.study, freeze=True)
        dev = coordinate(self.study, inbox=self.inbox)
        sha = dev["panel_sha256"]
        self.assertEqual(sha, coordinate(self.study)["panel_sha256"])
        with self.assertRaisesRegex(ValueError, "also recorded"):
            _dev_readers(self.study, sha, None, None, PAIRS, {"privatecode_3"}, None)
        with self.assertRaisesRegex(ValueError, "combined intake"):
            _dev_readers(self.study, sha, Path("suite/test"), None, PAIRS, set(), None)

        test = self.study.parent / "test"
        make_packs(test, "test")
        prior = {"dev_panel": (self.study, sha)}
        with self.assertRaisesRegex(ValueError, "external checksum"):
            coordinate(test, init=True, dev_panel=(self.study, "a" * 64))
        self.assertFalse((test / "roster.csv").exists())
        item = next((self.study / "responses").glob("*.json"))
        payload = item.read_bytes()
        item.write_bytes(payload + b" ")
        with self.assertRaisesRegex(ValueError, "external checksum"):
            coordinate(test, init=True, **prior)
        item.unlink()
        with self.assertRaisesRegex(ValueError, "Missing development"):
            coordinate(test, init=True, **prior)
        item.write_bytes(payload)
        progress = coordinate(test, init=True, **prior)
        self.assertEqual(progress["development"], {"panel_sha256": sha, "readers": 18})
        with (test / "roster.csv").open(encoding="utf-8-sig") as src:
            roster = list(csv.DictReader(src))
        for i, row in enumerate(roster):
            row.update(reader=f"new-{i}", **dict.fromkeys(CHECKS, "yes"))
        roster[0]["reader"] = "  PRIVateCode_17 "
        write_roster(test, roster)
        issue = coordinate(test, desk=True, **prior)
        self.assertEqual(issue["assigned"], 17)
        self.assertIn("read_development", issue["packets"][0]["issues"])
        html = (test / "panel.html").read_text().lower()
        self.assertNotIn("privatecode_", html)
        self.assertNotIn("do not reproduce", html)
        packet = json.loads((test / "coordinator.json").read_text())["packets"][0]
        folder = test / "inbox"
        folder.mkdir()
        (folder / "packet.json").write_text(
            json.dumps(
                {
                    "packet": packet["id"],
                    "answers": {code: {"note": "", "value": None} for code in packet["items"]},
                }
            )
        )
        with self.assertRaisesRegex(ValueError, "assignment and consent"):
            coordinate(test, inbox=folder, **prior)
        roster[0]["reader"] = "replacement"
        write_roster(test, roster)
        locked = coordinate(test, freeze=True, **prior)["assignment"]["sha256"]
        with self.assertRaisesRegex(ValueError, "Assignment"):
            coordinate(test, inbox=folder, assignment=locked)
        self.assertFalse(list((test / "responses").iterdir()))
        imported = coordinate(test, inbox=folder, assignment=locked, **prior)
        self.assertEqual(imported["received"], 1)
        self.assertNotIn("analysis", imported)
        self.assertNotIn("panel_sha256", imported)
