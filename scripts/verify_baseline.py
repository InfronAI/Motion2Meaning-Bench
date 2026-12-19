"""Verify a public ZIP without extraction, including continuity of tasks and research evidence."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

# Computed from Motion2Meaning-Bench-v0.3.zip, SHA-256
# d4a78c3816160a11694f4dc748b3042bdc72241c133bb8483d6c404ee2fb8fe3.
PREFIX = "Motion2Meaning-Bench/"
FROZEN = "7024d1f1c420e1063140bfb8cec88faf79d902b7ba4951eff2e345e0e18e0b3a"
BOARD = "5ac0f5827e50fda893a0a81423249685fd067219fc99b0fc9100151257f6ff23"
ADDED_DIAGNOSTICS = (
    "text_only_cer",
    "fenced_recoverable_valid",
    "fenced_recoverable_exact",
    "confidence_intervals",
)


# English packages have distinct hashes. Keep every original release pin
# intact and verify each archive against one complete set of fingerprints.
ENGLISH = {
    "tasks": "b767f9fabdb896b5697d56fa0b73dff3a157871c99f294ae7b7340a8568df4ba",
    "v04": "a4282bb1c81b19c18d6f922c53dfc79e82ffab32fc0f6ab6a896d92d9825f469",
    "v05": "3aa9bc1cf515a7df76bee65bafe96f0d0ece587bf3873c6b90f7c21976440471",
    "board": "0685d05dd3f19b5cd348ba920ff684af9ca8f65697978454540ec2754f321590",
    "provenance": "6f20960f74d304b9675613550418a550538ea4ecc522836ebafc8c613651bae6"
}
VERSION_FILES = [
    "reports/translation.json",
    "reports/task-versions.json",
    "reports/prompt-evidence.json",
    "reports/control-evidence.json",
    "m2m/language.json",
    "m2m/examples.json"
]


def frozen(name):
    return name.startswith(
        (
            "tasks/",
            "tasks-",
            "data/strokes/",
            "data/scenes/",
            "data/classifiers/",
            "data/pilot/",
            "reports/inputs/",
            "reports/runs/",
            "reports/audit/",
        )
    ) or name in {
        "data/pairs.jsonl",
        "reports/controls.json",
        "reports/dev-oracle.json",
        "reports/test-oracle.json",
        "reports/gesture-example.json",
        "reports/inventory.json",
        "reports/trajectories.json.gz",
    }


# Measured from Motion2Meaning-Bench-v0.4.zip, SHA-256
# a9ca7ac552e59f759fbac39543b2b9162264d9a69192ebdbe66926581624f679.
FROZEN_V04 = "f357a00b913975b45aabcf7c6124f0a69ab24125a64499fc9674aae53a5bb1f1"
EVIDENCE_V04 = {
    "experiments/adaptation-protocol.md",
    "experiments/choice-protocol.md",
    "experiments/conditions-protocol.md",
    "experiments/ink-protocol.md",
    "experiments/panel_weights.json",
    "experiments/replication-protocol.md",
    "experiments/transfer-protocol.md",
    "experiments/transfer_sources.json",
    "reports/adaptation-scores.jsonl",
    "reports/adaptation.json",
    "reports/assessment-data.json",
    "reports/assessment.md",
    "reports/conditions-scores.jsonl",
    "reports/conditions.json",
    "reports/development.md",
    "reports/ink-points.json.gz",
    "reports/ink.json",
    "reports/ink.md",
    "reports/leaderboard.json",
    "reports/lip-ablation.json",
    "reports/lip-selection.json",
    "reports/pen-stress.json",
    "reports/related-work.md",
    "reports/replication-scores.jsonl",
    "reports/replication.json",
    "reports/reproduce_assessment.py",
    "reports/review-v0.4.md",
    "reports/transfer-scores.jsonl",
    "reports/transfer-trajectories.json.gz",
    "reports/transfer.json",
    "reports/transfer.md",
    "reports/writing.md",
}


def frozen_v04(name):
    return (
        frozen(name)
        or name.startswith(
            (
                "data/adaptation/",
                "data/conditions/",
                "data/replication/",
                "data/transfer/",
                "reports/core/",
            )
        )
        or name in EVIDENCE_V04
    )


def check_v04(lines, expected=FROZEN_V04):
    previous = [line for line in lines if frozen_v04(line[66:-1].decode("utf-8"))]
    if hashlib.sha256(b"".join(previous)).hexdigest() != expected:
        raise ValueError("Archived experiment inputs or results differ from v0.4")
    return len(previous)


# Additional release evidence. Keep these pins separate from the full ZIP so
# documentation and viewer fixes cannot silently replace results or training data.
FROZEN_V05 = "fcbee302c62edf8d362c007a6849445f4a9d5fbb4f39c80a974f7a0029d61d25"
EVIDENCE_V05 = {
    "data/newwords-medians.json",
    *(
        f"experiments/{stem}-protocol.md"
        for stem in ("canvas", "holdout", "initial", "newwords", "placement", "screen", "video")
    ),
    "experiments/frame-budget.md",
    "experiments/holdout-sources.jsonl",
    "experiments/holdout-overlap.md",
    "experiments/number-design-protocol.md",
    "experiments/reading-order-protocol.md",
    "experiments/newwords-sources.jsonl",
    "experiments/video-axes.json",
    "experiments/video-checks.md",
    "experiments/video-weights.json",
    "experiments/word-diagnosis.md",
    "experiments/word-overlap.md",
    *(
        f"reports/{stem}{suffix}"
        for stem in (
            "frame-budget",
            "holdout",
            "newwords",
            "screen",
            "screen-first",
            "screen-intake",
            "word-diagnosis",
        )
        for suffix in (".json", "-scores.jsonl")
    ),
    "reports/canvas.json",
    "reports/holdout-overlap.json",
    "reports/number-design.json",
    "reports/reading-order.json",
    "reports/placement.json",
    "reports/video-summary.json",
    "reports/word-overlap.json",
}
FOLDERS_V05 = (
    "data/holdout/",
    "data/newwords/",
    "reports/canvas/",
    "reports/placement/",
    "reports/video/",
)


def check_v05(lines, expected=FROZEN_V05):
    extra = []
    for line in lines:
        name = line[66:-1].decode("utf-8")
        if name in EVIDENCE_V05 or name.startswith(FOLDERS_V05):
            extra.append(line)
    if hashlib.sha256(b"".join(extra)).hexdigest() != expected:
        raise ValueError("Changed v0.5 protocols, samples, inference logs or results")
    return len(extra)


def check_board(raw, expected=BOARD):
    """Remove only known additions at the row diagnostics level, preserving row order."""
    board = json.loads(raw)
    for group in board["boards"]:
        for row in group["rows"]:
            for key in ADDED_DIAGNOSTICS:
                row["diagnostics"].pop(key, None)
    canonical = json.dumps(board, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical.encode()).hexdigest() != expected:
        raise ValueError("Published leaderboard differs from v0.3 outside the added diagnostics")


def verify(path, *, require_v04=False, require_v05=False):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or any(
            not name.startswith(PREFIX)
            or name != str(PurePosixPath(name))
            or ".." in PurePosixPath(name).parts
            or "\\" in name
            or "\n" in name
            for name in names
        ):
            raise ValueError("Noncanonical release paths or duplicate files")
        manifest = archive.read(PREFIX + "SHA256SUMS")
        lines, original = [], []
        for name in sorted(names):
            relative = name.removeprefix(PREFIX)
            if relative == "SHA256SUMS":
                continue
            with archive.open(name) as item:
                digest = hashlib.file_digest(item, "sha256").hexdigest()
            line = f"{digest}  {relative}\n".encode()
            lines.append(line)
            if frozen(relative):
                original.append(line)
        if b"".join(lines) != manifest:
            raise ValueError("ZIP files do not match their ordered SHA256SUMS")
        pin_tasks, pin_v04, pin_v05, pin_board = FROZEN, FROZEN_V04, FROZEN_V05, BOARD
        if PREFIX + "reports/translation.json" in names:
            sources = [line for line in lines if line[66:-1].decode() in VERSION_FILES]
            if hashlib.sha256(b"".join(sources)).hexdigest() != ENGLISH["provenance"]:
                raise ValueError("English version metadata has changed")
            pin_tasks, pin_v04 = ENGLISH["tasks"], ENGLISH["v04"]
            pin_v05, pin_board = ENGLISH["v05"], ENGLISH["board"]
        if hashlib.sha256(b"".join(original)).hexdigest() != pin_tasks:
            raise ValueError("Frozen tasks, inputs, or evidence differ from v0.3")
        check_board(archive.read(PREFIX + "reports/leaderboard.json"), pin_board)
        current = require_v05 or PREFIX + "reports/review-v0.5.md" in names
        if current or require_v04 or PREFIX + "reports/review-v0.4.md" in names:
            print(
                f"Verified {check_v04(lines, pin_v04)} frozen files from v0.4, including the full leaderboard"
            )
        if current:
            print(f"Verified {check_v05(lines, pin_v05)} new v0.5 evidence files")
    print(f"Verified {len(lines)} files including {len(original)} frozen files and all v0.3 scores")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument(
        "--require-v04",
        action="store_true",
        help="Also require the v0.4 evidence and complete leaderboard",
    )
    parser.add_argument(
        "--require-v05",
        action="store_true",
        help="Also require the v0.4 evidence and the v0.5 protocols, media and experiment results",
    )
    args = parser.parse_args()
    verify(args.archive, require_v04=args.require_v04, require_v05=args.require_v05)
