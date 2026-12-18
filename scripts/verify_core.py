"""Verify every unranked diagnostic without a model, model weights, or a network."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import analyze_core, choice
from experiments.core_tables import MODELS, ROOT_DATA, SPLITS, render
from experiments.planning import sensitivity
from experiments.reuse import audit
from m2m.evidence import file_pair, read_data
from reports.reproduce_assessment import input_hashes

EXPECTED = {
    "dev": {"qwen": 192, "intern": 72, "smol": 72, "choice": 192},
    "test": {"qwen": 576, "intern": 216, "smol": 216, "choice": 576},
}


def same(expected, actual, path):
    def canonical(obj):
        return json.dumps(
            json.loads(json.dumps(obj, allow_nan=False)), sort_keys=True, allow_nan=False
        )

    if canonical(expected) != canonical(actual):
        raise ValueError(f"Stale or altered diagnostic data in {path}")


def verify_batch(split, model):
    summary, raw = file_pair(split, model)
    if raw.is_symlink() or raw.resolve().parent != ROOT_DATA.resolve():
        raise ValueError("Expected a local diagnostic file")
    data = (
        choice.evaluate(split, raw)
        if model == "choice"
        else analyze_core.evaluate(split, raw, model)
    )
    same(data, read_data(summary), summary)
    if data["requests"] != EXPECTED[split][model]:
        raise ValueError(f"Missing observations for {split}/{model}")
    return data


def verify_assessment_inputs():
    # CI separately replays the full assessment. Never package stale provenance.
    saved = json.loads((ROOT / "reports/assessment-data.json").read_text())
    if saved.get("inputs_sha256") != input_hashes():
        raise ValueError(
            "Regenerate reports/assessment-data.json with reports/reproduce_assessment.py"
        )


def verify():
    verify_assessment_inputs()
    data = {}
    for split in SPLITS:
        data[split] = {}
        for model in (*MODELS, "choice"):
            entry = verify_batch(split, model)
            data[split][model] = entry
            print(f"{split:>4} · {model:<6}  {entry['requests']:>3} calls verified", flush=True)
    same(sensitivity(), read_data(ROOT_DATA / "planning.json"), "planning.json")
    same(audit(), read_data(ROOT_DATA / "reuse.json"), "reuse.json")
    if (ROOT_DATA / "tables.md").read_text() != render(data):
        raise ValueError(
            "Regenerate reports/core/tables.md using python -m experiments.core_tables"
        )
    total = sum(d["requests"] for batch in data.values() for d in batch.values())
    print(f"Verified {total} diagnostic calls, all tables, source reuse and sensitivity")


if __name__ == "__main__":
    verify()
