import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from m2m.compile_scenes import frames_digest, locate
from m2m.scenes import BY_FAMILY, expected_timing
from scripts.sources import archive_member, selected, sources_by_archive, stage_item


class SourceMaterialTest(unittest.TestCase):
    def test_resolution(self):
        rows = selected(list(BY_FAMILY), None)
        dev = selected(list(BY_FAMILY), "dev")
        test = selected(list(BY_FAMILY), "test")
        self.assertEqual(len(rows), 528)
        self.assertTrue(dev.keys().isdisjoint(test))
        self.assertEqual(dev.keys() | test.keys(), rows.keys())
        groups = sources_by_archive(rows)
        self.assertEqual(len(groups[None]), 40)
        self.assertEqual(len(groups["16040322/hand_gesture_dataset_videos.zip"]), 48)
        self.assertEqual(len(groups["national/53386820.zip"]), 20)
        self.assertEqual(len(groups["national/53410655.zip"]), 52)
        for f in groups[None]:
            self.assertTrue(rows[f]["link"].startswith("https://tcmb.culture.tw/"))

    def test_selected_files_are_pinned_and_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            content = b"demo media"
            entry = {
                "dataset": "mandarin",
                "path": "17424107/clips/A/normal/1/1.avi",
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            name, member = archive_member(entry)
            self.assertEqual(name, "17424107/A.zip")
            with ZipFile(folder / "selected.zip", "w") as z:
                z.writestr(str(member), content)
                z.writestr("unused.txt", "extra")
            with ZipFile(folder / "selected.zip") as z:
                with self.assertRaisesRegex(ValueError, "checksum"):
                    stage_item(folder, dict(entry, sha256="0" * 64), z)
                self.assertFalse((folder / entry["path"]).exists())
                stage_item(folder, entry, z)
                media = locate(folder, entry)
                self.assertEqual(media.read_bytes(), content)
                self.assertFalse((folder / "unused.txt").exists())
                media.write_bytes(b"existing")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    stage_item(folder, entry, z)
                self.assertEqual(media.read_bytes(), b"existing")
            with self.assertRaises(ValueError):
                archive_member(dict(entry, path="../test"))

    def test_ordered_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            raw = folder / "raw"
            raw.mkdir()
            with ZipFile(folder / "example.zip", "w") as z:
                for i in (3, 2, 1):
                    file = f"{i:05}.jpg"
                    (raw / file).write_bytes(bytes([i]))
                    z.write(raw / file, "a/front/0001/" + file)
            a = {
                "path": "national/901/a/front/0001",
                "dataset": "csl_sparse",
                "frames": 3,
                "sha256": frames_digest(raw, 3),
                "fps": 2.5,
            }
            with ZipFile(folder / "example.zip") as z:
                stage_item(folder, a, z)
            self.assertEqual(len(list(locate(folder, a).glob("*.jpg"))), 3)
            self.assertEqual(expected_timing([a]), (3, 2.5))

    def test_delivery_timing_is_source_based_and_includes_repeated_clips(self):
        source = {"dataset": "mandarin", "frames": 32, "fps": 30, "source_rate": "30/1"}
        crop = dict(source, trim=[2, 9])
        self.assertEqual(expected_timing([crop, source, crop]), (46, 30))
        with self.assertRaisesRegex(ValueError, "cadence"):
            expected_timing([dict(source, source_rate="25/1")])
        with self.assertRaisesRegex(ValueError, "trim"):
            expected_timing([dict(source, trim=[1, 33])])
        with self.assertRaisesRegex(ValueError, "one frame rate"):
            expected_timing([source, dict(source, source_rate="25/1", fps=25)])
