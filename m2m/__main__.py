"""Motion2Meaning dataset tooling. Ranked inference runs through Harbor."""

import argparse
import csv
import json
import subprocess
from pathlib import Path

from .build import build, check
from .catalog import MODES, PAIRS, ROOT, collection_progress, messages, plan, read_index, schedule
from .inventory import FAMILIES
from .report import report, sanity
from .scenes import BY_FAMILY


def parser():
    cli = argparse.ArgumentParser(prog="python -m m2m")
    commands = cli.add_subparsers(dest="command", required=True)
    for name, summary in (
        ("plan", "Write the private collection schedule and a blank review sheet"),
        ("sanity", "Measure an always-A control over a task split or the collection plan"),
        ("synth", "Build the synthetic writing pilot from stroke medians"),
        ("pack", "Convert reviewed human recordings into two Harbor splits"),
    ):
        cmd = commands.add_parser(name, help=summary)
        source = cmd.add_mutually_exclusive_group() if name == "sanity" else cmd
        source.add_argument("--pairs", type=Path, default=PAIRS)
        if name == "sanity":
            source.add_argument(
                "--suite", type=Path, help="Use a packaged split, such as tasks-words/test"
            )
        if name != "sanity":
            cmd.add_argument("output", type=Path)
        if name in ("plan", "pack"):
            cmd.add_argument(
                "--mode", choices=MODES, help="Collect one modality instead of all three"
            )
        if name == "synth":
            cmd.add_argument(
                "--controlled", action="store_true", help="Match durations within each pair"
            )
            cmd.add_argument(
                "--kinematic",
                action="store_true",
                help="Omit orange stylus contact marker; require shadow/kinematic cues",
            )
        if name == "pack":
            cmd.add_argument("--recordings", type=Path, required=True)
            cmd.add_argument("--review", type=Path, required=True)
    numbers = commands.add_parser("number-plan", help="Plan a private continuous number study")
    numbers.add_argument("folder", type=Path)
    numbers.add_argument(
        "--balanced",
        action="store_true",
        help="Stratify repeats, zeros, digit counts and positions",
    )
    audit_numbers = commands.add_parser(
        "number-audit", help="Verify private cues and summarize number coverage without answers"
    )
    audit_numbers.add_argument("folder", type=Path)
    audit_numbers.add_argument("--expected", help="Require an independently held catalog SHA-256")
    audit_numbers.add_argument(
        "--require-balanced", action="store_true", help="Require the stratified pilot design"
    )
    collect = commands.add_parser("number-pack", help="Pack approved continuous number recordings")
    collect.add_argument("folder", type=Path)
    collect.add_argument("output", type=Path)
    collect.add_argument("--recordings", type=Path, required=True)
    collect.add_argument("--dev-only", action="store_true", help="Require only the reviewed pilot")
    blind = commands.add_parser(
        "blind", help="Create three independent reader packs per task and mode"
    )
    blind.add_argument("output", type=Path)
    blind.add_argument("--split", choices=("dev", "test"), default="test")
    blind.add_argument(
        "--space-pairs",
        action="store_true",
        help="Vary A/B order across readers and separate pairs on pages of six or more clips",
    )
    readers = commands.add_parser(
        "readers", help="Check returned packets and analyze complete panels"
    )
    readers.add_argument("study", type=Path)
    panel = commands.add_parser("panel", help="Audit private handouts, assignments and returns")
    panel.add_argument("study", type=Path)
    panel.add_argument("--init", action="store_true", help="Create a blank roster.csv once")
    panel.add_argument(
        "--freeze", action="store_true", help="Bind a complete assignment before the first return"
    )
    panel.add_argument(
        "--assignment", help="Require this independently kept assignment SHA-256 before importing"
    )
    panel.add_argument("--desk", action="store_true", help="Refresh the private panel.html")
    panel.add_argument("--inbox", type=Path, help="Import an entire folder of new JSON returns")
    panel.add_argument(
        "--audit-plan",
        type=Path,
        help="Recheck the packaged intake and reader/performer separation",
    )
    panel.add_argument(
        "--expected", help="External intake receipt SHA-256 to verify with --audit-plan"
    )
    panel.add_argument(
        "--dev-panel",
        nargs=2,
        metavar=("STUDY", "SHA256"),
        help="Recheck a completed development panel and exclude its readers from test roles",
    )
    panel.add_argument(
        "--adjudicate",
        action="store_true",
        help="Generate organizer-only issue review once the panel is complete",
    )
    panel.add_argument(
        "--decisions", type=Path, help="Validate saved organizational decisions for this panel"
    )
    for sub in (blind, readers, panel):
        source = sub.add_mutually_exclusive_group()
        source.add_argument(
            "--number-suite", type=Path, help="Use a reviewed continuous number split"
        )
        source.add_argument("--message-suite", type=Path, help="Use reviewed three-mode messages")
        sub.add_argument("--pairs", type=Path, default=PAIRS, help="Custom long-message catalog")
    kit = commands.add_parser("field-kit", help="Make local capture and review pages for one split")
    kit.add_argument("plan", type=Path)
    kit.add_argument("output", type=Path)
    kit.add_argument("--split", choices=("dev", "test"), default="dev")
    kit.add_argument(
        "--verify", action="store_true", help="Check all existing pages without writing"
    )
    receive = commands.add_parser("intake", help="Check hash-bound returns, optionally build tasks")
    receive.add_argument("plan", type=Path)
    receive.add_argument("--recordings", type=Path, required=True, action="append")
    receive.add_argument("--decisions", type=Path, required=True, action="append")
    receive.add_argument(
        "--include-test", action="store_true", help="Process dev and test together"
    )
    receive.add_argument(
        "--output", type=Path, help="Build a complete block in a new private folder"
    )
    receipt = commands.add_parser("verify-intake", help="Recheck a private intake and its receipt")
    receipt.add_argument("plan", type=Path)
    receipt.add_argument("output", type=Path)
    receipt.add_argument("--expected", help="Compare with the SHA-256 kept separately at intake")
    receipt.add_argument(
        "--screen", type=Path, help="Write a private review HTML outside this intake"
    )
    receipt.add_argument(
        "--split", choices=("dev", "test"), default="dev", help="Split visible on --screen"
    )
    receipt.add_argument("--recordings", type=Path, action="append")
    receipt.add_argument("--decisions", type=Path, action="append")
    for sub in (receive, receipt):
        sub.add_argument(
            "--dev-expected",
            help="For a combined intake, compare against the earlier dev receipt SHA-256",
        )
    for sub in (kit, receive, receipt):
        sub.add_argument("--pairs", type=Path, default=PAIRS, help="Custom long-message catalog")
    scene = commands.add_parser("scene", help="Compile a licensed public benchmark")
    scene.add_argument("family", choices=BY_FAMILY)
    scene.add_argument("output", type=Path)
    source = scene.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--originals", type=Path, help="Verified media root matching data/scenes/assets.json"
    )
    source.add_argument(
        "--packaged", type=Path, help="Existing family containing frozen MP4 inputs"
    )
    verify = commands.add_parser("check", help="Validate a Harbor split and every packaged input")
    verify.add_argument("suite", type=Path)
    source = verify.add_mutually_exclusive_group()
    source.add_argument("--number-plan", type=Path)
    source.add_argument(
        "--pairs", type=Path, help="Check every expected group against a frozen catalog"
    )
    commands.add_parser(
        "gesture-contrast",
        help="Verify the two archived gesture example prompts and compare model answers",
    )
    commands.add_parser("inventory", help="Check public sources, split separation and counts")
    tables = commands.add_parser(
        "tables", help="Recompute cross-scene Markdown tables from published results"
    )
    tables.add_argument("--split", choices=("dev", "test"), default="test")
    audit = commands.add_parser("audit", help="Audit decoding, timing and synthetic pen strokes")
    audit.add_argument("suite", type=Path)
    evaluate = commands.add_parser("report", help="Report a single Harbor job, including misses")
    evaluate.add_argument("suite", type=Path)
    evaluate.add_argument("job", type=Path)
    offline = commands.add_parser(
        "offline", help="Bundle published media and snapshots into one HTML page"
    )
    offline.add_argument("output", type=Path)
    start = offline.add_mutually_exclusive_group()
    start.add_argument("--open-probes", action="store_true", help="Open at the diagnostic tables")
    start.add_argument(
        "--open-transfer", action="store_true", help="Include and open the word transfer study"
    )
    start.add_argument(
        "--open-newwords", action="store_true", help="Include and open the held-out new-word study"
    )
    start.add_argument(
        "--open-matched", action="store_true", help="Include and open the matched-frame comparison"
    )
    offline.add_argument(
        "--family",
        action="append",
        choices=FAMILIES,
        help="Include one published task family with both splits (repeatable, default: all)",
    )
    web = commands.add_parser("web", help="Open the local task, experiment and leaderboard UI")
    progress = commands.add_parser(
        "progress", help="Summarize local collection and review progress"
    )
    progress.add_argument("plan", type=Path)
    progress.add_argument("--recordings", type=Path, required=True)
    web.add_argument("--plan", type=Path, help="Opt in to aggregate counts from a local pilot plan")
    web.add_argument("--recordings", type=Path, help="Recording directory for the selected plan")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--no-snapshots", action="store_true", help="Display only local Harbor runs")
    board = commands.add_parser("leaderboard", help="Export the web ranking by cohort and track")
    sources = board.add_mutually_exclusive_group()
    sources.add_argument(
        "--published", action="store_true", help="Recompute only published snapshots"
    )
    sources.add_argument(
        "--no-snapshots", action="store_true", help="Use only local Harbor results"
    )
    export = commands.add_parser("archive", help="Save a portable, re-scorable public run")
    export.add_argument("runs", nargs="+", metavar="JOB")
    export.add_argument("--output", type=Path, default=ROOT / "reports/runs")
    compare = commands.add_parser(
        "compare", help="Run paired McNemar significance and bootstrap delta CI between two runs"
    )
    compare.add_argument("left")
    compare.add_argument("right")
    analyze = commands.add_parser(
        "analyze", help="Inspect content clusters and crossed outcomes of a complete job"
    )
    analyze.add_argument("run", metavar="JOB")
    for sub in (compare, analyze):
        sources = sub.add_mutually_exclusive_group()
        sources.add_argument(
            "--published", action="store_true", help="Use published snapshots only"
        )
        sources.add_argument(
            "--no-snapshots", action="store_true", help="Use local Harbor runs only"
        )
    for sub in (web, export, board, compare, analyze):
        sub.add_argument(
            "--suite", action="append", type=Path, help="Dataset root or split. Repeatable."
        )
        sub.add_argument("--jobs", type=Path, default=ROOT / "jobs")
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command == "number-plan":
            from .numbers import make_plan

            print(json.dumps(make_plan(args.folder, balanced=args.balanced), indent=2))
        elif args.command == "number-audit":
            from .numbers import audit_plan

            coverage = audit_plan(
                args.folder, expected=args.expected, require_balanced=args.require_balanced
            )
            print(json.dumps(coverage, indent=2))
        elif args.command == "number-pack":
            from .numbers import read_plan

            count = build(
                read_plan(args.folder),
                args.output,
                args.recordings,
                args.folder / "review.csv",
                dev_only=args.dev_only,
            )
            print(f"{count} private Harbor tasks in {args.output}")
        elif args.command in ("field-kit", "intake", "verify-intake"):
            from .field import field_kit, intake, recheck

            if args.command == "field-kit":
                result = field_kit(
                    args.plan, args.output, split=args.split, pairs=args.pairs, verify=args.verify
                )
            elif args.command == "verify-intake":
                result = recheck(
                    args.plan,
                    args.output,
                    expected=args.expected,
                    dev_expected=args.dev_expected,
                    folders=args.recordings,
                    decisions=args.decisions,
                    desk=args.screen,
                    split=args.split,
                    pairs=args.pairs,
                )
            else:
                result = intake(
                    args.plan,
                    args.recordings,
                    args.decisions,
                    output=args.output,
                    include_test=args.include_test,
                    dev_expected=args.dev_expected,
                    pairs=args.pairs,
                )
            print(json.dumps(result, indent=2))
        elif args.command == "panel":
            from .panel import coordinate

            result = coordinate(
                args.study,
                number_suite=args.number_suite,
                message_suite=args.message_suite,
                pairs=args.pairs,
                init=args.init,
                freeze=args.freeze,
                assignment=args.assignment,
                inbox=args.inbox,
                desk=args.desk,
                audit_plan=args.audit_plan,
                expected=args.expected,
                dev_panel=args.dev_panel,
                adjudicate=args.adjudicate,
                decisions=args.decisions,
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command in ("blind", "readers"):
            from .blind import make_packs, summarize_readers

            source = {
                "number_suite": args.number_suite,
                "message_suite": args.message_suite,
                "pairs": args.pairs,
            }
            result = (
                make_packs(args.output, args.split, space_pairs=args.space_pairs, **source)
                if args.command == "blind"
                else summarize_readers(args.study, **source)
            )
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "scene":
            from .compile_scenes import compile_scene

            count = compile_scene(
                args.family, args.output, originals=args.originals, packaged=args.packaged
            )
            print(f"{count} Harbor tasks in {args.output}")
        elif args.command == "inventory":
            from .dashboard import Library
            from .inventory import inventory

            result = inventory(Library(jobs=None, snapshots=None))
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "tables":
            from .dashboard import Library
            from .inventory import inventory
            from .leaderboard import leaderboard
            from .tables import markdown, tables

            library = Library(jobs=None)
            sections = tables(leaderboard(library), inventory(library), args.split)
            print(markdown(sections, args.split))
        elif args.command == "gesture-contrast":
            from .dashboard import Library
            from .diagnostics import GESTURE_RUNS

            library = Library(roots=[ROOT / "tasks-gesture/dev"], jobs=None)
            library.refresh()
            if set(GESTURE_RUNS) - library.runs.keys():
                raise ValueError("Both published gesture example runs are required")
            result = library.run_detail(GESTURE_RUNS[0]).get("example_control")
            if not result:
                raise ValueError("Cannot verify gesture example prompts, settings and inputs")
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "progress":
            print(json.dumps(collection_progress(args.plan, args.recordings), indent=2))
        elif args.command == "offline":
            from .offline import export

            n, runs = export(
                args.output,
                families=args.family,
                open_probes=args.open_probes,
                open_transfer=args.open_transfer,
                open_newwords=args.open_newwords,
                open_matched=args.open_matched,
            )
            print(f"{n} tasks, {runs} archived runs in {args.output}")
        elif args.command == "web":
            from .dashboard import SNAPSHOTS
            from .web import serve

            if bool(args.plan) != bool(args.recordings):
                cli.error("Set both --plan and --recordings to monitor a local collection")
            collection = (args.plan, args.recordings) if args.plan else None
            serve(
                args.suite,
                args.jobs,
                args.port,
                None if args.no_snapshots else SNAPSHOTS,
                collection,
            )
        elif args.command == "leaderboard":
            from .dashboard import SNAPSHOTS, Library
            from .leaderboard import leaderboard

            library = Library(
                args.suite,
                None if args.published else args.jobs,
                None if args.no_snapshots else SNAPSHOTS,
            )
            print(json.dumps(leaderboard(library), indent=2, ensure_ascii=False, allow_nan=False))
        elif args.command == "archive":
            from .dashboard import Library

            library = Library(args.suite, args.jobs, snapshots=None)
            library.refresh()
            for run in args.runs:
                print(library.export(run, args.output))
        elif args.command in ("compare", "analyze"):
            from .dashboard import SNAPSHOTS, Library
            from .stats import compare_runs

            library = Library(
                args.suite,
                None if args.published else args.jobs,
                None if args.no_snapshots else SNAPSHOTS,
            )
            if args.command == "compare":
                result = compare_runs(library, args.left, args.right)
            else:
                library.refresh()
                run = library.run_detail(args.run)
                if "content_interval" not in run:
                    raise ValueError("Only a finished, complete job can be analyzed")
                result = {
                    k: run.get(k)
                    for k in ("id", "suite", "track", "eligible", "content_interval", "crossed")
                }
            print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        elif args.command == "check":
            if args.number_plan:
                from .catalog import check_coverage
                from .numbers import read_plan

                check_coverage(read_index(args.suite), read_plan(args.number_plan))
            print(f"{check(args.suite, args.pairs)} verified Harbor tasks")
        elif args.command == "sanity":
            rows = read_index(args.suite) if args.suite else schedule(messages(args.pairs))
            print(json.dumps(sanity(rows), indent=2, ensure_ascii=False))
        elif args.command == "audit":
            from .audit import audit

            print(json.dumps(audit(args.suite), indent=2, ensure_ascii=False))
        elif args.command == "report":
            print(json.dumps(report(args.suite, args.job), indent=2, ensure_ascii=False))
        else:
            items = messages(args.pairs)
            if args.command == "plan":
                counts = plan(items, args.output, args.mode)
                print(f"{len(items)} messages, {sum(counts.values())} clips")
                for (split, mode), count in sorted(counts.items()):
                    print(split, mode, count)
            else:
                count = build(
                    items,
                    args.output,
                    getattr(args, "recordings", None),
                    getattr(args, "review", None),
                    getattr(args, "mode", None),
                    controlled=getattr(args, "controlled", False),
                    kinematic=getattr(args, "kinematic", False),
                )
                print(f"{count} Harbor tasks in {args.output}")
    except (OSError, ValueError, KeyError, csv.Error, subprocess.CalledProcessError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
