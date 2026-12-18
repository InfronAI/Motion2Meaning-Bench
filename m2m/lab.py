"""Read-only views of the supplementary studies. Keep study media out of task and run lists."""

import hashlib
import json
from functools import lru_cache

from .scenes import public_suite


def published(library, profiles):
    if library.snapshots is None or library.collection is not None:
        return False
    found = {
        (s.info["profile"], s.info["split"]) for s in library.suites.values() if public_suite(s)
    }
    return all((profile, part) in found for profile in profiles for part in ("dev", "test"))


def _word_files():
    from experiments import frame_budget as budget
    from experiments import holdout, holdout_data, holdout_models, holdout_overlap, word_overlap
    from experiments import newwords as study
    from experiments import newwords_data as stimuli
    from experiments import word_diagnosis as extra

    return (
        *stimuli.FIXED,
        stimuli.DATA / "index.jsonl",
        study.SCORES,
        study.REPORT,
        extra.PLAN,
        extra.EXTRA,
        extra.REPORT,
        budget.PLAN,
        budget.SCORES,
        budget.REPORT,
        word_overlap.PLAN,
        word_overlap.REPORT,
        *holdout_data.FIXED,
        holdout_data.DATA / "index.jsonl",
        holdout_models.SCORES,
        holdout.REPORT,
        holdout_overlap.PLAN,
        holdout_overlap.REPORT,
    )


def has_words(library):
    return published(library, ("words-v1",)) and all(
        p.is_file() and p.resolve() == p for p in _word_files()
    )


def _stamp(paths):
    return tuple((s.st_mtime_ns, s.st_size) for s in (p.stat() for p in paths))


def words(library):
    if not has_words(library):
        raise KeyError("No public new-word study")
    return _words(_stamp(_word_files()))


def _clips(rows, folder, files):
    from experiments.transfer_data import video

    clips = []
    for r in rows:
        key = "newwords-" + r["sha256"]
        if key in files:
            raise ValueError("Repeated study clip")
        files[key] = (video(r, folder), r["sha256"], r["mode"] == "write")
        clips.append(
            dict(
                {k: r[k] for k in ("mode", "actor", "text", "altered", "frames", "sha256")},
                name=key,
                fps=2.5 if r["mode"] == "sign" else 30,
                source="synthetic" if r["mode"] == "write" else "public",
            )
        )
    return clips


def _vectors(path, report):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != report["scores_sha256"]:
        raise ValueError("New-word scores changed while reading")
    return [json.loads(line) for line in raw.splitlines()[1:]]


@lru_cache(maxsize=1)
def _words(stamp):
    from experiments import frame_budget as budget
    from experiments import holdout, holdout_data, holdout_models, holdout_overlap, word_overlap
    from experiments import newwords as study
    from experiments import newwords_data as stimuli
    from experiments import word_diagnosis as extra

    report = study.evaluate()
    if study.serialize(report) != study.REPORT.read_text():
        raise ValueError("Changed new-word summary")
    steps = extra.verify()
    control = budget.evaluate()
    if study.serialize(control) != budget.REPORT.read_text():
        raise ValueError("Changed frame-budget summary")
    vectors = budget.SCORES.read_bytes()
    if hashlib.sha256(vectors).hexdigest() != control["scores_sha256"]:
        raise ValueError("Frame-budget scores changed while reading")
    by_training = {}
    for record in map(json.loads, vectors.splitlines()):
        by_training[record["training_sha256"]] = {r["sha256"]: r for r in record["trials"]}
    files = {}
    initial, followup = stimuli.read(), holdout_data.read()
    clips = _clips(initial, stimuli.DATA, files)
    extra_clips = _clips(followup, holdout_data.DATA, files)
    results = holdout.evaluate(initial, followup)
    if study.serialize(results) != holdout.REPORT.read_text():
        raise ValueError("Changed follow-up results")
    # evaluate() validated every entry and recomputed the whole report. Forward the
    # score vectors only from the same bytes, so readers can inspect even tied scores.
    folds = _vectors(study.SCORES, report)
    for fold in folds:
        if budget.included(fold):
            trials = by_training.pop(fold["training_sha256"])
            for row in fold["trials"]:
                row.update(trials[row["sha256"]])
    if by_training:
        raise ValueError("Unmatched frame-budget fit")
    extra_folds = _vectors(holdout_models.SCORES, results)
    if stamp != _stamp(_word_files()):
        raise ValueError("Word-study files changed while loading")
    return {
        "clips": clips,
        "report": report,
        "folds": folds,
        "holdout": {
            "report": results,
            "clips": extra_clips,
            "folds": extra_folds,
            "joint": holdout_overlap.verify(),
        },
        "steps": steps,
        "control": control,
        "overlap": word_overlap.verify(),
    }, files


def word_media(library, key):
    from experiments.transfer_data import digest

    _, files = words(library)
    path, sha, pen = files[key]
    if path.resolve() != path or digest(path) != sha:
        raise ValueError("Changed new-word video")
    return path, sha, pen
