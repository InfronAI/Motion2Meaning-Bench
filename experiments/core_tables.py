"""Produce the public diagnostic tables from validated summaries, with denominators."""

import json
from collections import Counter

from m2m.catalog import MODES, ROOT, read_index
from m2m.evidence import file_pair

ROOT_DATA = ROOT / "reports/core"
MODELS = {"qwen": "Qwen3-VL 2B", "intern": "InternVL 3.5 1B", "smol": "SmolVLM 500M"}
FAMILIES = {"words": "认词", "digits": "报数"}
LABELS = {"lip": "口型", "write": "书写", "sign": "手语"}
CONDITIONS = {
    "native": "原片原提交",
    "video-json": "原片约束",
    "board": "工具图原提交",
    "board-json": "工具图约束",
    "blank-json": "白图约束",
    "board-text": "只答内容",
    "middle-json": "重复一帧",
    "shuffle-json": "乱序",
}
SPLITS = {"test": "测试集", "dev": "开发集"}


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
            "模型",
            "条件",
            "合格",
            "口型对",
            "书写对",
            "手语对",
            "A/B 全对",
            "三路均合格",
            "三路全对",
            "六题全对",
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
        ["任务", "模型", "条件变化", "口型换答", "书写换答", "手语换答", "对转错", "错转对"], rows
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
            "模型",
            "条件",
            "表达",
            "位数正确",
            "整串命中",
            "编辑数/位数",
            "宽松可读",
            "宽松命中",
            "宽松成对",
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
        for c, condition in (("board", "工具图"), ("blank", "白图"), ("shuffle", "乱序")):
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
            "任务",
            "输入",
            "表达",
            "输出 B",
            "换位稳定",
            "两序均对",
            "严格成对",
            "正配",
            "反配",
            "并列",
            "首步平分",
        ],
        rows,
    )


def budget(data):
    rows = []
    for split, title in SPLITS.items():
        for model, label in {**MODELS, "choice": "Qwen3-VL 二选一"}.items():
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
    return table(["分集", "系统", "调用", "输入 token", "生成 token", "调用秒数之和"], rows)


def render(data):
    result = [
        "# 三路诊断计数表",
        (
            "由 `python -m experiments.core_tables` 生成。实验设计与解读见[本轮评估](../review-v0.4.md)。"
            "原提交来自 v0.3 归档。附加调用没有经过 Harbor 隔离，全部只作诊断。"
            "三种表达依次为普通话口型、合成书写、手语。认词和报数分别使用国家通用手语与台湾手语。"
        ),
        (
            "合格指通过各条件的回答格式检查。各表达列给事实全对数。A/B 全对以同一表达的两段视频为单位。"
            "三路均合格与三路全对以一条消息为单位。六题全对要求一对消息在三路上全部答对。"
            "不适用项用横线，0/0 表示没有可比回答。原始记录保留每次调用的提示摘要、媒体摘要与输出。"
        ),
    ]
    for split, title in SPLITS.items():
        batch = data[split]
        links = []
        for model, label in {**MODELS, "choice": "二选一"}.items():
            summary, raw = file_pair(split, model)
            links.append(f"[{label} 汇总]({summary.name}) · [逐次调用]({raw.name})")
        result.extend([f"## {title}", "　".join(links)])
        for family, family_name in FAMILIES.items():
            result.extend([f"### {title} · {family_name}", scores(batch, family)])
        result.extend(
            [
                f"### {title} · 同题变化",
                (
                    "换答列只比较两次均有可解析目标字段的题目。对转错和错转对计全部对应题目，含格式变化。"
                    "重复一帧和乱序都沿用工具图提示，仅测口型和手语。"
                ),
                changes(batch),
                f"### {title} · 号码长度和错位",
                (
                    "下表是事后敏感性分析。前三列指标只算多位号码。编辑数按目标字段计算，缺失视作空串，可能超过参考位数。"
                    "最后三列另看所有长度的只答内容输出，去除空白、接受中文或 ASCII 数字组成的一至四位串。"
                    "不截断，不从解释中提取数字，不改变严格统计。"
                ),
                sequence_scores(batch),
                f"### {title} · 二选一",
                (
                    "[固定设计](../../experiments/choice-protocol.md)给出同对的两个候选。"
                    "严格成对要求两段视频、两种选项次序全部正确。正配只要求两段的正确候选相对优势之和大于零。"
                    "正配、反配、并列按对计，首步平分按调用计。输出 B 按每次实际生成的字母计，包含平分。"
                ),
                choices(batch["choice"], split),
            ]
        )
    result.extend(
        [
            "## 新增调用量",
            (
                "不同模型的视觉预处理、分词和运行时不同。同机有并发任务，调用秒数按本地推理函数的墙钟时间求和，"
                "不含加载模型和创建媒体的时间。不能据此排序吞吐量或推算云端费用。"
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
