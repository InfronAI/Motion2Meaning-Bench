"""Offline release checks. Run from the source workspace with Harbor 0.28.0."""

import argparse
import csv
import hashlib
import json
import re
import runpy
import subprocess
import sys
import tomllib
import zipfile
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from harbor.cli.publish import _resolve_paths
from harbor.models.dataset.manifest import DatasetManifest
from harbor.publisher.packager import Packager
from score import report, summarize

from build import FAMILIES, HERE, KEYS, NAME, ORG, ROOT, translated

SECRET = re.compile(
    rb"hf_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-[a-zA-Z0-9_-]{22,}|/Users/|/home/[^/]+/|(?:^|/)private/"
)
DATA = {
    "language.json",
    "reference.json",
    "gold.json",
    "vocabulary.json",
    "medians.json",
    "credits.json",
}


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False).encode()


def paths(base):
    files = {}
    for p in base.rglob("*"):
        if p.is_symlink() or p.name.startswith(".") and p.name != ".gitattributes":
            raise ValueError(f"Unexpected release path {p}")
        if p.is_file():
            files[p.relative_to(base).as_posix()] = p
            if p.suffix in (".mp4", ".zip", ".png", ".parquet"):
                continue
            raw = p.read_bytes()
            if SECRET.search(raw):
                raise ValueError(f"Possible secret or local path in {p.name}")
            if p.name not in DATA and not raw.isascii():
                raise ValueError(f"Non-English release text in {p}")
    return files


def files_and_digests(folder, hf):
    files = paths(folder)
    view = paths(hf)
    with zipfile.ZipFile(hf / (NAME + ".zip")) as package:
        assert len(package.namelist()) == len(files)
        assert set(package.namelist()) == {NAME + "/" + k for k in files}
        for k, f in files.items():
            key = NAME + "/" + k
            assert package.read(key) == f.read_bytes(), k
            if f.suffix == ".sh":
                assert (package.getinfo(key).external_attr >> 16) & 0o111
    sums = (hf / "SHA256SUMS").read_text().splitlines()
    assert {l[66:] for l in sums} == set(view) - {"SHA256SUMS"}
    for line in sums:
        assert hashlib.sha256(view[line[66:]].read_bytes()).hexdigest() == line[:64]
    for k in files.keys() & view.keys() - {"README.md"}:
        assert files[k].read_bytes() == view[k].read_bytes()
    for base in (hf, folder):
        md = (base / "README.md").read_text()
        assert "](concept.png)" in md and (base / "concept.png").read_bytes().startswith(b"\x89PNG")
        for link in re.findall(r"\]\(([^)]+)\)", md):
            assert link.startswith("https://") or (base / link).is_file()
    print("Matched all", len(files), "Harbor files to ZIP and checked", len(view), "Hub files")
    tasks, datasets, *_ = _resolve_paths([folder])
    assert datasets == [folder.resolve()] and len(tasks) == 720
    manifest = DatasetManifest.from_toml_file(folder / "dataset.toml")
    assert manifest.dataset.name == f"{ORG}/{NAME}"
    assert manifest.unique_task_count == manifest.task_count == 720
    assert {f.path for f in manifest.files} == {n for n in files if "/" not in n} - {
        "dataset.toml",
        "README.md",
    }
    assert all(
        "sha256:" + Packager.compute_file_hash(folder / file.path) == file.digest
        for file in manifest.files
    )
    assert {t.short_name for t in manifest.tasks} == {p.name for p in tasks}
    for ref in manifest.tasks:
        path = folder / ref.short_name
        digest, selection = Packager.compute_content_hash(path)
        assert "sha256:" + digest == ref.digest
        assert set(selection) == {p.resolve() for p in path.rglob("*") if p.is_file()}
    print(
        "Harbor publish discovery, files and content digests verified",
        manifest.compute_content_hash(),
    )


def check_task(task, source, row):
    name = task.name
    cfg = tomllib.loads((task / "task.toml").read_text())
    assert cfg["task"]["name"] == f"{ORG}/{name}"
    assert (
        cfg["environment"]["network_mode"] == "no-network"
        and cfg["verifier"]["environment_mode"] == "separate"
    )
    assert cfg["agent"]["user"] == "participant"
    assert cfg["metadata"]["family"] == row["family"] and cfg["metadata"]["split"] == row["split"]
    assert cfg["artifacts"] == ["/app/output/answer.json"]
    env = task / "environment"
    allow = {"input.mp4", "Dockerfile"}
    if row["family"] in ("words", "gesture", "syllables"):
        allow.add("vocabulary.json")
    assert {p.name for p in env.iterdir()} == allow
    clip = (env / "input.mp4").read_bytes()
    assert hashlib.sha256(clip).hexdigest() == row["media_sha256"]
    assert clip == (source / "environment/input.mp4").read_bytes()
    assert (task / "tests/grade.py").read_bytes() == (HERE / "grade.py").read_bytes()
    assert (task / "solution/SOURCES.md").stat().st_size > 160
    for script in ("solution/solve.sh", "tests/test.sh"):
        assert (task / script).read_bytes() == (source / script).read_bytes()
    gold = json.loads((source / "tests/gold.json").read_bytes())
    new = json.loads((task / "tests/gold.json").read_bytes())
    assert translated(gold) == new
    reference = (task / "solution/reference.json").read_bytes()
    assert json.loads(reference) == {k: new[k] for k in ("text", "facts")}
    score = runpy.run_path(str(task / "tests/grade.py"))["score"]
    result = score(new, reference)
    assert (
        result["valid"] == result["exact"] == result["target_hit"] == result["text_exact"] == 1
    ), name
    for bad in (
        b"",
        b"[]",
        b"{}",
        b"x" * 16385,
        b'{"text":"a","text":"b","facts":{}}',
        b'{"text":"ok","facts":{"undeclared":"x"}}',
        b'{"text":"","facts":{}}',
    ):
        assert score(new, bad)["valid"] == 0
    assert score(new, b'{"text":"ok","facts":{}}')["exact"] == 0
    return gold, new, score, reference


def replay(records):
    old_score = runpy.run_path(str(ROOT / "m2m/grade.py"))["score"]
    n = 0
    valid = 0
    for archive in sorted((ROOT / "reports/runs").glob("*.json")):
        for t in json.loads(archive.read_bytes())["run"]["trials"]:
            original, new, grade, _ = records[t["name"]]
            raw = t["answer"].encode()
            original_score = old_score(original, raw)
            assert original_score == t["metrics"], (archive.name, t["name"])
            if original_score["valid"]:
                reply = json.loads(raw)
                reply["facts"] = {KEYS[k]: v for k, v in reply["facts"].items()}
                raw = encoded(reply)
                valid += 1
            assert grade(new, raw) == original_score, (archive.name, t["name"])
            n += 1
    print(f"Replayed {n} archived submissions, renamed fact fields in {valid}, all metrics matched")


def check_results(rows):
    for part, clips, pairs, messages in [("dev", 196, 98, 12), ("test", 524, 262, 36)]:
        selected = [r for r in rows if r["split"] == part]
        for fixed in (None, "A", "B"):
            wins = {r["task_id"]: int(fixed is None or fixed == r["side"]) for r in selected}
            output = summarize(selected, wins)
            assert output["clips"] == {
                "total": clips,
                "correct": clips if fixed is None else clips // 2,
            }
            assert output["pairs"] == {"total": pairs, "correct": pairs if fixed is None else 0}
            assert output["three_way_messages"] == {
                "total": messages,
                "correct": messages if fixed is None else messages // 2,
            }
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        catalog = base / "catalog.csv"
        with catalog.open("w") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        for r in rows:
            sub = base / r["task_id"]
            sub.mkdir()
            data = {
                "task_name": "infronai/" + r["task_id"],
                "verifier_result": {"rewards": {"reward": 1}},
            }
            (sub / "result.json").write_text(json.dumps(data))
        assert report(catalog, base, None)["test"]["pairs"]["correct"] == 262
        data["exception_info"] = {"error": "test"}
        (sub / "result.json").write_text(json.dumps(data))
        assert report(catalog, base, None)[rows[-1]["split"]]["failed_trials_included_as_zero"] == 1

        def reject():
            try:
                report(catalog, base, None)
            except ValueError:
                return
            raise ValueError("Expected a rejected job")

        (sub / "result.json").unlink()
        reject()
        data["task_name"] = "infronai/" + rows[0]["task_id"]
        (sub / "result.json").write_text(json.dumps(data))
        reject()
    print("Both splits passed full-score, fixed-side, failure, missing and duplicate controls")


def verify(root, media):
    folder = root / "harbor" / NAME
    files_and_digests(folder, root / "huggingface" / NAME)
    folders = {v: k for k, v in FAMILIES.items()}
    with (folder / "catalog.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert (
        len(rows)
        == len({r["task_id"] for r in rows})
        == len({r["media_sha256"] for r in rows})
        == 720
    )
    records = {}
    spec = {}
    for row in rows:
        name = row["task_id"]
        origin = ROOT / folders[row["family"]] / row["split"]
        if origin not in spec:
            spec[origin] = {
                q["name"]: q
                for q in map(json.loads, (origin / "index.jsonl").read_text().splitlines())
            }
        source = spec[origin][name]
        assert all(str(source[k]) == row[k] for k in ("split", "mode", "pair", "side", "take"))
        task = folder / name
        records[name] = check_task(task, origin / name, row)
        if media:
            raw = subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_streams",
                    "-of",
                    "json",
                    str(task / "environment/input.mp4"),
                ]
            )
            (stream,) = json.loads(raw)["streams"]
            assert (
                stream["codec_type"] == "video"
                and stream["codec_name"] == "h264"
                and int(stream["nb_frames"]) > 0
            )
    side_a = {}
    for r in rows:
        if r["side"] == "A":
            side_a[(r["family"], r["pair"], r["take"], r["mode"])] = records[r["task_id"]][-1]
    sides = Counter()
    for r in rows:
        _, new, grade, _ = records[r["task_id"]]
        ref = side_a[r["family"], r["pair"], r["take"], r["mode"]]
        sides[r["side"]] += grade(new, ref)["exact"]
    assert sides == {"A": 360, "B": 0}, sides
    print(
        "Passed 720 references and 5,760 rejection cases. Fixed A scored 360/720 and 0/360 pairs."
    )
    if media:
        print("ffprobe verified 720 single-stream silent H.264 videos")
    replay(records)
    check_results(rows)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--media", action="store_true")
    args = parser.parse_args()
    verify(args.root, args.media)
