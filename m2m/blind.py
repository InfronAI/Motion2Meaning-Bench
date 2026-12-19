"""Blind, unranked reading studies. One expression and recording role per packet."""

import base64
import hashlib
import html
import json
import random
import re
import secrets
import tempfile
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from . import message_reading, reading_order
from .catalog import MODES, PAIRS, ROOT, check_coverage, messages, read_index
from .crossed import crossed
from .grade import _unique
from .numbers import PROFILE as NUMBER_PROFILE
from .report import digest_of
from .scenes import WORD_BANK

FAMILIES = ("words", "digits")
TEMPLATE = Path(__file__).with_name("templates") / "blind.html"
LABELS = {"lip": "Mandarin lip reading", "write": "Inkless writing", "sign": "Sign language"}
CODE = re.compile(r"[a-f0-9]{32}")


def _load(file):
    return json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=_unique)


def _cases(split, number_suite=None, *, message_suite=None, pairs=PAIRS):
    if split not in ("dev", "test"):
        raise ValueError("Expected dev or test")
    if message_suite is not None:
        if number_suite is not None:
            raise ValueError("Use one private suite per study")
        rows = read_index(message_suite)
        if any(
            r.get("profile", "standard") != "standard"
            or r["coverage"] != "all"
            or r["source"] != "human"
            or r["split"] != split
            for r in rows
        ):
            raise ValueError("Expected complete reviewed human messages in the selected split")
        check_coverage(rows, messages(pairs))
        return {"messages": {r["name"]: dict(r, profile=message_reading.PROFILE) for r in rows}}
    if pairs != PAIRS:
        raise ValueError("A custom catalog requires --message-suite")
    if number_suite is not None:
        rows = read_index(number_suite)
        if any(r.get("profile") != NUMBER_PROFILE or r["split"] != split for r in rows):
            raise ValueError("Expected the selected continuous number split")
        return {"continuous": {r["name"]: r for r in rows}}
    return {f: {r["name"]: r for r in read_index(ROOT / f"tasks-{f}" / split)} for f in FAMILIES}


def _roster(cases):
    for family, rows in cases.items():
        takes = sorted({r["take"] for r in rows.values()})
        for mode, take, slot in product(MODES, takes, range(1, 4)):
            yield family, mode, take, slot


def _filename(packet):
    extra = f"-take{packet['take']}" if packet["family"] in ("continuous", "messages") else ""
    return f"{packet['family']}-{packet['mode']}{extra}-{packet['slot']}"


def _page(packet, cases, split, media_suite=None):
    family, mode = packet["family"], packet["mode"]
    folder = media_suite if media_suite is not None else ROOT / f"tasks-{family}" / split
    items = []
    for code, name in packet["items"].items():
        video = (folder / name / "environment/input.mp4").read_bytes()
        if hashlib.sha256(video).hexdigest() != cases[name]["sha256"]:
            raise ValueError("Media hash mismatch")
        items.append({"id": code, "mp4": base64.b64encode(video).decode("ascii")})
    title = LABELS[mode]
    if family == "messages":
        if mode == "sign":
            title = "Natural Chinese Sign Language"
        data = {"items": items, "packet": packet["id"]}
        return (
            TEMPLATE.with_name("message-reader.html")
            .read_text()
            .replace("@@STYLE@@", TEMPLATE.with_name("field.css").read_text())
            .replace("@@TITLE@@", html.escape(title))
            .replace("@@DATA@@", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c"))
        )
    if mode == "sign":
        title = "Chinese National Sign Language · Sparse frames" if family == "words" else "Taiwan Sign Language · Digits"
    if family == "continuous":
        credit = "Continuous numbers pilot · For authorized independent reviewers only. Do not share or take screenshots."
    elif mode == "write":
        title += " · Orange means pen down, gray means pen up"
        credit = "Synthetic pen · hanzi-writer-data 2.0.1 / Make Me a Hanzi · Arphic Public License"
    else:
        sources = _load(ROOT / "data/scenes/collections.json")
        key = "mandarin" if mode == "lip" else ("tsl" if family == "digits" else "csl_sparse")
        source = sources[key]
        credit = " · ".join(source[k] for k in ("title", "credit", "license", "terms", "change"))
        # Never identify an individual dictionary entry in the reader's packet.
        credit += " " + ("https://tcmb.culture.tw/" if key == "tsl" else source["link"])
        if family == "digits":
            credit += " Multi-digit numbers concatenate individual clips."
    payload = {
        "packet": packet["id"],
        "items": items,
        "bank": list(WORD_BANK) if family == "words" else [],
    }
    return (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("@@TITLE@@", html.escape(title))
        .replace("@@CREDIT@@", html.escape(credit))
        .replace("@@DATA@@", json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c"))
    )


def make_packs(
    output, split="test", *, number_suite=None, message_suite=None, pairs=PAIRS, space_pairs=False
):
    """Write only to a fresh coordinator directory. Distribute individual HTML files."""
    if output.exists() or output.is_symlink():
        raise ValueError("Refusing to overwrite a reader study")
    cases = _cases(split, number_suite, message_suite=message_suite, pairs=pairs)
    media_suite = number_suite or message_suite
    if media_suite is not None:
        from .build import check

        check(media_suite)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "study"
        stage.mkdir(mode=0o700)
        (stage / "responses").mkdir()
        packets, orders = [], {}
        rng = random.SystemRandom()
        for family, mode, take, slot in _roster(cases):
            names = [k for k, r in cases[family].items() if (r["mode"], r["take"]) == (mode, take)]
            if space_pairs:
                role = family, mode, take
                if role not in orders:
                    orders[role] = reading_order.spaced_pages(cases[family], names, rng)
                names = orders[role][slot - 1]
            else:
                rng.shuffle(names)
            packet = {
                "family": family,
                "mode": mode,
                "take": take,
                "slot": slot,
                "id": secrets.token_hex(16),
                "items": {secrets.token_hex(16): name for name in names},
            }
            if space_pairs:
                packet["order"] = reading_order.SPACED
            packets.append(packet)
            file = stage / (_filename(packet) + ".html")
            file.write_text(_page(packet, cases[family], split, media_suite), encoding="utf-8")
        manifest = {"split": split, "cohort": digest_of(cases), "packets": packets}
        _checked_packets(manifest, cases)
        (stage / "coordinator.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        stage.rename(output)
    return {
        "split": split,
        "packets": len(packets),
        "judgments": sum(len(p["items"]) for p in packets),
    }


def _checked_packets(manifest, cases):
    packets = manifest["packets"]
    if not isinstance(packets, list) or not all(isinstance(p, dict) for p in packets):
        raise ValueError("Invalid packet list")
    expected = set(_roster(cases))
    ids = [p.get("id") for p in packets]
    if (
        manifest["cohort"] != digest_of(cases)
        or len(packets) != len(expected)
        or any(not isinstance(i, str) or not CODE.fullmatch(i) for i in ids)
        or len(set(ids)) != len(ids)
        or any(
            type(p.get("slot")) is not int
            or type(p.get("take", 1)) is not int
            or not isinstance(p.get("mode"), str)
            or not isinstance(p.get("family"), str)
            or not isinstance(p.get("items"), dict)
            for p in packets
        )
        or {(p["family"], p["mode"], p.get("take", 1), p["slot"]) for p in packets} != expected
    ):
        raise ValueError("Invalid study roster or cohort")
    for p in packets:
        names = {
            k
            for k, r in cases[p["family"]].items()
            if (r["mode"], r["take"]) == (p["mode"], p.get("take", 1))
        }
        if (
            not all(isinstance(s, str) for s in p["items"].values())
            or set(p["items"].values()) != names
            or len(p["items"]) != len(names)
            or any(not CODE.fullmatch(code) for code in p["items"])
        ):
            raise ValueError("Invalid packet coverage")
    by_id = {p["id"]: p for p in packets}
    if any("order" in p for p in packets):
        reading_order.audit(cases, by_id)
    return by_id


def checked_study(
    study,
    number_suite=None,
    *,
    message_suite=None,
    pairs=PAIRS,
    verify_pages=False,
    page_hashes=None,
):
    """Check the private key, and optionally the exact handouts made from it."""
    key = study / "coordinator.json"
    if key.is_symlink() or not key.is_file():
        raise ValueError("Expected the private coordinator file")
    manifest = _load(key)
    if not isinstance(manifest, dict) or set(manifest) != {"split", "cohort", "packets"}:
        raise ValueError("Invalid study key")
    split = manifest["split"]
    cases = _cases(split, number_suite, message_suite=message_suite, pairs=pairs)
    packets = _checked_packets(manifest, cases)
    if verify_pages or page_hashes is not None:
        for packet in packets.values():
            file = study / (_filename(packet) + ".html")
            if file.is_symlink() or not file.is_file():
                raise ValueError(f"Missing or altered reader page: {file.name}")
            original = file.read_bytes()
            if (
                original
                != _page(
                    packet, cases[packet["family"]], split, number_suite or message_suite
                ).encode()
            ):
                raise ValueError(f"Missing or altered reader page: {file.name}")
            if page_hashes is not None:
                page_hashes[file.name] = hashlib.sha256(original).hexdigest()
            del original
    return split, cases, packets


def _read_responses(folder, packets, *, originals=None):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Expected a response directory")
    responses = {}
    for path in sorted(p for p in folder.iterdir() if p.suffix.lower() == ".json"):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError("Invalid response file")
        content = path.read_bytes()
        doc = json.loads(content.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(doc, dict) or set(doc) != {"packet", "answers"}:
            raise ValueError("Expected a response object with packet and answers")
        pid = doc["packet"]
        if not isinstance(pid, str) or pid not in packets or pid in responses:
            raise ValueError("Unknown or duplicate response packet")
        packet = packets[pid]
        if len(content) > 100_000 and packet["family"] != "messages":
            raise ValueError("Invalid response file")
        answers = doc["answers"]
        if not isinstance(answers, dict) or answers.keys() != packet["items"].keys():
            raise ValueError("Expected one judgment for every clip")
        result = {}
        for code, item in answers.items():
            if (
                not isinstance(item, dict)
                or set(item) != {"value", "note"}
                or not isinstance(item["note"], str)
                or len(item["note"]) > 200
            ):
                raise ValueError("Invalid reader response")
            value = item["value"]
            if packet["family"] == "messages" and value is not None:
                value = message_reading.parse(value)
            elif value is not None and (
                not isinstance(value, str)
                or not (
                    value in WORD_BANK
                    if packet["family"] == "words"
                    else re.fullmatch("[0-9]{1,64}", value)
                )
            ):
                raise ValueError("Provide a word from the bank, digits, or explicit null")
            result[packet["items"][code]] = (value, bool(item["note"].strip()))
        responses[pid] = result
        if originals is not None:
            originals[pid] = content
    return responses


def summarize_readers(study, *, number_suite=None, message_suite=None, pairs=PAIRS):
    split, cases, packets = checked_study(
        study, number_suite, message_suite=message_suite, pairs=pairs
    )
    responses = _read_responses(study / "responses", packets)
    return summarize_votes(split, cases, packets, responses)


def _pair_support(blocks):
    """Compare voting per side with requiring the same two readers on both sides."""
    by_role = defaultdict(Counter)
    by_mode = defaultdict(Counter)
    by_take, by_content = defaultdict(list), defaultdict(list)
    different = []
    for (mode, pair, take), sides in sorted(
        blocks.items(), key=lambda entry: (MODES.index(entry[0][0]), *entry[0][1:])
    ):
        if set(sides) != {"A", "B"}:
            raise ValueError("Each reader must judge both sides in their assigned role")
        (a, left), (b, right) = sides["A"], sides["B"]
        if left.keys() != {1, 2, 3} or left.keys() != right.keys():
            raise ValueError("Expected the same three reader slots on both sides")
        count = sum(left[k] and right[k] for k in left)
        separate = min(sum(left.values()), sum(right.values())) >= 2
        together = count >= 2
        if separate and not together:
            different.append({"mode": mode, "take": take, "tasks": [a, b]})
        for table in (by_role[mode, take], by_mode[mode]):
            table.update(n=1, per_side=int(separate), same_readers=int(together))
            table[f"readers_{count}"] += 1
        by_take[pair, take].append((separate, together))
        by_content[pair].append((separate, together))

    if not by_take or any(len(group) != len(MODES) for group in by_take.values()):
        raise ValueError("Expected all three modes for every pair and take")

    def intersect(groups):
        return {
            "n": len(groups),
            "per_side": sum(all(a for a, _ in group) for group in groups.values()),
            "same_readers": sum(all(b for _, b in group) for group in groups.values()),
        }

    def stats(row):
        return {
            "n": row["n"],
            "per_side": row["per_side"],
            "same_readers": row["same_readers"],
            "histogram": [row[f"readers_{i}"] for i in range(4)],
        }

    return {
        "by_mode": {m: stats(row) for m, row in by_mode.items()},
        "by_role": [
            {"mode": mode, "take": take, **stats(row)} for (mode, take), row in by_role.items()
        ],
        "all_modes": intersect(by_take),
        "all_takes": intersect(by_content),
        "different_majorities": different,
    }


def summarize_votes(split, cases, packets, responses):
    missing = [_filename(p) for k, p in packets.items() if k not in responses]
    report = {
        "split": split,
        "received": len(responses),
        "missing": missing,
        "judgments": sum(map(len, responses.values())),
        "complete": not missing,
    }
    if missing:
        return report  # No selective reporting of a partial panel.
    for family, rows in cases.items():
        groups = defaultdict(list)
        for pid, packet in packets.items():
            if packet["family"] == family:
                for name, value in responses[pid].items():
                    groups[name].append((packet["slot"], *value))
        roles = sorted({(row["mode"], row["take"]) for row in rows.values()})
        by_role = {
            role: Counter(
                judgments=0,
                correct=0,
                unreadable=0,
                agreements=0,
                comparable=0,
                no_majority=0,
                reader_pairs=0,
                correct_pairs=0,
            )
            for role in roles
        }
        majority, review = [], []
        pair_hits = defaultdict(dict)
        for name, row in rows.items():
            votes = groups[name]
            truth = message_reading.reference(row)
            values = [message_reading.choice(v) for _, v, _ in votes]
            readable = [v for v in values if v is not None]
            winner = next((v for v, n in Counter(readable).items() if n >= 2), None)
            tally = by_role[row["mode"], row["take"]]
            tally.update(
                judgments=len(values),
                correct=values.count(truth),
                unreadable=values.count(None),
                no_majority=int(winner is None),
            )
            for a, b in combinations(readable, 2):
                tally["comparable"] += 1
                tally["agreements"] += a == b
            block = pair_hits[row["mode"], row["pair"], row["take"]]
            if row["side"] in block or len(votes) != 3:
                raise ValueError("Repeated side or invalid number of reader judgments")
            block[row["side"]] = (
                name,
                {slot: message_reading.choice(value) == truth for slot, value, _ in votes},
            )
            majority.append(dict(row, valid=int(winner is not None), exact=int(winner == truth)))
            if values.count(truth) != 3 or any(note for _, _, note in votes):
                review.append(
                    {
                        "name": name,
                        "correct": values.count(truth),
                        "unreadable": values.count(None),
                        "distinct": len(set(readable)),
                        "notes": sum(note for _, _, note in votes),
                    }
                )
        support = _pair_support(pair_hits)
        for role in support["by_role"]:
            by_role[role["mode"], role["take"]].update(
                reader_pairs=3 * role["n"],
                correct_pairs=sum(i * n for i, n in enumerate(role["histogram"])),
            )
        by_mode = {mode: Counter() for mode in MODES}
        for (mode, _), counts in by_role.items():
            by_mode[mode].update(counts)
        scores = crossed(majority)
        joint = support["all_modes"]
        if scores["six_of_six"] != {"n": joint["n"], "exact": joint["per_side"]}:
            raise ValueError("Per-side majorities disagree with the crossed score")
        report[family] = {
            "individual": by_mode,
            "majority": scores,
            "pair_support": support,
            "review": review,
        }
        if family == "messages":
            report[family].update(message_reading.details(rows, groups))
        if family in ("continuous", "messages"):
            report[family]["individual_by_take"] = {
                str(t): {m: by_role[m, t] for m in MODES} for t in sorted({v for _, v in roles})
            }
    return report
