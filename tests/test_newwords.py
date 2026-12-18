import json
import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

from experiments import aligned, newwords, newwords_data, word_diagnosis
from experiments import newwords_models as models
from experiments.transfer import line
from m2m import lab
from m2m.catalog import MODES, ROOT
from m2m.dashboard import Library
from m2m.scenes import WORD_BANK, assets
from scripts.transfer_sources import members
from scripts.verify_newwords import enumerate_joint, overlap


class NewWordTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = newwords_data.read()

    def test_conflicting_pair_is_quarantined_not_relabelled(self):
        raw = newwords_data.sources()
        self.assertEqual(len(raw), 240)
        bad = [r for r in raw if r["actor"] == "Fwml" and r["text"] == "饿"]
        self.assertCountEqual([r["annotated"] for r in bad], ["e2", "e4"])
        self.assertEqual(len(members(raw)), 12)
        self.assertEqual({r["phonetic"] for r in bad}, {"e4"})
        self.assertFalse({r["source"] for r in bad} & {r["source"] for r in self.rows})
        self.assertEqual(
            Counter(r["mode"] for r in self.rows), {"lip": 118, "sign": 120, "write": 120}
        )
        overlap(self.rows)
        with self.assertRaisesRegex(ValueError, "sharing"):
            overlap([dict(self.rows[0], source_sha256=next(iter(assets().values()))["sha256"])])
        with self.assertRaisesRegex(ValueError, "overlap|sharing"):
            overlap(
                [
                    dict(
                        self.rows[0],
                        sha256=json.loads(
                            (ROOT / "tasks-words/test/index.jsonl").read_text().splitlines()[0]
                        )["sha256"],
                    )
                ]
            )

    def test_cohort_policy_is_global_and_requires_both_conditions(self):
        primary, people, axis = newwords_data.cohort(self.rows)
        self.assertEqual((len(primary), len(people["lip"]), len(axis)), (340, 5, 10))
        self.assertFalse(any(r["actor"] == "Fwml" for r in primary))
        other, people, axis = newwords_data.cohort(self.rows, sensitivity=True)
        self.assertEqual((len(other), len(people["lip"]), len(axis)), (324, 6, 9))
        self.assertFalse(any(r["text"] == "饿" for r in other))
        for altered in (primary[:-1], primary + primary[:1], [*primary[1:], primary[1]]):
            with self.assertRaises(ValueError):
                newwords_data.cohort(altered)

    def test_every_fold_excludes_both_test_conditions_and_balances_people(self):
        seen = defaultdict(list)
        count = n = 0
        for meta, train, test in models.folds(self.rows):
            count += 1
            n += len(test)
            actor, key = meta["held_out"], meta["method"]
            self.assertEqual({t["actor"] for t in test}, {actor})
            self.assertNotIn(actor, {r["actor"] for r in train})
            self.assertFalse({r["sha256"] for r in train} & {r["sha256"] for r in test})
            self.assertEqual(set(meta["axis"]), {r["text"] for r in train})
            self.assertEqual(len(train), meta["training_clips"])
            multiplicity = Counter(r["sha256"] for r in train)
            self.assertEqual(set(multiplicity.values()), {2 if key == "duplicate" else 1})
            if key == "balanced":
                inside = {r["actor"] for r in train if r["altered"]}
                others = {r["actor"] for r in train if not r["altered"]}
                self.assertTrue(inside.isdisjoint(others))
                self.assertLessEqual(abs(len(inside) - len(others)), 1)
                self.assertEqual(set(meta["changed_actors"]), inside)
                seen[meta["study"], meta["mode"], actor].append(frozenset(inside))
        self.assertEqual((count, n), (506, 9520))
        self.assertEqual(len(seen), 23)
        for (study, mode, _), allocations in seen.items():
            self.assertEqual(len(set(allocations)), len(allocations))
            self.assertEqual(len(allocations), 6 if (study, mode) == ("primary", "lip") else 20)
            self.assertEqual(
                set(Counter(a for x in allocations for a in x).values()), {len(allocations) // 2}
            )

    def test_retention_joint_keeps_assignment_for_both_words_and_conditions(self):
        def event(word, hit):
            return [
                {
                    "text": word,
                    "altered": b,
                    "exact": hit,
                    "prediction": word if hit else "错",
                    "status": "unique",
                }
                for b in (False, True)
            ]

        def fold(a, b):
            return newwords.paired_events(event("甲", a) + event("乙", b), ["甲", "乙"])

        samples = [fold(True, False), fold(False, True)]
        self.assertEqual(newwords.mass(samples, ["甲"], "both"), Fraction(1, 2))
        self.assertEqual(newwords.mass(samples, ["甲", "乙"], "both"), 0)
        joint = newwords.intersection({m: {"one": samples} for m in MODES}, ["甲", "乙"])
        self.assertEqual(joint["single"]["both"], 0.25)
        self.assertEqual(joint["pair"]["both"], 0)
        opposite = event("甲", True)[:1] + event("甲", False)[1:]
        self.assertFalse(newwords.paired_events(opposite, ["甲"])["甲"]["both"])
        with self.assertRaises(ValueError):
            newwords.paired_events(event("甲", True) * 2, ["甲", "乙"])

    def test_reusing_old_axis_reproduces_old_solver(self):
        scores = [[abs(i - j) for j in range(len(WORD_BANK))] for i in range(len(WORD_BANK))]
        self.assertEqual(
            models.lip_fit(scores, WORD_BANK, WORD_BANK), aligned.fit_distances(scores, WORD_BANK)
        )
        with self.assertRaises(ValueError):
            models.lip_fit(scores, WORD_BANK, newwords_data.WORDS)
        for values, expected in [
            ([None, None], (None, "missing")),
            ([0, 0], (None, "tied")),
            ([None, 0], ("乙", "unique")),
        ]:
            self.assertEqual(models.winner(["甲", "乙"], values), expected)

    def test_refuse_wrong_schedule_missing_and_non_numeric_scores(self):
        header, second = models.SCORES.read_text().splitlines()[:2]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "changes.jsonl"
            for modify in (
                lambda r: r.update(held_out="changed"),
                lambda r: r.update(training_sha256="1" * 64),
                lambda r: r["trials"].reverse(),
                lambda r: r["trials"][0]["scores"].__setitem__(0, True),
                lambda r: r["trials"][0]["scores"].__setitem__(0, None),
                lambda r: r["trials"][0]["scores"].pop(),
                lambda r: r["trials"][0]["scores"].__setitem__(0, 0.123456789),
            ):
                item = json.loads(second)
                modify(item)
                path.write_text(header + "\n" + line(item) + "\n")
                with self.assertRaises(ValueError):
                    next(models.predictions(self.rows, path))
            path.write_text(header + "\n" + second + "\n")
            with self.assertRaisesRegex(ValueError, "Missing fold"):
                list(models.predictions(self.rows, path))

    def test_replay_and_independent_cartesian_count(self):
        report = newwords.evaluate()
        self.assertEqual(newwords.serialize(report), newwords.REPORT.read_text())
        enumerate_joint(self.rows, report)
        self.assertEqual(report["primary"]["lip"]["balanced"]["both"], 13.166667)
        self.assertEqual(report["primary"]["joint"]["combined"]["single"]["both"], 222)
        self.assertEqual(report["drop_word"]["lip"]["balanced"]["both"], 15.65)
        steps = word_diagnosis.verify()
        self.assertEqual(steps["swap_one"]["n"], 45)
        self.assertEqual(steps["add_test"]["delta_pp"], -0.648148)
        report["primary"]["joint"]["balanced"]["pair"]["both"] += 1
        with self.assertRaisesRegex(ValueError, "enumeration"):
            enumerate_joint(self.rows, report)

    def test_only_public_full_word_splits_can_open_media(self):
        self.assertFalse(lab.has_words(SimpleNamespace(collection={}, snapshots=ROOT)))
        self.assertFalse(lab.has_words(Library(roots=[ROOT / "tasks-words/dev"], jobs=None)))
        self.assertFalse(lab.has_words(Library(roots=[ROOT / "tasks-digits"], jobs=None)))
        lib = Library(roots=[ROOT / "tasks-words"], jobs=None)
        view, files = lab.words(lib)
        self.assertEqual((len(view["clips"]), len(view["folds"]), len(files)), (358, 506, 478))
        later = view["holdout"]
        self.assertEqual((len(later["clips"]), len(later["folds"])), (120, 482))
        extra = later["clips"][0]
        verified, key, _ = lab.word_media(lib, extra["name"])
        self.assertEqual((verified.parent.parent.name, key), ("holdout", extra["sha256"]))
        self.assertNotIn(str(ROOT), json.dumps(view))
        for key in (
            "newwords-../../private/review.csv",
            "newwords-" + "0" * 64,
            next(iter(files))[:25],
        ):
            with self.assertRaises(KeyError):
                lab.word_media(lib, key)
        clip = view["clips"][0]
        path, sha, pen = lab.word_media(lib, clip["name"])
        self.assertTrue(path.is_relative_to(newwords_data.DATA))
        self.assertEqual(sha, clip["sha256"])
        self.assertFalse(pen)

    def test_equal_frame_fits_and_length_ties(self):
        from experiments import frame_budget as audit
        from m2m.storyboard import frame_indices

        for n in (16, 29, 55, 91):
            self.assertEqual(audit.sample(range(n), 16), frame_indices(n))
        for n in range(8, 23):
            self.assertEqual(len(set(audit.sample(range(n), 8))), 8)
        with self.assertRaises(ValueError):
            audit.sample(range(7), 8)
        train = [
            {"frames": k, "text": word} for k, word in [(3, "甲"), (3, "甲"), (5, "乙"), (8, "丙")]
        ]
        scores = audit.nearest(train, 4, "甲乙丙")
        self.assertEqual(scores, [-1, -1, -4])
        self.assertEqual(audit.credit(scores, 0), (False, Fraction(1, 2), True, True))
        self.assertEqual(audit.credit(scores, 2), (False, 0, False, True))
        view = {
            "reference": True,
            **{k: audit.credit(scores, 1) for k in ("count", "fixed", "shuffled")},
        }
        event = audit.measure(view, view)
        self.assertEqual(
            (event["count"], event["count_uniform"], event["count_in_best"]),
            (False, Fraction(1, 4), True),
        )
        self.assertEqual(event["count_tied_clips"], 2)
        self.assertEqual(audit.verify(), 413)
        data = json.loads(audit.REPORT.read_text())
        self.assertEqual(data["clips_per_order"], 7756)
        for study in models.ANALYSES:
            for method in audit.METHODS:
                r = data[study]["sign"][method]
                self.assertEqual(r["fixed"], r["shuffled"])
                self.assertEqual(r["shuffled_lost_fixed"], 0)
                self.assertLessEqual(r["count"], r["count_uniform"])
                self.assertLessEqual(r["count_uniform"], r["count_in_best"])

    def test_order_free_scores_cannot_change_after_permutation(self):
        from experiments import frame_budget as audit

        meta = {"mode": "sign", "axis": ["李", "柳"]}
        test = [{"text": "李", "sha256": "1", "altered": False, "frames": 15}]
        row = {"sha256": "1", "fixed": [1, 2], "shuffled": [2, 1]}
        with self.assertRaisesRegex(ValueError, "budget trial"):
            audit.observations(meta, [], test, test, dict(meta, trials=[row]))
        with self.assertRaisesRegex(ValueError, "training assignment"):
            audit.observations(meta, [], [], [], dict(meta, trials=[], extra=True))
        for scores in ([True], [None], [float("nan")], [1.123456789]):
            with self.assertRaises(ValueError):
                audit.credit(scores, 0)

    def test_exact_permutation_counts_with_ties_fractions_and_paired_changes(self):
        from itertools import permutations

        from experiments import word_overlap as ref

        a = [[Fraction((i + 1) * j, 6) for j in [1, 2, 3, 3]] for i in range(4)]
        b = [[Fraction(2 * (3 - i) + j, 5) for j in range(4)] for i in range(4)]
        delta = ref.changes(a, b)
        expected = Counter(
            sum(a[i][j] - b[i][j] for i, j in enumerate(p)) for p in permutations(range(4))
        )
        self.assertEqual(ref.histogram(delta), expected)
        self.assertEqual(sum(expected.values()), 24)
        self.assertEqual(ref.histogram([[0] * 3 for _ in range(3)]), {0: 6})
        self.assertEqual(ref.describe([[0] * 3 for _ in range(3)])["equal"], 6)
        with self.assertRaises(ValueError):
            ref.histogram([[1, 2]])
        audit = ref.verify()
        for study, n in [("primary", 3628800), ("drop_word", 362880)]:
            for method in ref.METHODS:
                data = audit[study][method]["single"]
                self.assertEqual(data["above"] + data["below"] + data["equal"], n)
                self.assertEqual(data["permutations"], n)
        self.assertEqual(audit["primary"]["balanced"]["single"]["mean"], 118.105)
        self.assertEqual(audit["primary"]["combined"]["single"]["without_leaders"]["observed"], 78)

    def test_two_word_mean_uses_joint_hits_from_each_assignment(self):
        from itertools import combinations, permutations

        from experiments import word_overlap as ref

        labels = ["甲", "乙", "丙", "丁"]
        groups = list(combinations(labels, 2))
        records = {
            "lip": {"x": [set("甲乙"), set("丙丁")]},
            "sign": {"y": [set("甲乙丙"), set("乙丁")]},
            "write": {k: [set(labels)] for k in range(6)},
        }
        matrix = ref.joint_matrix(records, groups)
        self.assertEqual(matrix[0][0], Fraction(3, 2))
        self.assertEqual(sum(matrix[1]), 0)
        edges = {frozenset(g): i for i, g in enumerate(groups)}
        total = 0
        for order in permutations(labels):
            mapping = dict(zip(labels, order, strict=True))
            total += sum(
                matrix[i][edges[frozenset(mapping[k] for k in g)]] for i, g in enumerate(groups)
            )
        self.assertEqual(ref.describe(matrix, distribution=False)["mean"], total / 24)
        records["write"][1] = [set()]
        with self.assertRaises(ValueError):
            ref.joint_matrix(records, groups)
