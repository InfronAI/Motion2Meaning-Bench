import json
import unittest
from itertools import groupby

from experiments import ink, ink_study
from m2m.catalog import ROOT
from m2m.synthetic import motion


class InkTest(unittest.TestCase):
    def test_arc_length_ignores_pauses_but_not_reverse_direction(self):
        a = [(0, 0), (2, 1), (4, 5)]
        self.assertEqual(ink.resample(a), ink.resample(a[:1] * 15 + a + a[-1:] * 5))
        self.assertNotEqual(ink.resample(a), ink.resample(a[::-1]))
        self.assertEqual(ink.resample([a[0]]), [a[0]] * ink.SAMPLES)
        self.assertEqual(ink.strokes([None, *a, None, None, *a, None]), [ink.resample(a)] * 2)
        self.assertEqual(ink.strokes([None]), [])
        with self.assertRaises(ValueError):
            ink.resample([])

    def test_stroke_count_ties_and_template_rotation(self):
        horizontal = [(0, 0), (2, 0), (3, 0)]
        vertical = [(0, 0), (0, 2), (0, 3)]
        bank = ink.templates([("x", horizontal), ("y", vertical)])
        observed = ink.strokes([(10, 2), (14, 2), (16, 2)])
        self.assertIsNone(ink.recognize(bank, observed, counts_only=True))
        self.assertEqual(ink.recognize(bank, observed), "x")
        self.assertIsNone(ink.recognize(bank, []))
        self.assertIsNone(ink.recognize(bank, observed * 2))
        with self.assertRaises(ValueError):
            ink.templates([("z", [None])])

    def test_segmentation_without_character_boundaries_or_candidate_sentences(self):
        text = "不买一瓶水"
        points = [point if lift == 0 else None for point, lift in motion(text)]
        lines = ink.strokes(points)
        bank = ink.dictionary()
        self.assertEqual(sum(map(len, bank.values())), 120)
        self.assertEqual(ink.transcribe(bank, lines), text)
        self.assertIsNone(ink.transcribe(bank, []))
        character, vector, energy = bank[1][0]
        tied = {1: [(character, vector, energy), ("other", vector, energy)]}
        self.assertIsNone(ink.transcribe(tied, lines[:1]))

    def test_only_bridge_close_isolated_gaps_and_leave_original_untouched(self):
        source = [None, (0, 0), None, (2, 2), None, None, (4, 4), None, (24, 3), None]
        fixed, positions = ink.bridge(source)
        self.assertEqual(positions, [2])
        self.assertEqual(fixed[2], (1, 1))
        self.assertIsNone(source[2])
        self.assertEqual(fixed[3:], source[3:])
        self.assertEqual(ink.bridge(fixed), (fixed, []))
        for text in json.loads((ROOT / "data/strokes/medians.json").read_text())["medians"]:
            for lift, g in groupby(motion(text), lambda p: bool(p[1])):
                if lift:
                    self.assertGreater(len(list(g)), 1)

    def test_ink_results_and_extra_clip_inventory(self):
        cases = ink_study.load()
        self.assertEqual(len(cases["points"]), 160)
        study = ink_study.word_study(cases)
        self.assertEqual(study["retimed"]["summary"]["arc"]["exact"], 32)
        self.assertEqual(study["retimed"]["summary"]["frame"]["exact"], 3)
        self.assertEqual(study["both"]["summary"]["count"]["exact"], 4)
        self.assertEqual(study["both"]["summary"]["arc"]["exact_pairs"], 16)
        with self.assertRaises(ValueError):
            ink_study.score(study["both"]["trials"][:-1])
