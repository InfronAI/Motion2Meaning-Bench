"""Read-only, explicitly unranked local probes. Never merge into Harbor results."""

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from .catalog import ROOT
from .grade import _unique
from .scenes import public_suite

DIRECTORY = ROOT / "reports/core"
PROFILES = {"words-v1": "words", "digits-v1": "digits"}


def file_pair(split, model):
    if split not in ("dev", "test") or model not in ("qwen", "smol", "intern", "choice"):
        raise ValueError("Unknown diagnostic file")
    base = split if model == "qwen" else f"{model}-{split}"
    return DIRECTORY / (base + ".json"), DIRECTORY / (base + ".jsonl")


def available(library):
    if library.snapshots is None:
        return []
    return [
        suite.id
        for suite in library.suites.values()
        if suite.info["profile"] in PROFILES
        and public_suite(suite)
        and all(p.is_file() for p in file_pair(suite.info["split"], "qwen"))
    ]


def read_data(path: Path, lines=False):
    if path.is_symlink() or path.resolve().parent != DIRECTORY.resolve():
        raise ValueError("Expected a local diagnostic file")
    blob = path.read_bytes()
    if lines:
        return hashlib.sha256(blob).hexdigest(), [
            json.loads(line, object_pairs_hook=_unique) for line in blob.splitlines()
        ]
    return json.loads(blob, object_pairs_hook=_unique)


def choice_panel(suite, family, split, digests):
    """Score both candidate orders. Never expose other suites' answers or prompts."""
    from experiments.choice import CONDITIONS, MODEL, check_call, per_clip, summarize

    summary, raw = file_pair(split, "choice")
    if not summary.exists() and not raw.exists():
        return None
    data = read_data(summary)
    digest, records = read_data(raw, lines=True)
    if data["split"] != split or data["model"] != MODEL or data["raw_sha256"] != digest:
        raise ValueError("Unexpected choice archive")
    bank = defaultdict(set)
    for case in suite.cases.values():
        bank[case["pair"]].add(case["text"])
    calls = defaultdict(list)
    for r in records:
        if r["family"] != family:
            continue
        name, condition = r["name"], r["condition"]
        if (
            name not in suite.cases
            or condition not in CONDITIONS
            or set(r["choices"]) != bank[suite.cases[name]["pair"]]
            or r["media_sha256"] != digests.get((name, condition + "-json"))
        ):
            raise ValueError("Unexpected candidates or mismatched image")
        check_call(r)
        calls[condition, name].append(r)
    output = {}
    for c in CONDITIONS:
        groups = defaultdict(dict)
        trials = {}
        for name, case in suite.cases.items():
            if c == "shuffle" and case["mode"] == "write":
                continue
            ordered = calls[c, name]
            metrics = per_clip(case["text"], ordered)
            groups[case["mode"], case["pair"]][case["side"]] = metrics
            trials[name] = dict(
                metrics, calls=[{k: r[k] for k in ("choices", "raw", "logits")} for r in ordered]
            )
        result = summarize(groups)
        if result != data[family][c]["by_mode"]:
            raise ValueError("Stale two-option summary")
        output[c] = {"by_mode": result, "trials": trials}
    return output


def panel(library, key):
    """Limit data to the requested published suite and check all displayed counts."""
    from experiments.analyze_core import grade, summarize
    from experiments.core_probe import CONDITIONS, tile_order
    from experiments.panel import CONDITIONS as COMMON

    from .storyboard import COLUMNS, GUTTER, TILE

    if key not in available(library):
        raise KeyError(key)
    suite = library.suites[key]
    family = PROFILES[suite.info["profile"]]
    split = suite.info["split"]
    inputs = {}
    digests = {}
    output = {}
    for model in ("qwen", "smol", "intern"):
        summary, raw = file_pair(split, model)
        if model != "qwen" and not summary.exists() and not raw.exists():
            continue
        saved = read_data(summary)
        digest, records = read_data(raw, lines=True)
        if saved["model"] != model or saved["split"] != split or digest != saved["raw_sha256"]:
            raise ValueError("Unexpected diagnostic archive")
        grouped = {}
        for r in records:
            if r["family"] != family:
                continue
            c, name = r["condition"], r["name"]
            if digests.setdefault((name, c), r["media_sha256"]) != r["media_sha256"]:
                raise ValueError("Inconsistent diagnostic input")
            if c == "board-json":
                inputs[name] = r["media_sha256"]
            trials = grouped.setdefault(c, {})
            if name in trials or name not in suite.cases:
                raise ValueError("Unexpected diagnostic trial")
            row = grade(suite.cases[name], c, r["raw"])
            trials[name] = (r, row)
        if set(grouped) != set(CONDITIONS if model == "qwen" else COMMON):
            raise ValueError("Missing diagnostic condition")
        for condition, trials in grouped.items():
            filtered = condition in ("middle-json", "shuffle-json")
            names = {n for n, t in suite.cases.items() if not filtered or t["mode"] != "write"}
            if trials.keys() != names:
                raise ValueError("Incomplete diagnostic condition")
            stats = summarize([row for _, row in trials.values()])
            if any(
                json.loads(json.dumps(value)) != saved[family][condition][k]
                for k, value in stats.items()
            ):
                raise ValueError("Stale diagnostic summary")
            output.setdefault(model, {})[condition] = {
                "crossed": stats.get("crossed"),
                "by_mode": stats["by_mode"],
                "trials": {
                    n: {
                        "raw": r["raw"],
                        "valid": row["valid"],
                        "exact": row["exact"],
                        "visual_tokens": r["inference"]["visual_tokens"],
                    }
                    for n, (r, row) in trials.items()
                },
            }
    # Load only the frozen strict baselines, never a similarly named local job.
    from .dashboard import Library

    frozen = Library([suite.folder], jobs=None)
    for strategy in ("board", "native"):
        run = frozen.run_detail(f"qwen3vl-{family}-{strategy}-{split}")
        if not run["eligible"] or run["suite"] != key:
            raise ValueError("Wrong reference suite")
        trials = {}
        for trial in run["trials"]:
            name = trial["name"]
            if strategy == "board" and (
                not trial.get("verified_image") or trial["metadata"]["media_sha256"] != inputs[name]
            ):
                raise ValueError("Diagnostic input differs from published image")
            trials[name] = {
                "raw": trial["answer"],
                "exact": trial["metrics"]["exact"],
                "valid": trial["metrics"]["valid"],
                "visual_tokens": trial["metadata"]["inference"]["visual_tokens"],
            }
        output["qwen"][strategy] = {
            "crossed": run["crossed"],
            "by_mode": run["crossed"]["by_mode"],
            "trials": trials,
        }
    return {
        "models": output,
        "inputs": inputs,
        "choice": choice_panel(suite, family, split, digests),
        "layout": {
            "columns": COLUMNS,
            "tile": list(TILE),
            "gutter": GUTTER,
            "middle": tile_order("middle-json"),
            "shuffle": tile_order("shuffle-json"),
        },
    }
