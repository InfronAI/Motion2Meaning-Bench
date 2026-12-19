"""Generate the held-out-person report, including paired changes and deletion checks."""

import json
from collections import Counter

from experiments import adaptation, conditions, lip_ablation, replication, transfer
from experiments.core_tables import LABELS, fraction, table
from m2m.catalog import MODES, ROOT

REPORT = ROOT / "reports/transfer.md"
METHODS = {
    "temporal": "Time pyramid",
    "pooled": "Disordered motion",
    "shuffle": "Time Pyramid · Random Order",
    "middle": "Repeat mid-frame",
    "duration": "Number of frames",
    "extended_temporal": "Expand training · Time pyramid",
    "extended_pooled": "Expand training · unstructured motion",
    "specialized": "Split handling",
    "specialized_shuffle": "Split handling · shuffled",
    "arc_only": "Only pen shaft",
    "mixed": "Two-condition co-training",
    "routed": "Known conditions trained separately",
}


def summary(results):
    rows = []
    for k, value in results.items():
        single, pairs = [], []
        for mode in MODES:
            v = value["by_mode"][mode]
            single.append(fraction(v))
            pairs.append(fraction(v, "exact_pairs", "pairs"))
        rows.append([METHODS[k], *single, *pairs, fraction(value["three"]), fraction(value["six"])])
    return table(
        ["Method", "Lip reading", "Pen", "Sign language", "Lip pairs", "Pen pairs", "Sign pairs", "All three", "All six"], rows
    )


def actors(results):
    primary = results["temporal"]["by_actor"]
    rows = []
    extended = ["extended_temporal", "specialized"] if "specialized" in results else []
    for mode in MODES:
        for who, entry in primary[mode].items():
            row = [LABELS[mode], who, fraction(entry), fraction(entry, "exact_pairs", "pairs")]
            for k in extended:
                item = results[k]["by_actor"][mode][who]
                row += [fraction(item), fraction(item, "exact_pairs", "pairs")]
            rows.append(row)
    return table(
        ["Modality", "Group", "Original question", "Original pair"]
        + (["Expand question item", "Expand into pairs", "Branching item", "Development split"] if extended else []),
        rows,
    )


def changes(samples, mode):
    """Pair each decision by clip. Leave out a whole person or content pair at a time."""
    trials = [r for r in samples if r["mode"] == mode]
    counts = Counter()
    delta = []
    for r in trials:
        a, b = (r["answers"][m]["full"] == r["text"] for m in ("extended_temporal", "specialized"))
        counts[a, b] += 1
        delta.append(b - a)

    def drop(field):
        groups = {r[field] for r in trials}
        differences = []
        for group in sorted(groups):
            retained = [d for d, r in zip(delta, trials, strict=True) if r[field] != group]
            differences.append(100 * sum(retained) / len(retained))
        return f"{min(differences):+.1f} to {max(differences):+.1f}"

    return [
        LABELS[mode],
        counts[True, True],
        counts[True, False],
        counts[False, True],
        counts[False, False],
        f"{100 * sum(delta) / len(delta):+.1f}",
        drop("actor"),
        drop("pair"),
    ]


def content(value):
    results = []
    for metric in ("three", "six"):
        for mode in MODES:
            a = value[metric]["alignment"][mode]
            observed = value[metric]["exact"]
            hist = a["distribution"]
            results.append(
                [
                    "All three" if metric == "three" else "All six",
                    LABELS[mode],
                    observed,
                    sum(hist.values()),
                    f"{a['expected']:g}",
                    f"{a['delta']:+g}",
                    "Constant" if a["p_two_sided"] is None else f"{a['p_two_sided']:g}",
                ]
            )
    return table(["Metrics", "Mobile", "Observation", "Replacement number", "Mean", "Difference", "Bilateral p"], results)


def by_content(value):
    triples = value["three"]["by_content"]
    pairs = value["six"]["by_content"]
    n = len(value["combinations"])
    return table(
        ["A", "All three A", "B", "All three B", "All six"],
        [
            [a, f"{triples[a]}/{n}", b, f"{triples[b]}/{n}", f"{hits}/{n}"]
            for (a, b), hits in pairs.items()
        ],
    )


def ablations(data):
    rows = []
    for key, result in data["counts"].items():
        loc, trim, band = key.split("-")
        rows.append(
            [
                "Automatic" if loc == "located" else "Centered",
                "Trim static segments" if trim == "trim" else "Entire sequence",
                band,
                f"{result['balanced']}/80",
                f"{result['sensitivity']}/84",
                f"{result['all']}/95",
            ]
        )
    return table(["Window", "Time range", "Regular bandwidth", "Balance", "Minus a pair", "All valid lip shapes"], rows)


def paired_views(changed):
    output = [
        "## Same words and people under different conditions",
        (
            "[Planned comparison](../experiments/conditions-protocol.md) · "
            "[Per-class scores](conditions-scores.jsonl) · [Word-level, speaker-level, and combined results](conditions.json). "
            "Compare each row against the same model on the same signer and word across two input sets. Whisper is from a separate recording; side-hand is from a different camera view., "
            "Variable pen shaft only modifies the dwell time at sampling points. Same total score does not imply correct reading of the same word."
        ),
    ]
    cases = {
        "original": "Original",
        "lip": "Swap whisper",
        "write": "Only swap speed",
        "sign": "Only swap side",
        "changed": "All three modalities swapped",
        "both": "Both conditions are correct",
    }
    for scope, label in (("full", "Fixed 16-select 1"), ("options", "Paired choice")):
        output.extend([f"### {label}, Single predictions after the change", summary(changed["results"][scope])])
        rows, scores = [], []
        for k, change in changed["changes"][scope].items():
            for m, v in change["by_mode"].items():
                rows.append(
                    [
                        METHODS[k],
                        LABELS[m],
                        f"{v['both'] + v['lost']}/{v['n']}",
                        f"{v['both'] + v['gained']}/{v['n']}",
                        fraction(v, "both"),
                        v["lost"],
                        v["gained"],
                        v["neither"],
                        v["same_wrong"],
                        fraction(v, "paired", "pairs"),
                    ]
                )
            for name, values in change["joint"].items():
                scores.append(
                    [METHODS[k], cases[name], fraction(values["three"]), fraction(values["six"])]
                )
        output.extend(
            [
                f"### {label}, Matched clips",
                "Identical wrong answers count among cases where both attempts failed. Paired success across both conditions requires four correct decisions in the same modality.",
                table(
                    [
                        "Method",
                        "Modality",
                        "Original",
                        "Changed",
                        "Both correct",
                        "Lost",
                        "Gained",
                        "All wrong",
                        "Same error",
                        "Pairs correct twice",
                    ],
                    rows,
                ),
                "Both conditions must pass. Each combination requires six correct predictions per word and twelve per pair.",
                table(["Method", "Condition", "All three correct", "A/B All modalities correct"], scores),
            ]
        )
    return output


def intervention(changed, adapted):
    rows, joint = [], []
    original = changed["changes"]["full"]["specialized"]
    for method, v in {"specialized": original, **adapted["changes"]}.items():
        for m in MODES:
            counts = v["by_mode"][m]
            n, hits = counts["n"], counts["both"]
            rows.append(
                [
                    METHODS[method],
                    LABELS[m],
                    f"{hits + counts['lost']}/{n}",
                    f"{hits + counts['gained']}/{n}",
                    f"{hits}/{n}",
                    fraction(counts, "paired", "pairs"),
                    counts["same_wrong"],
                ]
            )
        joint.append(
            [
                METHODS[method],
                *(
                    fraction(v["joint"][k][metric])
                    for metric in ("three", "six")
                    for k in ("original", "changed", "both")
                ),
            ]
        )
    return [
        "## Post-hoc improvement, keep test split and participants unchanged",
        (
            "[Intervention plan](../experiments/adaptation-protocol.md) · [Retraining samples](../data/adaptation/index.jsonl) · "
            "[New prediction](adaptation-scores.jsonl) · [Complete results](adaptation.json) · [Writing method](ink.md). "
            "Compare after reviewing the above results. Fix 16 classes, test original conditions and variants with 192 segments each. "
            "First row method retains original score; other three use identical arc-length per-character recognition."
        ),
        (
            "Changing only the pen model leaves the other models fixed. Joint training adds whispers and side views from the first group without condition labels. Separate classifiers for speech, whispers, frontal signs and side views require knowing the condition at inference. Both words must be correct under both conditions for the same participant."
        ),
        table(["Method", "Modality", "Original", "Changed", "Both correct", "Pairs correct twice", "Same error"], rows),
        table(["Method", "Original joint hits", "New joint hits", "Both joint hits", "Original pair hits", "New pair hits", "Pairs correct twice"], joint),
        "Each group needs six correct decisions per word across both conditions and twelve for a pair. The 50 combinations per word reuse the same clips.",
    ]


def render(initial, extra, ablation, changed, adapted):
    selection = json.loads((ROOT / "reports/lip-selection.json").read_text())
    chosen = selection["scores"][selection["selected"]]
    samples = replication.trials()
    data = [
        "# The same words across participants and conditions",
        (
            "Generated by `python -m experiments.transfer_tables`. "
            "[Methods and replay](../docs/transfer.md), [First round proposal](../experiments/transfer-protocol.md), "
            "[Replication plan and scoring amendments](../experiments/replication-protocol.md)."
            " This supervised diagnostic uses a known vocabulary with eight independent content pairs and synthetic pen transformations. It is unranked."
        ),
        (
            "[First-round scores by category](transfer-scores.jsonl) · [First-round summary](transfer.json) · "
            "[Replication scores by class](replication-scores.jsonl) · [Replication summary](replication.json) · "
            "[Lip-reading model selection](lip-selection.json) · [Post-hoc ablation](lip-ablation.json)"
        ),
        (
            "Initial training uses two development examples per word and modality. The first five replication rows reuse the original models. Expanded training and modality-specific processing use all initial data only. Pair accuracy requires both A and B from one source. Three-way success requires all modalities for a message. Six-way success requires A and B for the same combination of people and pen rendering."
        ),
    ]
    for title, item in [
        ("First round test", initial),
        ("New participants with complete vocabularies", extra["balanced"]),
        ("Sensitivity analysis excluding goose and donkey for every participant", extra["sensitivity"]),
    ]:
        results = item["results"]
        data.extend(
            [
                f"## {title} ({item['test']} clips)",
                "### Count per group, fixed 16-select 1",
                actors(results["full"]),
                "### Fixed 16-select 1",
                summary(results["full"]),
                "### Paired choice",
                summary(results["options"]),
            ]
        )
        if "specialized" in results["full"]:
            group, _ = replication.cohort(samples, sensitivity=item is extra["sensitivity"])
            data.extend(
                [
                    "### Changes under same training volume, fixed 16-select 1",
                    (
                        "The final three columns show percentage-point changes from the expanded temporal pyramid to modality-specific processing. Remove one participant, pen transformation or content pair at a time while holding other predictions fixed. The minimum and maximum gains describe sensitivity to exclusions and are not confidence intervals."
                    ),
                    table(
                        ["Modality", "Both correct", "Lost", "Gained", "All wrong", "Full diff", "Source copy", "Leave a pair"],
                        [changes(group, m) for m in MODES],
                    ),
                ]
            )
    study = extra["balanced"]["results"]["full"]["specialized"]
    all_lip = extra["verified_lip"]
    data.extend(
        [
            "## Which words have concentrated matches?",
            "Balanced replication with new participants and modality-specific processing. Each prediction chooses one of 16 words. Denominators count participant combinations.",
            by_content(study),
            (
                "Permute intact A/B pairs within the same semantic dimension in one modality. Preserve both sides and all participants, and hold the other two modalities fixed. The two-sided probability is the fraction of permutations at least as far from the conditional mean. A constant result means all permutations agree. This tests correspondence in word difficulty across modalities and cannot prove shared representations."
            ),
            content(study),
            "## Selection and post-analysis of lip-reading processing",
            (
                f"First round {selection['n']} Lip sync by speaker with one verification, {len(selection['scores'])} In this setting"
                f"Select `{selection['selected']}`, Hit {chosen['full']}/{selection['n']}."
                f"Recheck {all_lip['n']} When all effective lip movements are retained, expand training time pyramid hits"
                f" {all_lip['full']['extended_temporal']} Segment, routing handling hit {all_lip['full']['specialized']} clips. "
                "One side missing, no completion for missing measurements."
            ),
            (
                "These eight post hoc comparisons retain all 16 classes. A bandwidth of zero aligns samples point by point. The formal replication uses an automatic window, trims stationary frames and keeps bandwidth 4 even if another setting scored higher."
            ),
            ablations(ablation),
        ]
    )
    return "\n\n".join([*data, *paired_views(changed), *intervention(changed, adapted)]) + "\n"


if __name__ == "__main__":
    print(
        render(
            transfer.verify(),
            replication.verify(),
            lip_ablation.verify(),
            conditions.verify(),
            adaptation.verify(),
        ),
        end="",
    )
