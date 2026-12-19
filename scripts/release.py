"""Build v0.5 with the frozen v0.3 benchmark and evidence from v0.4."""

import hashlib
import json
import stat
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import (
    canvas_analysis,
    holdout,
    holdout_data,
    holdout_overlap,
    ink_study,
    newwords_data,
    number_design,
    placement_analysis,
    reading_order,
    screening,
    transfer_data,
    video_inputs,
)
from m2m.build import check, task_files
from m2m.catalog import PAIRS, messages, plan
from m2m.dashboard import Library
from m2m.diagnostics import GESTURE_RUNS
from m2m.inventory import FAMILIES, inventory
from m2m.leaderboard import leaderboard
from m2m.offline import export, payload, write_page
from m2m.scenes import BY_FAMILY
from m2m.supervised import MODELS as SUPERVISED_MODELS
from m2m.supervised import certified
from m2m.tables import markdown, tables
from m2m.web import ASSETS
from scripts.verify_baseline import verify as verify_baseline
from scripts.verify_core import verify as verify_core
from scripts.verify_newwords import verify as verify_newwords
from scripts.verify_transfer import verify as verify_transfer
from scripts.verify_video import verify as verify_video

RELEASE = "Motion2Meaning-Bench-v0.5"
FOLDER = "Motion2Meaning-Bench"
SPLITS = ("dev", "test")
SUITES = set(FAMILIES)
SCENES = [f.removeprefix("tasks-") for f in BY_FAMILY]
ORACLES = {prefix + split + "-oracle" for prefix in ("", "matched-") for split in SPLITS}
ORACLES |= {f"oracle-{family}-{split}" for family in SCENES for split in SPLITS}
EXAMPLE_CONTROL = GESTURE_RUNS[1]
CONTROLS = ORACLES | {"dev-nop", "local-mock-native", EXAMPLE_CONTROL}
MODELS = {
    f"qwen3vl-{variant}{agent}-{split}"
    for variant in ("", "matched-")
    for agent in ("native", "trace", "examples")
    for split in SPLITS
}

MODELS |= {
    f"qwen3vl-{family}-{agent}-{split}"
    for family in SCENES
    for agent in ("native", "board")
    for split in SPLITS
}
SUPERVISED = {name + "-test" for name in SUPERVISED_MODELS}

# Only named public files are eligible. In particular never walk jobs/, private/,
# recordings/, a model cache or an arbitrary directory of published results.
PUBLIC = [
    ".github/workflows/ci.yml",
    ".gitignore",
    "LICENSE",
    "README.md",
    "pyproject.toml",
    "uv.lock",
    "docs/collection.md",
    "docs/studies.md",
    "docs/transfer.md",
    "docs/webui.md",
    "docs/protocol.md",
    "docs/scenes.md",
    "docs/screens/scenes.png",
    "docs/screens/words.png",
    "docs/screens/sign.png",
    "docs/screens/lip.png",
    "docs/screens/gesture.png",
    "docs/screens/tasks.png",
    "docs/screens/compare.png",
    "docs/screens/board.png",
    "docs/screens/runs.png",
    "docs/screens/sync.png",
    "data/pairs.jsonl",
    "data/transfer/index.jsonl",
    "data/replication/index.jsonl",
    "data/conditions/index.jsonl",
    "data/adaptation/index.jsonl",
    "data/scenes/assets.json",
    "data/scenes/collections.json",
    "data/scenes/published.json",
    "data/scenes/national.json",
    *[f"data/scenes/{name}.jsonl" for name in BY_FAMILY],
    *[f"data/classifiers/{name}.json" for name in SUPERVISED_MODELS],
    "data/strokes/ARPHICPL.TXT",
    "data/strokes/medians.json",
    "data/strokes/README.md",
    "data/pilot/messages.jsonl",
    "data/pilot/schedule.jsonl",
    "data/pilot/review.csv",
    "experiments/README.md",
    "experiments/aligned.py",
    "experiments/transfer.py",
    "experiments/transfer_data.py",
    "experiments/transfer_sources.json",
    "experiments/transfer-protocol.md",
    "experiments/transfer_tables.py",
    "experiments/replication.py",
    "experiments/replication-protocol.md",
    "experiments/conditions.py",
    "experiments/conditions-protocol.md",
    "experiments/adaptation.py",
    "experiments/adaptation-protocol.md",
    "experiments/ink-protocol.md",
    "experiments/ink_study.py",
    "experiments/ink.py",
    "experiments/lip_selection.py",
    "experiments/lip_ablation.py",
    "experiments/core_probe.py",
    "experiments/analyze_core.py",
    "experiments/core_tables.py",
    "experiments/choice.py",
    "experiments/choice-protocol.md",
    "experiments/panel.py",
    "experiments/panel_weights.json",
    "experiments/reuse.py",
    "experiments/planning.py",
    "experiments/pen_stress.py",
    "experiments/writing_lab.py",
    "experiments/mlx-requirements.txt",
    "experiments/weights.sha256",
    "experiments/run.py",
    "experiments/ridge.py",
    "experiments/serve_cuda.py",
    "experiments/serve_mlx.py",
    "experiments/stop.yaml",
    "m2m/__init__.py",
    "m2m/examples.json",
    "m2m/language.json",
    "m2m/provenance.py",
    "reports/translation.json",
    "reports/task-versions.json",
    "reports/prompt-evidence.json",
    "reports/control-evidence.json",
    "m2m/__main__.py",
    "m2m/agentic.py",
    "m2m/blind.py",
    "m2m/content.py",
    "m2m/crossed.py",
    "m2m/evidence.py",
    "m2m/numbers.py",
    "m2m/number_design.py",
    "m2m/observations.py",
    "m2m/audit.py",
    "m2m/build.py",
    "m2m/catalog.py",
    "m2m/scenes.py",
    "m2m/compile_scenes.py",
    "m2m/storyboard.py",
    "m2m/inventory.py",
    "m2m/kinematics.py",
    "m2m/motion.py",
    "m2m/ridge_agent.py",
    "m2m/supervised.py",
    "m2m/dashboard.py",
    "m2m/diagnostics.py",
    "m2m/grade.py",
    "m2m/leaderboard.py",
    "m2m/native.py",
    "m2m/offline.py",
    "m2m/prompts.py",
    "m2m/report.py",
    "m2m/stats.py",
    "m2m/synthetic.py",
    "m2m/tables.py",
    "m2m/trace.py",
    "m2m/transfer_view.py",
    "m2m/web.py",
    "m2m/templates/environment/Dockerfile",
    "m2m/templates/solution/solve.sh",
    "m2m/templates/tests/test.sh",
    "m2m/templates/tests/grade_v2.py",
    "m2m/templates/scene.md",
    "m2m/templates/blind.html",
    "m2m/templates/cues.html",
    "m2m/templates/instruction.md",
    "m2m/templates/task.toml.in",
    "m2m/templates/trace-examples.txt",
    "m2m/webui/LICENSE-Lucide",
    "reports/README.md",
    "reports/assessment.md",
    "reports/assessment-data.json",
    "reports/related-work.md",
    "reports/reproduce_assessment.py",
    "reports/review-v0.4.md",
    "reports/transfer.md",
    "reports/transfer.json",
    "reports/transfer-scores.jsonl",
    "reports/transfer-trajectories.json.gz",
    "reports/replication.json",
    "reports/replication-scores.jsonl",
    "reports/conditions.json",
    "reports/conditions-scores.jsonl",
    "reports/adaptation-scores.jsonl",
    "reports/adaptation.json",
    "reports/ink-points.json.gz",
    "reports/ink.json",
    "reports/ink.md",
    "reports/lip-selection.json",
    "reports/lip-ablation.json",
    "reports/core/planning.json",
    "reports/core/reuse.json",
    "reports/core/tables.md",
    *[
        f"reports/core/{prefix}{split}.{ext}"
        for prefix in ("", "intern-", "smol-", "choice-")
        for split in SPLITS
        for ext in ("json", "jsonl")
    ],
    "reports/development.md",
    "reports/writing.md",
    "reports/pen-stress.json",
    "reports/inventory.json",
    "reports/dev-oracle.json",
    "reports/test-oracle.json",
    "reports/controls.json",
    "reports/trajectories.json.gz",
    "reports/leaderboard.json",
    "reports/gesture-example.json",
    "scripts/prime-wheels.sh",
    "scripts/cache_points.py",
    "scripts/replay_media.py",
    "scripts/release.py",
    "scripts/sources.py",
    "scripts/verify_media.py",
    "scripts/verify_baseline.py",
    "scripts/verify_core.py",
    "scripts/verify_transfer.py",
    "scripts/transfer_sources.py",
    "tests/test_transfer.py",
    "tests/test_ink.py",
    "tests/test_sources.py",
    "tests/__init__.py",
    "tests/test_collection.py",
    "tests/test_crossed.py",
    "tests/test_choice.py",
    "tests/test_core.py",
    "tests/test_numbers.py",
    "tests/test_pen.py",
    "tests/test_observations.py",
    "tests/test_dashboard.py",
    "tests/test_diagnostics.py",
    "tests/test_experiments.py",
    "tests/test_harbor.py",
    "tests/test_improvements.py",
    "tests/test_leaderboard.py",
    "tests/test_offline.py",
    "tests/test_protocol.py",
    "tests/test_supervised.py",
    "tests/test_scenes.py",
    "tests/test_variants.py",
    "tests/browser.cjs",
    "tests/ui.test.mjs",
    # Public v0.5 supplements
    "data/holdout/index.jsonl",
    "data/newwords-medians.json",
    "data/newwords/index.jsonl",
    "docs/field.md",
    "docs/newwords.md",
    "docs/video.md",
    "experiments/canvas-protocol.md",
    "experiments/canvas.py",
    "experiments/canvas_analysis.py",
    "experiments/frame-budget.md",
    "experiments/frame_budget.py",
    "experiments/holdout-protocol.md",
    "experiments/holdout-overlap.md",
    "experiments/holdout-sources.jsonl",
    "experiments/holdout.py",
    "experiments/holdout_data.py",
    "experiments/holdout_models.py",
    "experiments/holdout_overlap.py",
    "experiments/initial-protocol.md",
    "experiments/initial.py",
    "experiments/newwords-protocol.md",
    "experiments/newwords-sources.jsonl",
    "experiments/newwords.py",
    "experiments/newwords_data.py",
    "experiments/newwords_models.py",
    "experiments/newwords_tables.py",
    "experiments/number-design-protocol.md",
    "experiments/number_design.py",
    "experiments/placement-protocol.md",
    "experiments/placement.py",
    "experiments/placement_analysis.py",
    "experiments/reading-order-protocol.md",
    "experiments/reading_order.py",
    "experiments/screen-protocol.md",
    "experiments/screening.py",
    "experiments/video-axes.json",
    "experiments/video-checks.md",
    "experiments/video-protocol.md",
    "experiments/video-weights.json",
    "experiments/video_analysis.py",
    "experiments/video_checks.py",
    "experiments/video_inputs.py",
    "experiments/video_mlx.py",
    "experiments/video_receipts.py",
    "experiments/video_tables.py",
    "experiments/word-diagnosis.md",
    "experiments/word_diagnosis.py",
    "experiments/word-overlap.md",
    "experiments/word_overlap.py",
    "m2m/adjudication.py",
    "m2m/field.py",
    "m2m/lab.py",
    "m2m/message_reading.py",
    "m2m/paired_view.py",
    "m2m/panel.py",
    "m2m/pilot.py",
    "m2m/reading_order.py",
    "m2m/screen.py",
    "m2m/templates/adjudicate.html",
    "m2m/templates/capture.html",
    "m2m/templates/field-index.html",
    "m2m/templates/field-review.html",
    "m2m/templates/field.css",
    "m2m/templates/message-reader.html",
    "m2m/templates/moments.js",
    "m2m/templates/panel.html",
    "m2m/templates/screen.html",
    "reports/canvas.json",
    "reports/frame-budget-scores.jsonl",
    "reports/frame-budget.json",
    "reports/holdout-scores.jsonl",
    "reports/holdout.json",
    "reports/holdout-overlap.json",
    "reports/holdout.md",
    "reports/newwords-scores.jsonl",
    "reports/newwords.json",
    "reports/newwords.md",
    "reports/number-design.json",
    "reports/number-design.md",
    "reports/placement.json",
    "reports/reading-order.json",
    "reports/reading-order.md",
    "reports/review-v0.5.md",
    "reports/screen-first-scores.jsonl",
    "reports/screen-first.json",
    "reports/screen-intake-scores.jsonl",
    "reports/screen-intake.json",
    "reports/screen-scores.jsonl",
    "reports/screen.json",
    "reports/screen.md",
    "reports/video-summary.json",
    "reports/video.md",
    "reports/word-diagnosis-scores.jsonl",
    "reports/word-diagnosis.json",
    "reports/word-overlap.json",
    "scripts/verify_newwords.py",
    "scripts/verify_video.py",
    "tests/field.cjs",
    "tests/labs.cjs",
    "tests/rehearse.py",
    "tests/test_canvas.py",
    "tests/test_field.py",
    "tests/test_holdout.py",
    "tests/test_message_reading.py",
    "tests/test_newwords.py",
    "tests/test_panel.py",
    "tests/test_pilot.py",
    "tests/test_reading_order.py",
    "tests/test_screen.py",
    "tests/test_video.py",
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_tables(results, counts):
    # Retain manually written interpretations, but never ship a stale metric table.
    sections = tables(results, counts)
    published = (ROOT / "reports/README.md").read_text()
    blocks = [part for part in published.strip().split("\n\n") if part.startswith("| ")]
    if len(sections) != 6 or blocks != list(sections.values()):
        raise ValueError(
            "Update the six metric tables in reports/README.md using python -m m2m tables"
        )
    dev = tables(results, counts, "dev")
    if (
        len(dev) != 4
        or (ROOT / "reports/development.md").read_text() != markdown(dev, "dev") + "\n"
    ):
        raise ValueError("Regenerate reports/development.md using python -m m2m tables --split dev")


def inputs(library, archive, results):
    files = set(PUBLIC)
    for source in (newwords_data, holdout_data):
        for row in source.read():
            files.add(transfer_data.video(row, source.DATA).relative_to(ROOT).as_posix())
    for model in video_inputs.MODELS:
        files.add(f"reports/canvas/{model}.jsonl")
        files.add(f"reports/placement/{model}.jsonl")
        for part in SPLITS:
            for family in video_inputs.FAMILIES:
                files.add(f"reports/video/{model}-{part}-{family}.jsonl")
    if not all(archive["json"]["/api/data"].get(k) for k in ("newwords", "matched", "transfer")):
        raise ValueError("Missing studies in complete offline archive")
    for folder, rows in transfer_data.datasets():
        for row in rows:
            if "task" not in row:
                files.add(transfer_data.video(row, folder).relative_to(ROOT).as_posix())
    files.update(f"m2m/webui/{file}" for file in ASSETS)
    with tempfile.TemporaryDirectory() as tmp:
        plan(messages(), Path(tmp))
        for file in Path(tmp).iterdir():
            if file.read_bytes() != (ROOT / "data/pilot" / file.name).read_bytes():
                raise ValueError("Expected the public, blank collection plan")
    counts = inventory(library)
    if counts != json.loads((ROOT / "reports/inventory.json").read_text()):
        raise ValueError("Regenerate reports/inventory.json using python -m m2m inventory")
    check_tables(results, counts)
    if len(library.tasks) != 720 or set(library.runs) != CONTROLS | MODELS | SUPERVISED:
        raise ValueError("Expected exactly the v0.3 public catalog and snapshots")
    for suite in library.suites.values():
        folder = suite.folder.relative_to(ROOT)
        reference = None if suite.family in BY_FAMILY else PAIRS
        if (
            suite.family not in SUITES
            or check(suite.folder, reference)
            != counts["catalog"][suite.family][folder.name]["tasks"]
        ):
            raise ValueError(f"Wrong catalog for {folder}")
        audit = suite.info["audit"]
        if audit.get("contact_errors", 0) or (
            suite.family == "tasks-controlled" and audit["pairs_with_different_lengths"]
        ):
            raise ValueError(f"Failed media audit in {folder}")
        files.add(f"reports/audit/{suite.family}-{folder.name}.json")
        files.add(f"{folder}/index.jsonl")
        for name, task in suite.cases.items():
            for relative in [*task_files(task), "environment/input.mp4"]:
                files.add(f"{folder}/{name}/{relative}")
            trace = archive["json"].get("/api/trace/" + name)
            if suite.has_trace(name) != (trace is not None) or (
                trace and len(trace["points"]) != suite.clips[name]["frames"]
            ):
                raise ValueError(f"Missing playback data for {name}")
    observed = {}
    for job in sorted(library.runs):
        files.add(f"reports/runs/{job}.json")
        run = archive["json"]["/api/runs/" + job]
        if run["eligible"] != (job in MODELS | SUPERVISED) or run["state"] != "finished":
            raise ValueError(f"Ineligible model run or incomplete control: {job}")
        if job in ORACLES and (run["passed"] != run["total"] or not run["report"]["complete"]):
            raise ValueError(f"Failed oracle: {job}")
        if job == EXAMPLE_CONTROL:
            comparison = run.get("example_control")
            if not comparison or comparison != json.loads(
                (ROOT / "reports/gesture-example.json").read_text()
            ):
                raise ValueError(
                    "Regenerate reports/gesture-example.json using python -m m2m gesture-contrast"
                )
            if (
                run["agent"] != "m2m-board-left-control"
                or not run["report"]["complete"]
                or run["track"] != "control"
            ):
                raise ValueError("Missing or invalid mirrored-example control")
        elif job in CONTROLS:
            continue
        if job in SUPERVISED:
            if (
                job != run["model"] + "-test"
                or run["track"] != "supervised"
                or not certified(run["model"], library.suites[run["suite"]], run["trials"])
            ):
                raise ValueError(f"Unverified supervised run: {job}")
            continue
        for trial in run["trials"]:
            meta = trial["metadata"]
            if (
                meta["prompt_sha256"] not in run["prompts"]
                or meta["inference"]["visual_tokens"] <= 0
            ):
                raise ValueError(f"Missing prompt or visual tokens in {job}")
            if run["track"] == "agent" or job == EXAMPLE_CONTROL:
                digest = meta["media_sha256"]
                if (
                    not trial.get("verified_image")
                    or observed.setdefault(trial["name"], digest) != digest
                ):
                    raise ValueError(f"Cannot verify exact request image in {job}")
                files.add(f"reports/inputs/{digest}.png")
    if set(observed) != library.tasks.keys():
        raise ValueError("Expected verified request images for every video")
    for relative in files:
        file = ROOT / relative
        if not file.is_file() or file.resolve() != file:
            raise ValueError(f"Missing or non-regular release file: {relative}")
    return sorted(files)


def bundle(destination, files):
    manifest = []
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as package:

        def add(relative, content):
            info = zipfile.ZipInfo(f"{FOLDER}/{relative}", date_time=(2026, 12, 18, 0, 0, 0))
            info.create_system = 3
            flags = 0o755 if relative.endswith(".sh") else 0o644
            info.external_attr = (stat.S_IFREG | flags) << 16
            package.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

        for relative in files:
            content = (ROOT / relative).read_bytes()
            manifest.append(f"{sha(content)}  {relative}\n")
            add(relative, content)
        add("SHA256SUMS", "".join(manifest).encode())
    verify_baseline(destination, require_v05=True)


def main():
    verify_core()
    verify_transfer()
    ink_study.verify()
    verify_newwords()
    holdout.verify()
    holdout_overlap.verify()
    verify_video()
    canvas_analysis.verify()
    placement_analysis.verify()
    screening.verify()
    number_design.verify()
    reading_order.verify()
    library = Library(jobs=None)
    archive = payload(library, include_transfer=True, include_newwords=True, include_matched=True)
    results = leaderboard(library)
    expected_boards = len(library.suites) * 2 + len(
        {family for family, _ in SUPERVISED_MODELS.values()}
    )
    if len(results["boards"]) != expected_boards or results["issues"]:
        raise ValueError("Expected all published tracks")
    if json.loads((ROOT / "reports/leaderboard.json").read_text()) != results:
        raise ValueError(
            "Regenerate reports/leaderboard.json using python -m m2m leaderboard --published"
        )
    files = inputs(library, archive, results)
    out = ROOT / "build" / "v0.5"
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        web = folder / "Motion2Meaning.html"
        write_page(archive, web)
        del archive
        words = folder / "three-ways.html"
        short = folder / "lip-and-tsl.html"
        if export(words, families=["tasks-words"]) != (48, 6):
            raise ValueError("Expected the complete three-way word demo")
        if export(short, families=["tasks-lip", "tasks-sign"]) != (80, 12):
            raise ValueError("Expected complete Mandarin phrase and TSL demos")
        core = folder / "core.html"
        if export(core, families=["tasks-words", "tasks-digits"], open_probes=True) != (144, 12):
            raise ValueError("Expected all three-way tasks and diagnostics")
        transfer = folder / "transfer.html"
        if export(transfer, families=["tasks-words"], open_transfer=True) != (48, 6):
            raise ValueError("Expected complete word transfer study")
        words_study = folder / "newwords.html"
        if export(words_study, families=["tasks-words"], open_newwords=True) != (48, 6):
            raise ValueError("Missing cross-fitted new-word study")
        comparison = folder / "matched.html"
        if export(comparison, families=["tasks-words", "tasks-digits"], open_matched=True) != (
            144,
            12,
        ):
            raise ValueError("Missing two-system matched diagnostics")
        source = folder / (RELEASE + ".zip")
        bundle(source, files)
        artifacts = (web, words, short, core, transfer, words_study, comparison, source)
        manifest = folder / (RELEASE + ".sha256")
        with manifest.open("w", encoding="utf-8") as stream:
            for item in artifacts:
                with item.open("rb") as src:
                    stream.write(f"{hashlib.file_digest(src, 'sha256').hexdigest()}  {item.name}\n")
        for f in (*artifacts, manifest):
            print(f.name, f.stat().st_size, "bytes")
            f.replace(out / f.name)


if __name__ == "__main__":
    main()
