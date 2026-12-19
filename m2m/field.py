"""Local-only field kits and hash-bound review of continuous human recordings."""

from .grade import KEYS
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from . import screen
from .build import check, finish_splits, inspect_video, package, timeline, transcode
from .catalog import (
    CHECKS,
    MODES,
    PAIRS,
    approved,
    check_coverage,
    load,
    messages,
    read_index,
    review_state,
    schedule,
)
from .grade import _unique
from .numbers import PROFILE, audit_plan, read_plan
from .report import digest_of

TEMPLATES = Path(__file__).with_name("templates")
FORM = "m2m-field-1"
EXTENSIONS = {".mp4", ".mov", ".webm"}
GUIDES = {
    "lip": ("Mandarin lip reading", "Face the camera with your mouth visible. Speak naturally in one take without exaggerating lip movements."),
    "write": ("Inkless handwriting", "Write continuously on white paper with an inkless pen. Leave no marks. Keep your hand and the pen in frame. "),
    "sign": ("Sign language", "Sign naturally as agreed with a fluent signer. Keep your face, hands and upper body in frame. "),
}


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_collection(folder, pairs=PAIRS):
    """Work with the original plan. Never re-roll numbers or copy held-out cues into dev."""
    if (folder / "numbers.json").is_file():
        audit_plan(folder)
        items = read_plan(folder)
    else:
        items = messages(pairs)
        if items != load(folder / "messages.jsonl"):
            raise ValueError("Long-message catalog mismatch. Specify the original --pairs.")
    rows = load(folder / "schedule.jsonl")
    modes = {row["mode"] for row in rows}
    only_mode = next(iter(modes)) if len(modes) == 1 else None
    if not modes or not modes <= set(MODES) or rows != schedule(items, only_mode):
        raise ValueError("Schedule differs from the planned roles")
    if len({row["clip"] for row in rows}) != len(rows):
        raise ValueError("Duplicate recording identifiers")
    review_state(rows, folder / "review.csv")
    return items, rows, only_mode


def _handout(rows, split):
    group = [r for r in rows if r["split"] == split]
    if not group:
        raise ValueError("No recordings in the requested split")
    return digest_of({"version": FORM, "split": split, "schedule": group})


def _page(name, data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = (TEMPLATES / name).read_text()
    return template.replace("@@STYLE@@", (TEMPLATES / "field.css").read_text()).replace(
        "@@DATA@@", raw
    )


def _directions(mode, number):
    title, guide = GUIDES[mode]
    if mode == "sign":
        title = "Taiwan Sign Language" if number else "Natural Chinese Sign Language"
    if mode == "write":
        guide += "Show the pen tip and its entire range of motion." if number else "Cover the pen tip and contact point as instructed."
    if number:
        guide += " Give every digit in order from left to right, including leading zeros and repeats."
    return title, guide


def _verify_pages(output, pages):
    for base in (output, output / "record"):
        if base.is_symlink() or not base.is_dir():
            raise ValueError("Expected the original field-kit directories")
        expected = {p.name for p in pages if (output / p).parent == base}
        if base == output:
            expected.add("record")
        actual = {
            p.name
            for p in base.iterdir()
            if p.name != ".DS_Store" or p.is_symlink() or not p.is_file()
        }
        if expected != actual:
            raise ValueError("Missing or unexpected field-kit pages. Check plan and split.")
    for relative, data in pages.items():
        path = output / relative
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size != len(data)
            or path.read_bytes() != data
        ):
            raise ValueError(f"Changed or linked field-kit page: {relative}")


def field_kit(plan, output, *, split="dev", pairs=PAIRS, verify=False):
    if not verify and (output.exists() or output.is_symlink()):
        raise ValueError("Choose a fresh field-kit folder")
    _, rows, _ = read_collection(plan, pairs)
    key = _handout(rows, split)
    number = rows[0].get("profile") == PROFILE
    common = {"version": FORM, "split": split, "number": number}
    roles = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["clip"]):
        if row["split"] != split:
            continue
        cue = {"clip": row["clip"], "text": row["text"]}
        if number:
            cue["digits"] = row["facts"][KEYS["number"]]
        roles[row["actor"]].append(cue)
    pages, review_items, guide = {}, [], []
    for role, cues in sorted(roles.items()):
        title, tips = _directions(role.split("-")[0], number)
        data = dict(common, role=role, title=title, tips=tips, items=cues)
        pages[Path("record", role + ".html")] = _page("capture.html", data).encode()
        guide.append({"role": role, "title": title, "count": len(cues)})
        review_items.extend(dict(c, role=role, title=title) for c in cues)
    review = _page("field-review.html", dict(common, plan=key, items=review_items))
    pages[Path("review.html")] = review.encode()
    pages[Path("index.html")] = _page("field-index.html", dict(common, roles=guide)).encode()
    if verify:
        _verify_pages(output, pages)
    else:
        output.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
            root = Path(tmp)
            (root / "record").mkdir(mode=0o700)
            for relative, content in pages.items():
                (root / relative).write_bytes(content)
            root.rename(output)
    return {
        "split": split,
        "roles": len(roles),
        "planned": len(review_items),
        "plan_sha256": key,
        "pages_sha256": digest_of(
            {p.as_posix(): hashlib.sha256(b).hexdigest() for p, b in pages.items()}
        ),
        "verified": verify,
    }


def _read_decisions(files, rows, splits):
    expected = {r["clip"]: r for r in rows if r["split"] in splits}
    entries = {}
    for file in files:
        if file.is_symlink() or not file.is_file() or file.stat().st_size > 2_000_000:
            raise ValueError("Expected a review JSON file")
        doc = json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=_unique)
        if (
            not isinstance(doc, dict)
            or set(doc) != {"version", "plan", "split", "entries"}
            or doc["version"] != FORM
            or doc["split"] not in splits
            or doc["plan"] != _handout(rows, doc["split"])
            or not isinstance(doc["entries"], dict)
        ):
            raise ValueError("Review does not match the requested plan and split")
        for clip, entry in doc["entries"].items():
            if (
                clip not in expected
                or expected[clip]["split"] != doc["split"]
                or clip in entries
                or not isinstance(entry, dict)
                or set(entry) != {"participant", "sha256", *CHECKS}
                or any(not isinstance(v, str) for v in entry.values())
                or not re.fullmatch("[A-Za-z0-9_-]{1,48}", entry["participant"])
                or not re.fullmatch("[a-f0-9]{64}", entry["sha256"])
                or any(entry[k] not in ("yes", "no", "") for k in CHECKS)
            ):
                raise ValueError("Unexpected, incomplete or duplicate clip review")
            entries[clip] = entry
    return entries


def _sources(folders, allowed):
    result = {}
    for folder in folders:
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("Expected a local folder of recordings")
        for path in folder.iterdir():
            if path.suffix.lower() not in EXTENSIONS:
                continue
            if (
                path.is_symlink()
                or not path.is_file()
                or path.stem not in allowed
                or path.stem in result
                or not path.stat().st_size
            ):
                raise ValueError("A clip is empty, unplanned, linked or present more than once")
            result[path.stem] = path
    return result


def _review_bytes(rows, entries):
    fields = ["clip", "split", "mode", "actor", "text", "participant", *CHECKS]
    with io.StringIO(newline="") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow({**r, **entries.get(r["clip"], {})})
        return stream.getvalue().encode("utf-8-sig")


def _sheet(path, rows, entries):
    path.write_bytes(_review_bytes(rows, entries))
    states, conflicts = review_state(rows, path)
    if conflicts:
        raise ValueError("Participant conflict: " + ", ".join(conflicts))
    return states


def _inspect(video, first, clip, flags, times=None):
    if times is None:
        times = timeline(video)
    result = screen.inspect(*screen.decode(video), times, screen.CUTOFF)
    result["timestamps_sha256"] = digest_of(times)
    _match_preview(result, first, clip, flags)
    return result


def _match_preview(result, first, clip, flags):
    if result["preview_sha256"] in first:
        result["flags"].append("matching_preview")
        result["similar_to"] = first[result["preview_sha256"]]
    first.setdefault(result["preview_sha256"], clip)
    flags.update(result["flags"])


def _key(row):
    return row["pair"], row["side"], row["mode"], row["take"]


def _completed(rows, review_bytes, clips, flags):
    n = len(rows)
    return {
        "version": FORM,
        "schedule_sha256": digest_of(rows),
        "review_sha256": hashlib.sha256(review_bytes).hexdigest(),
        "clips": clips,
        "summary": {
            "splits": sorted({r["split"] for r in rows}),
            "planned": n,
            "present": n,
            "reviewed": n,
            "approved": n,
            "checked": n,
            "complete": True,
            "warnings": dict(flags),
        },
    }


def _serialize(receipt):
    return (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()


def _development_digest(rows, entries, clips):
    """Recreate the original dev-only receipt, independent of cross-split preview matches."""
    dev = [r for r in rows if r["split"] == "dev"]
    if not dev or len(dev) == len(rows):
        raise ValueError("Development receipt comparison requires both splits")
    first, flags, subset = {}, Counter(), {}
    for clip in sorted(r["clip"] for r in dev):
        if clip not in clips:
            raise ValueError("Incomplete development recordings or review")
        item = dict(clips[clip])
        item.pop("similar_to", None)
        item["flags"] = [f for f in item["flags"] if f != "matching_preview"]
        _match_preview(item, first, clip, flags)
        subset[clip] = item
    prior = _completed(dev, _review_bytes(dev, entries), subset, flags)
    return hashlib.sha256(_serialize(prior)).hexdigest()


def _verify_dev(actual, expected):
    if actual != expected:
        raise ValueError("Development material or review differs from the earlier receipt")


def intake(
    plan, folders, decisions, *, output=None, include_test=False, pairs=PAIRS, dev_expected=None
):
    """Dry run unless a new output is requested. Use exactly the bytes shown to reviewers."""
    items, rows, only = read_collection(plan, pairs)
    splits = ("dev", "test") if include_test else ("dev",)
    if dev_expected is not None and not include_test:
        raise ValueError("Development receipt comparison requires both splits")
    requested = {r["clip"]: r for r in rows if r["split"] in splits}
    if not requested:
        raise ValueError("No planned recordings")
    if output is not None and (output.exists() or output.is_symlink()):
        raise ValueError("Choose a new dedicated output folder")
    if {r["split"] for r in requested.values()} != set(splits):
        raise ValueError("Each requested split must have recordings")
    entries = _read_decisions(decisions, rows, splits)
    files = _sources(folders, requested)
    report = {
        "splits": list(splits),
        "planned": len(requested),
        "present": len(files),
        "reviewed": len(entries),
        "approved": 0,
        "checked": 0,
        "warnings": {},
        "complete": False,
    }
    parent = output.parent if output is not None else None
    if parent:
        parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        root = Path(tmp)
        sheet = root / "review.csv"
        states = _sheet(sheet, requested.values(), entries)
        accepted = {c for c in requested if all(states[c].values())}
        report["approved"] = len(accepted)
        complete = accepted == files.keys() == requested.keys()
        if output is not None and not complete:
            raise ValueError("Need every recording and affirmative review before packaging")
        first, flags, digests = {}, Counter(), set()
        suite = root / "suite"
        receipt, records = {}, []
        if output is not None:
            approved(list(requested.values()), sheet)
        # Stage one approved source at a time. Never copy a raw recording into
        # the finished directory or decode a withheld or declined clip.
        with tempfile.TemporaryDirectory(dir=root) as work:
            for clip in sorted(accepted & files.keys()):
                raw = Path(work) / ("reviewed" + files[clip].suffix.lower())
                video = Path(work) / "normalized.mp4"
                shutil.copyfile(files[clip], raw)
                sha = _digest(raw)
                if sha != entries[clip]["sha256"]:
                    raise ValueError(f"Recording has changed since review: {clip}")
                if sha in digests:
                    raise ValueError("Repeated raw video across clips")
                digests.add(sha)
                try:
                    times = transcode(raw, video)
                    raw.unlink()
                    info = _inspect(video, first, clip, flags, times)
                    receipt[clip] = {"source_sha256": sha, **info}
                    if output is None:
                        digest = inspect_video(video)
                        receipt[clip].update(task=f"m2m-{digest[:16]}", video_sha256=digest)
                        video.unlink()
                    else:
                        row = dict(requested[clip], source="human", coverage=only or "all")
                        record = package(row, video, suite)
                        receipt[clip].update(task=record["name"], video_sha256=record["sha256"])
                        records.append(record)
                except (ValueError, subprocess.CalledProcessError) as exc:
                    raise ValueError(f"Recording {clip} failed media checks: {exc}") from exc
        report.update(complete=complete, checked=len(receipt), warnings=dict(flags))
        if dev_expected is not None:
            _verify_dev(_development_digest(requested.values(), entries, receipt), dev_expected)
        if output is not None:
            finish_splits(suite, records, items)
            for split in splits:
                check(suite / split)
            bundle = _completed(list(requested.values()), sheet.read_bytes(), receipt, flags)
            path = root / "receipt.json"
            path.write_bytes(_serialize(bundle))
            report["receipt_sha256"] = _digest(path)
            root.rename(output)
        if dev_expected is not None:
            report["verified_dev_receipt_sha256"] = dev_expected
    return report


def recheck(
    plan,
    output,
    *,
    expected=None,
    dev_expected=None,
    folders=None,
    decisions=None,
    pairs=PAIRS,
    desk=None,
    split="dev",
):
    """Recompute the entire chain; optionally reproduce from the approved originals."""
    if bool(folders) != bool(decisions):
        raise ValueError("Provide both original recordings and decisions, or neither")
    items, rows, only = read_collection(plan, pairs)
    if (
        output.is_symlink()
        or not output.is_dir()
        or {p.name for p in output.iterdir() if p.name != ".DS_Store"}
        != {"receipt.json", "review.csv", "suite"}
        or any(p.is_symlink() for p in output.rglob("*"))
    ):
        raise ValueError("Expected the unmodified private intake folder")
    path = output / "receipt.json"
    digest = _digest(path)
    if expected is not None and expected != digest:
        raise ValueError("The receipt does not match the external checksum")
    saved = json.loads(path.read_text(), object_pairs_hook=_unique)
    suite = output / "suite"
    splits = sorted(p.name for p in suite.iterdir() if p.is_dir())
    if splits not in (["dev"], ["dev", "test"]):
        raise ValueError("Missing or unexpected packaged split")
    selected = [r for r in rows if r["split"] in splits]
    by_role = {_key(r): r["clip"] for r in selected}
    sheet = output / "review.csv"
    approved(selected, sheet)
    with sheet.open(encoding="utf-8-sig", newline="") as f:
        labels = {r["clip"]: r for r in csv.DictReader(f)}
    by_clip = {}
    expected_profile = items[0].get("profile", "standard")
    for part in splits:
        check(suite / part)
        packaged = read_index(suite / part)
        check_coverage(packaged, items)
        for row in packaged:
            if (
                row["source"] != "human"
                or row.get("profile", "standard") != expected_profile
                or row["coverage"] != (only or "all")
                or row["split"] != part
            ):
                raise ValueError("Unexpected intake profile")
            clip = by_role[_key(row)]
            by_clip[clip] = (row, suite / part / row["name"] / "environment/input.mp4")
    if set(by_clip) != set(labels) or len({r["sha256"] for r, _ in by_clip.values()}) != len(
        labels
    ):
        raise ValueError("Incomplete or duplicate intake video")
    if folders:
        forms = _read_decisions(decisions, rows, splits)
        files = _sources(folders, set(labels))
        if forms.keys() != files.keys() or forms.keys() != by_clip.keys():
            raise ValueError("Missing reviewed files or decisions")
    first, flags, clips = {}, Counter(), {}
    seen = set()
    with tempfile.TemporaryDirectory() as work:
        for clip, (row, video) in sorted(by_clip.items()):
            sha = saved["clips"][clip]["source_sha256"]
            if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha) or sha in seen:
                raise ValueError("Invalid or reused source")
            seen.add(sha)
            if folders:
                if (
                    any(labels[clip][k] != forms[clip][k] for k in ("participant", *CHECKS))
                    or forms[clip]["sha256"] != sha
                ):
                    raise ValueError("Review does not agree with the original decision")
                source = Path(work) / ("reviewed" + files[clip].suffix.lower())
                candidate = Path(work) / "candidate.mp4"
                shutil.copyfile(files[clip], source)
                if _digest(source) != sha:
                    raise ValueError("Changed source file")
                transcode(source, candidate)
                if inspect_video(candidate) != row["sha256"]:
                    raise ValueError(
                        f"Transcode mismatch for {clip}; check source and FFmpeg build"
                    )
                source.unlink()
                candidate.unlink()
            clips[clip] = {
                "source_sha256": sha,
                "video_sha256": row["sha256"],
                "task": row["name"],
                **_inspect(video, first, clip, flags),
            }
    actual = _completed(selected, sheet.read_bytes(), clips, flags)
    if digest_of(actual) != digest_of(saved):
        raise ValueError("Receipt differs from packaged media, screening or review")
    summary = actual["summary"]
    if "test" in splits or dev_expected is not None:
        prior = _development_digest(selected, labels, clips)
        summary["reconstructed_dev_receipt_sha256"] = prior
    if dev_expected is not None:
        _verify_dev(prior, dev_expected)
        summary["verified_dev_receipt_sha256"] = dev_expected
    if desk is not None:
        summary["screen"] = screen.write_desk(desk, output, clips, selected, split, digest)
    return dict(
        summary,
        receipt_sha256=digest,
        source_replay=bool(folders),
        externally_checked=expected is not None,
    )
