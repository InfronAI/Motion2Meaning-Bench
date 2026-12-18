"""Generate the held-out-person report, including paired changes and deletion checks."""

import json
from collections import Counter

from experiments import adaptation, conditions, lip_ablation, replication, transfer
from experiments.core_tables import LABELS, fraction, table
from m2m.catalog import MODES, ROOT

REPORT = ROOT / "reports/transfer.md"
METHODS = {
    "temporal": "时间金字塔",
    "pooled": "无序运动",
    "shuffle": "时间金字塔 · 乱序",
    "middle": "重复中帧",
    "duration": "仅帧数",
    "extended_temporal": "扩大训练 · 时间金字塔",
    "extended_pooled": "扩大训练 · 无序运动",
    "specialized": "分路处理",
    "specialized_shuffle": "分路处理 · 乱序",
    "arc_only": "只改笔杆",
    "mixed": "两种条件合训",
    "routed": "已知条件分开训练",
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
        ["方法", "口型", "笔杆", "手语", "口型成对", "笔杆成对", "手语成对", "三路", "六项"], rows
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
        ["表达", "组别", "原单题", "原成对"]
        + (["扩大单题", "扩大成对", "分路单题", "分路成对"] if extended else []),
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
        return f"{min(differences):+.1f} 到 {max(differences):+.1f}"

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
                    "三路" if metric == "three" else "六项",
                    LABELS[mode],
                    observed,
                    sum(hist.values()),
                    f"{a['expected']:g}",
                    f"{a['delta']:+g}",
                    "常数" if a["p_two_sided"] is None else f"{a['p_two_sided']:g}",
                ]
            )
    return table(["指标", "移动", "观察值", "置换数", "均值", "差值", "双侧 p"], results)


def by_content(value):
    triples = value["three"]["by_content"]
    pairs = value["six"]["by_content"]
    n = len(value["combinations"])
    return table(
        ["A", "三路 A", "B", "三路 B", "六项"],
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
                "自动" if loc == "located" else "居中",
                "裁去静止段" if trim == "trim" else "全段",
                band,
                f"{result['balanced']}/80",
                f"{result['sensitivity']}/84",
                f"{result['all']}/95",
            ]
        )
    return table(["窗口", "时间范围", "规整带宽", "平衡", "减一对", "所有有效口型"], rows)


def paired_views(changed):
    output = [
        "## 同词同人，换呈现条件",
        (
            "[事先写下的比较方案](../experiments/conditions-protocol.md) · "
            "[逐类分数](conditions-scores.jsonl) · [逐词、逐人和组合结果](conditions.json)。"
            "每一行比较同一模型在相同人员与词上的两组输入。耳语为另一次录制，侧面手语来自另一机位，"
            "变速笔杆只改采样点的停留时间。单项总分相同并不代表读对了相同的词。"
        ),
    ]
    cases = {
        "original": "原条件",
        "lip": "只换耳语",
        "write": "只换变速",
        "sign": "只换侧面",
        "changed": "三路均换",
        "both": "两条件都对",
    }
    for scope, label in (("full", "固定 16 选 1"), ("options", "配对二选一")):
        output.extend([f"### {label}，改变后的单次结果", summary(changed["results"][scope])])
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
                f"### {label}，逐条配对",
                "同样错是两次均输出同一错误词，计入都错。两次成对要求一对词在两个条件下的四次单路判断均正确。",
                table(
                    [
                        "方法",
                        "表达",
                        "原",
                        "新",
                        "都对",
                        "失去",
                        "新增",
                        "都错",
                        "同样错",
                        "两次成对",
                    ],
                    rows,
                ),
                "“两条件都对”要求两套条件都通过。同一组合对一个词需要六次正确，完整一对词需要十二次正确。",
                table(["方法", "条件", "三路均对", "A/B 各路均对"], scores),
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
        "## 事后改进，保持测试片与人员不变",
        (
            "[干预方案](../experiments/adaptation-protocol.md) · [补训样本](../data/adaptation/index.jsonl) · "
            "[新增预测](adaptation-scores.jsonl) · [完整结果](adaptation.json) · [书写方法](ink.md)。"
            "以下比较在看过上方结果后实施。固定 16 类，测试原条件与变体各 192 段。"
            "第一行方法沿用原分数，其余三种均使用相同的逐笔等弧长识别。"
        ),
        (
            "只改笔杆保留另外两路的原模型。两种条件合训增加首轮人员的耳语与侧面手语，不给条件标签。"
            "分开训练针对普通发音、耳语、正面、侧面各训练对应的分类器，推理需要事先知道是哪种条件。"
            "两次成对要求同一人对两个词在两个条件下都正确。"
        ),
        table(["方法", "表达", "原", "新", "都对", "两次成对", "同样错"], rows),
        table(["方法", "三路原", "三路新", "三路都对", "成对原", "成对新", "成对都对"], joint),
        "同一组两次三路都对需通过 6 项，两次成对都对需通过 12 项。每个词仍只有 50 组人员组合，重复使用同一批片段。",
    ]


def render(initial, extra, ablation, changed, adapted):
    selection = json.loads((ROOT / "reports/lip-selection.json").read_text())
    chosen = selection["scores"][selection["selected"]]
    samples = replication.trials()
    data = [
        "# 同词换人，逐项复算",
        (
            "由 `python -m experiments.transfer_tables` 生成。"
            "见[方法与重放](../docs/transfer.md)、[首轮方案](../experiments/transfer-protocol.md)、"
            "[人员复验方案及评分前修订](../experiments/replication-protocol.md)。"
            "公开监督诊断，词表已知。独立内容只有 8 对，笔杆为合成变换，结果不入榜。"
        ),
        (
            "[首轮逐类分数](transfer-scores.jsonl) · [首轮汇总](transfer.json) · "
            "[复验逐类分数](replication-scores.jsonl) · [复验汇总](replication.json) · "
            "[口型选型](lip-selection.json) · [事后消融](lip-ablation.json)"
        ),
        (
            "首轮以每路每词两条开发样本训练。复验的前五行继续使用原模型。扩大训练与分路处理只使用首轮全部数据训练。"
            "成对要求同一来源的 A、B 均命中。三路要求一条消息在三种表达均命中。六项要求同一组人和笔杆变换同时通过 A 和 B。"
            "联合计数遍历所有组合，重复使用了单条视频。分母不代表独立试验次数。分数并列最高时不给分。"
            "二选一只在评分时保留正确词与同对另一词，用于诊断已给候选时的辨别能力。"
        ),
    ]
    for title, item in [
        ("首轮测试", initial),
        ("新人员复验，词表完整者", extra["balanced"]),
        ("敏感性分析，全部人员去掉鹅和驴", extra["sensitivity"]),
    ]:
        results = item["results"]
        data.extend(
            [
                f"## {title}（{item['test']} 段）",
                "### 每组单独计数，固定 16 选 1",
                actors(results["full"]),
                "### 固定 16 选 1",
                summary(results["full"]),
                "### 配对二选一",
                summary(results["options"]),
            ]
        )
        if "specialized" in results["full"]:
            group, _ = replication.cohort(samples, sensitivity=item is extra["sensitivity"])
            data.extend(
                [
                    "### 同训练量下的变化，固定 16 选 1",
                    (
                        "从扩大训练的时间金字塔到分路处理。最后三个差值栏以百分点计。"
                        "分别剔除一个人或一种笔杆变换、一个完整内容对，保持其余预测不变，报告最小和最大增益。"
                        "这些是描述性的删除诊断，不能作为置信区间。"
                    ),
                    table(
                        ["表达", "都对", "失去", "新增", "都错", "全量差", "留一来源", "留一对"],
                        [changes(group, m) for m in MODES],
                    ),
                ]
            )
    study = extra["balanced"]["results"]["full"]["specialized"]
    all_lip = extra["verified_lip"]
    data.extend(
        [
            "## 综合命中集中在哪些词",
            "新人员平衡复验，分路处理，16 选 1。每个分母是人员组合数。",
            by_content(study),
            (
                "在同一语义维度内置换一条表达的完整 A/B 对，保留两侧和全部人员，固定另两路。"
                "双侧概率按离条件均值至少同样远的排列比例计算。常数表示所有排列都一样。"
                "这是词条难度在不同表达间是否对应的诊断，不能证明模型共享表征。"
            ),
            content(study),
            "## 口型处理的选型和事后分析",
            (
                f"首轮 {selection['n']} 段口型按说话人留一验证，{len(selection['scores'])} 个设置中"
                f"选出 `{selection['selected']}`，命中 {chosen['full']}/{selection['n']}。"
                f"复验 {all_lip['n']} 段有效口型全部保留时，扩大训练的时间金字塔命中"
                f" {all_lip['full']['extended_temporal']} 段，分路处理命中 {all_lip['full']['specialized']} 段。"
                "其中一条缺少另一侧，不补全缺测。"
            ),
            (
                "以下八项在看过复验结果后计算，均保持 16 类。带宽 0 表示逐点对齐。"
                "正式复验使用自动窗口、裁去静止段、带宽 4，未用事后最高值替换。"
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
