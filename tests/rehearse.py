"""Run python -m tests.rehearse for a full 684-position mechanical check.

Only generate color cards and automatic replies within a disposable folder. No study
path is ever accepted. The synthetic reviews must never become human evidence.
"""

import argparse
import csv
import json
import subprocess
import tempfile
from pathlib import Path

from m2m.blind import make_packs
from m2m.catalog import check_coverage, messages, plan, read_index
from m2m.field import CHECKS, FORM, _digest, field_kit, intake, read_collection, recheck
from m2m.numbers import make_plan
from m2m.panel import CHECKS as P
from m2m.panel import coordinate
from tests.test_panel import write_roster


def demo_read(study, split, path, family, dev_panel=None, *, space_pairs=False):
    suite = {("number_suite" if family == "continuous" else "message_suite"): path}
    records = read_index(path)
    n = len(records)
    pack = make_packs(study, split, space_pairs=space_pairs, **suite)
    assert pack["judgments"] == 3 * n
    info = coordinate(study, init=True, desk=True, **suite)
    assert not info["ready"] and "analysis" not in info and info["judgments"] == 0
    assert info["order"]["design"] == ("spaced-v1" if space_pairs else "shuffle")
    if space_pairs:
        for role in info["order"]["by_role"]:
            assert role["same_first"] == 0
            if role["pairs"] >= 6:
                assert not role["adjacent"] and not role["one_between"]
    with (study / "roster.csv").open(encoding="utf-8-sig") as s:
        rows = list(csv.DictReader(s))
    for i, row in enumerate(rows):
        row.update(reader=f"testOnly_{split}_{i}", **dict.fromkeys(P, "yes"))
    write_roster(study, rows)
    suite.update(
        audit_plan=study.parent / "plan",
        expected=_digest(path.parent.parent / "receipt.json"),
        dev_panel=dev_panel,
    )
    locked = coordinate(study, freeze=True, **suite)
    suite.update(assignment=locked["assignment"]["sha256"])
    inbox = study / "inbox"
    inbox.mkdir()
    gold = {r["name"]: r for r in records}
    pairs = sorted({r["pair"] for r in records})
    for i, packet in enumerate(json.loads((study / "coordinator.json").read_text())["packets"]):
        answers = {}
        for code, name in packet["items"].items():
            r = gold[name]
            right = (r["pair"], r["take"], r["mode"], r["side"]) not in [
                (pairs[0], 1, "lip", "A"),
                (pairs[1], 2, "sign", "B"),
            ]
            value = (
                r["facts"][r["target"]]
                if family == "continuous"
                else {"text": r["text"], "facts": {"否定": "0", **r["facts"]}}
            )
            answers[code] = {"value": value if right else None, "note": ""}
        (inbox / (packet["id"] + ".json")).write_text(
            json.dumps({"packet": packet["id"], "answers": answers})
        )
        if not i:
            stat = coordinate(study, inbox=inbox, desk=True, **suite)
            assert not stat["ready"] and stat["received"] == 1 and "analysis" not in stat
            (inbox / (packet["id"] + ".json")).unlink()
    end = coordinate(
        study,
        inbox=inbox,
        desk=True,
        adjudicate=True,
        **suite,
    )
    assert end["adjudication"]["issues"] == n
    assert end["intake"]["externally_checked"]
    assert end["assignment"]["externally_checked"]
    if dev_panel:
        assert end["development"]["panel_sha256"] == dev_panel[1]
        assert end["development"]["readers"] == (18 if family == "continuous" else 27)
        print("earlier development panel and non-overlap checked", family, flush=True)
    if family == "continuous":
        agg = end["analysis"][family]["number_errors"]["all"]
        assert agg["clips"] == n and agg["no_majority"] == 2 and agg["exact"] == n - 2
        assert agg["both_correct"] == n // 2 - 2 and not agg["both_wrong"]
    assert end["ready"] and end["judgments"] == 3 * n
    tally = end["analysis"][family]
    assert end["order"] == info["order"]
    order = tally["by_order"]
    assert sum(r["first_correct"] + r["later_correct"] for r in order) == 3 * (n - 2)
    if space_pairs:
        assert sum(r["comparable"] for r in order) == n
        assert all(r["delta_pp"] == 0 for r in order)
    support = tally["pair_support"]
    assert not support["different_majorities"]
    assert support["all_modes"] == {"n": n // 6, "per_side": n // 6 - 2, "same_readers": n // 6 - 2}
    assert support["all_takes"]["same_readers"] == len(pairs) - 2
    for role in support["by_role"]:
        assert sum(role["histogram"]) == role["n"]
        assert role["histogram"][1:3] == [0, 0]
    if family == "continuous":
        assert tally["individual_by_take"]["1"]["lip"]["unreadable"] == 3
        assert tally["individual_by_take"]["2"]["sign"]["unreadable"] == 3
        joint = tally["majority"]["paired_takes"]
        assert joint["all_cells"]["both"] == n // 12 - 2
        assert joint["all_cells"]["first_only"] == joint["all_cells"]["second_only"] == 1
    else:
        assert tally["majority"]["three_way"]["exact"] == n // 3 - 2
        assert tally["majority"]["six_of_six"]["exact"] == n // 6 - 2
        assert sum(r["majority_target_hits"] for r in tally["by_dimension"].values()) == n - 2
        assert sum(r["majority_facts_hits"] for r in tally["by_dimension"].values()) == n - 2
        assert (
            tally["transcription"]["lip"]["exact"] == n - 3
            and tally["transcription"]["write"]["exact"] == n
        )
        assert set(tally["transcription"]) == {"lip", "write"}
    print("Test-only reading", family, split, len(rows), 3 * n, "OK", flush=True)
    return study, end["panel_sha256"]


def exercise(family, *, balanced=False, space_pairs=False):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / "plan"
        if family == "continuous":
            make_plan(folder, balanced=balanced)
        else:
            plan(messages(), folder)
        expected = (96, 288) if family == "continuous" else (84, 216)
        items, rows, _ = read_collection(folder)
        forms = []
        folders = []
        prior = None
        dev_panel = None
        for split, n in zip(["dev", "test"], expected):
            kit = field_kit(folder, root / f"kit-{split}", split=split)
            assert kit["planned"] == n
            assert field_kit(folder, root / f"kit-{split}", split=split, verify=True) == dict(
                kit, verified=True
            )
            raw = root / split
            raw.mkdir()
            folders.append(raw)
            entries = {}
            for i, r in enumerate(rows):
                if r["split"] != split:
                    continue
                color = f"0x{(i * 91771) % 16777216:06x}"
                path = raw / (r["clip"] + ".mp4")
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-nostdin",
                        "-f",
                        "lavfi",
                        "-i",
                        f"color=c={color}:s=320x320:r=25",
                        "-frames:v",
                        "4",
                        "-threads",
                        "1",
                        "-c:v",
                        "libx264",
                        str(path),
                    ],
                    check=True,
                )
                entries[r["clip"]] = {
                    "participant": r["actor"],
                    "sha256": _digest(path),
                    **dict.fromkeys(CHECKS, "yes"),
                }
            form = root / (split + ".json")
            form.write_text(
                json.dumps(
                    {
                        "version": FORM,
                        "plan": kit["plan_sha256"],
                        "split": split,
                        "entries": entries,
                    }
                )
            )
            forms.append(form)
            out = root / ("pilot" if split == "dev" else "full")
            count = expected[0] if split == "dev" else sum(expected)
            print("begin", family, split, count, flush=True)
            stat = intake(
                folder, folders, forms, output=out, include_test=split == "test", dev_expected=prior
            )
            assert stat["complete"] and stat["checked"] == count
            print("packaged", family, split, count, stat["warnings"], flush=True)
            assert len((out / "review.csv").read_text().splitlines()) == count + 1
            desk = root / f"screen-{split}.html"
            checks = recheck(
                folder,
                out,
                expected=stat["receipt_sha256"],
                desk=desk,
                split=split,
                dev_expected=prior,
            )
            if prior:
                assert (
                    stat["verified_dev_receipt_sha256"]
                    == checks["verified_dev_receipt_sha256"]
                    == prior
                )
                print("earlier development receipt matched", family, flush=True)
            assert checks["externally_checked"]
            assert checks["screen"] == {"split": split, "clips": n, "flagged": n, "moments": 0}
            page = desk.read_text()
            assert {r["clip"] for r in rows if r["clip"] in page} == set(entries)
            assert page.count("environment/input.mp4") == n
            print("offline recheck OK", family, split, flush=True)
            assert recheck(folder, out, folders=folders, decisions=forms)["source_replay"]
            print("original recheck OK", family, split, flush=True)
            path = out / "suite" / split
            rec = read_index(path)
            check_coverage(rec, items)
            assert len(rec) == n
            if split == "dev":
                prior = stat["receipt_sha256"]
                previous = rec
                assert not (out / "suite/test").exists()
            else:
                assert previous == read_index(out / "suite/dev")
            dev_panel = demo_read(
                root / ("read-" + split), split, path, family, dev_panel, space_pairs=space_pairs
            )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Exercise requires assertions enabled")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--balanced", action="store_true", help="Use stratified numbers")
    cli.add_argument("--space-pairs", action="store_true", help="Use spaced reader orders")
    args = cli.parse_args()
    print("Test-only layouts", vars(args), flush=True)
    for experiment in ("continuous", "messages"):
        exercise(experiment, balanced=args.balanced, space_pairs=args.space_pairs)
    print("PASS. Disposable mechanical test only. All fixture studies discarded.")
