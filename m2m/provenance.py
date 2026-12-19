"""Keep pre-translation receipts distinct from new English runs."""

import hashlib
import json
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@cache
def records(name):
    return json.loads((ROOT / "reports" / name).read_text(encoding="utf-8"))


def archived_prompt(name, agent):
    """Recover the exact prompt for auditing an existing call, never for new inference."""
    row = records("task-versions.json")[name]
    digest = row["prompts"][agent.removeprefix("m2m-")]
    text = records("prompt-evidence.json")[digest]
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("Damaged prompt evidence")
    return text


def original_digests(digests):
    """Only pair a complete set of unchanged English packages with its recorded versions."""
    versions = records("task-versions.json")
    if all(versions.get(k, {}).get("english") == v for k, v in digests.items()):
        return {k: versions[k]["original"] for k in digests}
    return None


def receipt_digest(path):
    """Identify a historical input by its verified English counterpart.

    The returned identifier belongs to the original release. Use a direct file
    hash when recording a new experiment.
    """
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    relative = path.resolve().relative_to(ROOT).as_posix()
    pair = records("translation.json")["files"].get(relative)
    if pair is None:
        return actual
    if actual != pair["english"]:
        raise ValueError(f"Changed translation of {relative}")
    return pair["original"]
