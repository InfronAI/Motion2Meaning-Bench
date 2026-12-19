"""Exercise dashboard APIs with a temporary two-task Harbor job and real bundled MP4s."""

import hashlib
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

import httpx

from m2m.catalog import ROOT, dump, load
from m2m.dashboard import Library, digest_of, verified_image
from m2m.grade import score
from m2m.report import report, task_digest
from m2m.web import ASSETS, byte_range, make_server


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False))


class JobFixture:
    """Use only public synthetic inputs. No existing jobs, model or Docker required."""

    def __init__(self, base):
        self.suite = base / "fixture/dev"
        self.jobs = base / "jobs"
        self.store = base / "archive"
        self.job = self.jobs / "experiment-1"
        source = ROOT / "tasks/dev"
        self.rows = sorted(
            (row for row in load(source / "index.jsonl") if row["pair"] == "q01"),
            key=lambda r: r["side"],
        )
        paths, plan = [], []
        for row in self.rows:
            name = row["name"]
            shutil.copytree(source / name, self.suite / name)
            paths.append(self.job / (name + "__trial"))
            plan.append(
                {
                    "task": {"name": name, "digest": task_digest(self.suite / name)},
                    "agent": {
                        "name": "m2m.native:NativeVideo",
                        "model_name": "sample/model",
                        "kwargs": {"private_config": "NOT-IN-AN-API"},
                    },
                }
            )
        self.paths = paths
        self.plan = plan
        dump(self.suite / "index.jsonl", self.rows)
        write(
            self.job / "lock.json",
            {"trials": plan, "harbor": {"version": "0.28.0"}, "n_concurrent_trials": 1},
        )
        write(self.job / "config.json", {"private_config": "NOT-IN-AN-API"})
        self.status(False)

    def library(self):
        return Library([self.suite], self.jobs, self.store)

    def status(self, done, **stats):
        write(
            self.job / "result.json",
            {
                "started_at": "2026-01-01T00:00:00",
                "finished_at": "2026-01-01T00:01:00" if done else None,
                "stats": stats,
            },
        )

    def complete(self, idx, answer=None, agent="m2m-native", model="sample/model", media=None):
        path, row = self.paths[idx], self.rows[idx]
        if answer is None:
            answer = json.dumps({k: row[k] for k in ("text", "facts")}, ensure_ascii=False)
        metrics = score(row, answer.encode())
        write(path / "lock.json", self.plan[idx])
        write(path / "verifier/metrics.json", metrics)
        (path / "verifier/reward.txt").write_text(str(metrics["exact"]))
        output = path / "artifacts/app/output/answer.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(answer)
        write(
            path / "result.json",
            {
                "task_name": "motion2meaning/" + row["name"],
                "agent_info": {"name": agent, "version": "v2", "model_info": {"name": model}},
                "verifier_environment_mode": "separate",
                "reward_valid": True,
                "agent_execution": {
                    "started_at": "2026-01-01T00:00:00Z",
                    "finished_at": "2026-01-01T00:00:01Z",
                },
                "agent_result": {
                    "n_input_tokens": 10,
                    "n_output_tokens": 20,
                    "metadata": {
                        "video_requests": 1,
                        "media_sha256": media or row["sha256"],
                        "unrelated": "NOT-IN-AN-API",
                        "inference": {"runtime": "unit", "unused": "NOT-IN-AN-API"},
                    },
                },
                "config": {"private_config": "NOT-IN-AN-API"},
                "verifier_result": {"rewards": {"reward": metrics["exact"]}},
            },
        )

    def finish(self, **kwargs):
        for i in range(2):
            self.complete(i, **kwargs)
        self.status(True)


class DashboardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f = JobFixture(Path(tmp.name))

    def test_refresh_running_to_finished_without_restart(self):
        f = self.f
        lib = f.library()
        initial = lib.refresh()["runs"][0]
        self.assertEqual(initial["state"], "running")
        self.assertFalse(initial["eligible"])
        self.assertIsNone(initial["report"])
        f.complete(0)
        f.paths[1].mkdir()
        running = lib.refresh()["runs"][0]
        self.assertEqual((running["done"], running["total"]), (1, 2))
        self.assertEqual(running["active"], {f.rows[1]["name"]: "running"})
        self.assertEqual(running["report"]["overall"]["accuracy"], 0.5)
        f.complete(1, answer="not-json")
        f.status(True)
        d = lib.refresh()
        r = d["runs"][0]
        self.assertTrue(r["eligible"])
        self.assertEqual(r["report"], report(f.suite, f.job))
        self.assertEqual(r["report"]["overall"]["pair"], {"accuracy": 0, "n": 1})
        self.assertCountEqual(r["outcomes"].values(), ["pass", "invalid"])
        details = lib.run_detail(r["id"])
        self.assertEqual(details["trials"][0]["phases"]["agent_execution"]["seconds"], 1)
        self.assertNotIn("NOT-IN-AN-API", json.dumps([d, details]))
        self.assertEqual(d, lib.refresh())

    def test_direct_run_requests_see_fresh_jobs_without_polling_the_index(self):
        f = self.f
        lib = f.library()
        name = lib.refresh()["runs"][0]["id"]
        f.complete(0)
        self.assertEqual(lib.run_detail(name)["done"], 1)
        f.complete(1)
        f.status(True)
        result = lib.run_detail(name)
        self.assertEqual(result["state"], "finished")
        self.assertEqual(result["passed"], 2)
        self.assertTrue(result["eligible"])
        with self.assertRaises(KeyError):
            lib.run_detail("other")
        self.assertEqual(lib.runs[name][0]["done"], 2)
        (f.job / "lock.json").unlink()
        with self.assertRaises(KeyError):
            lib.run_detail(name)

    def test_controls_and_malformed_runs_do_not_rank(self):
        f = self.f
        lib = f.library()
        for agent, model in (("oracle", None), ("nop", None), ("m2m-native", "mock")):
            f.finish(agent=agent, model=model)
            r = lib.refresh()["runs"][0]
            self.assertFalse(r["eligible"])
            self.assertEqual(r["track"], "control")
        f.finish(media="wrong-media")
        self.assertIn("native_protocol", lib.refresh()["runs"][0]["reasons"])
        f.finish()
        f.status(True, n_retries=1)
        self.assertIn("retry", lib.refresh()["runs"][0]["reasons"])
        f.status(True)
        file = f.paths[0] / "result.json"
        write(file, dict(json.loads(file.read_text()), verifier_environment_mode="same"))
        self.assertIn("verifier", lib.refresh()["runs"][0]["reasons"])
        f.finish()
        (f.paths[0] / "artifacts/app/output/answer.json").unlink()
        self.assertIn("artifact", lib.refresh()["runs"][0]["reasons"])
        (f.paths[1] / "result.json").unlink()
        self.assertEqual(lib.refresh()["runs"][0]["state"], "failed")
        file.write_text("{")
        self.assertTrue(lib.refresh()["issues"])
        self.assertFalse(lib.refresh()["runs"])
        f.finish()
        self.assertTrue(lib.refresh()["runs"][0]["eligible"])

    def test_detect_tampering_with_results_and_exports(self):
        f = self.f
        f.finish()
        lib = f.library()
        name = lib.refresh()["runs"][0]["id"]
        exported = lib.export(name, f.store)
        self.assertNotIn("NOT-IN-AN-API", exported.read_text())
        self.assertNotIn(str(f.jobs), exported.read_text())
        self.assertEqual(len(lib.refresh()["runs"]), 1)
        self.assertEqual(lib.refresh()["runs"][0]["origin"], "harbor")
        metrics = f.paths[0] / "verifier/metrics.json"
        write(metrics, dict(json.loads(metrics.read_text()), target_hit=0))
        self.assertTrue(lib.refresh()["issues"])
        with self.assertRaisesRegex(ValueError, "metrics disagree"):
            report(f.suite, f.job)
        f.finish()
        (f.paths[0] / "verifier/reward.txt").write_text("0")
        self.assertTrue(lib.refresh()["issues"])
        f.finish()
        (f.paths[0] / "artifacts/app/output/answer.json").write_text("{}")
        self.assertTrue(lib.refresh()["issues"])
        shutil.rmtree(f.job)
        restored = lib.refresh()["runs"][0]
        self.assertEqual(restored["origin"], "snapshot")
        self.assertTrue(restored["eligible"])
        envelope = json.loads(exported.read_text())
        envelope["run"]["trials"][0]["answer"] = "{}"
        envelope["sha256"] = digest_of(envelope["run"])
        write(exported, envelope)
        self.assertTrue(lib.refresh()["issues"])
        self.assertEqual(lib.refresh()["runs"], [])

    def test_lock_digest_mixed_or_duplicate_trials_are_rejected(self):
        f = self.f
        f.finish()
        lib = f.library()
        path = f.job / "lock.json"
        lock = json.loads(path.read_text())
        write(path, dict(lock, trials=[f.plan[0], f.plan[0]]))
        self.assertFalse(lib.refresh()["runs"])
        write(path, lock)
        self.assertTrue(lib.refresh()["runs"])
        write(f.paths[1] / "lock.json", f.plan[0])
        self.assertFalse(lib.refresh()["runs"])
        with self.assertRaisesRegex(ValueError, "Task changed"):
            report(f.suite, f.job)

    def test_cohort_binds_grouping_and_packages(self):
        f = self.f
        before = next(iter(f.library().suites))
        rows = [dict(row, pair="q97") for row in f.rows]
        dump(f.suite / "index.jsonl", rows)
        self.assertNotEqual(before, next(iter(f.library().suites)))
        rows[0]["profile"] = "matched-v1"
        dump(f.suite / "index.jsonl", rows)
        with self.assertRaisesRegex(ValueError, "profiles"):
            f.library()

    def test_same_basename_roots_have_distinct_selectors(self):
        with tempfile.TemporaryDirectory() as tmp:
            roots = []
            for folder in ("tasks", "tasks-controlled"):
                dest = Path(tmp) / folder / "bundle"
                shutil.copytree(ROOT / folder / "dev", dest / "dev")
                roots.append(dest)
            view = Library(roots, jobs=None, snapshots=None).refresh()
            self.assertEqual([s["family"] for s in view["suites"]], ["bundle", "bundle (2)"])
            self.assertEqual(len({r["suite"] for r in view["tasks"]}), 2)
            self.assertNotIn(tmp, json.dumps(view))

    def test_http_assets_navigation_and_range_requests(self):
        f = self.f
        f.finish()
        server = make_server(f.library(), 0)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        with httpx.Client(base_url=base, trust_env=False, timeout=20) as client:
            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            self.assertIn("Leaderboard", home.text)
            for asset, mime in ASSETS.items():
                r = client.get("/" + asset)
                self.assertEqual(r.headers["content-type"], mime)
            r = client.get("/api/data")
            self.assertNotIn("NOT-IN-AN-API", r.text)
            self.assertFalse(r.json()["matched"])
            self.assertFalse(r.json()["newwords"])
            self.assertEqual(len(r.json()["tasks"]), 2)
            name = f.rows[0]["name"]
            self.assertIn("instruction", client.get("/api/tasks/" + name).json())
            run = client.get("/api/runs/" + f.job.name).json()
            self.assertTrue(run["eligible"])
            self.assertEqual(len(run["trials"]), 2)
            for url in (
                "/task.toml",
                "/api/tasks/unknown",
                "/api/runs/no-run",
                "/jobs/experiment-1/config.json",
                "/media/%2e%2e%2findex.jsonl",
                "/api/newwords",
                "/api/matched",
                "/api/samples/" + name,
                "/api/samples/%2e%2e%2fprivate%2freview.csv",
                "/media/newwords-" + "0" * 64,
                "/api/trace/newwords-" + "0" * 64,
            ):
                self.assertEqual(client.get(url).status_code, 404)
            self.assertEqual(
                client.get("/api/data", headers={"Host": "not-local.invalid"}).status_code, 403
            )
            url = "/media/" + name
            blob = (f.suite / name / "environment/input.mp4").read_bytes()
            self.assertEqual(client.head(url).headers["content-length"], str(len(blob)))
            self.assertEqual(client.get(url).content, blob)
            for header, part in (
                ("bytes=9-47", blob[9:48]),
                ("bytes=500-", blob[500:]),
                ("bytes=-42", blob[-42:]),
            ):
                response = client.get(url, headers={"Range": header})
                self.assertEqual(response.status_code, 206)
                self.assertEqual(response.content, part)
                self.assertTrue(response.headers["content-range"].endswith("/" + str(len(blob))))
            bad = client.get(url, headers={"Range": "bytes=999999999-"})
            self.assertEqual(bad.status_code, 416)
            self.assertEqual(bad.headers["content-range"], "bytes */" + str(len(blob)))
            trace = client.get("/api/trace/" + name).json()
            self.assertEqual(trace["sha256"], hashlib.sha256(blob).hexdigest())
            self.assertEqual(len(trace["points"]), 320)
            self.assertIsNone(trace["points"][0])
            self.assertTrue(any(trace["points"]))
        self.assertIsNone(verified_image("nothing"))

    def test_range_edge_cases(self):
        self.assertEqual(byte_range("bytes=0-400", 100), (0, 99))
        self.assertEqual(byte_range("bytes=-100", 12), (0, 11))
        for invalid in ["bytes=-", "bytes=-0", "bytes=7-5", "items=0-1", "bytes=0-1,2-3"]:
            with self.assertRaises(ValueError):
                byte_range(invalid, 12)
