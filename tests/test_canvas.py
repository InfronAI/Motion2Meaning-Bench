"""Controls isolate outer image geometry and keep their prompts and cohorts fixed."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from experiments import canvas
from experiments import canvas_analysis as analysis
from m2m.catalog import ROOT, read_index


class CanvasTest(unittest.TestCase):
    def test_padding_retains_exact_source_pixels_and_mask_removes_strokes(self):
        source = Image.new("RGB", (83, 112), canvas.WHITE)
        source.putpixel((2, 1), canvas.INK)
        source.putpixel((81, 80), canvas.INK)
        (replay, padded, mask, blank), bbox = canvas.variants(source)
        self.assertEqual(replay, source)
        w, h = canvas.SIZE
        x, y = (w - 83) // 2, (h - 112) // 2
        self.assertEqual(padded.crop((x, y, x + 83, y + 112)), source)
        self.assertEqual(bbox, (x + 2, y + 1, x + 82, y + 81))
        self.assertEqual(mask.crop(bbox).getcolors(), [(80 * 80, canvas.INK)])
        self.assertEqual(ImageChops.difference(mask, blank).getbbox(), bbox)
        self.assertEqual(ImageChops.difference(padded, blank).getbbox(), bbox)
        self.assertEqual(blank.getcolors(), [(w * h, canvas.WHITE)])
        for invalid in (blank, source.convert("L"), Image.new("RGB", (w + 1, h))):
            with self.assertRaises(ValueError):
                canvas.variants(invalid)
        source.putpixel((22, 4), (10, 10, 10))
        with self.assertRaisesRegex(ValueError, "palette"):
            canvas.variants(source)

    def test_same_canvas_budget_and_white_control_for_all_lengths(self):
        white, prompts = set(), set()
        for split, count in canvas.SIZES.items():
            names = set()
            for req, data, _, r, _ in canvas.design(split):
                self.assertFalse(req["forced"])
                names.add(r["name"])
                prompts.add(req["prompt_sha256"])
                if req["condition"] != "replay":
                    self.assertEqual(req["shape"], [448, 1408, 3])
                if req["condition"] == "blank":
                    white.add(req["rgb_sha256"])
                    self.assertEqual(data, b"\xff" * (448 * 1408 * 3))
            self.assertEqual(len(names), count)
        self.assertEqual((len(white), len(prompts)), (1, 1))

    def test_all_calls_accounted_for_and_strict_pairs_independently_counted(self):
        result = analysis.verify()
        for system in canvas.MODELS:
            logs = [
                json.loads(line)
                for line in (analysis.PATH / f"{system}.jsonl").read_text().splitlines()
            ]
            self.assertEqual(len(logs), 128)
            calls = {(r["name"], r["condition"]): r for r in logs}
            self.assertEqual(len(calls), 128)
            for split in canvas.SIZES:
                cases = [
                    r for r in read_index(ROOT / "tasks-digits" / split) if r["mode"] == "write"
                ]
                for key in canvas.CONDITIONS:
                    matches, lengths = [], 0
                    for r in cases:
                        item = calls[r["name"], key]
                        obj = json.loads(item["raw"])
                        if obj["text"] == r["text"] and obj["facts"] == r["facts"]:
                            matches.append(r["pair"])
                        lengths += int(len(obj["text"]) == len(r["text"]))
                    data = result[split][system][key]
                    self.assertEqual(data["length_hits"], lengths)
                    self.assertEqual(data["exact"], len(matches))
                    self.assertEqual(
                        data["exact_pairs"], sum(matches.count(p) == 2 for p in set(matches))
                    )
                    self.assertEqual(sum(data["output_lengths"].values()), len(cases))

    def test_incomplete_or_tampered_logs_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            with self.assertRaisesRegex(ValueError, "regular canvas"):
                analysis.evaluate(folder)
            for m in canvas.MODELS:
                name = m + ".jsonl"
                obj = json.loads((analysis.PATH / name).read_text().splitlines()[0])
                obj["canvas_plan_sha256"] = "0" * 64
                (folder / name).write_text(json.dumps(obj))
            with self.assertRaisesRegex(ValueError, "protocol"):
                analysis.evaluate(folder)

    def test_reversible_shift_and_clipping_rejection(self):
        from experiments import placement

        img = Image.new("RGB", canvas.SIZE, canvas.WHITE)
        img.putpixel((22, 5), canvas.INK)
        pixels = img.tobytes()
        for x in placement.OFFSETS:
            moved = placement.shift(pixels, x)
            self.assertEqual(placement.shift(moved, -x), pixels)
            self.assertEqual(
                Image.frombytes("RGB", canvas.SIZE, moved).getpixel((22 + x, 5)), canvas.INK
            )
        with self.assertRaisesRegex(ValueError, "lose content"):
            placement.shift(pixels, -23)

    def test_position_intersections_preserve_actual_task_pairs(self):
        from experiments import placement_analysis as audit

        result = audit.verify()
        for split, n in canvas.SIZES.items():
            truth = {
                r["name"]: r
                for r in read_index(ROOT / "tasks-digits" / split)
                if r["mode"] == "write"
            }
            responses = result[split]["answers"]
            self.assertEqual(responses.keys(), truth.keys())
            for model in canvas.MODELS:
                for key in ("one_pixel", "all"):
                    report = result[split][model][key]
                    correct = {}
                    for name, row in truth.items():
                        values = {responses[name][model][str(x)] for x in report["positions"]}
                        if values == {row["facts"]["号码"]}:
                            correct.setdefault(row["pair"], set()).add(row["side"])
                    self.assertEqual(report["always_right"], sum(len(v) for v in correct.values()))
                    self.assertEqual(
                        report["all_pairs_right"], sum(v == {"A", "B"} for v in correct.values())
                    )
                    self.assertEqual(report["same_answer"] + report["changed"], n)
                    self.assertEqual(
                        report["mixed"] + report["always_right"] + report["always_wrong"], n
                    )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.stable({0: [{"name": "one"}], 1: [{"name": "other"}]}, (0, 1))
