"""Independent people and renderer settings for the word transfer study."""

import argparse
import json
from pathlib import Path

from experiments import aligned, transfer
from experiments.transfer_data import HELD_OUT, REPLICA, digest, read, video
from m2m import motion
from m2m.catalog import MODES, ROOT
from m2m.grade import _unique
from m2m.kinematics import detect

RAW = ROOT / "reports/replication-scores.jsonl"
REPORT = ROOT / "reports/replication.json"
METHODS = (
    *transfer.METHODS,
    "extended_temporal",
    "extended_pooled",
    "specialized",
    "specialized_shuffle",
)
BALANCED = {**HELD_OUT, "lip": tuple(p for p in HELD_OUT["lip"] if p != "Fwml")}


def header():
    return {
        "primary": transfer.header(),
        "index_sha256": digest(REPLICA / "index.jsonl"),
        "protocol_sha256": digest(Path(__file__).with_name("replication-protocol.md")),
        "aligned_sha256": digest(Path(aligned.__file__)),
        "selection_sha256": digest(ROOT / "reports/lip-selection.json"),
    }


def fit(rows):
    if any(r["split"] not in ("dev", "test") for r in rows):
        raise ValueError("Replication data cannot be used for training")
    models = {}
    for mode in MODES:
        part = [r for r in rows if r["mode"] == mode]
        dev = transfer.fit([r for r in part if r["split"] == "dev"])
        extended = transfer.fit(part, expanded=True)
        labels = [r["text"] for r in part]
        if mode == "write":
            specialist = aligned.fit_pen([video(r) for r in part], labels)
        elif mode == "lip":
            templates = [
                aligned.lip_template(
                    aligned.trim(aligned.mouth_series(aligned.lip_frames(video(r))))
                )
                for r in part
            ]
            specialist = aligned.fit_lips(templates, labels)
        else:
            specialist = extended["pooled"]
        models[mode] = dev, extended, specialist
    return models


def predict(models, mode, path):
    """Only the current clip and modality, no actor, answer choices or labels."""
    dev, extended, specialist = models[mode]
    frames = motion.decode(path)
    scores = transfer.predict(dev, frames)
    for variant in ("temporal", "pooled"):
        scores["extended_" + variant] = transfer.category_scores(extended[variant], frames)
    if mode == "sign":
        data, scorer = frames, transfer.category_scores
    elif mode == "lip":
        data = aligned.lip_frames(path)

        def scorer(model, images):
            return aligned.lip_scores(model, aligned.mouth_series(images))
    else:
        data, scorer = list(detect(path)), aligned.pen_scores
    if len(frames) != len(data):
        raise ValueError("Decoders disagree on the frame count")
    scores["specialized"] = scorer(specialist, data)
    scores["specialized_shuffle"] = scorer(specialist, transfer.shuffled_frames(data))
    if (
        mode == "sign"
        and not scores["specialized"] == scores["specialized_shuffle"] == scores["extended_pooled"]
    ):
        raise ValueError("Unexpected order sensitivity for the pooled model")
    return scores, len(frames)


def records():
    models = fit(read())
    stamps = {}
    for mode, (dev, extended, specialist) in models.items():
        stamps[mode] = {
            "original": {k: transfer.fingerprint(v) for k, v in dev.items()},
            "extended": transfer.fingerprint(extended),
            "specialized": transfer.fingerprint(specialist),
        }
    yield dict(header(), models=stamps)
    for r in read(replication=True):
        scores, count = predict(models, r["mode"], video(r, REPLICA))
        if r["frames"] != count:
            raise ValueError("Unexpected replication frame count")
        yield {"sha256": r["sha256"], "scores": scores}


def trials(raw=RAW):
    entries = iter(json.loads(s, object_pairs_hook=_unique) for s in raw.read_text().splitlines())
    stamp = next(entries)
    models = stamp.pop("models")
    with transfer.RAW.open() as stream:
        original = json.loads(next(stream), object_pairs_hook=_unique)["models"]
    if stamp != header() or set(models) != set(MODES):
        raise ValueError("Changed replication protocol")
    for mode, m in models.items():
        if (
            set(m) != {"original", "extended", "specialized"}
            or m["original"] != original[mode]
            or any(
                len(m[k]) != 64 or len(bytes.fromhex(m[k])) != 32
                for k in ("extended", "specialized")
            )
        ):
            raise ValueError("Unexpected replication model")
    return transfer.score_cases(read(replication=True), entries, METHODS)


def cohort(samples, sensitivity=False):
    if sensitivity:
        return [r for r in samples if r["pair"] != "w03"], HELD_OUT
    return [r for r in samples if r["actor"] != "Fwml"], BALANCED


def evaluate(raw=RAW):
    samples = trials(raw)
    speech = [r for r in samples if r["mode"] == "lip"]
    report = {
        "score_sha256": digest(raw),
        "clips": len(samples),
        "verified_lip": {
            "n": len(speech),
            **{
                scope: {
                    m: sum(r["answers"][m][scope] == r["text"] for r in speech) for m in METHODS
                }
                for scope in ("full", "options")
            },
        },
    }
    for group in ("balanced", "sensitivity"):
        cases, people = cohort(samples, sensitivity=group == "sensitivity")
        report[group] = {
            "test": len(cases),
            "words": len({r["text"] for r in cases}),
            "results": {
                scope: {m: transfer.summarize(cases, m, scope, people) for m in METHODS}
                for scope in ("full", "options")
            },
        }
    return report


def verify(refit=False):
    result = evaluate()
    if transfer.line(json.loads(REPORT.read_text(), object_pairs_hook=_unique)) != transfer.line(
        result
    ):
        raise ValueError("Outdated replication summary")
    if refit:
        from experiments.lip_selection import validate

        selection = json.loads(
            (ROOT / "reports/lip-selection.json").read_text(), object_pairs_hook=_unique
        )
        if validate() != selection:
            raise ValueError("Development selection has changed")
        for i, (new, expected) in enumerate(
            zip(records(), RAW.read_text().splitlines(), strict=True)
        ):
            if transfer.line(new) != expected:
                raise ValueError(f"Replication refit disagrees at record {i}")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    subs = cli.add_subparsers(dest="command", required=True)
    subs.add_parser("predict").add_argument("output", type=Path)
    subs.add_parser("score").add_argument("--input", type=Path, default=RAW)
    subs.add_parser("verify").add_argument("--refit", action="store_true")
    args = cli.parse_args()
    if args.command == "predict":
        with args.output.open("x", encoding="utf-8") as stream:
            for r in records():
                print(transfer.line(r), file=stream, flush=True)
    elif args.command == "score":
        print(json.dumps(evaluate(args.input), indent=2, ensure_ascii=False, allow_nan=False))
    else:
        result = verify(args.refit)
        print(f"Verified {result['clips']} replication clips, balanced and sensitivity analyses")


if __name__ == "__main__":
    main()
