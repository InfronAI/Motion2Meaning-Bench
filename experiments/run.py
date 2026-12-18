"""Reproduce the local Qwen3-VL runs. Serve the model separately before starting."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.serve_mlx import MODEL, REVISION
from m2m.catalog import read_index
from m2m.inventory import FAMILIES

AGENTS = {
    "native": "NativeVideo",
    "trace": "TraceAgent",
    "examples": "TraceExamples",
    "board": "BoardAgent",
    "example-left": "GestureLeftControl",
    "react": "SandboxReActAgent",
}
AGY_AGENTS = {
    "native": "m2m.agentic:AntigravityNative",
    "board": "m2m.agentic:AntigravityBoard",
    "react": "m2m.agentic:AntigravityReAct",
}


def plan_jobs(families, agents, splits, prefix):
    """Keep Harbor jobs independent even if several scenes are requested together."""
    if "example-left" in agents and (families != ["tasks-gesture"] or splits != ["dev"]):
        raise ValueError("The mirrored example control requires --suite tasks-gesture --split dev")
    jobs = []
    for family in families:
        writing = family in ("tasks", "tasks-controlled")
        if writing and "board" in agents:
            raise ValueError("Use the dedicated trace agents for the writing suites")
        if not writing and set(agents) - {"native", "board", "example-left", "react"}:
            raise ValueError("The stylus agents only support the two synthetic writing suites")
        suffix = {"tasks": "", "tasks-controlled": "-matched"}.get(
            family, family.removeprefix("tasks")
        )
        for agent in agents:
            for split in splits:
                jobs.append((agent, Path(family) / split, f"{prefix}{suffix}-{agent}-{split}"))
    if len(set(jobs)) != len(jobs):
        raise ValueError("Choose each suite, agent and split at most once per run")
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=FAMILIES,
        nargs="+",
        action="extend",
        help="Run one or more suites in order. Defaults to tasks (standard writing).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print a JSON plan and exit without starting any jobs",
    )
    parser.add_argument("--agent", choices=AGENTS, nargs="+", required=True)
    parser.add_argument("--split", choices=("dev", "test"), default=["dev", "test"], nargs="+")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--port", type=int, default=18721)
    parser.add_argument("--prefix", default="qwen3vl")
    parser.add_argument(
        "--model",
        default=MODEL,
        help="Model identifier (defaults to the pinned Qwen3-VL-2B MLX release)",
    )
    parser.add_argument(
        "--endpoint",
        default=None,
        help="Custom OpenAI-compatible /v1/chat/completions URL (overrides --port)",
    )
    parser.add_argument(
        "--backend",
        choices=("http", "agy"),
        default="http",
        help="Use an HTTP Chat Completions endpoint or the local sandboxed agy CLI",
    )
    parser.add_argument(
        "--json-schema",
        action="store_true",
        help="Request structured JSON Schema output derived from public task instructions",
    )
    args = parser.parse_args()
    if args.concurrency < 1 or not 1 <= args.port <= 65535:
        parser.error("Choose a positive concurrency and a valid local port")
    if not args.prefix or Path(args.prefix).name != args.prefix or args.prefix.startswith("."):
        parser.error("Choose a short job prefix without directory separators")
    if args.backend == "agy" and set(args.agent) - set(AGY_AGENTS):
        parser.error("The agy backend supports --agent native, board, and react")
    try:
        plan = plan_jobs(args.suite or ["tasks"], args.agent, args.split, args.prefix)
        counts = {path: len(read_index(ROOT / path)) for path in {p for _, p, _ in plan}}
    except (OSError, ValueError) as error:
        parser.error(str(error))

    def agent_import(key):
        if args.backend == "agy":
            return AGY_AGENTS[key]
        if key == "react":
            return "m2m.agentic:SandboxReActAgent"
        return f"m2m.native:{AGENTS[key]}"

    if args.dry_run:
        jobs = [
            {
                "name": name,
                "path": str(path),
                "agent": AGENTS[agent]
                if args.backend == "http"
                else AGY_AGENTS[agent].split(":")[1],
                "trials": counts[path],
                "exists": (ROOT / "jobs" / name).exists(),
            }
            for agent, path, name in plan
        ]
        print(json.dumps({"trials": sum(j["trials"] for j in jobs), "jobs": jobs}, indent=2))
        return
    if args.backend == "http" and not args.endpoint and ("react" in args.agent or args.json_schema):
        parser.error("Use --endpoint with a service supporting multi-turn or JSON Schema requests")
    harbor = Path(sys.executable).parent / "harbor"
    if not harbor.is_file():
        parser.error("Run with the benchmark Python environment containing Harbor")
    for _, _, job in plan:
        if (ROOT / "jobs" / job).exists():
            parser.error(f"{job} already exists. Choose another --prefix")
    endpoint = args.endpoint or f"http://127.0.0.1:{args.port}/v1/chat/completions"
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    if args.backend == "http":
        env["M2M_ENDPOINT"] = endpoint
        if not args.endpoint and args.model == MODEL:
            env.pop("M2M_API_KEY", None)
    if args.json_schema:
        env["M2M_JSON_SCHEMA"] = "1"
    else:
        env.pop("M2M_JSON_SCHEMA", None)
    pinned_mlx = args.backend == "http" and not args.endpoint and args.model == MODEL
    for agent, suite, job in plan:
        subprocess.run(
            [
                harbor,
                "run",
                "-p",
                suite,
                "-a",
                agent_import(agent),
                "-m",
                args.model,
                "-n",
                str(args.concurrency),
                "-k",
                "1",
                "--job-name",
                job,
                "--extra-docker-compose",
                ROOT / "experiments/stop.yaml",
                "-q",
            ],
            env=env,
            cwd=ROOT,
            check=True,
        )
        raw = subprocess.check_output(
            [sys.executable, "-m", "m2m", "report", suite, Path("jobs") / job], cwd=ROOT
        )
        result = json.loads(raw)
        if not result["complete"] or result["verified_artifacts"] != result["overall"]["n"]:
            raise RuntimeError(f"Review incomplete job {job}")
        if pinned_mlx and (result["revision"] != REVISION or result["model"] != MODEL):
            raise RuntimeError(f"Unexpected inference model or revision in {job}")
        if (
            not pinned_mlx
            and result["model"] != args.model.split("/")[-1]
            and result["model"] != args.model
        ):
            raise RuntimeError(f"Unexpected inference model in {job}: {result['model']}")
        print(job, result["overall"], flush=True)


if __name__ == "__main__":
    main()
