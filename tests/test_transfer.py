import json
import tempfile
import unittest
from collections import Counter, defaultdict
from itertools import groupby, permutations, product
from pathlib import Path
from unittest.mock import patch

from experiments import adaptation, aligned, conditions, lip_ablation, replication, transfer
from experiments import transfer_data as data
from m2m import transfer_view
from m2m.catalog import MODES, ROOT
from m2m.dashboard import Library
from m2m.scenes import WORD_BANK
from m2m.web import trajectory
from scripts.transfer_sources import members, sources, stage
from scripts.verify_transfer import verify_traces


class TransferDataTest(unittest.TestCase):
    def test_actor_isolation_labels_and_source_reuse(self):
        first, extra = data.read(), data.read(replication=True)
        full = first + extra
        self.assertEqual(
            Counter(r["split"] for r in full), {"dev": 96, "test": 112, "replication": 207}
        )
        self.assertEqual(sum("task" in r for r in full), 32)
        self.assertEqual(len({r["sha256"] for r in full}), 415)
        self.assertEqual(len({r["source_sha256"] for r in full if r["mode"] != "write"}), 319)
        self.assertEqual(Counter(r["mode"] for r in full), {"lip": 159, "sign": 160, "write": 96})
        for mode in MODES:
            seen = set()
            for split in ("dev", "test", "replication"):
                subset = [r for r in full if r["mode"] == mode and r["split"] == split]
                people = {r["actor"] for r in subset}
                self.assertTrue(people.isdisjoint(seen))
                seen.update(people)
                for actor in people:
                    expected = set(WORD_BANK) - ({"鹅"} if actor == "Fwml" else set())
                    self.assertEqual(
                        Counter(r["text"] for r in subset if r["actor"] == actor), Counter(expected)
                    )
        self.assertEqual(len(replication.cohort(extra)[0]), 192)
        self.assertEqual(len(replication.cohort(extra, True)[0]), 182)
        self.assertTrue(all(r["pair"] != "w03" for r in replication.cohort(extra, True)[0]))

    def test_local_source_instructions_include_the_exclusion_only_for_audit(self):
        rows, _ = sources()
        self.assertEqual(len(rows), 624)
        self.assertEqual([r["source"] for r in rows if "conflict" in r], ["Fwml/normal/79/79.avi"])
        files = members(rows)
        self.assertEqual(len(files), 20)
        self.assertIn(Path("Fwml/normal/79/79.TextGrid"), files["Fwml.zip"])
        self.assertEqual(len(files["Fwml.zip"]), 32)
        for path in ("/tmp/bad", "actor/../bad"):
            with self.assertRaises(ValueError):
                members([{"source": path}])
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            stage(Path(tmp), Path(tmp))

    def test_reject_symlink_or_edited_index_before_using_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            symlink = folder / "dataset"
            symlink.symlink_to(data.FOLDER, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "regular"):
                data.read(symlink)
            row = dict(data.read()[0], actor="changed")
            (folder / "index.jsonl").write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "record"):
                data.read(folder)

    def test_never_train_on_the_evaluated_person(self):
        with self.assertRaises(ValueError):
            transfer.fit([{"split": "test"}])
        with self.assertRaises(ValueError):
            transfer.fit([{"split": "replication"}], expanded=True)
        with self.assertRaises(ValueError):
            replication.fit([{"split": "dev"}, {"split": "replication"}])


class TransferScoringTest(unittest.TestCase):
    def test_only_full_score_winners_and_unambiguous_pairs(self):
        word1, word2, other = WORD_BANK[:3]
        samples = [
            {"pair": "ab", "text": word1, "sha256": "1"},
            {"pair": "ab", "text": word2, "sha256": "2"},
        ]
        one = [2, 1, 3] + [0] * (len(WORD_BANK) - 3)
        tie = [0] * len(WORD_BANK)
        entries = [
            {"sha256": "1", "scores": {"model": one}},
            {"sha256": "2", "scores": {"model": tie}},
        ]
        a, b = transfer.score_cases(samples, entries, ("model",))
        self.assertEqual(a["answers"]["model"], {"full": other, "options": word1})
        self.assertEqual(b["answers"]["model"], {"full": None, "options": None})
        for bad in (entries[:1], entries[::-1], entries * 2):
            with self.assertRaises(ValueError):
                transfer.score_cases(samples, bad, ("model",))
        for value in (one[:-1], [True] * 16, [float("inf")] * 16, [float("nan")] * 16):
            entries[0]["scores"]["model"] = value
            with self.assertRaises(ValueError):
                transfer.score_cases(samples, entries, ("model",))

    def test_different_people_cannot_supply_the_two_sides_of_a_pass(self):
        people = {"lip": ("L1", "L2"), "sign": ("S",), "write": ("P",)}
        hits = {(m, actor, w): True for m in MODES for actor in people[m] for w in "ab"}
        hits["lip", "L1", "a"] = hits["lip", "L2", "b"] = False
        groups = {"one": [("a", "b")]}
        out = transfer.joint(hits, groups, people)
        self.assertEqual((out["three"]["exact"], out["three"]["n"]), (2, 4))
        self.assertEqual((out["six"]["exact"], out["six"]["n"]), (0, 2))
        self.assertIsNone(out["six"]["alignment"]["lip"]["p_two_sided"])
        with self.assertRaisesRegex(ValueError, "unique"):
            transfer.joint(hits, {"one": [("a", "a")]}, people)
        hits.pop(("lip", "L1", "a"))
        with self.assertRaisesRegex(ValueError, "complete"):
            transfer.joint(hits, groups, people)

    def test_combination_aggregation_and_permutations_equal_explicit_enumeration(self):
        people = {"lip": ("L1", "L2"), "sign": ("S1", "S2", "S3"), "write": ("W",)}
        pairs = [("a", "b"), ("c", "d"), ("e", "f")]
        known = {
            "L1": "abcdf",
            "L2": "acde",
            "S1": "abde",
            "S2": "abcd",
            "S3": "abef",
            "W": "abcdef",
        }
        hits = {
            (m, actor, w): w in known[actor] for m in MODES for actor in people[m] for w in "abcdef"
        }
        out = transfer.joint(hits, {"one": pairs}, people)
        for metric in ("three", "six"):
            self.assertEqual(out[metric]["exact"], sum(r[metric] for r in out["combinations"]))
            self.assertEqual(out[metric]["exact"], sum(out[metric]["by_content"].values()))
        for mode in MODES:
            counts = {"three": Counter(), "six": Counter()}
            for perm in permutations(pairs):
                three = six = 0
                for actors in product(*(people[m] for m in MODES)):
                    for target, source in zip(pairs, perm, strict=True):
                        yes = [
                            all(
                                (source if m == mode else target)[i] in known[actor]
                                for m, actor in zip(MODES, actors, strict=True)
                            )
                            for i in (0, 1)
                        ]
                        three += sum(yes)
                        six += all(yes)
                counts["three"][str(three)] += 1
                counts["six"][str(six)] += 1
            for metric, histogram in counts.items():
                self.assertEqual(out[metric]["alignment"][mode]["distribution"], histogram)

    def test_archives_and_independent_ablation(self):
        initial = transfer.verify()
        self.assertEqual(initial["results"]["full"]["temporal"]["three"]["exact"], 2)
        extra = replication.verify()
        balanced = extra["balanced"]["results"]["full"]
        self.assertEqual(balanced["extended_temporal"]["by_mode"]["lip"]["exact"], 11)
        best = balanced["specialized"]
        self.assertEqual([best["by_mode"][m]["exact"] for m in MODES], [25, 32, 50])
        self.assertEqual([best[k]["exact"] for k in ("three", "six")], [160, 14])
        self.assertEqual(best["six"]["by_content"]["猫鸟"], 12)
        self.assertEqual(best["three"]["alignment"]["lip"]["expected"], 165)
        self.assertIsNone(best["six"]["alignment"]["write"]["p_two_sided"])
        self.assertEqual(lip_ablation.verify()["counts"]["located-trim-4"]["balanced"], 25)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "changed.jsonl"
            bad.write_text(replication.RAW.read_text().replace("index_sha256", "old", 1))
            with self.assertRaisesRegex(ValueError, "protocol"):
                replication.trials(bad)

    def test_pen_normalization_and_dtw_band(self):
        points = [(1, 1), (2, 3), None, (1, 2)]
        other = [(4, 6), (6, 10), None, (4, 8)]
        for a, b in zip(aligned.pen_template(points), aligned.pen_template(other), strict=True):
            self.assertAlmostEqual(a, b, places=14)
        self.assertNotEqual(aligned.pen_template(points), aligned.pen_template(points[::-1]))
        with self.assertRaises(ValueError):
            aligned.pen_template([None])
        a = [([v], v * v) for v in (0, 1, 2, 2)]
        b = [([v], v * v) for v in (0, 0, 1, 2)]
        self.assertEqual(aligned.distance(a, b, 0), 2)
        self.assertEqual(aligned.distance(a, b, 1), 0)
        self.assertEqual(aligned.distance(a, b), aligned.distance(b, a))
        with self.assertRaises(ValueError):
            aligned.distance(a, b[:-1])


class TransferViewTest(unittest.TestCase):
    def test_the_lab_only_uses_paired_public_clips_and_cached_pixel_paths(self):
        lib = Library([ROOT / "tasks-words"], jobs=None)
        self.assertFalse(transfer_view.available(Library([ROOT / "tasks-words/test"], jobs=None)))
        for key in ("collection", "snapshots"):
            with patch.object(lib, key, ROOT if key == "collection" else None):
                self.assertFalse(transfer_view.available(lib))
                with self.assertRaises(KeyError):
                    transfer_view.load(lib)
        study, files = transfer_view.load(lib)
        self.assertEqual(len(files), 510)
        self.assertFalse(set(files) & lib.tasks.keys())
        self.assertFalse(any(r["split"] == "dev" for r in study["clips"]))
        with self.assertRaises(KeyError):
            transfer_view.media(lib, "transfer-../../README.md")
        with patch("m2m.kinematics.detect", side_effect=AssertionError("not cached")):
            key = next(k for k, (_, _, pen) in files.items() if pen)
            path, sha, _ = transfer_view.media(lib, key)
            self.assertEqual(len(trajectory(path, sha, "kinematic-matched-v1")["points"]), 180)
        with (
            patch("experiments.transfer_data.digest", return_value="changed"),
            self.assertRaisesRegex(ValueError, "Changed"),
        ):
            transfer_view.media(lib, key)
        verify_traces(False)


class ConditionTest(unittest.TestCase):
    def test_one_view_change_per_clip_with_frozen_people_and_duration(self):
        first = data.read()
        normal, people = replication.cohort(data.read(replication=True))
        changed = data.read(altered=True)
        self.assertEqual(people, replication.BALANCED)
        pairs = conditions.align(normal, changed[::-1])
        self.assertEqual(len(pairs), 192)
        for a, b in pairs:
            if b["mode"] == "lip":
                self.assertEqual(a["crop"], b["crop"])
                self.assertIn("/whisper/", b["source"])
            if b["mode"] == "sign":
                self.assertIn("/left/", b["source"])
                self.assertEqual(a["gloss"], b["gloss"])
            if b["mode"] == "write":
                self.assertEqual(a["affine"], b["affine"])
                self.assertEqual(a["frames"], b["frames"])
                p = list(data.pen_path(a["text"], a["actor"]))
                q = list(data.pen_path(b["text"], b["actor"], b["slow"]))
                self.assertEqual([k for k, _ in groupby(p)], [k for k, _ in groupby(q)])
                self.assertNotEqual(p, q)
        for wrong in (
            changed[:-1],
            [*changed, changed[-1]],
            [dict(changed[0], actor="wrong"), *changed[1:]],
        ):
            with self.assertRaises(ValueError):
                conditions.align(normal, wrong)
        training = data.read(training=True)
        train = adaptation.training(first, training)
        self.assertEqual(len(train), 288)
        self.assertTrue({r["actor"] for r in train}.isdisjoint(r["actor"] for r in changed))
        for wrong in (
            training[:-1],
            [*training, changed[0]],
            [dict(training[0], actor="Mpc"), *training[1:]],
        ):
            with self.assertRaises(ValueError):
                adaptation.training(first, wrong)

    def test_equal_time_and_altered_dwell_times_never_drop_a_sample(self):
        for n in range(2, data.BUDGET + 1):
            for slow in (None, "first", "last"):
                seq = data.time_indices(n, slow)
                self.assertEqual(len(seq), data.BUDGET)
                self.assertEqual(list(dict.fromkeys(seq)), list(range(n)))
                self.assertEqual(seq, sorted(seq))
        with self.assertRaises(ValueError):
            data.time_indices(data.BUDGET + 1)

    def test_paired_totals_match_a_direct_intersection(self):
        original, _ = replication.cohort(replication.trials())
        changed = conditions.trials()
        results = conditions.verify()
        matches = conditions.align(original, changed)
        for name, method in results["changes"]["full"].items():
            by_mode = method["by_mode"]
            for mode in MODES:
                stats = by_mode[mode]
                self.assertEqual(
                    sum(stats[k] for k in ("both", "lost", "gained", "neither")), stats["n"]
                )
                self.assertEqual(stats["both"] + stats["same_wrong"], stats["same"])
                self.assertEqual(
                    stats["both"] + stats["gained"],
                    results["results"]["full"][name]["by_mode"][mode]["exact"],
                )
            expected = method["joint"]["both"]
            success = {
                (a["text"], a["mode"], a["actor"]): all(
                    r["answers"][name]["full"] == r["text"] for r in (a, b)
                )
                for a, b in matches
            }
            words = defaultdict(set)
            for a, _ in matches:
                words[a["pair"]].add(a["text"])
            three = six = 0
            for combination in product(*(replication.BALANCED[m] for m in MODES)):
                for pair in words.values():
                    hits = [
                        all(
                            success[word, m, actor]
                            for m, actor in zip(MODES, combination, strict=True)
                        )
                        for word in pair
                    ]
                    three += sum(hits)
                    six += all(hits)
            self.assertEqual((expected["three"]["exact"], expected["six"]["exact"]), (three, six))
        primary = results["changes"]["full"]["specialized"]
        self.assertEqual([primary["by_mode"][m]["both"] for m in MODES], [5, 3, 4])
        self.assertEqual(primary["joint"]["changed"]["three"]["exact"], 0)

    def test_interventions_do_not_change_original_models_or_pens_independently(self):
        for left, right in adaptation.trials():
            for r in (left, right):
                outputs = {k: v["full"] for k, v in r["answers"].items()}
                if r["mode"] == "write":
                    self.assertEqual({outputs[m] for m in adaptation.METHODS}, {r["text"]})
                else:
                    self.assertEqual(outputs["arc_only"], outputs["specialized"])
                    if r is left:
                        self.assertEqual(outputs["routed"], outputs["specialized"])
