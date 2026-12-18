"""Check the complete public release for overlap, reuse and source accounting."""

import hashlib
import re
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from .scenes import BY_FAMILY, DATA, assets, expected_timing, public_suite, references

FAMILIES = ("tasks", "tasks-controlled", *BY_FAMILY)


def actor(asset):
    """Use corpus identifiers, never infer a signer's identity from appearance."""
    parts = Path(asset["path"]).parts
    dataset = asset["dataset"]
    if dataset in {"mandarin", "grid"}:
        return dataset, parts[2]
    if dataset == "gestures":
        return dataset, parts[-2]
    if dataset in {"csl", "csl_sparse"}:
        return "csl", asset["signer"]
    return None


def duration_control(dev, test):
    """Expected exact accuracy of a duration-only lookup on a shared vocabulary.

    Use the whole label (including action for gestures). Each distinct nearest
    label gets equal probability, even when both views of one sign are tied.
    """

    def examples(rows):
        return [
            (
                Fraction(row["frames"]) / Fraction(str(row["fps"])),
                tuple(sorted(row["facts"].items())),
            )
            for row in rows
        ]

    train, held_out = examples(dev), examples(test)
    vocabulary = {label for _, label in train}
    if not vocabulary or vocabulary != {label for _, label in held_out}:
        raise ValueError("Duration control requires the same nonempty vocabulary in both splits")
    hits = Fraction(0)
    ties = 0
    for seconds, truth in held_out:
        nearest = min(abs(t - seconds) for t, _ in train)
        labels = {label for t, label in train if abs(t - seconds) == nearest}
        ties += int(len(labels) > 1)
        hits += Fraction(int(truth in labels), len(labels))
    return {
        "dev": len(train),
        "test": len(held_out),
        "classes": len(vocabulary),
        "tied_labels": ties,
        "uniform_accuracy": 1 / len(vocabulary),
        "nearest_duration_accuracy": float(hits / len(held_out)),
    }


def duration_controls(suites):
    """Skip partial local installations and non-public or uncertified catalogs."""
    from .supervised import FAMILIES as SHARED_VOCABULARY

    available = {
        (s.family, s.info["split"]): s
        for s in suites
        if SHARED_VOCABULARY.get(s.family) == s.info["profile"] and s.clips and public_suite(s)
    }

    def rows(suite):
        return (suite.public_row(name) for name in suite.cases)

    checks = {}
    for family in SHARED_VOCABULARY:
        dev, test = available.get((family, "dev")), available.get((family, "test"))
        if dev and test:
            checks[family] = duration_control(rows(dev), rows(test))
    return checks


def inventory(library):
    sources = assets()
    used, actors = {}, {}
    raw_hashes, singles = set(), set()
    by_mode, by_stimulus = Counter(), Counter()
    per_dataset = defaultdict(Counter)
    catalog = {}
    declared = {(f, split) for f in FAMILIES for split in ("dev", "test")}
    for key, source in sources.items():
        digest = source["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or digest in raw_hashes:
            raise ValueError(f"Duplicate or invalid original: {key}")
        raw_hashes.add(digest)
    for suite in library.suites.values():
        info = suite.info
        if not public_suite(suite):
            raise ValueError(f"Unpublished suite: {suite.family}")
        split = info["split"]
        if (suite.family, split) not in declared:
            raise ValueError("Unknown or duplicate public split")
        declared.remove((suite.family, split))
        if set(suite.cases) != set(suite.clips):
            raise ValueError(f"Missing or stale audit for {suite.family}/{split}")
        audit = info["audit"]
        if audit["pairs"] != info["pairs"] or info["pairs"] * 2 != info["n"]:
            raise ValueError("Pair counts disagree")
        recordings = set()
        participants = set()
        media = Counter()
        for name, row in suite.cases.items():
            stimulus = row.get("stimulus", "synthetic")
            media[stimulus] += 1
            by_mode[row["mode"]] += 1
            if stimulus == "synthetic":
                if not suite.has_trace(name) or suite.clips[name]["contact_errors"]:
                    raise ValueError(f"Unverified stroke geometry: {name}")
                continue
            clip = suite.clips[name]
            if (clip["frames"], clip["fps"]) != expected_timing(sources[k] for k in row["clips"]):
                raise ValueError(f"Unexpected decoded timing: {name}")
            citations = references(row)
            if not citations or any(
                not ref.get(k)
                for ref in citations
                for k in ("title", "credit", "link", "license", "terms", "change")
            ):
                raise ValueError(f"Incomplete attribution: {name}")
            for key in row["clips"]:
                if used.setdefault(key, split) != split:
                    raise ValueError(f"Source used in both splits: {key}")
                if stimulus in ("recording", "frames"):
                    if key in singles:
                        raise ValueError(f"Reused single recording: {key}")
                    singles.add(key)
                recordings.add(key)
                person = actor(sources[key])
                if person:
                    participants.add(person)
                    if actors.setdefault(person, split) != split:
                        raise ValueError(f"Participant shared between dev and test in {person[0]}")
        by_stimulus.update(media)
        catalog.setdefault(suite.family, {})[split] = {
            "cohort": suite.id,
            "tasks": info["n"],
            "ab_pairs": audit["pairs"],
            "frames": audit["frames"],
            "stimuli": dict(sorted(media.items())),
            "distinct_sources": len(recordings),
            "participants_with_ids": len(participants),
        }
    if declared or singles != sources.keys() or used.keys() != sources.keys():
        raise ValueError("Missing releases or unaccounted sources")
    for key, split in used.items():
        per_dataset[sources[key]["dataset"]][split] += 1
    return {
        "tasks": sum(by_mode.values()),
        "by_mode": dict(sorted(by_mode.items())),
        "by_stimulus": dict(sorted(by_stimulus.items())),
        "distinct_originals": len(used),
        "originals_by_split": {k: dict(sorted(v.items())) for k, v in sorted(per_dataset.items())},
        "participant_split_checked": sorted({k for k, _ in actors}),
        "participant_split_unverified": sorted(
            {s["dataset"] for s in sources.values() if not actor(s)}
        ),
        "recipes": {
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(DATA.iterdir())
            if f.suffix in {".json", ".jsonl"}
        },
        "duration_controls": duration_controls(library.suites.values()),
        "catalog": dict(sorted(catalog.items())),
    }
