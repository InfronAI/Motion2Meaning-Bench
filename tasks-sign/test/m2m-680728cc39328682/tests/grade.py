"""Standalone Harbor verifier. Uses only the Python standard library."""

import json
import re
import unicodedata
from pathlib import Path

MAX_BYTES = 16_384
SLOTS = {"事项", "对象", "数量", "单位", "星期", "原时间", "时间", "方向", "地点", "否定"}
DIGITS = dict(zip("零一二三四五六七八九", "0123456789"))
DIGITS.update({"〇": "0", "两": "2"})
ALIASES = {
    "事项": {"会议": "开会", "开会": "开会", "预定": "预订", "购买": "买", "转": "转弯",
           "等待": "等", "打开": "开", "关闭": "关", "会面": "见面", "集合起来": "集合"},
    "对象": {"窗户": "窗", "电灯": "灯", "雨伞": "伞"},
    "地点": {"沿河": "河边", "河岸": "河边", "学校": "校园"},
    "否定": {"是": "1", "否": "0", "true": "1", "false": "0", "肯定": "0", "否定": "1"},
}


def clean(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def number(value):
    if re.fullmatch(r"[0-9]+", value):
        return str(int(value))
    if "十" in value and re.fullmatch("[一二两三四五六七八九]?十[一二三四五六七八九]?", value):
        tens, ones = value.split("十")
        return DIGITS.get(tens, "1") + DIGITS.get(ones, "0")
    if value and all(c in DIGITS for c in value):
        return str(int("".join(DIGITS[c] for c in value)))
    return value


def clock(value):
    match = re.fullmatch(
        r"(早上|上午|中午|下午|晚上)?([0-9零一二两三四五六七八九十]+)(?:点|时|:)(半|一刻|[0-9零一二三四五六七八九十]+分?)?",
        value,
    )
    if not match:
        return value
    period, hours, minutes = match.groups()
    h = int(number(hours))
    m = {"半": 30, "一刻": 15, None: 0}.get(minutes)
    if m is None:
        m = int(number(minutes.removesuffix("分")))
    if period in {"下午", "晚上", "中午"} and h < 12:
        h += 12
    if period in {"上午", "早上"} and h == 12:
        h = 0
    return f"{h:02d}:{m:02d}" if h < 24 and m < 60 else value


def canonical(facts, rules=None):
    allowed = set(rules["slots"]) if rules else SLOTS
    if not isinstance(facts, dict) or not facts.keys() <= allowed:
        raise ValueError("facts must contain only documented fields")
    result = {}
    for key, raw in facts.items():
        if type(raw) is bool and key == "否定":
            raw = int(raw)
        if type(raw) not in (str, int):
            raise ValueError("invalid slot type")
        value = clean(str(raw))
        if not 0 < len(value) <= 64:
            raise ValueError("empty or overlong slot")
        if rules:
            if key in ("号码", "数字"):
                value = "".join(DIGITS.get(c, c) for c in value)
            result[key] = rules.get("aliases", {}).get(key, {}).get(value, value)
            continue
        if key == "星期":
            value = re.sub("^(星期|周|礼拜)", "", value)
            value = "7" if value in ("日", "天") else number(value)
        elif key == "数量":
            value = number(value)
        elif key in ("时间", "原时间"):
            value = clock(value)
        elif key == "方向":
            value = re.sub(r"^(?:向|往)?([东西南北左右上下])(?:边|方)?$", r"\1", value)
        result[key] = ALIASES.get(key, {}).get(value, value)
    if rules:
        return result
    # A gate may be expressed as one place or as two slots.
    place = result.get("地点", "")
    if re.fullmatch("[东西南北]门", place) and result.get("方向", place[0]) == place[0]:
        result.update({"方向": place[0], "地点": "门"})
    if result.get("否定") == "0":
        result.pop("否定")
    return result


def characters(text):
    return "".join(c for c in clean(text) if not unicodedata.category(c).startswith("P"))


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j - 1] + (x != y)))
        row = nxt
    return row[-1]


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def score(gold, raw):
    """Score one submission. Missing and invalid answers count as deletions."""
    rules = gold.get("rules")
    truth = canonical(gold["facts"], rules)
    target = gold["target"]
    ref = characters(gold["text"])
    valid, hyp, pred = False, "", {}
    try:
        if len(raw) > MAX_BYTES:
            raise ValueError("overlong submission")
        answer = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(answer, dict) or set(answer) != {"text", "facts"}:
            raise ValueError("invalid top-level fields")
        if not isinstance(answer["text"], str) or len(answer["text"]) > 512:
            raise ValueError("invalid transcript")
        text = characters(answer["text"])
        if not text or not any(c.isalnum() for c in text):
            raise ValueError("missing transcript")
        pred = canonical(answer["facts"], rules)
        hyp, valid = text, True
    except (ValueError, RecursionError):
        pass
    default = "0" if target == "否定" else None
    return {
        "valid": int(valid),
        "exact": int(valid and pred == truth),
        "target_hit": int(valid and (rules is not None or "事项" in pred) and pred.get(target, default) == truth.get(target, default)),
        "matches": len(pred.items() & truth.items()),
        "predicted": len(pred),
        "expected": len(truth),
        "edits": distance(ref, hyp),
        "characters": len(ref),
        "text_exact": int(valid and ref == hyp),
    }


def verify(gold_file, submission, log_dir):
    gold = json.loads(gold_file.read_text(encoding="utf-8"))
    raw = b""
    if submission.is_file() and not submission.is_symlink():
        try:
            with submission.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        except OSError:
            pass
    result = score(gold, raw)
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "metrics.json").write_text(json.dumps(result) + "\n")
    (log_dir / "reward.txt").write_text(f"{result['exact']}\n")


if __name__ == "__main__":
    verify(Path("/tests/gold.json"), Path("/app/output/answer.json"), Path("/logs/verifier"))
