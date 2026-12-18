"""Score a single motion task with the Python standard library."""

import json
import re
import unicodedata
from pathlib import Path

MAX_BYTES = 16_384
SLOTS = {
    "event",
    "object",
    "quantity",
    "unit",
    "weekday",
    "time",
    "previous_time",
    "direction",
    "place",
    "negated",
}
LANG = json.loads(Path(__file__).with_name("language.json").read_bytes())
DIGITS = dict(zip(LANG["digits"], "0123456789", strict=True)) | LANG["extra_digits"]


def clean(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def number(value):
    if re.fullmatch("[0-9]+", value):
        return str(int(value))
    if LANG["ten"] in value and re.fullmatch(LANG["tens"], value):
        tens, ones = value.split(LANG["ten"])
        return DIGITS.get(tens, "1") + DIGITS.get(ones, "0")
    if value and all(c in DIGITS for c in value):
        return str(int("".join(DIGITS[c] for c in value)))
    return value


def clock(value):
    match = re.fullmatch(LANG["clock"], value)
    if not match:
        return value
    period, hours, minutes = match.groups()
    h = int(number(hours))
    m = {LANG["half"]: 30, LANG["quarter"]: 15, None: 0}.get(minutes)
    if m is None:
        m = int(number(minutes.removesuffix(LANG["minute"])))
    if period in LANG["afternoon"] and h < 12:
        h += 12
    if period in LANG["morning"] and h == 12:
        h = 0
    return f"{h:02d}:{m:02d}" if h < 24 and m < 60 else value


def canonical(facts, rules=None):
    allowed = set(rules["slots"]) if rules else SLOTS
    if not isinstance(facts, dict) or not facts.keys() <= allowed:
        raise ValueError("Undocumented field")
    result = {}
    for key, raw in facts.items():
        if type(raw) is bool and key == "negated":
            raw = int(raw)
        if type(raw) not in (str, int):
            raise ValueError("Invalid value")
        value = clean(str(raw))
        if not 0 < len(value) <= 64:
            raise ValueError("Missing or overlong value")
        if rules:
            if key in ("number", "digit"):
                value = "".join(DIGITS.get(c, c) for c in value)
            result[key] = rules.get("aliases", {}).get(key, {}).get(value, value)
            continue
        if key == "weekday":
            value = re.sub(LANG["week"], "", value)
            value = "7" if value in LANG["sunday"] else number(value)
        elif key == "quantity":
            value = number(value)
        elif key in ("time", "previous_time"):
            value = clock(value)
        elif key == "direction":
            value = re.sub(LANG["direction"], r"\1", value)
        result[key] = LANG["aliases"].get(key, {}).get(value, value)
    if rules:
        return result
    # Accept a direction and a gate as either one place or two fields.
    place = result.get("place", "")
    if re.fullmatch(LANG["gate_pattern"], place) and result.get("direction", place[0]) == place[0]:
        result.update({"direction": place[0], "place": LANG["gate"]})
    if result.get("negated") == "0":
        result.pop("negated")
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
    default = "0" if target == "negated" else None
    return {
        "valid": int(valid),
        "exact": int(valid and pred == truth),
        "target_hit": int(
            valid
            and (rules is not None or "event" in pred)
            and pred.get(target, default) == truth.get(target, default)
        ),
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
