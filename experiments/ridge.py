"""Train on dev or run the frozen pooled and temporal classifiers on Harbor test tasks."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from m2m.dashboard import Suite
from m2m.motion import LEVELS
from m2m.scenes import public_suite
from m2m.supervised import ALGORITHM, FAMILIES, STORE, model_id

IMAGE = "motion2meaning-motion:0.3"
FIT = """
import json
from pathlib import Path
from motion import decode,fit
data=json.loads(Path("dev.json").read_bytes())
samples=[decode(path) for path in data["labels"]]
labels=list(data["labels"].values())
for variant,model_id in data["models"].items():
    state=fit(samples,labels,variant,data["source"])
    Path(model_id+".json").write_text(json.dumps(state,ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\\n")
"""
REPLAY = """
import json
from pathlib import Path
from motion import predict
for weights in sorted(Path(".").glob("ridge-*.json")):
    records={}
    for video in sorted(Path(".").glob("*.mp4")):
        records[video.stem]=predict(video,weights)
    Path(weights.stem+".replay").write_text(json.dumps(records))
"""


def sandbox(folder, native_context, program):
    """Mount only the selected split. The Docker build context contains a single public clip."""
    shutil.copyfile(ALGORITHM, folder / "motion.py")
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, native_context], check=True)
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
            f"{folder}:/work",
            "-w",
            "/work",
            IMAGE,
            "python",
            "-c",
            program,
        ],
        check=True,
    )


def suite_of(family, split):
    suite = Suite(ROOT / family / split)
    if (
        not public_suite(suite)
        or suite.info["profile"] != FAMILIES[family]
        or suite.info["split"] != split
    ):
        raise ValueError(f"Expected frozen {family}/{split}")
    return suite


def train(family, variants, output):
    """Only dev labels enter this pipeline. Refuse to overwrite any changed parameters."""
    dev = suite_of(family, "dev")
    labels = {}
    models = {v: model_id(family, v) for v in variants}
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
        folder = Path(temp)
        for i, key in enumerate(sorted(dev.cases)):
            clip = f"example-{i:03}.mp4"
            labels[clip] = dev.cases[key]["facts"]
            shutil.copyfile(dev.video(key), folder / clip)
        (folder / "dev.json").write_text(
            json.dumps({"source": dev.id, "labels": labels, "models": models})
        )
        sandbox(folder, dev.video(next(iter(dev.cases))).parent, FIT)
        output.mkdir(exist_ok=True, parents=True)
        for name in models.values():
            file = output / (name + ".json")
            raw = (folder / file.name).read_bytes()
            if file.exists() and file.read_bytes() != raw:
                raise ValueError(
                    f"Training produced different weights for {name}. Choose --output to inspect."
                )
            if not file.exists():
                file.write_bytes(raw)
            print(
                name,
                len(labels),
                "dev clips",
                len(json.loads(raw)["classes"]),
                "classes",
                flush=True,
            )


def job_name(name, prefix):
    return f"{prefix}{name}-test"


def evaluate(family, variants, concurrency, prefix):
    from m2m.dashboard import present, read_job

    suite = suite_of(family, "test")
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    for variant in variants:
        model = model_id(family, variant)
        job = job_name(model, prefix)
        dest = ROOT / "jobs" / job
        if dest.exists():
            raise FileExistsError("Choose another --prefix to preserve " + job)
        if not (STORE / (model + ".json")).is_file():
            raise FileNotFoundError(f"Missing weights for {model}")
        subprocess.run(
            [
                Path(sys.executable).parent / "harbor",
                "run",
                "-p",
                suite.folder,
                "-a",
                "m2m.ridge_agent:MotionRidge",
                "-m",
                model,
                "-n",
                str(concurrency),
                "-k",
                "1",
                "--job-name",
                job,
                "--extra-docker-compose",
                ROOT / "experiments/stop.yaml",
                "-q",
            ],
            cwd=ROOT,
            env=env,
            check=True,
        )
        run = present(read_job(dest, dict.fromkeys(suite.cases, suite)), suite, "local")
        if not run["eligible"] or run["track"] != "supervised":
            raise ValueError(f"Unverified supervised job {job}: {run['reasons']}")
        print(job, run["report"]["overall"], flush=True)


def replay(family, variants, prefix):
    """Independently recompute every prediction in a clean sandbox, with no reference labels."""
    from m2m.dashboard import Library

    test = suite_of(family, "test")
    lib = Library([test.folder], jobs=None)
    lib.refresh()
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
        folder = Path(temp)
        for key in test.cases:
            shutil.copyfile(test.video(key), folder / (key + ".mp4"))
        names = [model_id(family, v) for v in variants]
        for name in names:
            shutil.copy(STORE / (name + ".json"), folder)
        sandbox(folder, test.video(next(iter(test.cases))).parent, REPLAY)
        for name in names:
            run = lib.run_detail(job_name(name, prefix))
            replayed = json.loads((folder / (name + ".replay")).read_bytes())
            if not run["eligible"] or len(run["trials"]) != len(replayed):
                raise ValueError("Incomplete supervised run")
            for trial in run["trials"]:
                answer, meta = replayed[trial["name"]]
                if trial["answer"] != answer or any(
                    trial["metadata"][k] != v for k, v in meta.items()
                ):
                    raise ValueError(f"Replay mismatch for {name} {trial['name']}")
            print("Verified", name, len(replayed), "predictions and feature diagnostics")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["fit", "run", "verify"])
    parser.add_argument("--suite", choices=FAMILIES, nargs="+", default=list(FAMILIES))
    parser.add_argument("--variant", choices=LEVELS, nargs="+", default=list(LEVELS))
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--prefix", default="")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.concurrency < 1 or (
        args.prefix and (Path(args.prefix).name != args.prefix or args.prefix.startswith("."))
    ):
        parser.error("Choose a positive concurrency and a prefix without directory separators")
    if args.output and args.action != "fit":
        parser.error("--output is only available for fit")
    (ROOT / "build").mkdir(exist_ok=True)
    for family in args.suite:
        if args.action == "fit":
            train(family, args.variant, args.output or STORE)
        elif args.action == "run":
            evaluate(family, args.variant, args.concurrency, args.prefix)
        else:
            replay(family, args.variant, args.prefix)


if __name__ == "__main__":
    main()
