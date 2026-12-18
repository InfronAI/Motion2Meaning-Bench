"""Host-side definitions for licensed visual communication benchmarks.

Raw asset IDs, compositing recipes and contrast labels never enter /app.
"""

import json
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from .grade import canonical, clean

DATA = Path(__file__).resolve().parent.parent / "data/scenes"
# The same ordered response vocabulary appears in all three modalities and both splits.
WORD_BANK = tuple(sorted("猫鸟满软鹅驴扔举摸玩热晕木银美乱"))
# The answer bank is identical across every speaker. Each fixed-tone pair has
# a one-letter Mandarin initial and two different finals.
SYLLABLE_BANK = {
    "眯": "mi1",
    "蒙": "meng1",
    "门": "men2",
    "谋": "mou2",
    "灭": "mie4",
    "妙": "miao4",
    "李": "li3",
    "柳": "liu3",
    "农": "nong2",
    "能": "neng2",
    "绕": "rao4",
    "肉": "rou4",
}
CSL_PROFILES = ("csl-v1", "csl-sparse-v1")
SCENES = {
    "digits-v1": {
        "family": "tasks-digits",
        "title": "三路报数",
        "coverage": "all",
        "slots": ["号码"],
        "targets": {"digit": "号码", "substitution": "号码", "order": "号码"},
        "language": "普通话 · 台湾手语 · 中文书写",
        "note": "单个数字取自独立录制的口型与手语词条。多位号码按位拼接，书写为合成轨迹。按相同的号码计算三路同时正确率。",
        "contrast": "单项变化",
    },
    "words-v1": {
        "family": "tasks-words",
        "title": "三路认词",
        "coverage": "all",
        "slots": ["词义"],
        "targets": {k: "词义" for k in ("animal", "quality", "activity", "material", "sensation")},
        "language": "普通话 · 国家通用手语 · 中文书写",
        "note": "每个词有一段真人单音节口型、一套国家通用手语正面抽帧和一段合成笔杆动作。三路独立答题，共用固定的 16 词词表。开发集和测试集使用不同的目标词、说话人和手语者。",
        "contrast": "同类词对照",
    },
    "syllables-v1": {
        "family": "tasks-syllables",
        "title": "普通话口型辨音",
        "coverage": "lip",
        "slots": ["词义"],
        "targets": {f"final_{c}": "词义" for c in "mlnr"},
        "language": "普通话 · 单音节",
        "note": "同一说话人分别读两个单字。声母和声调相同，韵母不同。每题使用相同的 12 字词表，开发与测试由不同说话人录制。",
        "contrast": "韵母对照",
    },
    "mandarin-v1": {
        "family": "tasks-lip",
        "title": "普通话唇读",
        "coverage": "lip",
        "slots": ["动作"],
        "targets": {"verb": "动作"},
        "language": "普通话",
        "note": "真人连续短句，保留嘴部画面。转录整句并提取核心动词。两句的主语或宾语也可能不同。两次录制来自不同说话人。",
        "contrast": "语义对照",
    },
    "csl-v1": {
        "family": "tasks-csl",
        "title": "国家通用手语",
        "coverage": "sign",
        "slots": ["词义"],
        "targets": {k: "词义" for k in ("activity", "orientation", "concept")},
        "language": "中国国家通用手语 · 双视角",
        "note": "同一手语者、同一词分别从正面与左侧观察。开发和测试使用不同手语者、相同词表。每条独立作答，另计双视角全对率。词义对照不要求动作只差一个细节。",
        "contrast": "词义对照",
    },
    "csl-sparse-v1": {
        "family": "tasks-csl-sparse",
        "title": "国家通用手语 · 抽帧",
        "coverage": "sign",
        "slots": ["词义"],
        "targets": {
            k: "词义" for k in ("temporal", "person", "orientation", "place", "object", "activity")
        },
        "language": "中国国家通用手语 · 稀疏帧",
        "note": "使用公开的 256 × 256 有序图片，每幅展示 0.4 秒。开发和测试使用不同手语者、相同词表。词条与完整视频题组不同，成绩差异不能单独归因于抽帧。",
        "contrast": "词义对照",
    },
    "tsl-v1": {
        "family": "tasks-sign",
        "title": "台湾手语",
        "coverage": "sign",
        "slots": ["词义"],
        "targets": {
            k: "词义" for k in ("activity", "concept", "temporal", "numeral", "place", "person")
        },
        "language": "台湾手语（TSL）",
        "note": "真人独立词条，按收录的词义和列明的同义表达评分。保留面部与双手。该题组不测连续句翻译，也不用于推断其他手语的表现。",
        "contrast": "词义对照",
    },
    "gesture-v1": {
        "family": "tasks-gesture",
        "title": "隔空手势",
        "coverage": "gesture",
        "slots": ["动作", "方向"],
        "targets": {k: "方向" for k in ("swipe", "fingers", "vertical", "depth")},
        "language": "非语言操作手势",
        "note": "按观看者视角判断手形与运动方向。每对由同一人演示，开发集与测试集使用不同参与者。操作手势独立于手语计分。",
        "contrast": "方向对照",
    },
    "grid-v1": {
        "family": "tasks-grid",
        "title": "英语口令",
        "coverage": "lip",
        "slots": ["动作", "颜色", "字母", "数字"],
        "targets": {"coordinate": "数字"},
        "language": "英语 · GRID",
        "note": "每条为真人连续说出的六词口令。同一对仅数字词不同，两侧来自不同说话人。按动作、颜色、字母和数字四项事实评分。",
        "contrast": "单词变化",
    },
}
BY_FAMILY = {s["family"]: p for p, s in SCENES.items()}
DIGIT_TASKS = {
    "lip": "观察无声普通话口型，按说出顺序读出数字。",
    "write": "观察合成的无墨迹书写，按从左到右的顺序读出中文数字。笔端橙色表示落笔，灰色表示抬笔。",
    "sign": "观察台湾手语（TSL）数字词，按表达顺序读出数字。须按手语词义解读。",
}
QUESTIONS = {
    "syllables-v1": (
        (
            "观察无声的普通话嘴部视频，从固定词表中选出说话人读出的一个字。括号中为拼音，末位数字表示声调。"
            + "、".join(f"{w}（{SYLLABLE_BANK[w]}）" for w in sorted(SYLLABLE_BANK))
            + "。text 填这个汉字，facts 只填「词义」，值也填这个汉字，不填拼音。示例中的字在词表外。"
        ),
        {"text": "雨", "facts": {"词义": "雨"}},
    ),
    "mandarin-v1": (
        "仅凭无声普通话嘴部视频逐字转录整个短句。facts 只填「动作」，照录句中主要动词，不含主语、宾语、时态助词或补语。",
        {"text": "妈妈清洗衣服", "facts": {"动作": "清洗"}},
    ),
    "tsl-v1": (
        (
            "观看一段台湾手语（TSL）独立词条。用简体中文翻译这个词或短语，数字写中文或阿拉伯数字均可。"
            "facts 只填「词义」，给出最简洁的中文词义。不要描述手的位置或形状。"
        ),
        {"text": "图书馆", "facts": {"词义": "图书馆"}},
    ),
    "gesture-v1": (
        (
            "观察一段隔空操作手势，用中文简述动作。facts 只填「动作」和「方向」。"
            "以观看者的画面为准，忽略预备和收手，判断主要动作。"
            "「动作」选 手掌滑动、双指滑动、平掌升降、推拉 中的一种。"
            "「方向」选 左、右、上、下、靠近、远离 中的一种。靠近表示手向镜头运动，远离表示手离开镜头。"
            "手掌基本朝向镜头时在画面内平移为手掌滑动，掌面朝上或朝下时沿竖直方向移动为平掌升降。"
            "沿镜头轴运动为推拉，伸出食指和中指划动为双指滑动。"
        ),
        {"text": "双指向画面右侧滑动", "facts": {"动作": "双指滑动", "方向": "右"}},
    ),
    "grid-v1": (
        (
            "根据无声英语口型转录完整的六词英文口令，数字读音写为英文单词。"
            "词序为动词、颜色、介词、字母、数字、结尾词。facts 只填「动作」「颜色」「字母」「数字」。"
            "前三项填英文原词或单个英文字母，数字填一位阿拉伯数字。"
        ),
        {
            "text": "move yellow to w one today",
            "facts": {"动作": "move", "颜色": "yellow", "字母": "w", "数字": "1"},
        },
    ),
}


def scene_prompt(row):
    if row["profile"] == "digits-v1":
        question = DIGIT_TASKS[row["mode"]] + (
            "视频中可能只有一位，多位时每个数字独立呈现，可能有重复。"
            "text 逐位写成连续中文数字。facts 只填「号码」，按原顺序写成阿拉伯数字串，不加空格或其他字符。"
        )
        example = {"text": "三零", "facts": {"号码": "30"}}
    elif row["profile"] == "words-v1":
        question = {
            "lip": "观察嘴部动作，判断说出的一个普通话单音节词。",
            "sign": "观察按时间顺序排列的国家通用手语正面抽帧，判断表达的一个词。",
            "write": "根据无墨迹书写的笔杆运动，判断写下的一个简体汉字。笔端橙色表示落笔，灰色表示抬笔。",
        }[row["mode"]] + (
            "从以下固定词表中选一个字作答。" + "、".join(WORD_BANK) + "。"
            "text 填这个字，facts 只填「词义」，值填同一个字。示例仅表示格式，用的是词表外的字。"
        )
        example = {"text": "雨", "facts": {"词义": "雨"}}
    elif row["profile"] in CSL_PROFILES:
        question = (
            "观察一段国家通用手语（中国手语）独立词条，画面可能来自正面或左侧。"
            "用简体中文写出表达的一个词或短语。facts 只填「词义」，给出最简洁的中文词义。"
            "不要描述手的位置或形状。"
        )
        if row["profile"] == "csl-sparse-v1":
            question += "视频由按时间顺序排列的稀疏采样帧组成。"
        example = {"text": "自行车", "facts": {"词义": "自行车"}}
    else:
        question, example = QUESTIONS[row["profile"]]
    return question, json.dumps(example, ensure_ascii=False, separators=(",", ":"))


def assets():
    return json.loads((DATA / "assets.json").read_text(encoding="utf-8"))


def expected_timing(clips):
    """Return full decoded frame count and delivered FPS, including repeated source clips."""
    rates = set()
    total = 0
    for source in clips:
        size = source["frames"]
        start, end = source.get("trim", (0, size))
        rate = source["fps"]
        if not 0 <= start < end <= size:
            raise ValueError("Source trim extends outside the decoded recording")
        if source["dataset"] == "csl_sparse":
            if rate != 2.5:
                raise ValueError("Expected 0.4 seconds per image")
        else:
            actual = Fraction(source["source_rate"])
            # Dictionary recordings are delivered at 30 fps instead of ~29.97.
            if abs(actual - rate) > 0.04 or (source["dataset"] != "tsl" and actual != rate):
                raise ValueError("Declared rate disagrees with the original frame cadence")
        total += end - start
        rates.add(rate)
    if len(rates) != 1:
        raise ValueError("Expected one frame rate for all concatenated segments")
    return total, rates.pop()


@lru_cache(maxsize=4)
def _read_credits(path, mtime_ns):
    """Cache read-only source tables across hundreds of per-clip attribution calls."""
    return json.loads(path.read_text(encoding="utf-8"))


def _credit_table(name):
    path = DATA / name
    return _read_credits(path, path.stat().st_mtime_ns)


def references(row):
    if row.get("source") != "public" or not row["clips"]:
        return []
    sources = _credit_table("assets.json")
    collections = _credit_table("collections.json")
    refs = []
    for key in dict.fromkeys(row["clips"]):
        asset = sources[key]
        citation = {**collections[asset["dataset"]], "id": key}
        for k in ("title", "link"):
            if k in asset:
                citation[k] = asset[k]
        if row["stimulus"] == "sequence":
            citation["change"] += " 数字词条按给定顺序拼接。"
        if asset["dataset"] in {"csl", "csl_sparse"}:
            side = {"front": "正面", "left": "左侧"}[asset["view"]]
            citation["change"] += f" 词条 {asset['gloss']}，手语者 {asset['signer']}，{side}。"
        refs.append(citation)
    return refs


def credits(row):
    blocks = ["# Motion2Meaning · 素材来源"]
    if row["mode"] == "write":
        blocks.append(
            "合成笔杆运动。笔顺中线来自 hanzi-writer-data 2.0.1（Make Me a Hanzi），按 Arphic Public License 使用。"
            "原始包见 https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz 。"
        )
    for ref in references(row):
        blocks.append(
            f"[{ref['title']}]({ref['link']}) · {ref['credit']} · [{ref['license']}]({ref['terms']})"
            f"\n\n{ref['id']} · {ref['change']}"
        )
    return "\n\n".join(blocks) + "\n"


def validate_syllables(rows, sources):
    """Verify pinyin, minimal contrasts and complete vocabulary per speaker."""
    people = {"dev": ("Fhy", "Mdyf"), "test": ("Fdx", "Mccy")}
    observed = set()
    pronunciations = {}
    for row in rows:
        key = row["pair"]
        text = row["text"]
        label = SYLLABLE_BANK.get(text)
        if len(row["clips"]) != 1 or row["take"] not in (1, 2) or label is None:
            raise ValueError(f"Unexpected syllable, speaker or recording in {key}")
        src = sources[row["clips"][0]]
        speaker = Path(src["path"]).parts[2]
        if (
            speaker != people[row["split"]][row["take"] - 1]
            or src["dataset"] != "mandarin"
            or src.get("word") != text
            or src.get("phonetic") != label
            or row["facts"] != {"词义": text}
            or row["dimension"] != "final_" + label[0]
            or (speaker, text) in observed
        ):
            raise ValueError(f"Misaligned syllable or speaker in {key}")
        observed.add((speaker, text))
        pronunciations.setdefault(key, set()).add(label)
    if len(observed) != 4 * len(SYLLABLE_BANK):
        raise ValueError("Every syllable must be recorded by each of the four speakers")
    for key, labels in pronunciations.items():
        if len(labels) != 2 or len({(v[0], v[-1]) for v in labels}) != 1:
            raise ValueError(f"Only the Mandarin final may change in {key}")


def scene_items(profile):
    """Expand the public recipe, including every expected split, take and modality."""
    spec = SCENES[profile]
    modes = ("lip", "write", "sign") if spec["coverage"] == "all" else (spec["coverage"],)
    pairs = (DATA / (spec["family"] + ".jsonl")).read_text(encoding="utf-8").splitlines()
    identifiers, seen, rows = set(), {}, []
    sources = assets()
    for line in pairs:
        pair = json.loads(line)
        pid, split, dimension = (pair[k] for k in ("id", "split", "dimension"))
        target = spec["targets"][dimension]
        if pid in identifiers or split not in ("dev", "test") or len(pair["variants"]) != 2:
            raise ValueError(f"Invalid pair {pid}")
        identifiers.add(pid)
        counts, contrasts = set(), []
        presenters = set()
        for side, message in zip("AB", pair["variants"], strict=True):
            text, facts = message["text"], message["facts"]
            if not text or set(facts) != set(spec["slots"]) or set(message["inputs"]) != set(modes):
                raise ValueError(f"Incorrect slots or modalities for {pid}")
            rules = {"slots": spec["slots"]}
            aliases = {clean(a): clean(facts[target]) for a in message.get("aliases", [])}
            if aliases:
                rules["aliases"] = {target: aliases}
            contrasts.append({clean(facts[target]), *aliases})
            for mode, takes in message["inputs"].items():
                counts.add(len(takes))
                for take, clips in enumerate(takes, start=1):
                    if mode == "write":
                        if clips:
                            raise ValueError("Synthetic writing has no input recordings")
                    elif not clips or any(sources[k]["mode"] != mode for k in clips):
                        raise ValueError(f"Missing or wrong source type for {pid}")
                    for k in clips:
                        if seen.setdefault(k, split) != split:
                            raise ValueError(f"Source reused across dev/test: {k}")
                    if profile == "digits-v1":
                        digits = canonical({"号码": text}, rules)["号码"]
                        if digits != facts["号码"] or (
                            mode != "write"
                            and "".join(sources[k]["digit"] for k in clips) != digits
                        ):
                            raise ValueError(f"Misaligned number in {pid}")
                    stimulus = (
                        "synthetic"
                        if mode == "write"
                        else "sequence"
                        if len(clips) > 1
                        else "recording"
                    )
                    if profile == "words-v1":
                        if text not in WORD_BANK or text != facts["词义"] or len(takes) != 1:
                            raise ValueError(f"Unexpected word or take in {pid}")
                        if mode != "write":
                            if len(clips) != 1 or sources[clips[0]].get("word") != text:
                                raise ValueError(f"Misaligned word in {pid}")
                            src = sources[clips[0]]
                            if mode == "sign":
                                if src["dataset"] != "csl_sparse" or src["view"] != "front":
                                    raise ValueError(f"Expected a front view in {pid}")
                                stimulus = "frames"
                            elif src["dataset"] != "mandarin":
                                raise ValueError(f"Expected Mandarin in {pid}")
                    if profile in CSL_PROFILES:
                        asset = sources[clips[0]]
                        sparse = profile == "csl-sparse-v1"
                        if (
                            len(takes) != 2
                            or len(clips) != 1
                            or asset["dataset"] != ("csl_sparse" if sparse else "csl")
                            or asset["view"] != ("front" if take == 1 else "left")
                            or asset["word"] != text
                            or facts["词义"] != text
                        ):
                            raise ValueError(f"Unpaired or mislabeled sign view: {pid}")
                        presenters.add(asset["signer"])
                        if len(presenters) != 1:
                            raise ValueError(f"Views must use the same signer: {pid}")
                        stimulus = "frames" if sparse else "recording"
                    rows.append(
                        {
                            "pair": pid,
                            "side": side,
                            "dimension": dimension,
                            "mode": mode,
                            "take": take,
                            "split": split,
                            "source": "public",
                            "coverage": spec["coverage"],
                            "target": target,
                            "text": text,
                            "facts": facts,
                            "profile": profile,
                            "stimulus": stimulus,
                            "clips": clips,
                            "rules": rules,
                            **(
                                {"signer": asset["signer"], "view": asset["view"]}
                                if profile in CSL_PROFILES
                                else {}
                            ),
                        }
                    )
        if len(counts) != 1 or 0 in counts or contrasts[0] & contrasts[1]:
            raise ValueError(f"Unbalanced or indistinguishable contrast {pid}")
    if profile == "syllables-v1":
        validate_syllables(rows, sources)
    if profile == "words-v1" and sorted(r["text"] for r in rows if r["mode"] == "lip") != list(
        WORD_BANK
    ):
        raise ValueError("Every candidate must appear once in each modality")
    return rows


def verify_catalog(rows):
    profile = rows[0]["profile"]
    expected = [r for r in scene_items(profile) if r["split"] == rows[0]["split"]]

    def indexed(items):
        return {
            (r["pair"], r["side"], r["mode"], r["take"]): {
                k: v for k, v in r.items() if k not in {"name", "sha256"}
            }
            for r in items
        }

    if len(expected) != len(rows) or indexed(rows) != indexed(expected):
        raise ValueError("Scene differs from its declared catalog or recording sources")


def public_suite(suite):
    """Local recordings and altered third-party packages never enter static exports."""
    if suite.info["source"] == "synthetic":
        return True
    if suite.info["source"] != "public":
        return False
    release = json.loads((DATA / "published.json").read_text())
    return release.get(suite.info["profile"], {}).get(suite.info["split"]) == suite.id
