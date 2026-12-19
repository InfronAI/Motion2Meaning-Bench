"""Private message catalog and recording schedule. These files stay outside containers."""

from .grade import KEYS
import csv
import hashlib
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from .grade import canonical, characters
from .scenes import SCENES, verify_catalog

ROOT = Path(__file__).resolve().parent.parent
PAIRS = ROOT / "data/pairs.jsonl"
MODES = ("lip", "write", "sign")
MATCHED_PROFILES = ("matched-v1", "kinematic-matched-v1")
KINEMATIC_PROFILES = ("kinematic-v1", "kinematic-matched-v1")
TARGETS = {
    "quantity": KEYS["quantity"],
    "time": KEYS["time"],
    "direction": KEYS["direction"],
    "negation": KEYS["negated"],
    "correction": KEYS["time"],
    "location": KEYS["place"],
}
CHECKS = ("consent", "visual_ok", "meaning_ok")


def dump(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False, separators=(",", ":")), file=stream)


def load(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def messages(source=PAIRS):
    result, used, texts = [], set(), set()
    for pair in load(source):
        pid = pair["id"]
        if not re.fullmatch("[a-z0-9-]{1,32}", pid) or pid in used:
            raise ValueError(f"Invalid or duplicate pair id: {pid}")
        used.add(pid)
        dim, split, takes = pair["dimension"], pair["split"], pair.get("takes", 2)
        if (
            dim not in TARGETS
            or split not in ("dev", "test")
            or type(takes) is not int
            or takes < 1
        ):
            raise ValueError(f"{pid}: invalid dimension, split or takes")
        target = TARGETS[dim]
        common = pair["facts"]
        if (
            KEYS["event"] not in common
            or target in common
            or pair["template"].count("{}") != 1
            or len(pair["variants"]) != 2
            or (KEYS["previous_time"] in common) != (dim == "correction")
        ):
            raise ValueError(f"{pid}: malformed contrast")
        variants = []
        for side, (surface, value) in zip("AB", pair["variants"]):
            text = pair["template"].format(surface)
            facts = {**common, target: value}
            normalized = canonical(facts)
            if not characters(text) or characters(text) in texts:
                raise ValueError(f"{pid}: empty or repeated message")
            texts.add(characters(text))
            if dim == "correction" and normalized[KEYS["time"]] == normalized[KEYS["previous_time"]]:
                raise ValueError(f"{pid}: time did not change")
            variants.append(normalized)
            result.append(
                {
                    "pair": pid,
                    "side": side,
                    "split": split,
                    "dimension": dim,
                    "target": target,
                    "takes": takes,
                    "text": text,
                    "facts": facts,
                }
            )
        a, b = variants
        if {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} != {target}:
            raise ValueError(f"{pid}: change exactly one normalized fact")
    if not result:
        raise ValueError("Empty catalog")
    return result


def schedule(items, only_mode=None):
    rows = []
    for msg in items:
        for take in range(1, msg["takes"] + 1):
            for mode in MODES:
                if only_mode and only_mode != mode:
                    continue
                # Cue IDs belong only to production. Task IDs are based on the finished video.
                actor = f"{mode}-{msg['split']}-{take:02}"
                cue = f"{actor}/{msg['pair']}/{msg['side']}/{msg['text']}"
                clip = hashlib.sha256(cue.encode()).hexdigest()[:16]
                rows.append(dict(clip=clip, mode=mode, take=take, actor=actor, **msg))
    return rows


def plan(items, out, only_mode=None):
    rows = schedule(items, only_mode)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "review.csv").exists() and (
        not (out / "schedule.jsonl").exists() or load(out / "schedule.jsonl") != rows
    ):
        raise ValueError(
            "Existing review sheet belongs to a different plan. Choose a new directory."
        )
    dump(out / "messages.jsonl", items)
    dump(out / "schedule.jsonl", rows)
    # Never overwrite an existing human review sheet.
    review = out / "review.csv"
    if not review.exists():
        fields = ["clip", "split", "mode", "actor", "text", "participant", *CHECKS]
        with review.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(sorted(rows, key=lambda x: (x["actor"], x["clip"])))
    return Counter((r["split"], r["mode"]) for r in rows)


def review_state(rows, review):
    """Validate cues and return individual readiness without exposing participant codes."""
    with review.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"clip", "split", "mode", "text", "actor", "participant", *CHECKS}
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError("Review CSV is missing columns")
        entries = list(reader)
    by_id = {r["clip"]: r for r in entries}
    if len(by_id) != len(entries) or by_id.keys() != {r["clip"] for r in rows}:
        raise ValueError("Review CSV does not match the schedule or has duplicate clips")
    actors, splits, roles = {}, {}, {}
    states, conflicts = {}, set()
    for row in rows:
        entry = by_id[row["clip"]]
        if any(row[k] != entry[k] for k in ("split", "mode", "text", "actor")):
            raise ValueError(f"Changed recording cue: {row['clip']}")
        person = (entry["participant"] or "").strip().casefold()
        flags = {k: entry[k] == "yes" for k in CHECKS}
        flags["participant"] = bool(re.fullmatch(r"[a-z0-9_-]{1,48}", person))
        states[row["clip"]] = flags
        if not flags["participant"]:
            continue
        if splits.setdefault(person, row["split"]) != row["split"]:
            conflicts.add("split")
        if actors.setdefault(row["actor"], person) != person:
            conflicts.add("actor")
        if roles.setdefault((person, row["split"], row["mode"]), row["actor"]) != row["actor"]:
            conflicts.add("take")
    return states, sorted(conflicts)


def approved(rows, review, *, dev_only=False):
    """Only a reviewed, complete recording block may be published as a suite."""
    states, conflicts = review_state(rows, review)
    for row in rows:
        if dev_only and row["split"] != "dev":
            continue
        clip = row["clip"]
        if not all(states[clip].values()):
            raise ValueError(f"Missing participant code or review: {clip}")
    if "split" in conflicts:
        raise ValueError("A participant appears in both dev and test")
    if "actor" in conflicts:
        raise ValueError("One recording role must belong to one participant")
    if "take" in conflicts:
        raise ValueError("Repeated takes of a modality need different participants")


def collection_progress(folder=ROOT / "data/pilot", recordings=None):
    """Report only aggregate plan counts. Inspect local filenames only on explicit opt-in."""
    rows = load(folder / "schedule.jsonl")
    messages_in_plan = load(folder / "messages.jsonl")
    if any(r.get("profile") == "continuous-digits-v1" for r in messages_in_plan):
        from .numbers import read_plan

        messages_in_plan = read_plan(folder)
    modes = {r["mode"] for r in rows}
    if modes != set(MODES) and (len(modes) != 1 or not modes <= set(MODES)):
        raise ValueError("Invalid collection modalities")
    expected = schedule(messages_in_plan, next(iter(modes)) if len(modes) == 1 else None)
    if rows != expected:
        raise ValueError("Recording plan differs from its catalog")
    tracked = recordings is not None
    states, conflicts = review_state(rows, folder / "review.csv") if tracked else ({}, [])
    counts = defaultdict(Counter)
    total = Counter()
    for row in rows:
        record = {"planned": 1}
        if tracked:
            clip = row["clip"]
            flags = states[clip]
            file = recordings / (clip + ".mp4")
            present = file.is_file() and file.stat().st_size > 0
            record.update(
                **flags,
                present=present,
                reviewed=all(flags.values()),
                ready=present and all(flags.values()),
            )
        counts[row["mode"], row["split"]].update(record)
        total.update(record)
    return {
        **(
            {"kind": "continuous-digits-v1"}
            if rows and rows[0].get("profile") == "continuous-digits-v1"
            else {}
        ),
        "tracked": tracked,
        "total": dict(total),
        "groups": [
            dict(mode=key[0], split=key[1], **value) for key, value in sorted(counts.items())
        ],
        "conflicts": conflicts,
        "ready_for_pack": tracked and total["ready"] == len(rows) and not conflicts,
    }


def read_index(suite):
    """Verify the host-only grouping and labels independently of trial success."""
    rows = load(suite / "index.jsonl")
    cohort = {(r["source"], r["split"], r["coverage"]) for r in rows}
    if len(cohort) != 1:
        raise ValueError("Expected a single nonempty split and source")
    source, split, coverage = cohort.pop()
    if (
        split not in ("dev", "test")
        or source not in ("human", "synthetic", "public")
        or (coverage not in (*MODES, "all") and source != "public")
        or (source == "synthetic" and coverage != "write")
    ):
        raise ValueError("Invalid source, split or modality")
    from .numbers import DIMENSIONS, PROFILE, validate_index

    profiles = {r.get("profile", "standard") for r in rows}
    if source == "public":
        if len(profiles) != 1 or not profiles <= SCENES.keys():
            raise ValueError("Unknown scene or mixed scenes")
        profile = rows[0]["profile"]
        verify_catalog(rows)
        targets = SCENES[profile]["targets"]
    elif profiles == {PROFILE} and source == "human" and coverage == "all":
        targets = dict.fromkeys(DIMENSIONS, KEYS["number"])
        validate_index(rows)
    elif profiles != {"standard"} and not (
        len(profiles) == 1
        and profiles <= set(MATCHED_PROFILES + KINEMATIC_PROFILES)
        and source == "synthetic"
    ):
        raise ValueError("Cannot combine rendering profiles")
    else:
        targets = TARGETS
    modes = MODES if coverage == "all" else (coverage,)
    names = {row["name"] for row in rows}
    if len(names) != len(rows) or names != {p.name for p in suite.iterdir() if p.is_dir()}:
        raise ValueError("Index and Harbor tasks differ")

    labels, groups, dimensions = {}, set(), {}
    for row in rows:
        if type(row["take"]) is not int or row["take"] < 1:
            raise ValueError("Invalid recording take")
        if dimensions.setdefault(row["pair"], row["dimension"]) != row["dimension"]:
            raise ValueError("Both sides must use the same dimension")
        key = (row["pair"], row["side"])
        label = {k: row[k] for k in ("text", "facts", "target")}
        if source == "public" or profiles == {PROFILE}:
            label["rules"] = row["rules"]
        if labels.setdefault(key, label) != label or targets[row["dimension"]] != row["target"]:
            raise ValueError(f"Inconsistent reference for {key}")
        meta = tomllib.loads((suite / row["name"] / "task.toml").read_text())["metadata"]
        if meta["modality"] != row["mode"] or meta["source_type"] != source:
            raise ValueError(f"Index and task modality or source differ: {row['name']}")
        if load(suite / row["name"] / "tests/gold.json") != [label]:
            raise ValueError(f"Index and task gold differ: {row['name']}")
        groups.add((row["pair"], row["take"], row["mode"], row["side"]))
    if len(groups) != len(rows) or groups != {
        (pair, take, mode, side) for pair, take, _, _ in groups for mode in modes for side in "AB"
    }:
        raise ValueError("Incomplete or duplicate contrast groups")
    for pair, side in labels:
        if side == "A":
            a, b = labels[pair, "A"], labels[pair, "B"]
            x = canonical(a["facts"], a.get("rules"))
            y = canonical(b["facts"], b.get("rules"))
            changes = {k for k in x.keys() | y.keys() if x.get(k) != y.get(k)}
            if changes != {a["target"]} or a["target"] != b["target"]:
                raise ValueError(f"Not a minimal pair: {pair}")
    return rows


def check_coverage(rows, items):
    """Bind an index to its declared source catalog, including wholly absent groups."""
    split, source, coverage = (rows[0][k] for k in ("split", "source", "coverage"))
    subset = [m for m in items if m["split"] == split]
    expected = (
        [dict(m, mode="write", take=1) for m in subset]
        if source == "synthetic"
        else schedule(subset, None if coverage == "all" else coverage)
    )
    keys = ("pair", "side", "mode", "take")
    fields = ("dimension", "text", "facts", "target")

    def label_map(entries):
        return {tuple(r[k] for k in keys): tuple(r[k] for k in fields) for r in entries}

    if len(rows) != len(expected) or label_map(rows) != label_map(expected):
        raise ValueError("Split does not match the declared catalog and recording schedule")
