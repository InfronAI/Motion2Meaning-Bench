"""Produce the public diagnostic tables from validated summaries, with denominators."""

import json
from collections import Counter

from m2m.catalog import MODES, ROOT, read_index
from m2m.evidence import file_pair

ROOT_DATA = ROOT / "reports/core"
MODELS = {"qwen": "Qwen3-VL 2B", "intern": "InternVL 3.5 1B", "smol": "SmolVLM 500M"}
FAMILIES = {"words": "Words", "digits": "Digits"}
LABELS = {"lip": "Lip reading", "write": "Writing", "sign": "Sign language"}
CONDITIONS = {
    "native": "Original video submission",
    "video-json": "Original clip constraint",
    "board": "Tool image original submitted",
    "board-json": "Tool image constraint",
    "blank-json": "White image constraint",
    "board-text": "Development split, test split, pair accuracy, signer, speaker, character, pen shaft, frame, blind reading, reference answer, contact sheet",
    "middle-json": "Repeat a frame",
    "shuffle-json": "Shuffled",
}
SPLITS = {"test": "Test", "dev": "Development"}


def table(header, lines):
    def row(values):
        if len(values) != len(header):
            raise ValueError("Unequal number of table cells")
        return "| " + " | ".join(map(str, values)) + " |"

    return "\n".join([row(header), row(["---"] * len(header)), *(row(items) for items in lines)])


def fraction(value, key="exact", total="n"):
    return f"{value[key]}/{value[total]}" if value else "—"


def scores(batch, family):
    rows = []
    for model, label in MODELS.items():
        entries = batch[model][family]
        for c, title in CONDITIONS.items():
            if c not in entries:
                continue
            value = entries[c]
            modes = value["by_mode"]
            sums = {
                k: sum(m[k] for m in modes.values()) for k in ("n", "valid", "exact_pairs", "pairs")
            }
            x = value.get("crossed", {})
            t = x.get("three_way")
            rows.append(
                [
                    label,
                    title,
                    fraction(sums, "valid"),
                    *(fraction(modes.get(m)) for m in MODES),
                    fraction(sums, "exact_pairs", "pairs"),
                    fraction(t, "valid"),
                    fraction(t),
                    fraction(x.get("six_of_six")),
                ]
            )
    return table(
        [
            "Model",
            "Condition",
            "Valid",
            "Lip reading correct",
            "Writing correct",
            "Signs correct",
            "A/B All correct",
            "All three qualify",
            "All three correct",
            "All six correct",
        ],
        rows,
    )


def changes(batch):
    rows = []
    for family, title in FAMILIES.items():
        for model, label in MODELS.items():
            for c, condition in CONDITIONS.items():
                info = batch[model][family].get(c, {}).get("comparison")
                if not info:
                    continue
                values = info["by_mode"]
                rows.append(
                    [
                        title,
                        label,
                        CONDITIONS[info["from"]] + " → " + condition,
                        *(fraction(values.get(m), "changed", "both_answered") for m in MODES),
                        *(sum(v[k] for v in values.values()) for k in ("lost", "gained")),
                    ]
                )
    return table(
        ["Task", "Model", "Condition change", "Lip reading changes", "Writing changes", "Sign changes", "Correct to incorrect", "Incorrect to correct"], rows
    )


def sequence_scores(batch):
    rows = []
    for model, label in MODELS.items():
        for c in ("board-json", "blank-json", "video-json", "board-text"):
            entry = batch[model]["digits"].get(c)
            if not entry:
                continue
            for mode in MODES:
                v = entry["by_mode"][mode]["multi_digit"]
                relaxed = v.get("relaxed_all_lengths")
                rows.append(
                    [
                        label,
                        CONDITIONS[c],
                        LABELS[mode],
                        fraction(v, "right_length"),
                        fraction(v),
                        fraction(v, "edits", "reference_digits"),
                        fraction(relaxed, "valid"),
                        fraction(relaxed),
                        fraction(relaxed, "exact_pairs", "pairs"),
                    ]
                )
    return table(
        [
            "Model",
            "Condition",
            "Modality",
            "Correct length",
            "Exact sequence",
            "Edit count/digit count",
            "Relaxed valid",
            "Relaxed hits",
            "Relaxed pairs",
        ],
        rows,
    )


def choices(data, split):
    modes = {
        r["name"]: r["mode"]
        for family in FAMILIES
        for r in read_index(ROOT / ("tasks-" + family) / split)
    }
    votes = Counter()
    for line in file_pair(split, "choice")[1].read_text().splitlines():
        trial = json.loads(line)
        votes[trial["family"], trial["condition"], modes[trial["name"]], trial["raw"]] += 1
    rows = []
    for family, title in FAMILIES.items():
        for c, condition in (("board", "Tool image"), ("blank", "White image"), ("shuffle", "Shuffled")):
            for m in MODES:
                v = data[family][c]["by_mode"].get(m)
                if not v:
                    continue
                b = votes[family, c, m, "B"]
                n = votes[family, c, m, "A"] + b
                if n != 2 * v["clips"]:
                    raise ValueError("Expected both candidate orders")
                rows.append(
                    [
                        title,
                        condition,
                        LABELS[m],
                        f"{b}/{n}",
                        fraction(v, "stable", "clips"),
                        fraction(v, "strict_clips", "clips"),
                        fraction(v, "strict_pairs", "pairs"),
                        *(v[k] for k in ("matched", "reversed", "tied", "first_token_ties")),
                    ]
                )
    return table(
        [
            "Task",
            "Input",
            "Modality",
            "Output B",
            "Order invariant",
            "Both orders correct",
            "Strict pairs",
            "Positive",
            "Reversed",
            "Tie",
            "First-step ties",
        ],
        rows,
    )


def budget(data):
    rows = []
    for split, title in SPLITS.items():
        for model, label in {**MODELS, "choice": "Qwen3-VL Two choices"}.items():
            d = data[split][model]
            t = d["tokens"]
            ms = d["inference_ms"]
            seconds = (sum(ms.values()) if isinstance(ms, dict) else ms) / 1000
            rows.append(
                [
                    title,
                    label,
                    d["requests"],
                    t["prompt_tokens"],
                    t["completion_tokens"],
                    f"{seconds:.1f}",
                ]
            )
    return table(["Split", "System", "Calls", "Input token", "Output token", "Total call time (s)"], rows)


def render(data):
    result = [
        "# Cross-modal diagnostic results",
        (
            "Generated by `python -m experiments.core_tables`. See the [study design and interpretation](../review-v0.4.md). The original submissions come from the v0.3 archive. Additional calls ran outside Harbor isolation and are for diagnostics only. The three modalities are Mandarin lip reading, synthetic writing and signing. Word tasks use Chinese National Sign Language and digit tasks use Taiwan Sign Language."
        ),
        (
            "Valid responses meet the format requirements for their condition. Each modality column counts complete fact matches. A/B requires both clips to be correct in one modality. Three-way validity and accuracy count messages, while six-way accuracy requires both messages to be correct in every modality. A dash means the metric does not apply. A ratio of 0/0 means no responses can be compared. The logs include each prompt hash, media hash and output."
        ),
    ]
    for split, title in SPLITS.items():
        batch = data[split]
        links = []
        for model, label in {**MODELS, "choice": "Two choices"}.items():
            summary, raw = file_pair(split, model)
            links.append(f"[{label} Summary]({summary.name}) · [Call log]({raw.name})")
        result.extend([f"## {title}", "　".join(links)])
        for family, family_name in FAMILIES.items():
            result.extend([f"### {title} · {family_name}", scores(batch, family)])
        result.extend(
            [
                f"### {title} · Changes by task",
                (
                    "Answer changes require a parseable target in both responses. Gains and losses include every matched task, even if the format changed. Repeated and shuffled frames use the contact sheet prompt for lip reading and signing only."
                ),
                changes(batch),
                f"### {title} · Sequence length and alignment errors",
                (
                    "This post hoc sensitivity analysis uses multi-digit numbers for the first three metrics. Edit distance uses the target field, treats missing answers as empty strings and may exceed the reference length. The last three columns consider content-only responses at every length. After whitespace removal, accept one to four Chinese or ASCII digits. No truncation or extraction from prose is allowed. Strict scores remain unchanged."
                ),
                sequence_scores(batch),
                f"### {title} · Two choices",
                (
                    "The [two-choice design](../../experiments/choice-protocol.md) presents both candidates from one pair. Strict success requires both videos in both option orders. A positive assignment only requires the combined margin for the correct candidates to exceed zero. Positive, reversed and tied assignments count pairs. First-step ties and actual B outputs count calls, including ties."
                ),
                choices(batch["choice"], split),
            ]
        )
    result.extend(
        [
            "## Additional inference calls",
            (
                "The models differ in visual preprocessing, tokenization and runtime. Total call time sums wall time inside each local inference function, excluding model loading and media creation. Other jobs ran concurrently, so these times cannot rank throughput or estimate cloud charges."
            ),
            budget(data),
        ]
    )
    return "\n\n".join(result) + "\n"


def stored():
    return {
        s: {m: json.loads(file_pair(s, m)[0].read_text()) for m in (*MODELS, "choice")}
        for s in SPLITS
    }


if __name__ == "__main__":
    print(render(stored()), end="")
