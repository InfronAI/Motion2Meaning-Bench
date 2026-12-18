"""Aggregate complete, paired cohorts, using the index rather than the successful trials."""

import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime
from statistics import mean

from .catalog import MODES, read_index
from .diagnostics import contrast_diagnostics, diagnostic_summary
from .grade import MAX_BYTES, score
from .observations import ADAPTER_VERSION, checked_calls, trial_protocol
from .scenes import CSL_PROFILES
from .stats import confidence_intervals


def grouped(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    return groups


def joint(rows, group_by, members, expected):
    groups = grouped(rows, *group_by)
    correct = 0
    for group in groups.values():
        keys = {tuple(r[k] for k in members) for r in group}
        if len(keys) != len(group) or keys != expected:
            raise ValueError("Index has incomplete or repeated group members")
        correct += all(r["exact"] for r in group)
    return {"n": len(groups), "accuracy": correct / len(groups)}


def summary(rows, triads, *, views=False):
    transcript = [r for r in rows if r["mode"] in ("write", "lip")]
    counts = sum(r["expected"] + r["predicted"] for r in rows)
    result = {
        "n": len(rows),
        "valid": sum(r["valid"] for r in rows),
        "accuracy": mean(r["exact"] for r in rows),
        "target_accuracy": mean(r["target_hit"] for r in rows),
        "fact_f1": 2 * sum(r["matches"] for r in rows) / counts,
        "pair": joint(rows, ("pair", "take", "mode"), ("side",), {("A",), ("B",)}),
        "three_way": joint(rows, ("pair", "take", "side"), ("mode",), {(m,) for m in MODES})
        if triads
        else None,
        "cer": (
            sum(r["edits"] for r in transcript) / sum(r["characters"] for r in transcript)
            if transcript
            else None
        ),
        "text_accuracy": mean(r["text_exact"] for r in transcript) if transcript else None,
    }
    if views:
        result["two_view"] = joint(
            rows, ("pair", "side", "signer"), ("view",), {("front",), ("left",)}
        )
    return result


def aggregate(rows):
    if (
        not rows
        or len(
            {(r["source"], r["split"], r["coverage"], r.get("profile", "standard")) for r in rows}
        )
        != 1
    ):
        raise ValueError("One source and split per report")
    triads = rows[0]["coverage"] == "all"
    views = rows[0].get("profile") in CSL_PROFILES
    result = {
        "source": rows[0]["source"],
        "split": rows[0]["split"],
        "coverage": rows[0]["coverage"],
        "profile": rows[0].get("profile", "standard"),
        "overall": summary(rows, triads, views=views),
        "by_mode": {
            mode: summary(group, False, views=views)
            for (mode,), group in grouped(rows, "mode").items()
        },
        "by_dimension": {
            dim: summary(group, triads, views=views)
            for (dim,), group in grouped(rows, "dimension").items()
        },
        "by_role": {
            f"{mode}-{take}": summary(group, False)
            for (mode, take), group in grouped(rows, "mode", "take").items()
        },
    }
    if views:
        result["by_view"] = {
            view: summary(group, False) for (view,), group in grouped(rows, "view").items()
        }
        result["by_signer"] = {
            person: summary(group, False, views=True)
            for (person,), group in grouped(rows, "signer").items()
        }
    return result


def sanity(rows):
    """Counterfactual: always choose the A message, including on B videos."""
    known = {r["pair"]: {k: r[k] for k in ("text", "facts")} for r in rows if r["side"] == "A"}
    graded = [dict(r, **score(r, json.dumps(known[r["pair"]]).encode())) for r in rows]
    return summary(
        graded,
        rows[0].get("coverage", "all") == "all",
        views=rows[0].get("profile") in CSL_PROFILES,
    )


def digest_of(data):
    raw = json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def task_digest(directory):
    from harbor.publisher.packager import Packager

    content_hash, _ = Packager.compute_content_hash(directory)
    return f"sha256:{content_hash}"


PHASES = ("environment_setup", "agent_setup", "agent_execution", "verifier")


def track_for(agent, model):
    if agent in ("oracle", "nop", "m2m-board-left-control") or re.search(
        r"(^|[/_.:-])(mock|dummy|fake)([/_.:-]|$)", model or "", re.IGNORECASE
    ):
        return "control"
    if agent == "m2m-ridge":
        return "supervised"
    return "native" if agent == "m2m-native" else "agent"


def duration(item):
    if not item.get("started_at") or not item.get("finished_at"):
        return None
    start, end = (datetime.fromisoformat(item[k]) for k in ("started_at", "finished_at"))
    return (end - start).total_seconds()


def public_metadata(metadata):
    """Allowlist inference observations. Never copy credentials, logs or arbitrary kwargs."""
    metadata = metadata if isinstance(metadata, dict) else {}
    result = {}
    if "calls" in metadata:
        result["calls"] = checked_calls(metadata["calls"])
    if metadata.get("stylus_tool") in ("trace.py", "kinematics.py"):
        result["stylus_tool"] = metadata["stylus_tool"]
    for key in ("video_requests", "image_requests"):
        if type(metadata.get(key)) is int and metadata[key] >= 0:
            result[key] = metadata[key]
    for key in ("prompt_sha256", "media_sha256"):
        if isinstance(metadata.get(key), str) and re.fullmatch("[0-9a-f]{64}", metadata[key]):
            result[key] = metadata[key]
    for key, fields in (
        ("trace", ("frames", "contact_frames", "strokes")),
        ("board", ("frames", "tiles", "columns")),
        ("react", ("turns", "exec_calls", "schema_retries")),
        ("classifier", ("frames", "training_clips", "classes", "features", "bins", "margin")),
        (
            "inference",
            (
                "revision",
                "runtime",
                "visual_tokens",
                "sampled_frames",
                "max_tokens",
                "requested_fps",
                "max_frames",
            ),
        ),
    ):
        values = metadata.get(key)
        if key in ("board", "classifier", "react") and not isinstance(values, dict):
            continue
        result[key] = {}
        if not isinstance(values, dict):
            continue
        for field in fields:
            value = values.get(field)
            if field in ("runtime", "revision"):
                if isinstance(value, str) and 0 < len(value) <= 200:
                    result[key][field] = value
            elif (
                field == "margin"
                and type(value) in (float, int)
                and math.isfinite(value)
                and value >= 0
                or type(value) is int
                and value >= 0
            ):
                result[key][field] = value
    return result


def read_trial(file, trial, row, digest):
    """Reconcile the verifier and the submitted artifact without reinterpreting model output."""
    name = row["name"]
    lock = json.loads((file.parent / "lock.json").read_text())
    if lock["task"]["digest"] != digest:
        raise ValueError(f"Task changed since evaluation: {name}")
    agent = trial["agent_info"]
    model = agent.get("model_info") or {}
    usage = trial.get("agent_result") or {}
    phases = {}
    for key in PHASES:
        phase = trial.get(key) or {}
        if phase.get("started_at"):
            phases[key] = {
                "started_at": phase["started_at"],
                "finished_at": phase.get("finished_at"),
                "seconds": duration(phase),
            }
    result = {
        "name": name,
        "digest": digest,
        "agent": agent["name"],
        "version": agent["version"],
        "provider": model.get("provider"),
        "model": model.get("name"),
        "started_at": trial.get("started_at"),
        "finished_at": trial.get("finished_at"),
        "seconds": duration(trial),
        "phases": phases,
        "input_tokens": usage.get("n_input_tokens"),
        "output_tokens": usage.get("n_output_tokens"),
        "cost_usd": usage.get("cost_usd"),
        "metadata": public_metadata(usage.get("metadata")),
        "verifier_mode": trial.get("verifier_environment_mode"),
    }
    if trial.get("exception_info") or not trial.get("reward_valid"):
        result["error"] = (trial.get("exception_info") or {}).get("exception_type", "No reward")
        return result
    metrics = json.loads((file.parent / "verifier/metrics.json").read_text())
    reward = trial["verifier_result"]["rewards"]["reward"]
    if reward != metrics["exact"]:
        raise ValueError(f"Reward and metrics disagree for {name}")
    reward_file = file.parent / "verifier/reward.txt"
    if reward_file.is_file() and float(reward_file.read_text()) != reward:
        raise ValueError(f"Reward file and trial disagree for {name}")
    answer = file.parent / "artifacts/app/output/answer.json"
    if (
        answer.is_file()
        and not answer.is_symlink()
        and answer.resolve().is_relative_to(file.parent.resolve())
    ):
        with answer.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if metrics != score(row, raw):
            raise ValueError(f"Artifact and metrics disagree for {name}")
        result["answer"] = raw.decode("utf-8", errors="replace")
        result["truncated"] = len(raw) > MAX_BYTES
    result["metrics"] = metrics
    return result


def completed_trials(suite, job, cases, digests=None):
    trials = {}
    for file in sorted(job.glob("*/result.json")):
        if file.is_symlink() or file.parent.is_symlink():
            continue
        trial = json.loads(file.read_text())
        name = trial["task_name"].split("/")[-1]
        if name not in cases or name in trials:
            raise ValueError(f"Unrecognized or duplicate trial: {name}. Use one job with -k 1.")
        trials[name] = file, trial
    return [
        read_trial(
            file, trial, cases[name], digests[name] if digests else task_digest(suite / name)
        )
        for name, (file, trial) in trials.items()
    ]


def summarize_run(rows, trials, cohort):
    cases = {r["name"]: r for r in rows}
    names = {t["name"] for t in trials}
    if len(names) != len(trials) or names - cases.keys():
        raise ValueError("Unrecognized or duplicate trial")
    agents = {(t["agent"], t["version"], t["provider"], t["model"]) for t in trials}
    if len(agents) != 1:
        raise ValueError("Expected one agent and model version, and at least one completed trial")
    agent, version, provider, model = agents.pop()
    revisions = {
        (meta.get("revision"), meta.get("runtime"))
        for t in trials
        if "error" not in t
        for meta in [t["metadata"].get("inference", {})]
    }
    if len(revisions) > 1:
        raise ValueError("Mixed model revisions or inference runtimes in the same job")
    revision, runtime = next(iter(revisions), (None, None))
    sampling_policies = {
        (meta.get("requested_fps"), meta.get("max_frames"))
        for t in trials
        if "error" not in t
        for meta in [t["metadata"].get("inference", {})]
    }
    if len(sampling_policies) > 1:
        raise ValueError("Mixed video sampling policies in the same job")
    fps, limit = next(iter(sampling_policies), (None, None))
    sampling = {}
    if fps is not None or limit is not None:
        if not all(type(value) is int and value > 0 for value in (fps, limit)):
            raise ValueError("Expected positive sampling frequency and frame limit")
        sampling = {"sampling": {"requested_fps": fps, "max_frames": limit}}
    protocols = set()
    for trial in trials:
        if "error" in trial:
            continue
        meta = trial["metadata"]
        if limit is not None:
            frames = meta.get("inference", {}).get("sampled_frames")
            if (frames is not None or version == ADAPTER_VERSION) and (
                type(frames) is not int or not 1 <= frames <= limit
            ):
                raise ValueError("Missing or out-of-budget sampled frame count")
        protocols.add(trial_protocol(trial))
    if len(protocols) > 1:
        raise ValueError("Mixed transports, schema settings or missing call logs")
    metrics, errors, times, costs = {}, {}, [], []
    for trial in trials:
        name = trial["name"]
        elapsed = trial["phases"].get("agent_execution", {}).get("seconds")
        if elapsed is not None:
            if not math.isfinite(elapsed) or elapsed < 0:
                raise ValueError(f"Invalid duration for {name}")
            times.append(elapsed)
        cost = trial["cost_usd"]
        if cost is not None:
            if not math.isfinite(cost) or cost < 0:
                raise ValueError(f"Invalid cost for {name}")
            costs.append(cost)
        if "error" in trial:
            errors[name] = trial["error"]
        else:
            metrics[name] = trial["metrics"]
    graded = [dict(r, **(metrics.get(r["name"]) or score(r, b""))) for r in rows]
    summary_stats = aggregate(graded)
    triads = summary_stats["coverage"] == "all"
    views = summary_stats["profile"] in CSL_PROFILES
    return {
        "cohort": cohort,
        "track": track_for(agent, model),
        "revision": revision,
        "runtime": runtime,
        **sampling,
        "agent": agent,
        "version": version,
        "provider": provider,
        "model": model,
        "complete": len(metrics) == len(rows),
        "missing": sorted(cases.keys() - names),
        "errors": errors,
        "verified_artifacts": sum("answer" in t for t in trials),
        "agent_seconds_mean": mean(times) if times else None,
        "timed_trials": len(times),
        "cost_usd_observed": sum(costs) if costs else None,
        "priced_trials": len(costs),
        "diagnostics": {
            **diagnostic_summary(cases, trials),
            "contrasts": contrast_diagnostics(cases, trials)[0],
            "confidence_intervals": confidence_intervals(graded, triads, views=views),
        },
        **summary_stats,
    }


def report(suite, job):
    rows = read_index(suite)
    cases = {r["name"]: r for r in rows}
    digests = {name: task_digest(suite / name) for name in cases}
    return summarize_run(
        rows, completed_trials(suite, job, cases, digests), digest_of([cases, digests])
    )
