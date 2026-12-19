"""Reader-facing, deterministic tables generated from the two new-word reports."""

import json

from experiments import newwords, word_diagnosis
from experiments.newwords_models import METHODS
from m2m.catalog import ROOT

TABLE = ROOT / "reports/newwords.md"
LABEL = {
    "original": "Original",
    "balanced": "Balanced mix",
    "combined": "Full mix",
    "changed": "Changed only",
    "duplicate": "Original twice",
    "arc": "Equal arc length",
    "count": "Stroke count only",
}
MODES = {"lip": "Lip reading", "sign": "Sign language", "write": "Synthetic pen"}
STEPS = {
    "full": "Five participants, ten characters",
    "score_nine": "Exclude e4 from scoring",
    "mask_one": "Also mask the e4 score",
    "fit_nine": "Retrain with 9-character input",
    "swap_one": "4-person training, rotate one participant",
    "add_training": "Add a fifth training participant",
    "add_test": "Include the sixth held-out participant",
}


def fmt(n):
    return str(round(n, 3)) if n != int(n) else str(int(n))


def table(headers, rows, left=1):
    def line(row):
        return "| " + " | ".join(map(str, row)) + " |"

    body = [line(headers), line(["---"] * left + ["---:"] * (len(headers) - left))]
    for row in rows:
        if len(row) != len(headers):
            raise ValueError("Incomplete results table")
        body.append(line(row))
    return "\n".join(body)


def sections(d):
    mode = []
    for key, label in MODES.items():
        for method, x in d[key].items():
            mode.append(
                [
                    label,
                    LABEL[method],
                    x["n"],
                    *[
                        fmt(x[k])
                        for k in ("original", "changed", "both", "neither", "ties", "missing")
                    ],
                ]
            )
    yield table(
        [
            "Modality",
            "Training or reference",
            "Subject × character",
            "Original hits",
            "New hits",
            "Both correct",
            "Both wrong",
            "Ties",
            "No match",
        ],
        mode,
        2,
    )
    delta = []
    for key in ("lip", "sign"):
        for method in ("balanced", "combined"):
            x = d[key][method]["change_from_original"]
            delta.append(
                [
                    MODES[key],
                    LABEL[method],
                    fmt(x["retained"]),
                    fmt(x["gained"]),
                    fmt(x["lost"]),
                    fmt(x["delta_pp"]),
                    *[
                        " to ".join(map(fmt, x[k]))
                        for k in ("drop_one_actor_pp", "drop_one_word_pp")
                    ],
                ]
            )
    yield table(
        ["Modality", "Vs. original training", "Retain", "Gained", "Lost", "Change (pp)", "Omit one person", "Omit one character"],
        delta,
        2,
    )
    joint = []
    for method in METHODS:
        x = d["joint"][method]
        a, b = x["single"], x["pair"]
        joint.append(
            [
                LABEL[method],
                a["n"],
                *[fmt(a[k]) for k in ("original", "changed", "both")],
                b["n"],
                fmt(b["both"]),
            ]
        )
    yield table(
        [
            "Lip and Sign Language Training",
            "Character combinations",
            "Original three-way pair",
            "Three-path pair",
            "Two times three routes pair",
            "Two-character combination",
            "Two chars, two times, three modalities",
        ],
        joint,
    )


def render(report, extra):
    parts = [
        "# Does training across conditions help with ten new characters?",
        "[Protocol and amendments](../experiments/newwords-protocol.md) · [Recalculation and Source](../docs/newwords.md) · [All scores](newwords-scores.jsonl) · [Summary](newwords.json) · [Post-hoc investigation](word-diagnosis.json)",
        "Each clip contains one character. Training includes every character but excludes every recording by the test participant. We check whether the same person and character are recognized under both conditions. Each fold fits a separate model. Folds reuse observations, so combinations, training assignments and predictions are dependent.",
        "The original conditions are normal speech, frontal signs and uniform sampling. The changed conditions are whispers, left-side views and locally varied speed. The six pen renderings count as participants. Each pen model trains only on other renderings under the original condition. Signs represent single-character entries, while speech can have homophones. Results apply only to this closed vocabulary.",
        "The duplicate baseline repeats the same examples. The full mix adds the other condition for each training participant. The balanced mix uses one condition per participant with as even a split as possible. Each assignment is scored separately, then averaged. Fractional counts are expectations rounded to three decimal places. Ties and missing matches count predictions. Other columns count person-character combinations.",
    ]
    for study, title in (
        ("primary", "Main analysis, remove speakers with incomplete annotations"),
        ("drop_word", "Sensitivity analysis retaining every participant and excluding e4 from all three modalities"),
    ):
        d = report[study]
        coverage = ", ".join(f"{label} {len(d['people'][k])} groups" for k, label in MODES.items())
        n1 = d["lip"]["balanced"]["assignments_per_actor"]
        n2 = d["sign"]["balanced"]["assignments_per_actor"]
        tables = list(sections(d))
        parts.extend(
            [
                "## " + title,
                f"{len(d['words'])} A character, {coverage}, Total {d['videos']} Segment. each has a development split, a test split, pair accuracy, signer, speaker, character, pen shaft, frame, blind reading, reference answer, contact sheet {n1} Lip reading, {n2} Equal-quantity training allocation for sign language.",
                tables[0],
                "### Changes in recognition under both conditions relative to original training",
                "Ranges show changes in rates when one participant or character is removed at a time with predictions fixed. These are sensitivity checks, not confidence intervals.",
                tables[1],
                "### Maintain three-way intersection",
                "The two-character analysis includes every unordered pair. Both characters must be correct for the same participant and training allocation in each modality. Both characters across both conditions and all three modalities require 12 correct predictions. These pairs were not designed as semantic minimal pairs.",
                tables[2],
            ]
        )
    primary = report["primary"]
    single = primary["joint"]["combined"]["single"]["by_content"]
    pair = primary["joint"]["combined"]["pair"]["by_content"]
    parts.extend(
        [
            "## Which characters benefit from the full mix?",
            table(
                ["characters", "Lip reading correct twice", "Sign correct twice", "Pen correct twice", "Joint hits"],
                [
                    [
                        w,
                        primary["lip"]["combined"]["by_word"][w]["both"],
                        primary["sign"]["combined"]["by_word"][w]["both"],
                        primary["write"]["arc"]["by_word"][w]["both"],
                        single[w]["both"],
                    ]
                    for w in primary["words"]
                ],
            ),
            "Two-character co-occurrence pairs and their frequencies"
            + "、".join(f"“{w[0]}、{w[1]}” {d['both']}" for w, d in pair.items() if d["both"])
            + ".All others zero.",
            "## Why do equal-mix variations of lip movements lack stability?",
            "This [follow-up](../experiments/word-diagnosis.md) was designed after inspecting both sets of results. The first five participants are unchanged. Fwml is new. The analysis first restricts scoring, then varies candidates, training vocabulary and training participants. The last three steps replace participants in nine-character retraining, add a training participant and include the new participant in held-out testing. Changes cannot establish any individual’s ability.",
            table(
                ["Configuration", "Test combination", "Original training, both correct", "Balanced training, both correct", "Change (pp)"],
                [
                    [STEPS[k], x["n"], fmt(x["original"]), fmt(x["balanced"]), fmt(x["delta_pp"])]
                    for k, x in extra["steps"].items()
                ],
            ),
            "### Remove one character from training and evaluation split, then retrain",
            table(
                ["Remove", "Test combination", "Original training, both correct", "Balanced training, both correct", "Change (pp)"],
                [
                    [k, x["n"], fmt(x["original"]), fmt(x["balanced"]), fmt(x["delta_pp"])]
                    for k, x in extra["drop_training_word"].items()
                ],
            ),
            "The [follow-up results](word-diagnosis.json) give denominators for all 36 combinations per replacement. The [raw scores](word-diagnosis-scores.jsonl) include each candidate score used in the comparison.",
        ]
    )
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    print(
        render(
            json.loads(newwords.REPORT.read_text()), json.loads(word_diagnosis.REPORT.read_text())
        ),
        end="",
    )
