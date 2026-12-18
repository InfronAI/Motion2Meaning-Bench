"""Post-hoc sensitivity of lip predictions to localization, boundary trimming and warping."""

import json
from itertools import product

from PIL import Image

from experiments import aligned, replication, transfer
from experiments.transfer_data import REPLICA, read, video
from m2m.catalog import ROOT
from m2m.grade import _unique
from m2m.scenes import WORD_BANK

OUTPUT = ROOT / "reports/lip-ablation.json"
LOCAL = ("center", "located")
TRIM = ("full", "trim")
BAND = (0, 4)


def features(path):
    frames = aligned.lip_frames(path)
    center = []
    for frame in frames:
        # The same 60 x 34 area as the main pipeline, at the image center.
        crop = frame.crop((30, 23, 90, 57))
        center.append(
            tuple(
                layer.resize(size, Image.Resampling.BILINEAR).tobytes()
                for layer in (crop.convert("L"), aligned.chroma(crop))
                for size in ((5, 3), (10, 6))
            )
        )
    out = {}
    for region, seq in zip(LOCAL, (center, aligned.mouth_series(frames)), strict=True):
        for name, sub in zip(TRIM, (seq, aligned.trim(seq)), strict=True):
            out[region, name] = aligned.lip_template(sub)
    return out


def run():
    train = [r for r in read() if r["mode"] == "lip"]
    test = [r for r in read(replication=True) if r["mode"] == "lip"]
    train_features = [features(video(r)) for r in train]
    test_features = [features(video(r, REPLICA)) for r in test]
    labels = [r["text"] for r in train]
    original = {
        r["sha256"]: r["scores"]["specialized"]
        for r in map(json.loads, replication.RAW.read_text().splitlines()[1:])
    }
    hits = {r["sha256"]: {} for r in test}
    for loc, trim, band in product(LOCAL, TRIM, BAND):
        bank = [x[loc, trim] for x in train_features]
        matrix = [[aligned.distance(x, y, band) for x in bank] for y in bank]
        model = aligned.fit_distances(matrix, labels)
        for r, seq in zip(test, test_features, strict=True):
            values = aligned.distance_scores(
                model, [aligned.distance(seq[loc, trim], ref, band) for ref in bank]
            )
            if (loc, trim, band) == ("located", "trim", 4) and values != original[r["sha256"]]:
                raise ValueError(
                    "Full feature pipeline no longer agrees with the original experiment"
                )
            hits[r["sha256"]][f"{loc}-{trim}-{band}"] = transfer.winner(
                dict(zip(WORD_BANK, values, strict=True))
            )
    return {"status": "post_hoc", "predictions": hits, "counts": counts(test, hits)}


def counts(rows, hits):
    if set(hits) != {r["sha256"] for r in rows}:
        raise ValueError("Mismatched lip ablation input")
    out = {}
    for loc, trim, band in product(LOCAL, TRIM, BAND):
        key = f"{loc}-{trim}-{band}"
        matches = [r for r in rows if hits[r["sha256"]][key] == r["text"]]
        out[key] = {
            "balanced": sum(r["actor"] != "Fwml" for r in matches),
            "sensitivity": sum(r["pair"] != "w03" for r in matches),
            "all": len(matches),
        }
    return out


def verify(refit=False):
    data = json.loads(OUTPUT.read_text(), object_pairs_hook=_unique)
    cases = [r for r in replication.trials() if r["mode"] == "lip"]
    preds = data["predictions"]
    expected = counts(cases, preds)
    if data != {"status": "post_hoc", "counts": expected, "predictions": preds}:
        raise ValueError("Changed lip ablation counts")
    for r in cases:
        p = preds[r["sha256"]]
        if (
            p.keys() != expected.keys()
            or any(x not in (None, *WORD_BANK) for x in p.values())
            or p["located-trim-4"] != r["answers"]["specialized"]["full"]
        ):
            raise ValueError("Unexpected ablation result")
    if refit and run() != data:
        raise ValueError("Recomputed lip ablation differs")
    return data


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False, allow_nan=False))
