"""Reproduce the cross-scene tables in the v0.3 report from scored snapshots."""

SCENES = ("words", "digits", "lip", "syllables", "grid", "csl", "csl-sparse", "sign", "gesture")
SUPERVISED = ("syllables", "csl", "csl-sparse", "gesture")
METHODS = {"native": "Native", "board": "Agent", "pooled": "Pooled", "temporal": "Temporal"}
HEADINGS = {
    "Individual and paired results": ("Input", "Both correct", "Correct clips", "Target hits", "Valid format"),
    "Three ways to express the same message": ("Method", "Lip reading", "Writing", "Sign language", "All three correct"),
    "Lip reading and transcription": ("Method", "Exact transcripts", "CER", "Valid answers"),
    "Sign language and camera angle": ("Method", "Front", "Left", "Both views correct"),
    "Development-set supervision": ("Features", "Correct clips", "Target hits", "Both correct", "Both views correct", "A/B Identical answers"),
    "Duration control": ("Class", "Uniform guess", "Duration only", "Duration ties"),
}


def ratio(stats, key="accuracy"):
    if not stats:
        return "—"
    n = stats["n"]
    return f"{round(stats[key] * n)}/{n}"


def table(header, rows, left):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"

    sep = ["---"] * left + ["---:"] * (len(header) - left)
    return "\n".join(map(line, [header, sep, *rows]))


def tables(board, counts, split="test"):
    """Each row links to a fixed release run. Never mix local reruns into a published table."""
    if split not in {"dev", "test"} or board["issues"]:
        raise ValueError("Expected clean published snapshots and a single dev or test split")
    index = {s["id"]: s for s in board["suites"]}
    entries = {}
    for group in board["boards"]:
        suite = index[group["suite"]]
        if suite["split"] == split:
            for r in group["rows"]:
                entries[suite["family"], r["id"]] = (suite, r)

    rows = {title: [] for title in HEADINGS}
    for scene in SCENES:
        family = "tasks-" + scene
        for method, title in METHODS.items():
            generative = method in ("native", "board")
            if not generative and (split == "dev" or scene not in SUPERVISED):
                continue
            prefix = "qwen3vl" if generative else "ridge"
            job = f"{prefix}-{scene}-{method}-{split}"
            if (family, job) not in entries:
                continue
            suite, r = entries[family, job]
            name = suite["title"]
            run = f"[{title}](runs/{job}.json)"
            o = r["overall"]
            valid = f"{o['valid']}/{o['n']}"
            if generative:
                link = f"[{name}](http://127.0.0.1:8765/#/board?suite={suite['id'][:12]}&track=all&metric=pair)"
                rows["Individual and paired results"].append(
                    [link, run, ratio(o["pair"]), ratio(o), ratio(o, "target_accuracy"), valid]
                )
                if o["three_way"]:
                    modes = [ratio(r["by_mode"][k]) for k in ("lip", "write", "sign")]
                    rows["Three ways to express the same message"].append([name, run, *modes, ratio(o["three_way"])])
                elif o["cer"] is not None:
                    rows["Lip reading and transcription"].append(
                        [name, run, ratio(o, "text_accuracy"), f"{o['cer']:.1%}", valid]
                    )
            else:
                d = r["diagnostics"]["contrasts"]
                same = f"{d['target_patterns']['same']}/{d['comparable_targets']}"
                rows["Development-set supervision"].append(
                    [
                        name,
                        run,
                        ratio(o),
                        ratio(o, "target_accuracy"),
                        ratio(o["pair"]),
                        ratio(o.get("two_view")),
                        same,
                    ]
                )
            if o.get("two_view"):
                views = r["by_view"]
                rows["Sign language and camera angle"].append(
                    [name, run, ratio(views["front"]), ratio(views["left"]), ratio(o["two_view"])]
                )

    if split == "test":
        titles = {s["family"]: s.get("title") for s in index.values() if s["split"] == split}
        for scene in SUPERVISED:
            family = "tasks-" + scene
            d = counts["duration_controls"][family]
            rows["Duration control"].append(
                [
                    titles[family],
                    d["classes"],
                    f"{d['uniform_accuracy']:.1%}",
                    f"{d['nearest_duration_accuracy']:.1%}",
                    f"{d['tied_labels']}/{d['test']}",
                ]
            )

    label = "Test" if split == "test" else "Development"
    result = {}
    for title, data in rows.items():
        if not data:
            continue
        header = [label, *HEADINGS[title]]
        result[title] = table(header, data, 1 if title == "Duration control" else 2)
    return result


def markdown(sections, split):
    label = "Development" if split == "dev" else "Test"
    intro = f"# Motion2Meaning · {label} results" + "\n\nEach row links to an archived run from one of nine task families. Denominators include invalid responses. See the [test report](README.md)."
    return "\n\n".join([intro, *(f"## {title}\n\n{body}" for title, body in sections.items())])
