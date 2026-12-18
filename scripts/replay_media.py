"""Recreate model image inputs in a sandbox. Publish only bytes attested by a Harbor trial."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from m2m.catalog import KINEMATIC_PROFILES
from m2m.inventory import FAMILIES

IMAGE = "motion2meaning-image-replay:0.3"
DRIVER = """
from pathlib import Path
from trace import detect, draw_trace
from kinematics import detect as detect_kinematic, draw_trace as draw_kinematic
from storyboard import storyboard
for file in sorted(Path('/replay').glob('*.mp4')):
    if file.name.startswith('board-'):
        storyboard(file, file.with_suffix('.png'))
    elif file.name.startswith('kinematic-'):
        draw_kinematic(detect_kinematic(file), file.with_suffix('.png'))
    else:
        draw_trace(detect(file), file.with_suffix('.png'))
"""


IMAGE_AGENTS = {"m2m-trace", "m2m-trace-examples", "m2m-board", "m2m-board-left-control"}


def job_inputs(jobs):
    """Extract model request records from local Harbor trial directories."""
    for job in jobs:
        found = False
        for file in job.glob("*/result.json"):
            trial = json.loads(file.read_text())
            if trial["agent_info"]["name"] not in IMAGE_AGENTS:
                continue
            meta = (trial.get("agent_result") or {}).get("metadata") or {}
            if meta.get("media_sha256"):
                found = True
                yield trial["task_name"].split("/")[-1], meta
        if not found:
            raise ValueError(f"No image request records in {job}")


def published_inputs(library):
    """Only replay images backed by both a validated snapshot and a packaged PNG."""
    data = library.refresh()
    if data["issues"]:
        raise ValueError("Invalid published run archive")
    for run in data["runs"]:
        if run["agent"] not in IMAGE_AGENTS:
            continue
        if run["state"] != "finished" or not run["report"]["complete"]:
            raise ValueError(f"Incomplete published image run: {run['id']}")
        details = library.run_detail(run["id"])
        for trial in details["trials"]:
            meta = trial["metadata"]
            if (
                not trial.get("verified_image")
                or meta.get("prompt_sha256") not in details["prompts"]
            ):
                raise ValueError(f"Unverified model input: {run['id']}/{trial['name']}")
            yield trial["name"], meta


def collect(records):
    requested, methods = {}, {}
    for name, meta in records:
        tool = meta.get("stylus_tool")
        if tool not in (None, "trace.py", "kinematics.py") or (tool and meta.get("board")):
            raise ValueError(f"Ambiguous image extraction method for {name}")
        kind = "board" if meta.get("board") else "kinematic" if tool == "kinematics.py" else "trace"
        sha = meta["media_sha256"]
        if methods.setdefault(name, kind) != kind or requested.setdefault(name, sha) != sha:
            raise ValueError(f"Inconsistent model input: {name}")
    return requested, methods


def run(jobs, *, published=False, families=None, suites=None):
    from m2m.dashboard import Library
    from m2m.scenes import public_suite

    if published:
        roots = [ROOT / key for key in dict.fromkeys(families)] if families else None
        library = Library(roots, jobs=None)
        requested, methods = collect(published_inputs(library))
        if requested.keys() != library.tasks.keys():
            raise ValueError("Expected a published request image for every selected task")
    else:
        library = Library(roots=suites, jobs=None, snapshots=None)
        requested, methods = collect(job_inputs(jobs))
    videos = {
        name: suite.video(name)
        for name, suite in library.tasks.items()
        if name in requested
        and public_suite(suite)
        and suite.has_trace(name) == (methods[name] != "board")
        and (suite.info["profile"] in KINEMATIC_PROFILES) == (methods[name] == "kinematic")
    }
    if not videos or videos.keys() != requested.keys():
        raise ValueError(
            "Expected matching image jobs from the selected synthetic or public suites"
        )
    dest = ROOT / "reports/inputs"
    if not published:
        dest.mkdir(parents=True, exist_ok=True)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        folder = Path(tmp)
        shutil.copyfile(ROOT / "m2m/trace.py", folder / "trace.py")
        shutil.copyfile(ROOT / "m2m/kinematics.py", folder / "kinematics.py")
        shutil.copyfile(ROOT / "m2m/storyboard.py", folder / "storyboard.py")
        for name, video in videos.items():
            shutil.copyfile(video, folder / (methods[name] + "-" + name + ".mp4"))
        # Use only the bundled Dockerfile even when the user points to a local dataset.
        context = folder / "environment"
        context.mkdir()
        shutil.copyfile(ROOT / "m2m/templates/environment/Dockerfile", context / "Dockerfile")
        (context / "input.mp4").touch()
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, context], check=True)
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--cpus",
                "1",
                "--memory",
                "1g",
                "-v",
                f"{folder}:/replay",
                "-w",
                "/replay",
                IMAGE,
                "python",
                "-c",
                DRIVER,
            ],
            check=True,
        )
        for name in videos:
            image = (folder / (methods[name] + "-" + name + ".png")).read_bytes()
            digest = hashlib.sha256(image).hexdigest()
            if digest != requested[name]:
                raise ValueError(f"PNG differs from actual request for {name}")
            if not published:
                (dest / (digest + ".png")).write_bytes(image)
    print(f"Verified {len(videos)} images against Harbor request digests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs", type=Path, nargs="*")
    parser.add_argument(
        "--published",
        action="store_true",
        help="Verify archived PNGs without raw job directories or rewriting any inputs",
    )
    parser.add_argument(
        "--family",
        choices=FAMILIES,
        action="append",
        help="Select a published task family (repeatable)",
    )
    parser.add_argument(
        "--suite",
        type=Path,
        action="append",
        help="Task directory for local jobs (repeatable, synthetic or published only)",
    )
    args = parser.parse_args()
    if (
        args.published == bool(args.jobs)
        or (args.family and not args.published)
        or (args.suite and args.published)
    ):
        parser.error("Specify job directories or --published [--family ...]")
    run(args.jobs, published=args.published, families=args.family, suites=args.suite)
