"""Private reader coordination. This module never registers a job or publishes a page."""

import csv
import hashlib
import io
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from . import reading_order
from .blind import FAMILIES, _filename, _read_responses, checked_study, summarize_votes
from .catalog import MODES, PAIRS, ROOT
from .message_reading import choice, reference
from .report import digest_of

TEMPLATE = Path(__file__).with_name("templates") / "panel.html"
CHECKS = ("qualified", "unexposed", "independent", "consent")
FIELDS = ("study", "packet", "reader", *CHECKS)
READER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}")


def _sheet(path, study_id, names):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        for name in names:
            writer.writerow({"study": study_id, "packet": name})


def _assignments(path, study_id, by_name, participants=(), dev_readers=()):
    if not path.exists() and not path.is_symlink():
        return {name: ["not_assigned"] for name in by_name}, set(), None
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 100_000:
        raise ValueError("Expected a private roster CSV")
    raw = path.read_bytes()
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("Wrong roster fields")
        rows = list(reader)
    if (
        len(rows) != len(by_name)
        or {row["packet"] for row in rows} != by_name.keys()
        or any(row["study"] != study_id or None in row or None in row.values() for row in rows)
    ):
        raise ValueError("Roster does not belong to this exact set of packets")
    readers, used, issues = set(), defaultdict(list), {}
    for row in rows:
        name = row["packet"]
        code = row["reader"].strip()
        issues[name] = [key for key in CHECKS if row[key].strip().lower() != "yes"]
        if not READER.fullmatch(code):
            issues[name].append("not_assigned" if not code else "invalid_code")
            continue
        # A reader can cover two disjoint vocabularies. Within one family even
        # different modes and recording roles expose the very same messages.
        code = code.lower()
        if code in participants:
            issues[name].append("also_recorded")
        if code in dev_readers:
            issues[name].append("read_development")
        readers.add(code)
        used[by_name[name]["family"], code].append(name)
    for group in used.values():
        if len(group) > 1:
            for name in group:
                issues[name].append("repeated_reader")
    return issues, readers, hashlib.sha256(raw).hexdigest()


def _commitment(study, study_id, pages, roster_sha, intake, *, freeze, expected, dev_sha=None):
    """Optionally bind an independently kept hash to this exact pre-return assignment."""
    file = study / "assignment.json"
    if not freeze and expected is None and not (file.exists() or file.is_symlink()):
        return None
    record = {
        "format": "m2m-assignment-1",
        "study": study_id,
        "pages": pages,
        "roster_sha256": roster_sha,
        "receipt_sha256": intake["receipt_sha256"] if intake else None,
    }
    if dev_sha is not None:
        record["dev_panel_sha256"] = dev_sha
    raw = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    sha = hashlib.sha256(raw).hexdigest()
    if freeze:
        with tempfile.TemporaryDirectory(dir=study) as scratch:
            source = Path(scratch) / file.name
            source.write_bytes(raw)
            source.chmod(0o600)
            os.link(source, file)
    if (
        file.is_symlink()
        or not file.is_file()
        or file.stat().st_size != len(raw)
        or file.read_bytes() != raw
        or (expected is not None and expected != sha)
    ):
        raise ValueError(
            "Assignment does not match the roster, handouts, intake or external digest"
        )
    return {"sha256": sha, "externally_checked": expected is not None}


def _identity(split, cases, packets):
    by_name = {_filename(p): p for p in packets.values()}
    # Include each shuffled order; sort_keys alone would discard it.
    study_id = digest_of(
        {
            "split": split,
            "packets": {key: dict(p, items=list(p["items"].items())) for key, p in by_name.items()},
            "cohort": digest_of(cases),
        }
    )
    return by_name, study_id


def _completed(study_id, pages, roster_sha, raw, intake, commitment, dev_sha=None):
    """Bind the inputs to a complete panel. Never put anonymous codes or answers in the report."""
    returns = digest_of({pid: hashlib.sha256(data).hexdigest() for pid, data in raw.items()})
    stamp = digest_of(
        {
            "format": "m2m-panel-1",
            "study": study_id,
            "pages": pages,
            "roster": roster_sha,
            "returns": returns,
            "receipt": intake["receipt_sha256"] if intake else None,
            "assignment": commitment["sha256"] if commitment else None,
            "dev_panel": dev_sha,
        }
    )
    return {"roster_sha256": roster_sha, "returns_sha256": returns, "panel_sha256": stamp}


def _dev_readers(study, sha, number_suite, message_suite, pairs, participants, intake):
    """Replay a prior panel against the dev portion of this exact release or combined intake."""
    if study.is_symlink() or not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise ValueError("Expected a development study and its completed panel SHA-256")
    receipt = None
    if number_suite is not None or message_suite is not None:
        if not intake or "reconstructed_dev_receipt_sha256" not in intake:
            raise ValueError("Verify the combined intake with --audit-plan for --dev-panel")
        receipt = {"receipt_sha256": intake["reconstructed_dev_receipt_sha256"]}
    pages = {}
    split, cases, packets = checked_study(
        study,
        number_suite.parent / "dev" if number_suite is not None else None,
        message_suite=message_suite.parent / "dev" if message_suite is not None else None,
        pairs=pairs,
        page_hashes=pages,
    )
    if split != "dev":
        raise ValueError("Expected the completed development study")
    by_name, study_id = _identity(split, cases, packets)
    issues, readers, roster_sha = _assignments(study / "roster.csv", study_id, by_name)
    if any(issues.values()):
        raise ValueError("The development roster is incomplete or inconsistent")
    commitment = _commitment(
        study, study_id, pages, roster_sha, receipt, freeze=False, expected=None
    )
    raw = {}
    responses = _read_responses(study / "responses", packets, originals=raw)
    if responses.keys() != packets.keys():
        raise ValueError("Missing development returns")
    complete = _completed(study_id, pages, roster_sha, raw, receipt, commitment)
    if complete["panel_sha256"] != sha:
        raise ValueError("Development panel does not match the external checksum")
    if readers & participants:
        raise ValueError("A development reader also recorded material in this intake")
    return readers


def _accept(inbox, destination, packets, existing, issues):
    """Validate the entire batch first. Never move originals or replace any return."""
    originals = {}
    incoming = _read_responses(inbox, packets, originals=originals)
    if not incoming:
        raise ValueError("No JSON responses in the incoming directory")
    if existing.keys() & incoming.keys():
        raise ValueError("A packet has already been returned")
    blocked = sorted(name for pid in incoming if issues[name := _filename(packets[pid])])
    if blocked:
        raise ValueError("Check assignment and consent before import: " + ", ".join(blocked))
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = []
        for pid, content in originals.items():
            file = Path(tmp) / (pid + ".json")
            file.write_bytes(content)
            file.chmod(0o600)
            staged.append((file, destination / file.name))
        made = []
        try:
            for file, target in staged:
                os.link(file, target)
                made.append((file, target))
        except OSError:
            for file, target in made:
                if not target.is_symlink() and target.exists() and target.samefile(file):
                    target.unlink()
            raise
    return incoming, originals


def _public_models(family, split):
    """Only frozen, checked unranked controls. The recognition protocols differ."""
    from .dashboard import Library
    from .evidence import panel

    library = Library([ROOT / f"tasks-{family}" / split], jobs=None)
    library.refresh()
    (key,) = library.suites
    evidence = panel(library, key)["models"]
    selections = (
        ("qwen", "video-json"),
        ("qwen", "board-json"),
        ("intern", "board-json"),
        ("smol", "board-json"),
    )
    return {
        f"{model}/{condition}": {
            name: bool(item["exact"]) for name, item in evidence[model][condition]["trials"].items()
        }
        for model, condition in selections
    }


def _matched_models(split):
    """Rebuild only the reader partition. References, white or prefix probes are never answers."""
    from experiments import video_analysis as study
    from experiments.video_receipts import PATH, records

    if not PATH.exists() and not study.REPORT.exists():
        return {}
    saved = json.loads(study.REPORT.read_text())
    for model in study.MODELS:
        for family in study.FAMILIES:
            filename = f"{model}-{split}-{family}.jsonl"
            path = PATH / filename
            if (
                path.resolve() != path
                or hashlib.sha256(path.read_bytes()).hexdigest() != saved["logs"][filename]
            ):
                raise ValueError("Changed matched recognition log")
    stream = list(records(split))
    if study.serialize(study.analyze(stream)[0]) != study.serialize(saved[split]):
        raise ValueError("Changed matched experiment")
    result = defaultdict(lambda: defaultdict(dict))
    for model, row, call, _ in stream:
        condition = call["condition"]
        if condition not in ("ordered", "board") or call["forced"]:
            continue
        name = row["name"]
        key = f"{model}/matched-{condition}"
        result[call["family"]][key][name] = bool(study.grade(row, condition, call["raw"])["exact"])
    return result


def _pair_overlap(rows, decisions, models):
    """Group equal-content sides within an expression and take before comparing systems."""
    pairs = defaultdict(dict)
    for name in decisions:
        row = rows[name]
        group = pairs[row["pair"], row["take"]]
        if row["side"] in group:
            raise ValueError("Duplicate side within a reader comparison")
        group[row["side"]] = name
    if any(g.keys() != {"A", "B"} for g in pairs.values()):
        raise ValueError("Missing side within a reader comparison")
    results = {}
    for model, correct in models.items():
        counts = dict.fromkeys(("both", "reader_only", "model_only", "neither"), 0)
        for pair in pairs.values():
            reader = all(decisions[n] for n in pair.values())
            system = all(correct[n] for n in pair.values())
            counts[
                {
                    (True, True): "both",
                    (True, False): "reader_only",
                    (False, True): "model_only",
                    (False, False): "neither",
                }[reader, system]
            ] += 1
        results[model] = counts
    return results


def _agreement(votes):
    # Fleiss' kappa needs a fixed number of readings per item. Report the
    # complete-case denominator; abstentions are never a shared category.
    counts = [Counter(v) for v in votes if None not in v]
    n = len(counts)
    chance = sum(x * x for x in sum(counts, Counter()).values())
    total = (3 * n) ** 2
    matches = sum(x * (x - 1) // 2 for row in counts for x in row.values())
    return {
        "all_readable": n,
        "excluded": len(votes) - n,
        "fleiss_kappa": round((matches * 3 * n - chance) / (total - chance), 6)
        if total > chance
        else None,
    }


def _inspect_votes(rows, votes, models, support):
    if rows.keys() != votes.keys() or any(v.keys() != rows.keys() for v in models.values()):
        raise ValueError("Reader/model comparison requires identical task coverage")
    different = {n for block in support["different_majorities"] for n in block["tasks"]}
    truth = {name: reference(row) for name, row in rows.items()}
    answers = {(r["pair"], r["side"]): truth[name] for name, r in rows.items()}
    review, by_mode = [], {}
    for mode in MODES:
        readings, outcomes, decisions = [], Counter(), {}
        overlap = {
            model: {"both": 0, "reader_only": 0, "model_only": 0, "neither": 0} for model in models
        }
        for name, row in rows.items():
            if row["mode"] != mode:
                continue
            cells = votes[name]
            choices = [choice(v) for v, _ in cells]
            if len(cells) != 3:
                raise ValueError("Expected three independent ratings")
            readings.append(choices)
            notes = sum(has_note for _, has_note in cells)
            counts = Counter(x for x in choices if x is not None)
            majority = next((value for value, n in counts.items() if n >= 2), None)
            correct = majority == truth[name]
            decisions[name] = correct
            opposite = answers[row["pair"], "B" if row["side"] == "A" else "A"]
            if correct:
                outcome = "unanimous" if counts[majority] == 3 else "majority"
            elif majority is None:
                outcome = "undecided"
            else:
                outcome = "other_side" if majority == opposite else "other_error"
            outcomes[outcome] += 1
            for model, trials in models.items():
                if correct:
                    key = "both" if trials[name] else "reader_only"
                else:
                    key = "model_only" if trials[name] else "neither"
                overlap[model][key] += 1
            if outcome != "unanimous" or notes:
                review.append(
                    {
                        "task": name,
                        "mode": mode,
                        "take": row["take"],
                        "reason": outcome,
                        "correct": counts[truth[name]],
                        "abstained": choices.count(None),
                        "noted": notes,
                        **({"different_majorities": True} if name in different else {}),
                    }
                )
        # The same-reader pass is a subset of the per-side pass. Suppress only those
        # pairs for the stricter comparison, leaving individual trial outcomes intact.
        strict = {name: ok and name not in different for name, ok in decisions.items()}
        joint = _pair_overlap(rows, strict, models)
        if any(
            v["both"] + v["reader_only"] != support["by_mode"][mode]["same_readers"]
            for v in joint.values()
        ):
            raise ValueError("Paired overlap and reader support disagree")
        by_mode[mode] = {
            "n": len(readings),
            "outcomes": dict(outcomes),
            "agreement": _agreement(readings),
            "overlap": overlap,
            "pair_overlap": _pair_overlap(rows, decisions, models),
            "same_reader_overlap": joint,
        }
    return {"by_mode": by_mode, "review": review}


def analyze_votes(split, cases, packets, responses):
    summary = summarize_votes(split, cases, packets, responses)
    if not summary["complete"]:
        raise ValueError("A complete reader panel is required")
    by_order = reading_order.compare(cases, packets, responses)
    results = {}
    matched = _matched_models(split) if any(f in FAMILIES for f in cases) else {}
    for family, rows in cases.items():
        votes = defaultdict(list)
        for pid, packet in packets.items():
            if packet["family"] == family:
                for name, value in responses[pid].items():
                    votes[name].append(value)
        models = _public_models(family, split) if family in FAMILIES else {}
        models.update(matched.get(family, {}))
        support = summary[family]["pair_support"]
        item = _inspect_votes(rows, votes, models, support)
        if family == "continuous":
            from .pilot import number_errors

            item["number_errors"] = number_errors(rows, votes)
        item["majority"] = summary[family]["majority"]
        item["individual"] = summary[family]["individual"]
        item["pair_support"] = support
        item["by_order"] = by_order[family]
        for field in ("individual_by_take", "by_dimension", "transcription"):
            if field in summary[family]:
                item[field] = summary[family][field]
        results[family] = item
    return results


def _write_desk(study, report):
    """Refresh only our own disposable view. No codes, text answers or notes in HTML."""
    file = study / "panel.html"
    marker = "<!doctype html>\n<!-- m2m private panel -->"
    if file.is_symlink() or (file.exists() and not file.read_text().startswith(marker)):
        raise ValueError("Will not replace an unrelated panel.html")
    raw = json.dumps(report, ensure_ascii=False).replace("<", r"\u003c")
    html = TEMPLATE.read_text().replace("@@DATA@@", raw)
    if not html.startswith(marker):
        raise ValueError("Missing panel template marker")
    with tempfile.TemporaryDirectory(dir=study) as tmp:
        page = Path(tmp) / file.name
        page.write_text(html, encoding="utf-8")
        page.chmod(0o600)
        page.replace(file)


def coordinate(
    study,
    *,
    number_suite=None,
    message_suite=None,
    pairs=PAIRS,
    init=False,
    freeze=False,
    assignment=None,
    inbox=None,
    desk=False,
    audit_plan=None,
    expected=None,
    dev_panel=None,
    adjudicate=False,
    decisions=None,
):
    """An organizer's view. A completed questionnaire alone cannot establish independence."""
    if study.is_symlink():
        raise ValueError("Use a real study directory")
    if (freeze and (init or inbox is not None or assignment is not None)) or (
        init and assignment is not None
    ):
        raise ValueError("Freeze assignments separately, after allocation and before any returns")
    pages = {}
    split, cases, packets = checked_study(
        study, number_suite, message_suite=message_suite, pairs=pairs, page_hashes=pages
    )
    participants, flags, intake = set(), {}, None
    if audit_plan is not None:
        from .pilot import bind

        participants, flags, intake = bind(
            audit_plan, number_suite or message_suite, split, pairs, expected
        )
    elif expected is not None:
        raise ValueError("Set --audit-plan to verify an intake checksum")
    dev_readers, dev_sha = set(), None
    if dev_panel is not None:
        if split != "test":
            raise ValueError("Only a test study can be checked against --dev-panel")
        directory, dev_sha = dev_panel
        dev_readers = _dev_readers(
            Path(directory), dev_sha, number_suite, message_suite, pairs, participants, intake
        )
    by_name, study_id = _identity(split, cases, packets)
    order = reading_order.audit(cases, packets)
    roster = study / "roster.csv"
    if init:
        _sheet(roster, study_id, by_name)
    issues, readers, roster_sha = _assignments(roster, study_id, by_name, participants, dev_readers)
    folder = study / "responses"
    raw = {}
    responses = _read_responses(folder, packets, originals=raw)
    if freeze and (responses or any(issues.values()) or adjudicate or decisions is not None):
        raise ValueError("Freeze only a complete assignment before any returns or review")
    commitment = _commitment(
        study,
        study_id,
        pages,
        roster_sha,
        intake,
        freeze=freeze,
        expected=assignment,
        dev_sha=dev_sha,
    )
    if inbox is not None:
        incoming, originals = _accept(inbox, folder, packets, responses, issues)
        responses.update(incoming)
        raw.update(originals)
    ready = not any(issues.values()) and len(responses) == len(packets)
    result = {
        "study": study_id,
        "split": split,
        "verified_pages": len(packets),
        "order": order,
        "readers": len(readers),
        "assigned": sum(not errors for errors in issues.values()),
        "received": len(responses),
        "expected": sum(len(p["items"]) for p in packets.values()),
        "judgments": sum(map(len, responses.values())),
        "ready": ready,
        "packets": [
            {
                "packet": name,
                "mode": p["mode"],
                "family": p["family"],
                "take": p.get("take", 1),
                "slot": p["slot"],
                "clips": len(p["items"]),
                "issues": issues[name],
                "returned": p["id"] in responses,
            }
            for name, p in by_name.items()
        ],
    }
    if intake is not None:
        result["intake"] = intake
    if commitment:
        result["assignment"] = commitment
    if dev_sha is not None:
        result["development"] = {"panel_sha256": dev_sha, "readers": len(dev_readers)}
    if ready:
        result.update(_completed(study_id, pages, roster_sha, raw, intake, commitment, dev_sha))
        result["analysis"] = analyze_votes(split, cases, packets, responses)
        if adjudicate or decisions is not None:
            from .adjudication import review

            result["adjudication"] = review(
                study,
                result,
                cases,
                flags,
                number_suite or message_suite,
                file=decisions,
                desk=adjudicate,
            )
            result["adjudication"]["page"] = adjudicate
    elif decisions is not None:
        raise ValueError("Only a complete independent panel can have adjudication decisions")
    if desk:
        _write_desk(study, result)
    return result
