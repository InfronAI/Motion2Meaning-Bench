"""Optional public word-transfer experiment. No extra Harbor tasks or ranked runs."""

from functools import lru_cache

from .catalog import ROOT
from .scenes import public_suite


def available(library):
    """Do not mix data from the lab into a private collection or a single split."""
    if library.snapshots is None or library.collection is not None:
        return False
    splits = {
        s.info["split"]
        for s in library.suites.values()
        if s.info["profile"] == "words-v1" and public_suite(s)
    }
    return splits == {"dev", "test"} and all(p.is_file() for p in _files())


def _files():
    from experiments import adaptation, conditions, replication, transfer, transfer_data

    return (
        transfer.REPORT,
        transfer.RAW,
        replication.REPORT,
        replication.RAW,
        conditions.REPORT,
        conditions.RAW,
        adaptation.REPORT,
        adaptation.RAW,
        ROOT / "reports/ink.json",
        transfer_data.FOLDER / "index.jsonl",
        transfer_data.REPLICA / "index.jsonl",
        transfer_data.ALTERED / "index.jsonl",
        transfer_data.ADDITIONAL / "index.jsonl",
        ROOT / "reports/lip-selection.json",
    )


def _summary(section):
    return {
        "test": section["test"],
        "results": {
            scope: {
                name: {
                    "by_mode": method["by_mode"],
                    "by_actor": method["by_actor"],
                    **{
                        metric: {
                            "exact": method[metric]["exact"],
                            "n": method[metric]["n"],
                            "range": [
                                op(r[metric] for r in method["combinations"]) for op in (min, max)
                            ],
                        }
                        for metric in ("three", "six")
                    },
                }
                for name, method in methods.items()
            }
            for scope, methods in section["results"].items()
        },
    }


@lru_cache(maxsize=1)
def _load(stamp):
    from experiments import adaptation, conditions, replication, transfer, transfer_data

    initial = transfer.verify()
    extra = replication.verify()
    altered = conditions.verify()
    treatments = adaptation.verify()
    extra["balanced"]["results"]["full"].update(treatments["original"])
    altered["results"]["full"].update(treatments["changed"])
    altered["changes"]["full"].update(treatments["changes"])
    paired = {r["sha256"]: r for pair in adaptation.trials() for r in pair}
    clips = []
    files = {}
    folders = {
        "test": transfer_data.FOLDER,
        "replication": transfer_data.REPLICA,
        "conditions": transfer_data.ALTERED,
    }
    for r in [
        *transfer.trials(transfer_data.read(), transfer.RAW),
        *replication.trials(),
        *(r for r in paired.values() if r["split"] == "conditions"),
    ]:
        # The single unpaired word for this actor contributes only to the
        # all-recordings count. It is not part of either paired cohort.
        if r["actor"] == "Fwml" and r["pair"] == "w03":
            continue
        r = paired.get(r["sha256"], r)
        key = "transfer-" + r["sha256"][:16]
        if key in files:
            raise ValueError("Duplicate transfer key")
        path = transfer_data.video(r, folders[r["split"]])
        files[key] = (path, r["sha256"], r["mode"] == "write")
        clips.append(
            dict(
                {
                    k: r[k]
                    for k in (
                        "text",
                        "mode",
                        "actor",
                        "side",
                        "pair",
                        "split",
                        "frames",
                        "answers",
                        "sha256",
                    )
                },
                name=key,
                original=r.get("original_sha256"),
                source="synthetic" if r["mode"] == "write" else "public",
                fps=2.5 if r["mode"] == "sign" else 30,
            )
        )
    return {
        "clips": clips,
        "groups": {
            "initial": _summary(initial),
            "balanced": _summary(extra["balanced"]),
            "sensitivity": _summary(extra["sensitivity"]),
            "conditions": _summary(altered),
        },
        "changes": {
            scope: {
                name: {
                    "by_mode": change["by_mode"],
                    "joint": {
                        key: {metric: v[metric]["exact"] for metric in ("three", "six")}
                        for key, v in change["joint"].items()
                    },
                }
                for name, change in methods.items()
            }
            for scope, methods in altered["changes"].items()
        },
    }, files


def load(library):
    if not available(library):
        raise KeyError("transfer study not available")
    return _load(tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in _files()))


def media(library, key):
    from experiments.transfer_data import digest

    _, files = load(library)
    path, sha, has_trace = files[key]
    if path.is_symlink() or path.resolve() != path or digest(path) != sha:
        raise ValueError("Changed transfer video")
    return path, sha, has_trace
