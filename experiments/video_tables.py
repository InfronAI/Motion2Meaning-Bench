"""Render supplementary matched-call results directly from the verified aggregate."""

from experiments.initial import CONTROLS
from experiments.newwords_tables import table
from experiments.video_analysis import COMPARISONS
from experiments.video_inputs import CONDITIONS, FAMILIES
from m2m.catalog import ROOT

TABLE = ROOT / "reports/video.md"
SYSTEMS = {"qwen": "Qwen3-VL-2B", "gemma": "Gemma 4 E2B"}
INPUTS = {
    "ordered": "正序",
    "shuffled": "乱序",
    "white-video": "白视频",
    "board": "工具图",
    "white-image": "白图",
}
TASKS = {"words": "认词", "digits": "报数"}
CHANNELS = {"lip": "口型", "write": "合成笔杆", "sign": "手语"}


def count(data, correct="exact", n="n"):
    return f"{data[correct]}/{data[n]}"


def span(values):
    return " / ".join(str(x) for x in values)


def primary(results):
    p = results["primary"]
    yield (
        f"正序原帧的 A/B 严格全对，Qwen 为 **{count(p, 'qwen')}**，Gemma 为 **{count(p, 'gemma')}**。"
        f"Gemma 减 Qwen 为 {100 * p['delta_gemma_minus_qwen']:+.2f} 个百分点。"
        f"两者都过 {p['matched']['pairs']['retained']} 对，仅 Qwen 过 {p['matched']['pairs']['lost']} 对，"
        f"仅 Gemma 过 {p['matched']['pairs']['gained']} 对。"
    )
    rows = []
    for name, key in (("同一内容", "by_content"), ("再并入共用原片的内容", "by_source")):
        e = p[key]
        value = e["sign_flip_p_two_sided"]
        rows.append(
            [name, e["clusters"], e["nonzero_clusters"], "无分辨力" if value is None else value]
        )
    yield table(["同时交换两系统结果的单位", "组数", "差值非零组", "双侧精确 p"], rows)
    yield (
        "每一内容对含三种表达。交换检验以组为单位。共享来源的合并只考虑有记录的共同片段，不能消除同人依赖。"
        "没有差值时不做显著性判断。此时重采样会得到退化区间，不能证明两系统等效。"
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
                    "相同输入" if key == "repeat" else "相同前缀路径",
                    value["n"],
                    value["raw_different"],
                    value["logits_different"],
                ]
            )
    yield "### 自主识别与首次分歧位置的取证"
    yield (
        "前两列命中仅用自主回答。不同回答数合并认词和报数统计。右侧四列都给了分析者候选对，"
        "有共同前缀时还为模型另行强制该前缀。按两段之间的分差判对应，正向内含两段各自都严格倾向正确字的情况。"
        "这些计数无法代替完整识别。"
    )
    yield table(
        ["系统", "输入", "单题", "A/B", "不同回答", "正向", "反向", "平局", "各自都对"], scores, 2
    )
    yield "### 分路与交集"
    yield (
        "三路指同一内容同一侧全部严格正确。六项还要求另一侧全部正确。口型为普通话，笔杆为合成。"
        "手语在认词里是国家通用手语，在报数里是台湾手语。多位号码来自拼接或合成。"
    )
    yield table(["系统", "输入", "题型", *CHANNELS.values(), "A/B", "三路", "六项"], families, 3)
    yield "### 同一题切换输入"
    yield table(
        ["系统", "变化", "同答", "单题保持", "丢失", "新增", "整对保持", "丢失", "新增"],
        comparisons,
        2,
    )
    yield "### 并列有多大影响"
    yield (
        "以下三数依次为无并列的正确数、实际正确数、在首次错误处仍可能走对的上界。未观察替代路径的后续决策。"
        "右侧把自主解码的每条错误按第一处偏离分为四类。"
    )
    yield table(
        [
            "系统",
            "输入",
            "单题下限 / 实际 / 上限",
            "整对下限 / 实际 / 上限",
            "首字错",
            "后续字错",
            "提前结束",
            "过长",
        ],
        ambiguity,
        2,
    )
    yield "### 调用预算与核对"
    yield (
        "决策数与其中的并列数仅统计自主解码的分支。三种令牌总数包含前缀取证。视觉令牌为提示的一部分，"
        "模型处理器不同，不能按相同帧数推定计算量相同。"
    )
    yield table(
        ["系统", "输入", "自主调用", "前缀调用", "并列", "决策数", "视觉", "提示", "生成"],
        billing,
        2,
    )
    yield (
        "相同输入按相同模型、形状、RGB、题面及前缀分组，每组与首条比较。"
        "相同前缀路径只比较自主解码已经走到指定前缀的调用及其另行取证的后续分支。"
    )
    yield table(["系统", "核对", "比较次数", "回答不同", "候选分数不同"], checks, 2)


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
    yield "### 补充分析，首字的完整候选集"
    yield (
        "只看自主第一步。校正为每个字的分数减去同尺寸白输入的分数。并列第一都判错。号码只看首位。"
        "并列和胜率分别给出原值、校正值。胜率按真值与其余所有字逐个比较，平分记半。"
        "整对仅纳入首字不同的 A/B，两列命中后附该分母。"
    )
    yield table(
        [
            "系统",
            "输入",
            "题型",
            "段数",
            "原对",
            "校正对",
            "新增",
            "丢失",
            "并列",
            "原整对 / 校正整对 / 对数",
            "胜率",
        ],
        rows,
        3,
    )


def render(data):
    width = data["width_only"]
    paragraphs = [
        "# 等帧输入下的两系统对照",
        (
            "[预案](../experiments/video-protocol.md) · [首字补充](../experiments/initial-protocol.md) · "
            "[并列补充](../experiments/video-checks.md) · [复算](../docs/video.md) · [结构化结果](video-summary.json) · [逐次日志](video/)"
        ),
        (
            "两套四位量化模型独立接收相同的 16 帧或同一工具图。每次强制 JSON 结构，允许所有 16 个词或 1 至 4 位数字串。"
            "共 1,440 次自主识别与 360 次独立前缀取证。不计入正式榜单。"
            "主结果只有测试集正序 A/B。其余均为诊断，开发与测试分开。"
        ),
        "## 测试集",
        *primary(data["test"]),
        *main_scores(data["test"]),
        *supplement(data["test"]),
        "### 工具图的尺寸信息",
        (
            f"只用开发集书写号码的轨迹图宽度做最近邻，测试位数命中 {round(width['nearest_width_credit'], 3)}/{width['n']}，"
            f"只用开发集最常见长度为 {round(width['no_width_credit'], 3)}/{width['n']}。并列均分。"
            "这项检查只判断号码长度。全白图片也保留各自尺寸，因而可能带有不同的信息。"
        ),
        "## 开发集",
        *primary(data["dev"]),
        *main_scores(data["dev"]),
        *supplement(data["dev"]),
    ]
    return "\n\n".join(paragraphs) + "\n"
