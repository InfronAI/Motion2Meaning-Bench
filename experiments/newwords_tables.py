"""Reader-facing, deterministic tables generated from the two new-word reports."""

import json

from experiments import newwords, word_diagnosis
from experiments.newwords_models import METHODS
from m2m.catalog import ROOT

TABLE = ROOT / "reports/newwords.md"
LABEL = {
    "original": "原条件",
    "balanced": "等量混合",
    "combined": "完整混合",
    "changed": "仅新条件",
    "duplicate": "双份原条件",
    "arc": "逐笔等弧长",
    "count": "仅看笔画数",
}
MODES = {"lip": "口型", "sign": "手语", "write": "合成笔杆"}
STEPS = {
    "full": "5 人，10 字",
    "score_nine": "去掉“饿”的评测项",
    "mask_one": "同时屏蔽“饿”的分数",
    "fit_nine": "用 9 字重新训练",
    "swap_one": "保持 4 人训练，轮换其中 1 人",
    "add_training": "原 4 人加上第 5 位训练者",
    "add_test": "再纳入第 6 人的留一结果",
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
            "表达",
            "训练或对照",
            "主体 × 字",
            "原条件对",
            "新条件对",
            "两次都对",
            "两次均错",
            "并列次",
            "无匹配次",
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
                        " 至 ".join(map(fmt, x[k]))
                        for k in ("drop_one_actor_pp", "drop_one_word_pp")
                    ],
                ]
            )
    yield table(
        ["表达", "与原训练比", "保留", "新增", "失去", "变化百分点", "去掉一人", "去掉一字"],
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
            "口型与手语训练",
            "单字组合",
            "原三路对",
            "新三路对",
            "两次三路对",
            "两字组合",
            "两字两次三路对",
        ],
        joint,
    )


def render(report, extra):
    parts = [
        "# 换十个字以后，换条件训练是否仍有用",
        "[协议与修订](../experiments/newwords-protocol.md) · [复算与来源](../docs/newwords.md) · [全部分数](newwords-scores.jsonl) · [汇总](newwords.json) · [事后追查](word-diagnosis.json)",
        "每段只识别一个字。训练时所有字都见过，测试人的全部录像都留出。比较同一人同一字换条件前后能否都认对。每次留一都是独立拟合，多个折会重复使用数据。这里的组合、训练分配和预测次数不可当成独立样本。",
        "原条件为普通发音、正面手语和匀速采样。新条件为耳语、左侧手语和局部变速。笔杆为六组渲染参数，始终只在其他参数的原条件上训练。人数栏包含这些渲染。手语词表标的是单字词条，口型可能对应同音字。所有结果只描述这套封闭词表。",
        "双份原条件重复相同样本。完整混合加入同一批训练人的另一条件。等量混合让每位训练者只贡献一个条件，尽量各半。每种分配分别判分后取平均，小数为期望计数，表格最多保留三位。并列和无匹配按每次预测计数，其余列以同人同字为单位。",
    ]
    for study, title in (
        ("primary", "主分析，去掉标注不完整的说话人"),
        ("drop_word", "敏感性，所有人均保留，三路一起去掉“饿”"),
    ):
        d = report[study]
        coverage = "、".join(f"{label} {len(d['people'][k])} 组" for k, label in MODES.items())
        n1 = d["lip"]["balanced"]["assignments_per_actor"]
        n2 = d["sign"]["balanced"]["assignments_per_actor"]
        tables = list(sections(d))
        parts.extend(
            [
                "## " + title,
                f"{len(d['words'])} 个字，{coverage}，共 {d['videos']} 段。每个留出主体有 {n1} 种口型、{n2} 种手语的等量训练分配。",
                tables[0],
                "### 两次都对相对于原条件训练的变化",
                "范围是在固定预测上分别剔除一人或一字，再计算比例差。它衡量少数人和字对计数的影响，不能用作置信区间。",
                tables[1],
                "### 保持三路交集",
                "两字组合包含全部无序两字组合。要求每一路的同一主体和同一训练分配认对两个字。“两字两次三路对”共需 12 项正确。这里没有按照语义维度设计最小对。",
                tables[2],
            ]
        )
    primary = report["primary"]
    single = primary["joint"]["combined"]["single"]["by_content"]
    pair = primary["joint"]["combined"]["pair"]["by_content"]
    parts.extend(
        [
            "## 完整混合的主分析落在哪些字",
            table(
                ["字", "口型两次对", "手语两次对", "笔杆两次对", "共同组合"],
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
            "有两字共同命中的组合及次数为"
            + "、".join(f"“{w[0]}、{w[1]}” {d['both']}" for w, d in pair.items() if d["both"])
            + "。其余组合为零。",
            "## 为什么口型的等量混合变化不稳定",
            "这是看到两组结果以后做的[补充分析](../experiments/word-diagnosis.md)。前五人相同，新增人员为 Fwml。先缩小计分范围，再改变候选、训练词表和训练人员。后三步分别是对九字重训的人员替换、增加训练者和纳入新增人员的留出测试。不能把观察到的变化归结为任何个人的能力。",
            table(
                ["配置", "测试组合", "原训练两次对", "等量混合两次对", "变化百分点"],
                [
                    [STEPS[k], x["n"], fmt(x["original"]), fmt(x["balanced"]), fmt(x["delta_pp"])]
                    for k, x in extra["steps"].items()
                ],
            ),
            "### 逐一去掉一个训练与评测字，再重训",
            table(
                ["去掉", "测试组合", "原训练两次对", "等量混合两次对", "变化百分点"],
                [
                    [k, x["n"], fmt(x["original"]), fmt(x["balanced"]), fmt(x["delta_pp"])]
                    for k, x in extra["drop_training_word"].items()
                ],
            ),
            "替换人员的每项明细见[补充结果](word-diagnosis.json)，包含各自 36 个组合的分母。对照使用的每一列候选分数见[补充原始分数](word-diagnosis-scores.jsonl)。",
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
