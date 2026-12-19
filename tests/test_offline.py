import base64
import hashlib
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from m2m.dashboard import Library
from m2m.offline import export, payload, render, write_page
from scripts import verify_baseline


class OfflineTest(unittest.TestCase):
    def test_frozen_research_files_are_independent_of_the_zip_manifest(self):
        root = Path(__file__).resolve().parents[1]
        paths = set(verify_baseline.EVIDENCE_V05)
        for folder in verify_baseline.FOLDERS_V05:
            paths.update(
                p.relative_to(root).as_posix()
                for p in (root / folder).rglob("*")
                if p.is_file() and p.name != ".DS_Store"
            )
        manifest = []
        for name in sorted(paths):
            with (root / name).open("rb") as f:
                sha = hashlib.file_digest(f, "sha256").hexdigest()
            manifest.append(f"{sha}  {name}\n".encode())
        self.assertEqual(verify_baseline.check_v05(manifest, verify_baseline.ENGLISH["v05"]), 532)
        for changed in (manifest[1:], [b"0" * 64 + manifest[0][64:], *manifest[1:]]):
            with self.assertRaisesRegex(ValueError, "v0.5"):
                verify_baseline.check_v05(changed, verify_baseline.ENGLISH["v05"])

    def test_v03_scores_pinned_without_post_release_diagnostics(self):
        path = Path(__file__).resolve().parents[1] / "reports/leaderboard.json"
        board = json.loads(path.read_bytes())
        verify_baseline.check_board(path.read_bytes(), verify_baseline.ENGLISH["board"])
        row = board["boards"][0]["rows"][0]
        for field in verify_baseline.ADDED_DIAGNOSTICS:
            del row["diagnostics"][field]
        verify_baseline.check_board(json.dumps(board), verify_baseline.ENGLISH["board"])
        row["rank"] += 1
        with self.assertRaisesRegex(ValueError, "differs from v0.3"):
            verify_baseline.check_board(json.dumps(board), verify_baseline.ENGLISH["board"])

    def test_release_rejects_drift_even_with_updated_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.zip"
            for data, error in [(b"stale", "SHA256SUMS"), (b"change", "Frozen tasks")]:
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr(verify_baseline.PREFIX + "tasks/test/clip", b"change")
                    digest = hashlib.sha256(data).hexdigest()
                    z.writestr(
                        verify_baseline.PREFIX + "SHA256SUMS", f"{digest}  tasks/test/clip\n"
                    )
                with self.assertRaisesRegex(ValueError, error):
                    verify_baseline.verify(path)

    def test_embedded_content_is_inert_and_module_imports_are_local(self):
        body = '</script><b id="unexpected">arbitrary model text</b>&'
        page = render({"json": {"sample": body}, "media": {}})
        self.assertNotIn(body, page)
        self.assertNotIn("/icons.svg#", page)
        self.assertNotIn('src="/', page)
        data = re.search(r'id="m2m-archive">(.*?)</script>', page).group(1)
        self.assertEqual(json.loads(data)["json"]["sample"], body)
        code = re.search(r'src="data:text/javascript;base64,([^"]+)"', page).group(1)
        code = base64.b64decode(code).decode()
        self.assertNotRegex(code, r"""from\s+['"]\.""")
        self.assertIn("data:text/javascript;base64,", code)

    def test_streamed_html_is_identical_and_an_invalid_export_leaves_the_previous_file(self):
        uri = "data:video/mp4;base64,cmF3"
        archive = {"json": {"item": "</script>"}, "media": {"/video": uri}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "web.html"
            write_page(archive, out)
            expected = render(archive)
            self.assertEqual(out.read_text(), expected)
            self.assertIn('type="application/octet-stream">' + uri, expected)
            self.assertEqual(expected.count(uri), 1)
            archive["media"]["/video"] = uri + "</script>"
            with self.assertRaisesRegex(ValueError, "embedded"):
                write_page(archive, out)
            self.assertEqual(out.read_text(), expected)

    def test_subset_contains_only_requested_families_and_their_finished_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "subset.html"
            count, runs = export(path, families=["tasks-sign", "tasks-lip", "tasks-sign"])
            self.assertEqual(count, 80)
            page = path.read_text()
            data = json.loads(re.search(r'id="m2m-archive">(.*?)</script>', page).group(1))
            catalog = data["json"]["/api/data"]
            cohorts = {s["id"] for s in catalog["suites"]}
            self.assertEqual(len(cohorts), 4)
            self.assertEqual({s["family"] for s in catalog["suites"]}, {"tasks-sign", "tasks-lip"})
            self.assertEqual(runs, len(catalog["runs"]))
            self.assertTrue(
                all(r["suite"] in cohorts and r["origin"] == "snapshot" for r in catalog["runs"])
            )
            self.assertEqual(
                {k for k in data["media"] if k.startswith("/media/")},
                {"/media/" + t["name"] for t in catalog["tasks"]},
            )
            self.assertFalse(catalog["collection"])
            self.assertFalse(catalog["duration_controls"])
            self.assertNotIn("qwen3vl-gesture-board-test", page)
            for invalid in [[], ["private"], ["../recordings"]]:
                with self.assertRaises(ValueError):
                    export(path, families=invalid)
            self.assertEqual(path.read_text(), page)

    def test_public_data_contains_videos_and_rescored_runs(self):
        lib = Library(jobs=None)
        archive = payload(lib)
        summary = archive["json"]["/api/data"]
        self.assertFalse(summary["issues"])
        self.assertEqual(len(summary["tasks"]), 720)
        self.assertEqual(summary["collection"]["total"], {"planned": 300})
        self.assertEqual(len(summary["suites"]), 22)
        for task in summary["tasks"]:
            name = task["name"]
            video = archive["media"]["/media/" + name]
            digest = hashlib.sha256(base64.b64decode(video.partition(",")[-1])).hexdigest()
            self.assertEqual(digest, task["sha256"])
            trace = archive["json"].get("/api/trace/" + name)
            detail = archive["json"]["/api/tasks/" + name]
            if task["source"] == "synthetic" or task.get("stimulus") == "synthetic":
                self.assertEqual(len(trace["points"]), task["frames"])
            else:
                self.assertIsNone(trace)
                self.assertTrue(detail["references"])
                self.assertEqual(detail["media"]["fps"], task["fps"])
                self.assertTrue(all("license" in r for r in detail["references"]))
        jobs = {r["id"]: r for r in summary["runs"]}
        for name in ("dev-oracle", "test-oracle", "dev-nop", "local-mock-native"):
            self.assertEqual(jobs[name]["track"], "control")
            self.assertFalse(jobs[name]["eligible"])
        for job in jobs.values():
            self.assertEqual(job["origin"], "snapshot")
            self.assertEqual(job["report"]["cohort"], job["suite"])
            details = archive["json"]["/api/runs/" + job["id"]]
            if job["eligible"]:
                self.assertTrue(job["report"]["complete"])
                self.assertEqual(job["report"]["verified_artifacts"], job["total"])
                if job["track"] == "supervised":
                    from m2m.supervised import certified

                    self.assertTrue(
                        certified(job["model"], lib.suites[job["suite"]], details["trials"])
                    )
                    self.assertTrue(
                        all(t["metadata"]["classifier"]["margin"] >= 0 for t in details["trials"])
                    )
                elif job["agent"].startswith("m2m-"):
                    for trial in details["trials"]:
                        meta = trial["metadata"]
                        prompt = details["prompts"][meta["prompt_sha256"]]
                        self.assertEqual(
                            hashlib.sha256(prompt.encode()).hexdigest(), meta["prompt_sha256"]
                        )
                        if meta.get("image_requests"):
                            self.assertTrue(trial.get("verified_image"))
                            image = archive["media"]["/api/input/" + meta["media_sha256"]]
                            png = base64.b64decode(image.partition(",")[-1])
                            self.assertEqual(hashlib.sha256(png).hexdigest(), meta["media_sha256"])
        self.assertEqual(
            jobs["qwen3vl-trace-test"]["report"]["overall"]["pair"]["accuracy"], 3 / 18
        )
        with self.assertRaisesRegex(ValueError, "published snapshots"):
            payload(Library())
