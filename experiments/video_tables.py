"""Render supplementary matched-call results directly from the verified aggregate."""

from experiments.initial import CONTROLS
from experiments.newwords_tables import table
from experiments.video_analysis import COMPARISONS
from experiments.video_inputs import CONDITIONS, FAMILIES
from m2m.catalog import ROOT

TABLE = ROOT / "reports/video.md"
SYSTEMS = {"qwen": "Qwen3-VL-2B", "gemma": "Gemma 4 E2B"}
INPUTS = {
    "ordered": "Original order",
    "shuffled": "Shuffled",
    "white-video": "White video",
    "board": "Tool image",
    "white-image": "White image",
}
TASKS = {"words": "Words", "digits": "Digits"}
CHANNELS = {"lip": "Lip reading", "write": "Synthetic pen", "sign": "Sign language"}


def count(data, correct="exact", n="n"):
    return f"{data[correct]}/{data[n]}"


def span(values):
    return " / ".join(str(x) for x in values)


def primary(results):
    p = results["primary"]
    yield (
        f"Original frame in order A/B Strictly correct, Qwen is **{count(p, 'qwen')}**, Gemma is **{count(p, 'gemma')}**."
        f"Gemma minus Qwen is {100 * p['delta_gemma_minus_qwen']:+.2f} Percentage points."
        f"Both passed {p['matched']['pairs']['retained']} Yes only Qwen over {p['matched']['pairs']['lost']} pairs, "
        f"Only Gemma over {p['matched']['pairs']['gained']} pairs."
    )
    rows = []
    for name, key in (("Same content", "by_content"), ("Integrate shared original clip content", "by_source")):
        e = p[key]
        value = e["sign_flip_p_two_sided"]
        rows.append(
            [name, e["clusters"], e["nonzero_clusters"], "No discriminative power" if value is None else value]
        )
    yield table(["Unit of mutual exchange between two systems", "Number of groups", "Non-zero difference group", "Bilateral precision p"], rows)
    yield (
        "Each content pair has three modalities. Permutation tests use groups. Merging shared sources accounts only for documented clip reuse. Dependencies between clips from one person remain. When the difference is zero, resampling gives a degenerate interval. We draw no significance conclusion or claim of equivalence."
    )


def main_scores(results):
    scores, families, comparisons, ambiguity, checks, billing = [], [], [], [], [], []
    for model, label in SYSTEMS.items():
        groups = results[model]
        for cond in CONDITIONS:
            key = [label, INPUTS[cond]]
            d = groups["conditions"][cond]
            r = d["recognition"]
            e = d["paired_evidence"]
            scores.append(
                [
                    *key,
                    count(r),
                    count(r, "exact_pairs", "pairs"),
                    r["distinct"],
                    e["right"],
                    e["reversed"],
                    e["tie"],
                    e["individually_right"],
                ]
            )
            for family in FAMILIES:
                f = d[family]
                cr = f["crossed"]
                families.append(
                    [
                        *key,
                        TASKS[family],
                        *(count(f["by_mode"][m]) for m in CHANNELS),
                        count(f["recognition"], "exact_pairs", "pairs"),
                        count(cr["three_way"]),
                        count(cr["six_of_six"]),
                    ]
                )
            b = results["checks"][model][cond]["all"]
            ambiguity.append(
                [
                    *key,
                    span(b["single_bounds"]),
                    span(b["pair_bounds"]),
                    *(b["outcomes"][k] for k in ("first", "later", "early_stop", "extra_digit")),
                ]
            )
            free, aux = (d["cost"][k] for k in ("recognition", "prefix"))
            billing.append(
                [
                    *key,
                    free["calls"],
                    aux["calls"],
                    free["tied_decisions"],
                    free["decisions"],
                    *(
                        free[k]["total"] + aux[k]["total"]
                        for k in ("visual_tokens", "prompt_tokens", "completion_tokens")
                    ),
                ]
            )
        for a, b in COMPARISONS:
            d = groups["changes"][f"{a}_to_{b}"]["all"]
            comparisons.append(
                [
                    label,
                    f"{INPUTS[a]} → {INPUTS[b]}",
                    d["same_answer"],
                    *[
                        d[k][e]
                        for k in ("individual", "pairs")
                        for e in ("retained", "lost", "gained")
                    ],
                ]
            )
        for key, value in results["checks"][model]["consistency"].items():
            checks.append(
                [
                    label,
                    "Same input" if key == "repeat" else "Same prefix path",
                    value["n"],
                    value["raw_different"],
                    value["logits_different"],
                ]
            )
    yield "### Free decoding and the first divergent decision"
    yield (
        "The first two columns use unassisted responses. Distinct outputs combine words and numbers. For the last four columns the analyst knows the candidate pair. When the candidates share a prefix, a separate probe forces that prefix. Assignment uses the difference between clip margins. Positive assignments include cases where both clips individually favor the correct character. These counts do not measure full recognition."
    )
    yield table(
        ["System", "Input", "Item", "A/B", "Different answers", "Correct assignment", "Reversed", "Tie", "Both individually correct"], scores, 2
    )
    yield "### Individual and joint results"
    yield (
        "Three-way success requires the same side of a content pair to be strictly correct across modalities. Six-way success requires both sides. Speech is Mandarin and pen motion is synthetic. Words use Chinese National Sign Language and digits use Taiwan Sign Language. Longer sequences use concatenated recordings or synthetic motion."
    )
    yield table(["System", "Input", "Task type", *CHANNELS.values(), "A/B", "All three", "All six"], families, 3)
    yield "### Changing the input for the same task"
    yield table(
        ["System", "Change", "Identical answers", "Item retention", "Lost", "Gained", "Keep the pair", "Lost", "Gained"],
        comparisons,
        2,
    )
    yield "### How ties affect accuracy"
    yield (
        "The three counts show correct answers without ties, observed correct answers and the upper bound if the correct path remained possible at the first error. Later decisions on alternative paths were not observed. The right side classifies free decoding errors by the first divergence."
    )
    yield table(
        [
            "System",
            "Input",
            "Per-question lower / actual / upper",
            "Lower bound / actual / upper bound",
            "First character error",
            "Subsequent character errors",
            "End early",
            "Too long",
        ],
        ambiguity,
        2,
    )
    yield "### Call budget and verification"
    yield (
        "Decision and tie counts cover free decoding only. All three token totals include prefix probes. Visual tokens form part of the prompt. Different processors can require different computational budgets even for identical frame counts."
    )
    yield table(
        ["System", "Input", "Free calls", "Prefix probes", "Tie", "Decisions", "Visual", "Prompt", "Output"],
        billing,
        2,
    )
    yield (
        "Group identical inputs by model, shape, RGB values, instructions and prefix. Compare each call with the first in its group. Prefix comparisons use only calls that independently reached the specified prefix and the subsequent branches from the separate probe."
    )
    yield table(["System", "Verify", "Number of comparisons", "Different responses", "Different candidate scores"], checks, 2)


def supplement(results):
    rows = []
    for model, label in SYSTEMS.items():
        for cond in CONTROLS:
            for f in FAMILIES:
                block = results["supplement"][model][cond][f]["all"]
                a, b = (block[k] for k in ("raw", "centered"))
                rows.append(
                    [
                        label,
                        INPUTS[cond],
                        TASKS[f],
                        block["n"],
                        a["correct"],
                        b["correct"],
                        block["gained"],
                        block["lost"],
                        span([a["tied"], b["tied"]]),
                        span(
                            [a["both_correct"], b["both_correct"], block["pairs_different_initial"]]
                        ),
                        span(
                            [
                                round(a["average_pairwise_win"], 3),
                                round(b["average_pairwise_win"], 3),
                            ]
                        ),
                    ]
                )
    yield "### All first-character candidates"
    yield (
        "Consider only the first unassisted decision. Subtract each character’s score on a blank input of the same size. Ties for first count as errors. Numbers contribute only their first digit. The table reports raw and adjusted ties and win rates. Compare the correct character to every alternative, counting a tie as half a win. Paired counts include only A/B pairs with distinct initial characters and show their denominator after the two hit counts."
    )
    yield table(
        [
            "System",
            "Input",
            "Task type",
            "Clip count",
            "Raw hits",
            "Adjusted hits",
            "Gained",
            "Lost",
            "Tie",
            "Original pairs / corrected pairs / log pairs",
            "Win rate",
        ],
        rows,
        3,
    )


def render(data):
    width = data["width_only"]
    paragraphs = [
        "# Two-system comparison under equal-frame input",
        (
            "[Study plan](../experiments/video-protocol.md) · [First-character analysis](../experiments/initial-protocol.md) · "
            "[Tie analysis](../experiments/video-checks.md) · [Recompute](../docs/video.md) · [Structured results](video-summary.json) · [Sequential log](video/)"
        ),
        (
            "Two four-bit models independently receive the same 16 frames or tool image. Constrained JSON decoding permits all 16 words or sequences of one to four digits. The study includes 1,440 independent recognition calls and 360 prefix probes. Only ordered test pairs form the primary comparison. All other comparisons are diagnostic. Development and test results remain separate and outside the leaderboard."
        ),
        "## Test",
        *primary(data["test"]),
        *main_scores(data["test"]),
        *supplement(data["test"]),
        "### Tool image dimensions",
        (
            f"Nearest-neighbor prediction of sequence length from development trace widths scores {round(width['nearest_width_credit'], 3)}/{width['n']}, "
            f"compared with the most frequent development length at {round(width['no_width_credit'], 3)}/{width['n']}. Ties split credit equally. "
            "This check only verifies number length. Full-white images retain their original sizes, thus may carry different information."
        ),
        "## Development",
        *primary(data["dev"]),
        *main_scores(data["dev"]),
        *supplement(data["dev"]),
    ]
    return "\n\n".join(paragraphs) + "\n"
