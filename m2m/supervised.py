"""Host policy for a distinct track trained exclusively on public dev data."""

import json
from functools import lru_cache
from pathlib import Path

from .motion import LEVELS, VERSION, sha
from .scenes import DATA

FAMILIES = {
    "tasks-csl": "csl-v1",
    "tasks-csl-sparse": "csl-sparse-v1",
    "tasks-gesture": "gesture-v1",
    "tasks-syllables": "syllables-v1",
}
STORE = DATA.parent / "classifiers"
ALGORITHM = Path(__file__).with_name("motion.py")
AGENT = "m2m-ridge"


def model_id(family, variant):
    if family not in FAMILIES or variant not in LEVELS:
        raise ValueError("Unknown supervised task family or representation")
    return f"ridge-{family.removeprefix('tasks-')}-{variant}"


MODELS = {model_id(f, v): (f, v) for f in FAMILIES for v in LEVELS}


@lru_cache(maxsize=12)
def _profile(name, stamp):
    path = STORE / (name + ".json")
    spec = json.loads(path.read_bytes())
    return {
        "revision": sha(path),
        "version": spec["version"],
        "algorithm": spec["algorithm_sha256"],
        "cohort": spec["development_cohort"],
        "variant": spec["variant"],
        "training_clips": spec["training_clips"],
        "classes": len(spec["classes"]),
        "features": len(spec["weights"][0]),
    }


def certified(name, suite, trials):
    """Require the frozen training cohort, exact estimator, and every input digest."""
    if name not in MODELS:
        return False
    family, variant = MODELS[name]
    if suite.info["profile"] != FAMILIES[family] or suite.info["split"] != "test":
        return False
    try:
        weights = STORE / (name + ".json")
        d = _profile(name, weights.stat().st_mtime_ns)
        current = json.loads((DATA / "published.json").read_text())[FAMILIES[family]]
        if (
            d["cohort"] != current["dev"]
            or suite.id != current["test"]
            or d["algorithm"] != sha(ALGORITHM)
            or d["version"] != VERSION
            or d["variant"] != variant
        ):
            return False
        for trial in trials:
            if "error" in trial:
                continue
            meta = trial["metadata"]
            info = meta["classifier"]
            key = trial["name"]
            if (
                meta["inference"]["revision"] != d["revision"]
                or meta["inference"]["runtime"] != "motion-ridge-" + VERSION
                or meta["media_sha256"] != suite.cases[key]["sha256"]
                or info["frames"] != suite.clips[key]["frames"]
                or info["bins"] != LEVELS[variant][-1]
                or not all(info[k] == d[k] for k in ("features", "training_clips", "classes"))
            ):
                return False
    except (KeyError, OSError, ValueError, TypeError, IndexError):
        return False
    return True
