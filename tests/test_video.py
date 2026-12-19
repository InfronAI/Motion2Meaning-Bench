import json
import unittest
from copy import deepcopy
from fractions import Fraction

from experiments import initial
from experiments import video_analysis as analysis
from experiments import video_checks as checks
from experiments import video_inputs as inputs
from experiments import video_receipts as receipts
from experiments.core_probe import CHINESE, encode_answer
from experiments.video_mlx import token_tree
from m2m.scenes import WORD_BANK


def fake(word, prefix="", *, family="digits"):
    axis = CHINESE if family == "digits" else WORD_BANK
    steps = []
    for pos, c in enumerate(word[len(prefix) :], len(prefix)):
        scores = [0.0] * (len(axis) + int(pos > 0))
        scores[axis.index(c)] = 1.0
        steps.append(scores)
    if family == "digits" and len(word) < 4:
        steps.append([0.0] * len(axis) + [1.0])
    return {
        "family": family,
        "forced": prefix,
        "raw": encode_answer(family, word, archived=True),
        "logits": steps,
        "completion_tokens": 13 if family == "words" else 10 + 2 * len(word),
    }


class GreedyTests(unittest.TestCase):
    def test_single_character_tokenization_prevents_double_digit_shortcuts(self):
        class Tokenizer:
            eos_token_id = -1

            def encode(self, text, add_special_tokens=False):
                return list(map(ord, text))

            def decode(self, ids):
                return "".join(map(chr, ids))

        tree, axis = token_tree(Tokenizer(), "digits")
        node = tree
        for c in '{"text":"':
            node = node[ord(c)]
        self.assertEqual(set(node), set(axis[:-1]))
        for c in "零一二":
            node = node[ord(c)]
            self.assertEqual(set(node), set(axis))
        self.assertEqual(list(node[ord("三")]), [axis[-1]])

        class Collision(Tokenizer):
            def encode(self, text, add_special_tokens=False):
                return [1]

        with self.assertRaisesRegex(ValueError, "collide"):
            token_tree(Collision(), "words")

    def test_stop_is_optional_after_one_to_three_and_mandatory_after_four(self):
        for n in range(1, 5):
            word = "零一二三"[:n]
            for k in range(min(n + 1, 4)):
                record = fake(word, word[:k])
                self.assertEqual(receipts.trace(record), 0)
                self.assertEqual(len(record["logits"]), n - k + int(n < 4))
                row = record["logits"][0]
                self.assertEqual(len(row), 10 + int(k > 0))
                row.append(0)
                with self.assertRaises(ValueError):
                    receipts.trace(record)
        for invalid in ("一二三四五", "", "12", "十一"):
            record = fake("零")
            record["raw"] = json.dumps({"text": invalid})
            with self.assertRaises(ValueError):
                receipts.trace(record)
        r = fake("零一", "零")
        r["forced"] = "三"
        with self.assertRaises(ValueError):
            receipts.trace(r)

    def test_winner_path_and_tie_count(self):
        r = fake("零一")
        self.assertEqual(receipts.trace(r), 0)
        r["logits"][1][-1] = 1
        self.assertEqual(receipts.trace(r), 1)
        r["logits"][1][-1] = 1.01
        with self.assertRaisesRegex(ValueError, "greedy"):
            receipts.trace(r)
        for x in (True, None, float("inf"), float("nan"), "0"):
            item = fake("零")
            item["logits"][0][2] = x
            with self.assertRaises(ValueError):
                receipts.trace(item)
        w = fake(WORD_BANK[0], family="words")
        self.assertEqual(receipts.trace(w), 0)
        w["completion_tokens"] = 12
        with self.assertRaises(ValueError):
            receipts.trace(w)
        w["logits"] = []
        with self.assertRaises(ValueError):
            receipts.trace(w)

    def test_schema_and_reused_media_consistency(self):
        request = {
            "family": "digits",
            "forced": "",
            "name": "m2m-test",
            "condition": "ordered",
            "shape": [16, 5, 5, 3],
            "indices": [0] * 16,
            "prompt_sha256": "1" * 64,
            "rgb_sha256": "2" * 64,
            "video_sha256": "3" * 64,
        }
        model = "qwen"
        spec = inputs.MODELS[model]
        item = dict(request, **fake("一"))
        item.update(
            model=spec["model"],
            revision=spec["revision"],
            protocol_sha256=receipts.FROZEN[inputs.PROTOCOL],
            runtime="mlx-vlm@0.8.5",
            sampled_frames=16,
            axis=receipts.AXES[model]["digits"],
            visual_tokens=20,
            prompt_tokens=40,
            prompt_ids_sha256="4" * 64,
            pixels_sha256="5" * 64,
            generation_seconds=1.0,
        )
        self.assertEqual(receipts.check(item, request, model), 0)
        for key, value in (
            ("indices", [False] * 16),
            ("sampled_frames", 16.0),
            ("shape", [16, 5, 5, 3, 3]),
            ("visual_tokens", True),
            ("prompt_tokens", 12),
            ("generation_seconds", -1),
            ("axis", item["axis"][::-1]),
            ("pixels_sha256", "invalid"),
            ("extra", "unexpected"),
        ):
            with self.assertRaises(ValueError, msg=key):
                receipts.check(dict(item, **{key: value}), request, model)
        cache = {}
        receipts.consistent(cache, model, item)
        receipts.consistent(cache, model, dict(item, forced="一"))
        for key in ("pixels_sha256", "prompt_ids_sha256", "visual_tokens"):
            with self.assertRaisesRegex(ValueError, "Inconsistent"):
                receipts.consistent(cache, model, dict(item, **{key: None}))

    def test_first_wrong_branch_is_the_last_observed_correct_prefix(self):
        cases = [
            ("一", "一", "exact"),
            ("二", "一", "first"),
            ("零一", "零二", "later"),
            ("一", "一二", "early_stop"),
            ("一二", "一", "extra_digit"),
        ]
        for value, ref, kind in cases:
            r = fake(value)
            self.assertEqual(checks.branch(r, ref), (kind, kind == "exact", kind == "exact"))
            for row in r["logits"]:
                row[:] = [0] * len(row)
            self.assertEqual(checks.branch(r, ref), (kind, False, True))
        pair = [
            ({"pair": "p", "mode": "lip", "side": side, "text": text}, fake(word))
            for side, word, text in [("A", "零", "零"), ("B", "一二三", "一三四")]
        ]
        pair[1][1]["logits"][1][3] = 1
        self.assertEqual(checks.bounds(pair)["pair_bounds"], [0, 0, 1])
        with self.assertRaises(ValueError):
            checks.bounds(pair[:1])
        with self.assertRaises(ValueError):
            checks.bounds(pair * 2)
        with self.assertRaises(ValueError):
            checks.branch(fake("一二", "一"), "一二")

    def test_repeat_checks_keep_shapes_separate_and_suffix_only(self):
        r = dict(
            fake("零二"),
            shape=[5, 6, 3],
            prompt_sha256="p",
            rgb_sha256="r",
            name="one",
            condition="board",
        )
        repeated = dict(r, name="two")
        extra = dict(r, shape=[6, 5, 3], name="three")
        prefix = dict(r, **fake("零二", "零"))
        entries = [(None, x) for x in (r, prefix, repeated, extra)]
        result = checks.repeatability(entries)
        for k in ("prefix", "repeat"):
            self.assertEqual(result[k], {"n": 1, "raw_different": 0, "logits_different": 0})
        prefix["logits"][0][0] = -100
        self.assertEqual(checks.repeatability(entries)["prefix"]["logits_different"], 1)


class VideoAnalysisTests(unittest.TestCase):
    def test_same_prediction_can_still_have_different_relative_evidence(self):
        a, b = fake("一二", "一"), fake("一二", "一")
        b["logits"][0][3] = 0.2
        result = analysis.contrast("一二", "一三", a, b)
        self.assertEqual((result["assignment"], result["individually_right"]), ("right", False))
        self.assertEqual(analysis.contrast("一二", "一三", a, a)["assignment"], "tie")
        self.assertEqual(analysis.contrast("一二", "一三", b, a)["assignment"], "reversed")
        self.assertTrue(
            analysis.contrast("一二", "一三", a, fake("一三", "一"))["individually_right"]
        )
        with self.assertRaises(ValueError):
            analysis.contrast("一二", "一三", a, fake("一三"))
        with self.assertRaises(ValueError):
            inputs.shared_prefix("一二", "一")
        with self.assertRaises(ValueError):
            inputs.shared_prefix("一二", "一二")

    def test_initial_uses_only_own_matching_white_control(self):
        d = dict(
            fake("零一"),
            name="a",
            shape=[16, 200, 300, 3],
            condition="ordered",
            axis=list(range(11)),
            model="m",
            prompt_sha256="a",
        )
        control = deepcopy(d)
        control["condition"] = "white-video"
        control["logits"][0][0] = 3
        scores = initial.first(d, control)
        self.assertEqual(scores["centered"]["零"], -2)
        self.assertEqual(initial.evaluate_letters(scores["raw"], "零"), (True, False, 1))
        self.assertEqual(initial.evaluate_letters(scores["centered"], "零"), (False, True, 0))
        self.assertEqual(
            initial.evaluate_letters(dict.fromkeys("一二三", 0), "二"),
            (False, True, Fraction(1, 2)),
        )
        for k, v in (
            ("forced", "零"),
            ("shape", [16, 300, 200, 3]),
            ("model", "q"),
            ("name", "b"),
            ("condition", "white-image"),
            ("prompt_sha256", "b"),
            ("axis", []),
            ("logits", [[0]]),
        ):
            with self.assertRaises(ValueError):
                initial.first(d, dict(control, **{k: v}))

    def test_initial_pair_requires_different_initials(self):
        values = {"raw": {"零": 1, "二": 0}, "centered": {"零": 0, "二": 1}}
        cases = [
            (
                {"name": str(i), "pair": i // 2, "mode": "write", "side": "AB"[i % 2], "text": t},
                values,
            )
            for i, t in enumerate(["零一", "零二", "零", "二"])
        ]
        scores = initial.summarize(cases)
        self.assertEqual((scores["pairs_different_initial"], scores["raw"]["both_correct"]), (1, 0))
        self.assertEqual((scores["gained"], scores["lost"]), (1, 3))

    def test_width_only_shares_credit_and_matched_transitions_require_complete_pairs(self):
        x = analysis.lengths(
            {"a": (10, 1), "b": (14, 2), "c": (19, 1)}, {"x": (12, 2), "y": (18, 1)}
        )
        self.assertEqual(x["nearest_width_credit"], 1.5)
        self.assertEqual(x["no_width_credit"], 1)
        with self.assertRaises(ValueError):
            analysis.transition({"a": 1}, {"b": 1})
        item = {"pair": "p", "mode": "lip", "side": "A", "exact": True}
        for rows in ([item], [item, item]):
            with self.assertRaises(ValueError):
                analysis.outcomes(rows)
        self.assertEqual(
            analysis.outcomes([item, dict(item, side="B", exact=False)]), {("p", "lip"): 0}
        )


class ViewerTests(unittest.TestCase):
    def test_quick_view_requires_pinned_sources_and_defers_decoding(self):
        from unittest.mock import patch

        from m2m import paired_view
        from m2m.catalog import ROOT
        from m2m.dashboard import Library

        lib = Library(roots=[ROOT / "tasks-words", ROOT / "tasks-digits"], jobs=None)
        paired_view._load.cache_clear()
        with (
            patch.object(paired_view, "PUBLISHED", "0" * 64),
            self.assertRaisesRegex(ValueError, "Changed matched"),
        ):
            paired_view.load(lib)
        with patch.object(inputs, "frames", side_effect=AssertionError("unexpected decode")):
            self.assertEqual(len(paired_view.load(lib)["details"]["test"]["clips"]), 108)

    def test_requires_both_public_splits_and_hides_collection_work(self):
        from types import SimpleNamespace

        from m2m import paired_view
        from m2m.catalog import ROOT
        from m2m.dashboard import Library

        for view in (
            SimpleNamespace(snapshots=ROOT, collection={}),
            SimpleNamespace(snapshots=None),
            Library(roots=[ROOT / "tasks-words"], jobs=None),
            Library(roots=[ROOT / "tasks-words", ROOT / "tasks-digits/test"], jobs=None),
        ):
            self.assertFalse(paired_view.available(view))
            with self.assertRaises(KeyError):
                paired_view.load(view)

    def test_public_samples_rebuild_the_expected_rgb_before_resize(self):
        from types import SimpleNamespace

        from m2m import paired_view
        from m2m.catalog import ROOT, read_index
        from m2m.dashboard import Library

        lib = Library(roots=[ROOT / "tasks-words", ROOT / "tasks-digits"], jobs=None)
        self.assertTrue(paired_view.available(lib))
        name = read_index(ROOT / "tasks-words/dev")[0]["name"]
        payload = paired_view.load(lib)
        self.assertEqual([len(payload["details"][s]["clips"]) for s in ("dev", "test")], [36, 108])
        self.assertNotIn(str(ROOT), json.dumps(payload))
        image = paired_view.preview(lib, name)
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        clip = payload["details"]["dev"]["clips"][name]
        self.assertEqual(set(clip["calls"]), set(inputs.CONDITIONS))
        call = clip["calls"]["ordered"]["gemma"]["free"]
        self.assertEqual(call["rgb_sha256"], clip["calls"]["ordered"]["qwen"]["free"]["rgb_sha256"])
        with self.assertRaisesRegex(ValueError, "frame mismatch"):
            paired_view._atlas(
                lib.tasks[name].video(name), clip["frames"], tuple(call["shape"]), "0" * 64
            )
        with self.assertRaises(KeyError):
            paired_view.preview(lib, "../private/bad")
        with self.assertRaises(KeyError):
            paired_view.load(SimpleNamespace(snapshots=None))
