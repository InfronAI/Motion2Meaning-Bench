"""Build a read-only view of local Harbor splits, jobs and portable, re-scored runs."""

import hashlib
import json
import re
import subprocess
import threading
import tomllib
from datetime import datetime
from pathlib import Path

from .catalog import KINEMATIC_PROFILES, MATCHED_PROFILES, ROOT, collection_progress, read_index
from .content import content_interval
from .crossed import crossed
from .diagnostics import GESTURE_RUNS, analyze, contrast_diagnostics, gesture_example
from .evidence import available
from .grade import MAX_BYTES, canonical, score
from .inventory import duration_controls
from .numbers import PROFILE as NUMBER_PROFILE
from .prompts import replay_prompt
from .provenance import archived_prompt, original_digests, records
from .report import (
    completed_trials,
    digest_of,
    public_metadata,
    summarize_run,
    task_digest,
    track_for,
)
from .scenes import BY_FAMILY, SCENES, public_suite, references

STATIC = Path(__file__).with_name("webui")
SNAPSHOTS = ROOT / "reports/runs"
AGENTS = {
    "m2m.native:NativeVideo": "m2m-native",
    "m2m.native:TraceAgent": "m2m-trace",
    "m2m.native:TraceExamples": "m2m-trace-examples",
    "m2m.native:BoardAgent": "m2m-board",
    "m2m.native:GestureLeftControl": "m2m-board-left-control",
    "m2m.ridge_agent:MotionRidge": "m2m-ridge",
    "m2m.agentic:SandboxReActAgent": "m2m-react",
    "m2m.agentic:AntigravityNative": "m2m-native",
    "m2m.agentic:AntigravityBoard": "m2m-board",
    "m2m.agentic:AntigravityReAct": "m2m-react",
}
TASK_NAME = re.compile(r"m2m-[0-9a-f]{16}")
RUN_NAME = re.compile(r"[\w.-]{1,160}")
SCHEMA = 1


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8"))


def iso_local(value):
    # Harbor 0.28 writes job start/end in local time and trial phases in UTC.
    return datetime.fromisoformat(value).astimezone().isoformat() if value else None


def split_paths(roots):
    if not roots:
        roots = [ROOT / "tasks"]
        roots.extend(
            ROOT / name for name in ("tasks-controlled", *BY_FAMILY) if (ROOT / name).is_dir()
        )
    for root in roots:
        if (root / "index.jsonl").is_file():
            yield root
        else:
            paths = [root / split for split in ("dev", "test") if (root / split).is_dir()]
            if not paths:
                raise ValueError(f"No Harbor splits in {root}")
            yield from paths


def verified_image(sha):
    if not isinstance(sha, str) or not re.fullmatch("[a-f0-9]{64}", sha):
        return None
    file = ROOT / "reports/inputs" / (sha + ".png")
    if not file.is_file() or file.is_symlink():
        return None
    content = file.read_bytes()
    if hashlib.sha256(content).hexdigest() == sha:
        return content
    return None


class Suite:
    def __init__(self, folder):
        self.folder = folder
        rows = read_index(folder)
        self.cases = {row["name"]: row for row in rows}
        self.digests = {}
        for name, row in self.cases.items():
            path = folder / name
            if not TASK_NAME.fullmatch(name) or any(
                part.is_symlink() for part in (path, *path.rglob("*"))
            ):
                raise ValueError(f"Expected a local task with regular files: {name}")
            with self.video(name).open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if row["sha256"] != digest or name != "m2m-" + digest[:16]:
                raise ValueError(f"Video and index disagree for {name}")
            self.digests[name] = task_digest(path)
        # Include the host's pair/side assignments as well as each Harbor package.
        self.current_digests = self.digests
        self.current_id = digest_of([self.cases, self.digests])
        self.id = self.current_id
        # Resolve the exact frozen benchmark for reading published results.
        # New job locks are always checked against their own package digests.
        original = original_digests(self.current_digests)
        if original:
            prior = digest_of([self.cases, original])
            if prior in records("translation.json")["cohorts"]:
                self.digests = original
                self.id = prior
        self.family = folder.parent.resolve().name or rows[0]["source"]
        self.info = {
            "id": self.id,
            "family": self.family,
            "profile": rows[0].get("profile", "standard"),
            "source": rows[0]["source"],
            "coverage": rows[0]["coverage"],
            "split": rows[0]["split"],
            "n": len(rows),
            "pairs": len({(r["pair"], r["take"], r["mode"]) for r in rows}),
            "pair_ids": len({r["pair"] for r in rows}),
        }

        self.clips = {}
        if self.info["profile"] in KINEMATIC_PROFILES:
            matched = self.info["profile"] in MATCHED_PROFILES
            self.info.update(
                title="Duration-matched unmarked writing" if matched else "Unmarked writing",
                note=(
                    "The simulated pen tip keeps the same color. Estimate its path from the shaft and shadow. "
                    + ("Each pair shares a frame count and geometric perturbation." if matched else "Clip lengths may differ within a pair.")
                ),
            )
        if self.info["profile"] == NUMBER_PROFILE:
            self.info.update(
                title="Continuous numbers", note="Lip reading, handwriting and Taiwan Sign Language. Private pilot for authorized evaluation only."
            )
        if self.info["source"] == "public":
            spec = SCENES[self.info["profile"]]
            self.info.update({k: spec[k] for k in ("title", "contrast", "language", "note")})
        if self.info["source"] in ("synthetic", "public"):
            audit = ROOT / "reports/audit" / f"{self.family}-{self.info['split']}.json"
            if audit.is_file():
                quality = read_json(audit)
                clips = quality.pop("clips")
                if clips.keys() == self.cases.keys() and all(
                    c["sha256"] == self.cases[k]["sha256"] for k, c in clips.items()
                ):
                    self.clips = clips
                    self.info["audit"] = quality

    def public_row(self, name):
        clip = self.clips.get(name, {})
        row = self.cases[name]
        exposed = {k: v for k, v in row.items() if k not in ("clips", "rules")}
        return dict(
            exposed,
            suite=self.id,
            frames=clip.get("frames"),
            fps=clip.get("fps", 30 if row["source"] == "synthetic" else None),
        )

    def has_trace(self, name):
        row = self.cases[name]
        return row["source"] == "synthetic" or row.get("stimulus") == "synthetic"

    def video(self, name):
        return self.folder / name / "environment/input.mp4"

    def detail(self, name):
        directory = self.folder / name
        manifest = tomllib.loads((directory / "task.toml").read_text())
        row = self.cases[name]
        clip = self.clips.get(name, {})
        media = (
            {k: clip[k] for k in ("frames", "fps", "width", "height")} if "fps" in clip else None
        )
        if not clip:
            from .audit import probe

            try:
                media = probe(self.video(name))
            except (OSError, ValueError, ZeroDivisionError, KeyError, subprocess.SubprocessError):
                pass
        return {
            "digest": self.current_digests[name],
            "audit": self.clips.get(name) if self.has_trace(name) else None,
            "media": media,
            "references": references(row),
            "accepted": list(row.get("rules", {}).get("aliases", {}).get(row["target"], {})),
            "instruction": (directory / "instruction.md").read_text(),
            "schema": manifest["schema_version"],
            "resources": {
                k: manifest["environment"].get(k)
                for k in ("cpus", "memory_mb", "storage_mb", "network_mode", "build_timeout_sec")
            },
            "agent_timeout": manifest["agent"]["timeout_sec"],
            "verifier_timeout": manifest["verifier"]["timeout_sec"],
            "verifier_mode": manifest["verifier"]["environment_mode"],
            "bytes": self.video(name).stat().st_size,
        }


def read_job(job, suites):
    """Use the job lock for pending trials. Ignore unrelated Harbor projects."""
    lock = read_json(job / "lock.json")
    planned = lock.get("trials") or []
    if not planned:
        return None
    tasks = [entry["task"]["name"].split("/")[-1] for entry in planned]
    if not any(name in suites for name in tasks):
        return None
    suite = suites[tasks[0]]
    if len(tasks) != len(set(tasks)) or any(name not in suite.cases for name in tasks):
        raise ValueError("One split and one sample per task required")
    if any(
        suite.digests[name] != trial["task"]["digest"]
        for name, trial in zip(tasks, planned, strict=True)
    ):
        raise ValueError("Task changed since the job was launched")
    status = read_json(job / "result.json") if (job / "result.json").is_file() else {}
    stats = status.get("stats") or {}
    trials = completed_trials(suite.folder, job, suite.cases, suite.digests)
    completed = {t["name"] for t in trials}
    if completed - set(tasks):
        raise ValueError("Unexpected trial outside the Harbor lock")
    active = {}
    if not status.get("finished_at"):
        for directory in job.iterdir():
            name = directory.name.split("__")[0]
            if (
                name not in tasks
                or name in completed
                or directory.is_symlink()
                or not directory.is_dir()
            ):
                continue
            if (directory / "verifier/metrics.json").is_file():
                active[name] = "finalizing"
            elif (directory / "artifacts/app/output/answer.json").is_file():
                active[name] = "verifying"
            else:
                active[name] = "running"
    agent = planned[0]["agent"]
    return {
        "id": job.name,
        "suite": suite.id,
        "planned": tasks,
        "started_at": iso_local(status.get("started_at") or lock.get("created_at")),
        "finished_at": iso_local(status.get("finished_at")),
        "harbor": lock["harbor"]["version"],
        "concurrency": lock.get("n_concurrent_trials"),
        "retries": stats.get("n_retries", 0),
        "cancelled": stats.get("n_cancelled_trials", 0),
        "agent": AGENTS.get(agent["name"], agent["name"]),
        "model": agent.get("model_name"),
        "trials": trials,
        "active": active,
    }


def check_snapshot(record, suite):
    """A snapshot carries observed predictions, never a precomputed ranking."""
    if not record["finished_at"] or record["suite"] != suite.id:
        raise ValueError("Snapshot cohort mismatch")
    if (
        len(record["planned"]) != len(set(record["planned"]))
        or set(record["planned"]) - suite.cases.keys()
    ):
        raise ValueError("Snapshot has an inconsistent trial plan")
    for t in record["trials"]:
        name = t["name"]
        if t["metadata"] != public_metadata(t["metadata"]):
            raise ValueError("Unsupported inference metadata")
        if name not in record["planned"] or t["digest"] != suite.digests[name]:
            raise ValueError("Snapshot task mismatch")
        if "error" not in t and (
            len(t["answer"].encode()) > MAX_BYTES
            or t["metrics"] != score(suite.cases[name], t["answer"].encode())
        ):
            raise ValueError("Snapshot prediction and metrics disagree")


def present(record, suite, origin):
    trials = record["trials"]
    expected = len(suite.cases)
    report = summarize_run(list(suite.cases.values()), trials, suite.id) if trials else None
    agent = report["agent"] if report else record["agent"]
    model = report["model"] if report else record["model"]
    track = track_for(agent, model)
    errors = sum("error" in t for t in trials)
    failed = bool(errors or record["cancelled"] or len(trials) != len(record["planned"]))
    state = ("failed" if failed else "finished") if record["finished_at"] else "running"
    reasons = []
    if track == "control":
        reasons.append("control")
    if state != "finished":
        reasons.append(state)
    if len(record["planned"]) != expected:
        reasons.append("partial")
    if not model and track != "control":
        reasons.append("unknown_model")
    if record["retries"]:
        reasons.append("retry")
    if any(t["verifier_mode"] != "separate" for t in trials):
        reasons.append("verifier")
    if any("answer" not in t for t in trials if "error" not in t):
        reasons.append("artifact")
    if track == "native" and any(
        t["metadata"].get("video_requests") != 1
        or t["metadata"].get("media_sha256") != suite.cases[t["name"]]["sha256"]
        for t in trials
    ):
        reasons.append("native_protocol")
    if track == "supervised" and state == "finished":
        from .supervised import certified

        if not certified(model, suite, trials):
            reasons.append("supervised_protocol")
    if not reasons and (not report or not report["complete"]):
        reasons.append("partial")
    passed = sum(t.get("metrics", {}).get("exact", 0) for t in trials)
    info = {k: v for k, v in record.items() if k not in ("trials", "planned")}
    info.update(
        origin=origin,
        agent=agent,
        model=model,
        track=track,
        state=state,
        eligible=not reasons,
        reasons=reasons,
        total=len(record["planned"]),
        done=len(trials),
        passed=passed,
        errors=errors,
        report=report,
        outcomes={
            t["name"]: (
                "error"
                if "error" in t
                else "pass"
                if t["metrics"]["exact"]
                else "miss"
                if t["metrics"]["valid"]
                else "invalid"
            )
            for t in trials
        },
    )
    return info


def describe_trial(t, row):
    details = dict(
        t, diagnostic=analyze(row, t), reference=canonical(row["facts"], row.get("rules"))
    )
    if t.get("metrics", {}).get("valid") and "answer" in t:
        answer = json.loads(t["answer"])
        details["transcript"] = answer["text"]
        details["facts"] = canonical(answer["facts"], row.get("rules"))
    return details


class Library:
    def __init__(self, roots=None, jobs=ROOT / "jobs", snapshots=SNAPSHOTS, collection=None):
        self.collection = collection
        self.public_plan = collection_progress() if not roots and not collection else None
        self.roots, self.jobs, self.snapshots = roots, jobs, snapshots
        self.suites, self.tasks = {}, {}
        families = {}
        for path in split_paths(roots):
            suite = Suite(path)
            # Different users can both name their export folder "tasks". Keep their
            # splits distinct in selectors without disclosing full host paths.
            parent = path.parent.resolve()
            if parent not in families:
                label = suite.family
                suffix = 2
                while label in families.values():
                    label = f"{suite.family} ({suffix})"
                    suffix += 1
                families[parent] = label
            suite.family = suite.info["family"] = families[parent]
            if self.tasks.keys() & suite.cases.keys():
                raise ValueError("Each task must belong to just one loaded suite")
            self.suites[suite.id] = suite
            self.tasks.update({name: suite for name in suite.cases})
        self.duration_controls = duration_controls(self.suites.values())
        self._lock = threading.RLock()
        self.runs = {}
        self._cache = {}

    def _sources(self):
        local = {
            d.name: d
            for d in (self.jobs.glob("*") if self.jobs else ())
            if RUN_NAME.fullmatch(d.name) and not d.is_symlink() and (d / "lock.json").is_file()
        }
        for name, job in local.items():
            yield name, job, "harbor"
        if self.snapshots:
            for file in self.snapshots.glob("*.json"):
                if (
                    file.stem not in local
                    and not file.is_symlink()
                    and RUN_NAME.fullmatch(file.stem)
                ):
                    yield file.stem, file, "snapshot"

    def _load(self, name, file, origin):
        if origin == "snapshot":
            envelope = read_json(file)
            record = envelope["run"]
            if record["suite"] not in self.suites:
                return None
            if (
                record["id"] != name
                or envelope["schema"] != SCHEMA
                or digest_of(record) != envelope["sha256"]
            ):
                raise ValueError("Damaged snapshot")
            check_snapshot(record, self.suites[record["suite"]])
            return record
        # A local English job has a different cohort even when the videos match.
        lock = read_json(file / "lock.json")
        trials = lock.get("trials") or []
        if trials:
            first = trials[0]["task"]
            name = first["name"].split("/")[-1]
            suite = self.tasks.get(name)
            if suite and suite.id != suite.current_id and first["digest"] == suite.current_digests[name]:
                from copy import copy

                current = copy(suite)
                current.digests = suite.current_digests
                current.id = suite.current_id
                current.info = dict(suite.info, id=current.id)
                self.suites[current.id] = current
                return read_job(file, dict.fromkeys(current.cases, current))
        return read_job(file, self.tasks)

    def _refresh_records(self, *, force=False, only=None):
        """Recheck the selected artifacts under the library lock, retaining unrelated jobs."""
        issues = []
        runs, cache = {}, {}
        if only is not None:
            runs = {k: v for k, v in self.runs.items() if k not in only}
            cache = {k: v for k, v in self._cache.items() if k not in only}
        for name, file, origin in self._sources():
            if only is not None and name not in only:
                continue
            try:
                # A verifier or answer may change independently of the job summary.
                if origin == "harbor":
                    stamp = tuple(
                        (p, p.stat().st_mtime_ns)
                        for pattern in (
                            "lock.json",
                            "result.json",
                            "*/result.json",
                            "*/lock.json",
                            "*/verifier/*.json",
                            "*/verifier/reward.txt",
                            "*/artifacts/app/output/answer.json",
                        )
                        for p in sorted(file.glob(pattern))
                    )
                else:
                    stamp = file.stat().st_mtime_ns
                cached = self._cache.get(name)
                if not force and cached and cached[0] == stamp:
                    _, record, info = cached
                else:
                    record = self._load(name, file, origin)
                    if record is None:
                        continue
                    info = present(record, self.suites[record["suite"]], origin)
                    json.dumps(info, allow_nan=False)
                cache[name] = (stamp, record, info)
                runs[name] = (info, record)
            except (
                ValueError,
                KeyError,
                IndexError,
                OSError,
                TypeError,
                AttributeError,
            ) as error:
                issues.append({"id": name, "type": type(error).__name__})
        self._cache, self.runs = cache, runs
        return issues

    def refresh(self, force=False):
        with self._lock:
            if force:
                fresh = Library(self.roots, self.jobs, self.snapshots, self.collection)
                self.suites, self.tasks = fresh.suites, fresh.tasks
                self.public_plan = fresh.public_plan
                self.duration_controls = fresh.duration_controls
            issues = self._refresh_records(force=force)
            plan = self.public_plan
            if self.collection:
                try:
                    plan = collection_progress(*self.collection)
                except (ValueError, KeyError, TypeError, OSError):
                    plan = {"error": True}
            return {
                "collection": plan,
                "probes": available(self),
                "duration_controls": self.duration_controls,
                "suites": [s.info for s in self.suites.values()],
                "tasks": [s.public_row(k) for k, s in self.tasks.items()],
                "runs": sorted(
                    (v[0] for v in self.runs.values()),
                    key=lambda r: r["started_at"] or "",
                    reverse=True,
                ),
                "issues": issues,
            }

    def run_detail(self, name):
        with self._lock:
            if self.jobs is not None or name not in self.runs:
                # Direct detail requests need to work even if the browser has not
                # polled /api/data since the most recent trial finished.
                self._refresh_records(only=set(GESTURE_RUNS) if name in GESTURE_RUNS else {name})
            result = self._detail(name)
            if name in GESTURE_RUNS and all(
                k in self.runs and self.runs[k][0]["state"] == "finished" for k in GESTURE_RUNS
            ):
                pair = [result if k == name else self._detail(k) for k in GESTURE_RUNS]
                try:
                    result["example_control"] = gesture_example(*pair)
                except ValueError:
                    # A replacement job can share a name without being a matched control.
                    result["example_control"] = None
            return result

    def _detail(self, name):
        info, record = self.runs[name]
        suite = self.suites[record["suite"]]
        prompts, trials = {}, []
        _, contrasts = contrast_diagnostics(suite.cases, record["trials"])
        for trial in record["trials"]:
            key = trial["name"]
            details = describe_trial(trial, suite.cases[key])
            details["contrast"] = contrasts[key]
            meta = trial["metadata"]
            if digest := meta.get("prompt_sha256"):
                instruction = (suite.folder / key / "instruction.md").read_text()
                prompt = replay_prompt(trial["agent"], instruction)
                if suite.id != suite.current_id and prompt:
                    prompt = archived_prompt(key, trial["agent"])
                if prompt and hashlib.sha256(prompt.encode()).hexdigest() == digest:
                    prompts[digest] = prompt
            if (
                public_suite(suite)
                and meta.get("image_requests") == 1
                and verified_image(meta.get("media_sha256")) is not None
            ):
                details["verified_image"] = True
            trials.append(details)
        result = dict(info, planned=record["planned"], prompts=prompts, trials=trials)
        if info["state"] == "finished" and info["report"] and info["report"]["complete"]:
            rows = [dict(suite.cases[t["name"]], **t["metrics"]) for t in trials]
            result["content_interval"] = content_interval(rows)
            if suite.info["profile"] in ("words-v1", "digits-v1", NUMBER_PROFILE):
                result["crossed"] = crossed(rows)
        return result

    def export(self, name, output):
        info, record = self.runs[name]
        suite = self.suites[record["suite"]]
        if not public_suite(suite) or info["origin"] != "harbor":
            raise ValueError("Only local runs on synthetic or frozen public tasks can be archived")
        check_snapshot(record, suite)
        output.mkdir(exist_ok=True, parents=True)
        dest = output / (name + ".json")
        envelope = {"schema": SCHEMA, "sha256": digest_of(record), "run": record}
        dest.write_text(json.dumps(envelope, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        return dest
