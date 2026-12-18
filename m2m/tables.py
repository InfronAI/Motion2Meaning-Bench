"""Reproduce the cross-scene tables in the v0.3 report from scored snapshots."""

SCENES = ("words", "digits", "lip", "syllables", "grid", "csl", "csl-sparse", "sign", "gesture")
SUPERVISED = ("syllables", "csl", "csl-sparse", "gesture")
METHODS = {"native": "Native", "board": "Agent", "pooled": "全片汇总", "temporal": "分时段"}
HEADINGS = {
    "单题与成对结果": ("输入", "成对全对", "单题全对", "目标命中", "格式有效"),
    "同一信息的三种表达": ("方法", "口型", "书写", "手语", "三路全对"),
    "唇读与转录": ("方法", "转录全对", "CER", "有效答案"),
    "手语与视角": ("方法", "正面", "左侧", "双视角全对"),
    "开发集监督": ("特征", "单题全对", "目标命中", "成对全对", "双视角全对", "A/B 同答"),
    "时长对照": ("类别", "均匀猜", "只看时长", "时长并列多解"),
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
                rows["单题与成对结果"].append(
                    [link, run, ratio(o["pair"]), ratio(o), ratio(o, "target_accuracy"), valid]
                )
                if o["three_way"]:
                    modes = [ratio(r["by_mode"][k]) for k in ("lip", "write", "sign")]
                    rows["同一信息的三种表达"].append([name, run, *modes, ratio(o["three_way"])])
                elif o["cer"] is not None:
                    rows["唇读与转录"].append(
                        [name, run, ratio(o, "text_accuracy"), f"{o['cer']:.1%}", valid]
                    )
            else:
                d = r["diagnostics"]["contrasts"]
                same = f"{d['target_patterns']['same']}/{d['comparable_targets']}"
                rows["开发集监督"].append(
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
                rows["手语与视角"].append(
                    [name, run, ratio(views["front"]), ratio(views["left"]), ratio(o["two_view"])]
                )

    if split == "test":
        titles = {s["family"]: s.get("title") for s in index.values() if s["split"] == split}
        for scene in SUPERVISED:
            family = "tasks-" + scene
            d = counts["duration_controls"][family]
            rows["时长对照"].append(
                [
                    titles[family],
                    d["classes"],
                    f"{d['uniform_accuracy']:.1%}",
                    f"{d['nearest_duration_accuracy']:.1%}",
                    f"{d['tied_labels']}/{d['test']}",
                ]
            )

    label = "测试集" if split == "test" else "开发集"
    result = {}
    for title, data in rows.items():
        if not data:
            continue
        header = [label, *HEADINGS[title]]
        result[title] = table(header, data, 1 if title == "时长对照" else 2)
    return result


def markdown(sections, split):
    label = "开发集" if split == "dev" else "测试集"
    intro = f"# Motion2Meaning · {label}分表\n\n汇总九组新增任务中已归档的公开实验。每行链接到作业快照，表中分母包含格式无效的回答。详见[评测说明与测试结果](README.md)。"
    return "\n\n".join([intro, *(f"## {title}\n\n{body}" for title, body in sections.items())])
