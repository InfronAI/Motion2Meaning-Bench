"""Reproduce leave-one-speaker-out selection on the initial 64 clips only."""

from m2m.grade import KEYS
import json
from functools import partial
from itertools import combinations

from experiments import aligned, transfer
from experiments.transfer_data import read, video
from m2m import motion
from m2m.scenes import WORD_BANK

CHANNELS = {"luminance": (1,), "chroma": (3,), "both": (1, 3), "compact": (0, 2)}


def validate():
    rows = [r for r in read() if r["mode"] == "lip"]
    actors = list(dict.fromkeys(r["actor"] for r in rows))
    labels = [r["text"] for r in rows]
    sequences = [aligned.mouth_series(aligned.lip_frames(video(r))) for r in rows]
    output = {}

    def assess(name, fit_predict):
        metric = {}
        for held in actors:
            test = [i for i, r in enumerate(rows) if r["actor"] == held]
            train = [i for i, r in enumerate(rows) if r["actor"] != held]
            full = options = 0
            for i, values in zip(test, fit_predict(train, test), strict=True):
                scores = dict(zip(WORD_BANK, values, strict=True))
                pair = [labels[j] for j in test if rows[j]["pair"] == rows[i]["pair"]]
                full += transfer.winner(scores) == labels[i]
                options += transfer.winner(scores, pair) == labels[i]
            metric[held] = {"full": full, "options": options}
        output[name] = {
            "by_actor": metric,
            **{k: sum(r[k] for r in metric.values()) for k in ("full", "options")},
        }

    for selection in ("raw", "trim"):
        data = sequences if selection == "raw" else [aligned.trim(x) for x in sequences]
        for variant in ("temporal", "pooled"):

            def ridge(train, test, data=data, variant=variant):
                model = motion.fit(
                    [data[i] for i in train],
                    [{KEYS["meaning"]: labels[i]} for i in train],
                    variant,
                    "selection",
                )
                return [transfer.category_scores(model, data[j]) for j in test]

            assess(f"{selection}-{variant}", ridge)

        settings = [("luminance", center, band) for center in ("start", "mean") for band in (0, 4)]
        if selection == "trim":
            settings.extend((channel, "mean", 4) for channel in ("chroma", "both", "compact"))
        for channel, center, band in settings:
            templates = [
                aligned.lip_template(seq, CHANNELS[channel], center=center) for seq in data
            ]
            d = [[0.0] * len(rows) for _ in rows]
            for i, j in combinations(range(len(rows)), 2):
                d[i][j] = d[j][i] = aligned.distance(templates[i], templates[j], band)

            def match(train, test, rule, d=d):
                if rule == "similarity":
                    model = aligned.fit_distances(
                        [[d[i][j] for j in train] for i in train], [labels[i] for i in train]
                    )
                    return [aligned.distance_scores(model, [d[i][j] for j in train]) for i in test]
                k = {"mean": 3, "nearest": 1, "best2": 2}[rule]
                return [
                    [
                        -sum(sorted(d[i][j] for j in train if labels[j] == word)[:k])
                        for word in WORD_BANK
                    ]
                    for i in test
                ]

            rules = (
                ("mean", "nearest", "best2", "similarity")
                if (selection, center, band) == ("trim", "mean", 4)
                else ("mean",)
            )
            for rule in rules:
                assess(f"{selection}-{channel}-{center}-{band}-{rule}", partial(match, rule=rule))
    return {
        "n": len(rows),
        "primary": "full",
        "selected": "trim-compact-mean-4-similarity",
        "scores": output,
    }


if __name__ == "__main__":
    print(json.dumps(validate(), ensure_ascii=False, indent=2))
