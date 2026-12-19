"""Post-hoc condition augmentation with isolated training actors. Never part of ranking."""

from m2m.grade import KEYS
import argparse
import json
from pathlib import Path

from experiments import aligned, conditions, ink_study, replication, transfer
from experiments.transfer_data import ADDITIONAL, ALTERED, PARTS, REPLICA, digest, read, video
from m2m import motion
from m2m.catalog import ROOT
from m2m.grade import _unique
from m2m.scenes import WORD_BANK

RAW = ROOT / "reports/adaptation-scores.jsonl"
REPORT = ROOT / "reports/adaptation.json"
METHODS = ("arc_only", "mixed", "routed")
MODALITIES = ("lip", "sign")


def header():
    return {
        "first": replication.header(),
        "additional_sha256": digest(ADDITIONAL / "index.jsonl"),
        "initial_scores_sha256": digest(replication.RAW),
        "altered_scores_sha256": digest(conditions.RAW),
        "pen_sha256": digest(ink_study.REPORT),
        "protocol_sha256": digest(Path(__file__).with_name("adaptation-protocol.md")),
    }


def training(rows, added):
    permitted = {m: {a for s in PARTS.values() for a in s[m]} for m in MODALITIES}
    if (
        not rows
        or not added
        or any(r["split"] not in PARTS for r in rows)
        or any(r["split"] != "training" for r in added)
    ):
        raise ValueError("Incorrect training split")
    source = {r["sha256"]: r for r in rows if r["mode"] in MODALITIES}
    if set(source) != {r["original_sha256"] for r in added} or len(source) != len(added):
        raise ValueError("Unmatched training views")
    for r in added:
        original = source[r["original_sha256"]]
        if r["actor"] not in permitted[r["mode"]] or any(
            r[k] != original[k] for k in ("mode", "actor", "pair", "text", "side")
        ):
            raise ValueError("Unexpected training actor or label")
    return list(source.values()) + added


def fit():
    rows = training(read(), read(training=True))
    models = {}
    for mode in MODALITIES:
        pool = [r for r in rows if r["mode"] == mode]
        samples = []
        for r in pool:
            path = video(r, ADDITIONAL) if r["split"] == "training" else video(r)
            if mode == "lip":
                frames = aligned.lip_frames(path)
                samples.append(aligned.lip_template(aligned.trim(aligned.mouth_series(frames))))
            else:
                frames = motion.decode(path)
                samples.append(frames)
            if len(frames) != r["frames"]:
                raise ValueError("Changed training video")
        for method in ("mixed", "routed"):
            ids = [i for i, r in enumerate(pool) if method == "mixed" or r["split"] == "training"]
            inputs = [samples[i] for i in ids]
            labels = [pool[i]["text"] for i in ids]
            if set(labels) != set(WORD_BANK):
                raise ValueError("Missing training word")
            if mode == "lip":
                model = aligned.fit_lips(inputs, labels)
            else:
                stamp = transfer.fingerprint([pool[i]["sha256"] for i in ids])
                model = motion.fit(inputs, [{KEYS["meaning"]: word} for word in labels], "pooled", stamp)
                if [r[KEYS["meaning"]] for r in model["classes"]] != list(WORD_BANK):
                    raise ValueError("Expected standard class order")
            models[mode, method] = model
    return models


def records():
    models = fit()
    stamps = {f"{m}-{k}": transfer.fingerprint(v) for (m, k), v in models.items()}
    yield dict(header(), models=stamps)
    for altered in (False, True):
        rows = read(altered=True) if altered else replication.cohort(read(replication=True))[0]
        for r in rows:
            mode = r["mode"]
            if mode not in MODALITIES:
                continue
            path = video(r, ALTERED if altered else REPLICA)
            if mode == "lip":
                features, score = aligned.mouth_series(aligned.lip_frames(path)), aligned.lip_scores
            else:
                features, score = motion.decode(path), transfer.category_scores
            if len(features) != r["frames"]:
                raise ValueError("Changed input")
            methods = ("mixed", "routed") if altered else ("mixed",)
            yield {
                "sha256": r["sha256"],
                "scores": {k: score(models[mode, k], features) for k in methods},
            }


def trials(raw=RAW):
    entries = iter(json.loads(s, object_pairs_hook=_unique) for s in raw.read_text().splitlines())
    stamp = next(entries)
    models = stamp.pop("models")
    if (
        stamp != header()
        or models.keys() != {f"{m}-{k}" for m in MODALITIES for k in ("mixed", "routed")}
        or any(len(v) != 64 or len(bytes.fromhex(v)) != 32 for v in models.values())
    ):
        raise ValueError("Unexpected adaptation protocol")
    words = json.loads(ink_study.REPORT.read_text(), object_pairs_hook=_unique)["words"]
    old, _ = replication.cohort(replication.trials())
    new = conditions.trials()
    for group, rows in (("uniform", old), ("retimed", new)):
        # Exactly the same held-out videos receive the same pen prediction in each intervention.
        pen = {r["sha256"]: r for r in words[group]["trials"]}
        targets = [r for r in rows if r["mode"] in MODALITIES]
        scored = transfer.score_cases(
            targets,
            [next(entries) for _ in targets],
            ("mixed", "routed") if group == "retimed" else ("mixed",),
        )
        updates = {r["sha256"]: r["answers"] for r in scored}
        for r in rows:
            answers = r["answers"]
            if r["mode"] == "write":
                p = pen.pop(r["sha256"])
                if (
                    p["text"] != r["text"]
                    or p["predictions"]["frame"] != answers["specialized"]["full"]
                ):
                    raise ValueError("Pen observation mismatch")
                for method in METHODS:
                    answers[method] = {"full": p["predictions"]["arc"]}
            else:
                updates_for_clip = updates[r["sha256"]]
                for method in METHODS:
                    value = updates_for_clip.get(method, answers["specialized"])
                    answers[method] = {"full": value["full"]}
        if pen:
            raise ValueError("Unexpected extra pen prediction")
    if next(entries, None) is not None:
        raise ValueError("Unexpected extra scores")
    return conditions.align(old, new)


def evaluate(raw=RAW):
    pairs = trials(raw)
    return {
        "status": "post_hoc",
        "score_sha256": digest(raw),
        "original": {
            m: transfer.summarize([a for a, _ in pairs], m, "full", replication.BALANCED)
            for m in METHODS
        },
        "changed": {
            m: transfer.summarize([b for _, b in pairs], m, "full", replication.BALANCED)
            for m in METHODS
        },
        "changes": {m: conditions.compare(pairs, m, "full") for m in METHODS},
    }


def verify(refit=False):
    result = evaluate()
    if transfer.line(result) != transfer.line(
        json.loads(REPORT.read_text(), object_pairs_hook=_unique)
    ):
        raise ValueError("Outdated adaptation outcomes")
    if refit:
        for i, (row, expected) in enumerate(
            zip(records(), RAW.read_text().splitlines(), strict=True)
        ):
            if transfer.line(row) != expected:
                raise ValueError(f"Adaptation refit differs at record {i}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="command", required=True)
    cmd.add_parser("predict").add_argument("output", type=Path)
    cmd.add_parser("score").add_argument("--input", type=Path, default=RAW)
    cmd.add_parser("verify").add_argument("--refit", action="store_true")
    args = parser.parse_args()
    if args.command == "predict":
        with args.output.open("x", encoding="utf-8") as stream:
            for row in records():
                print(transfer.line(row), file=stream, flush=True)
    elif args.command == "score":
        print(transfer.line(evaluate(args.input)))
    else:
        verify(args.refit)
        print("Verified adaptation controls")
