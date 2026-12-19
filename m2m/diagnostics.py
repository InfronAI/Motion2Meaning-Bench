"""Host-only analysis. Diagnostics never change task rewards or ranking."""

import json
from collections import Counter

from .grade import KEYS, VOCAB, MAX_BYTES, SLOTS, canonical, characters, distance, score


RIGHT = VOCAB["gestures"]["direction"]["right"]
LEFT = VOCAB["gestures"]["direction"]["left"]


class JSONObject(dict):
    """Preserve duplicate key information even for a malformed nested facts object."""

    def __init__(self, pairs):
        super().__init__(pairs)
        self.repeated = {key for key, n in Counter(k for k, _ in pairs).items() if n > 1}


def strip_fences(raw):
    """Extract body inside an outer Markdown code fence for diagnostic analysis only."""
    text = raw.strip()
    if not text.startswith("```"):
        return None
    lines = text.splitlines()
    if len(lines) >= 2 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return None


def analyze(row, trial):
    """Read text independently of facts, without changing formal rewards."""
    raw = trial.get("answer")
    info = {
        "text": None,
        "text_match": None,
        "failure": None,
        "unknown_keys": [],
        "fields": {},
        "fence_recoverable": False,
        "fence_exact": False,
    }
    if raw is None:
        info["failure"] = "unavailable"
        return info
    if trial.get("truncated") or len(raw.encode()) > MAX_BYTES:
        info["failure"] = "too_large"
        return info
    if not raw.strip():
        info["failure"] = "empty"
        return info
    try:
        obj = json.loads(raw, object_pairs_hook=JSONObject)
    except (ValueError, RecursionError):
        if raw.lstrip().startswith("```"):
            info["failure"] = "fenced"
            if unfenced := strip_fences(raw):
                recovered = score(row, unfenced.encode("utf-8"))
                info["fence_recoverable"] = bool(recovered["valid"])
                info["fence_exact"] = bool(recovered["exact"])
        else:
            info["failure"] = "json"
        return info
    if not isinstance(obj, dict):
        info["failure"] = "shape"
        return info
    transcript = None if "text" in obj.repeated else obj.get("text")
    if (
        isinstance(transcript, str)
        and 0 < len(transcript) <= 512
        and any(c.isalnum() for c in characters(transcript))
    ):
        info["text"] = transcript
        if row["mode"] in ("write", "lip"):
            info["text_match"] = characters(row["text"]) == characters(transcript)
    facts = obj.get("facts")
    if obj.repeated or isinstance(facts, JSONObject) and facts.repeated:
        info["failure"] = "duplicate"
    elif set(obj) != {"text", "facts"}:
        info["failure"] = "shape"
    elif info["text"] is None:
        info["failure"] = "text"
    elif not isinstance(facts, dict):
        info["failure"] = "facts"
    elif keys := sorted(({KEYS[k] for k in facts} if facts.keys() <= KEYS.keys() else facts.keys()) - set(row.get("rules", {}).get("slots", SLOTS))):
        info["failure"] = "unknown_keys"
        info["unknown_keys"] = keys
    elif not trial["metrics"]["valid"]:
        info["failure"] = "slot"
    else:
        # Apply the same field normalization as the verifier. A format failure
        # is not evidence that the model missed every field in the message.
        reference = canonical(row["facts"], row.get("rules"))
        submitted = canonical(facts, row.get("rules"))
        for field in sorted(reference.keys() | submitted.keys()):
            if field not in reference:
                state = "extra"
            elif field not in submitted:
                state = "missing"
            elif reference[field] != submitted[field]:
                state = "wrong"
            else:
                state = "match"
            info["fields"][field] = state
    return info


def diagnostic_summary(cases, trials):
    """Use the full indexed cohort. Partial runs never inflate the denominator."""
    available = readable = correct = invalid_exact = fact_errors = 0
    fence_valid = fence_exact = 0
    failures = Counter()
    fields = {}
    graded_facts = 0
    n = sum(row["mode"] in ("write", "lip") for row in cases.values())
    by_name = {}
    for trial in trials:
        row = cases[trial["name"]]
        info = analyze(row, trial)
        by_name[trial["name"]] = info
        if info["failure"]:
            failures[info["failure"]] += 1
            fence_valid += int(info["fence_recoverable"])
            fence_exact += int(info["fence_exact"])
        else:
            graded_facts += 1
            for field, kind in info["fields"].items():
                counts = fields.setdefault(
                    field, {"match": 0, "wrong": 0, "missing": 0, "extra": 0}
                )
                counts[kind] += 1
        if row["mode"] not in ("write", "lip"):
            continue
        available += "answer" in trial
        readable += info["text"] is not None
        if info["text_match"]:
            correct += 1
            if not trial["metrics"]["valid"]:
                invalid_exact += 1
            elif not trial["metrics"]["exact"]:
                fact_errors += 1
    text_edits = text_chars = 0
    for name, row in cases.items():
        if row["mode"] not in ("write", "lip"):
            continue
        ref = characters(row["text"])
        text_chars += len(ref)
        hyp_text = (by_name.get(name) or {}).get("text")
        text_edits += distance(ref, characters(hyp_text)) if hyp_text is not None else len(ref)
    return {
        "transcripts": n,
        "artifacts": available,
        "readable_text": readable,
        "text_only_exact": correct,
        "text_only_accuracy": correct / n if n else None,
        "text_only_cer": (text_edits / text_chars) if text_chars else None,
        "text_exact_but_invalid": invalid_exact,
        "text_exact_but_wrong_facts": fact_errors,
        "fenced_recoverable_valid": fence_valid,
        "fenced_recoverable_exact": fence_exact,
        "format_failures": dict(failures),
        "graded_facts": graded_facts,
        "fact_fields": dict(sorted(fields.items())),
    }


def contrast_diagnostics(cases, trials):
    """Partition whole pairs and compare the two submitted target values.

    Never turn two blanks or a format failure into evidence of a fixed response.
    Compare the answers using the union of the pair's declared target aliases,
    without changing either trial's exact or target score.
    """
    groups = {}
    for name, row in cases.items():
        key = (row["pair"], row["take"], row["mode"])
        group = groups.setdefault(key, {})
        if row["side"] in group:
            raise ValueError("Duplicate A/B member")
        group[row["side"]] = name
    observed = {t["name"]: t for t in trials}
    counts = dict.fromkeys(("both", "a_only", "b_only", "neither", "invalid", "unavailable"), 0)
    patterns = dict.fromkeys(("same", "swapped", "correct_order", "other", "absent"), 0)
    labels = {}
    for group in groups.values():
        if set(group) != {"A", "B"}:
            raise ValueError("Incomplete A/B pair")
        names = group["A"], group["B"]
        pair = [observed.get(name) for name in names]
        pattern = None
        if any(t is None or "error" in t or "answer" not in t for t in pair):
            outcome = "unavailable"
        elif not all(t["metrics"]["valid"] for t in pair):
            outcome = "invalid"
        else:
            a, b = (bool(t["metrics"]["exact"]) for t in pair)
            outcome = ("both" if b else "a_only") if a else ("b_only" if b else "neither")
            rows = [cases[name] for name in names]
            pattern = target_pattern(rows, pair)
            patterns[pattern] += 1
        counts[outcome] += 1
        for name, peer in (names, names[::-1]):
            labels[name] = {"peer": peer, "outcome": outcome, "pattern": pattern}
    return {
        "n": len(groups),
        "outcomes": counts,
        "comparable_targets": sum(patterns.values()) - patterns["absent"],
        "target_patterns": patterns,
    }, labels


def target_pattern(rows, pair):
    field = rows[0]["target"]
    if rows[1]["target"] != field:
        raise ValueError("Mismatched contrast field")
    aliases = {}
    for row in rows:
        aliases.update(row.get("rules", {}).get("aliases", {}).get(field, {}))

    def target(row, facts):
        norm = canonical(facts, row.get("rules"))
        value = norm.get(field, "0" if field == KEYS["negated"] else None)
        return aliases.get(value, value)

    reference = [target(r, r["facts"]) for r in rows]
    answers = [target(r, json.loads(t["answer"])["facts"]) for r, t in zip(rows, pair, strict=True)]
    if None in answers:
        return "absent"
    if answers[0] == answers[1]:
        return "same"
    if answers == reference[::-1]:
        return "swapped"
    if answers == reference:
        return "correct_order"
    return "other"


GESTURE_RUNS = ("qwen3vl-gesture-board-dev", "qwen3vl-gesture-example-left-dev")


def gesture_example(original, mirrored):
    """Compare the development runs only after verifying the two model inputs."""
    from .prompts import left_control

    pair = original, mirrored
    if (
        tuple(r["id"] for r in pair) != GESTURE_RUNS
        or original["suite"] != mirrored["suite"]
        or (original["agent"], mirrored["agent"]) != ("m2m-board", "m2m-board-left-control")
        or not original["eligible"]
        or mirrored["eligible"]
        or mirrored["reasons"] != ["control"]
    ):
        raise ValueError("Expected the original and the unranked gesture example control")
    settings = ("model", "revision", "runtime", "version")
    for run in pair:
        report = run["report"]
        if (
            run["state"] != "finished"
            or not report
            or not report["complete"]
            or report["coverage"] != "gesture"
            or report["split"] != "dev"
            or any(not report.get(k) or report[k] != original["report"][k] for k in settings)
        ):
            raise ValueError("Mismatched or incomplete development runs")
    names = set(original["planned"])
    left = {t["name"]: t for t in mirrored["trials"]}
    if not names or any(
        set(r["planned"]) != names
        or {t["name"] for t in r["trials"]} != names
        or len(r["trials"]) != len(names)
        for r in pair
    ):
        raise ValueError("Incomplete gesture example pairs")
    counts = dict.fromkeys(
        ("invalid", "absent", "same", "right_to_left", "left_to_right", "other"), 0
    )
    rows = []
    for a in sorted(original["trials"], key=lambda t: t["name"]):
        b = left[a["name"]]
        prompts = []
        inputs = []
        for run, t in zip(pair, (a, b), strict=True):
            meta = dict(t["metadata"])
            prompts.append(run["prompts"].get(meta.pop("prompt_sha256", None)))
            if not t.get("verified_image") or not meta.get("inference") or not prompts[-1]:
                raise ValueError("Unverified gesture input")
            inputs.append(meta)
        if (
            inputs[0] != inputs[1]
            or a["digest"] != b["digest"]
            or left_control(prompts[0]) != prompts[1]
        ):
            raise ValueError("Gesture control changed the task, image, model settings or prompt")
        first, second = (t.get("facts", {}).get(KEYS["direction"]) for t in (a, b))
        if not (a["metrics"]["valid"] and b["metrics"]["valid"]):
            change = "invalid"
        elif not first or not second:
            change = "absent"
        elif first == second:
            change = "same"
        else:
            change = {(RIGHT, LEFT): "right_to_left", (LEFT, RIGHT): "left_to_right"}.get(
                (first, second), "other"
            )
        counts[change] += 1
        rows.append(
            {
                "name": a["name"],
                "reference": a["reference"][KEYS["direction"]],
                "original": first,
                "mirrored": second,
                "change": change,
            }
        )
    return {
        "original": original["id"],
        "mirrored": mirrored["id"],
        "suite": original["suite"],
        **{k: original["report"][k] for k in settings},
        "n": len(rows),
        "comparable": len(rows) - counts["invalid"] - counts["absent"],
        "changes": counts,
        "rows": rows,
    }
