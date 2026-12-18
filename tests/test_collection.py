import json
import tempfile
import unittest
from pathlib import Path

from m2m.catalog import (
    ROOT,
    check_coverage,
    collection_progress,
    messages,
    plan,
    read_index,
    schedule,
)
from m2m.dashboard import Library
from m2m.offline import payload
from tests.test_protocol import fill_review, save_review


class CollectionTest(unittest.TestCase):
    def test_public_counts_are_targets_only(self):
        public = collection_progress()
        self.assertEqual(public["total"], {"planned": 300})
        self.assertFalse(public["tracked"])
        self.assertEqual(len(public["groups"]), 6)
        for group in public["groups"]:
            self.assertEqual(group["planned"], 28 if group["split"] == "dev" else 72)

    def test_progress_with_partial_recordings_and_identity_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            collection = folder / "plan"
            inputs = folder / "recordings"
            inputs.mkdir()
            plan(messages(), collection, "write")
            report = collection_progress(collection, inputs)
            self.assertEqual(report["total"]["planned"], 100)
            self.assertEqual(report["total"]["present"], 0)
            self.assertFalse(report["ready_for_pack"])
            reviews = fill_review(collection)
            for entry in reviews:
                (inputs / (entry["clip"] + ".mp4")).write_bytes(b"placeholder")
            report = collection_progress(collection, inputs)
            self.assertTrue(report["ready_for_pack"])
            self.assertEqual(report["total"]["ready"], 100)
            (inputs / (reviews[0]["clip"] + ".mp4")).write_bytes(b"")
            reviews[1]["visual_ok"] = "no"
            for row in reviews:
                if row["actor"] in ("write-dev-01", "write-test-02"):
                    row["participant"] = "privateparticipant"
            save_review(collection / "review.csv", reviews)
            library = Library(
                [ROOT / "tasks/dev"], jobs=None, snapshots=None, collection=(collection, inputs)
            )
            report = library.refresh()["collection"]
            self.assertEqual(report["total"]["ready"], 98)
            self.assertEqual(report["conflicts"], ["split"])
            self.assertFalse(report["ready_for_pack"])
            for key in ["privateparticipant", "write-dev-01", reviews[0]["clip"], str(inputs)]:
                self.assertNotIn(key, json.dumps(report))
            with self.assertRaisesRegex(ValueError, "published snapshots"):
                payload(library)
            reviews[0]["text"] = "changed"
            save_review(collection / "review.csv", reviews)
            self.assertEqual(library.refresh()["collection"], {"error": True})

    def test_missing_whole_pairs_and_rounds_are_detected(self):
        items = messages()
        for suite in ("tasks/dev", "tasks-controlled/test"):
            rows = read_index(ROOT / suite)
            check_coverage(rows, items)
            remaining = [row for row in rows if row["pair"] != rows[0]["pair"]]
            with self.assertRaisesRegex(ValueError, "catalog"):
                check_coverage(remaining, items)
        human = [
            dict(row, source="human", coverage="all")
            for row in schedule(items)
            if row["split"] == "dev"
        ]
        check_coverage(human, items)
        with self.assertRaisesRegex(ValueError, "catalog"):
            check_coverage([row for row in human if row["take"] != 3], items)
