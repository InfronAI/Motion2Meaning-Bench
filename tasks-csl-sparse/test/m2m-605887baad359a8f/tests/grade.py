"""Standalone Harbor verifier. Uses only the Python standard library."""

import json
import re
import unicodedata
from pathlib import Path

MAX_BYTES = 16_384
# The vocabulary is data, shared by the host and the standalone verifier.
VOCAB = json.loads(Path(__file__).with_name("language.json").read_text(encoding="utf-8"))
KEYS = VOCAB["keys"]
LANG = VOCAB["language"]
SLOTS = {KEYS[name] for name in (
    "event", "object", "quantity", "unit", "weekday", "previous_time",
    "time", "direction", "place", "negated",
)}
DIGITS = dict(zip(LANG["digits"], "0123456789"))
DIGITS.update(LANG["extra_digits"])
ALIASES = {KEYS[k]: v for k, v in LANG["aliases"].items()}


def english_facts(facts):
    """Expose English field names without changing the recorded answer values."""
    names = {v: k for k, v in KEYS.items()}
    return {names[k]: v for k, v in facts.items()}


def clean(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def number(value):
    if re.fullmatch(r"[0-9]+", value):
        return str(int(value))
    if LANG["ten"] in value and re.fullmatch(LANG["tens"], value):
        tens, ones = value.split(LANG["ten"])
        return DIGITS.get(tens, "1") + DIGITS.get(ones, "0")
    if value and all(c in DIGITS for c in value):
        return str(int("".join(DIGITS[c] for c in value)))
    return value


def clock(value):
    match = re.fullmatch(
        LANG["clock"],
        value,
    )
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
    # Historical snapshots use the original field names. Reject mixed schemas.
    if isinstance(facts, dict) and facts.keys() <= KEYS.keys():
        facts = {KEYS[k]: v for k, v in facts.items()}
    if not isinstance(facts, dict) or not facts.keys() <= allowed:
        raise ValueError("facts must contain only documented fields")
    result = {}
    for key, raw in facts.items():
        if type(raw) is bool and key == KEYS["negated"]:
            raw = int(raw)
        if type(raw) not in (str, int):
            raise ValueError("invalid slot type")
        value = clean(str(raw))
        if not 0 < len(value) <= 64:
            raise ValueError("empty or overlong slot")
        if rules:
            if key in (KEYS["number"], KEYS["digit"]):
                value = "".join(DIGITS.get(c, c) for c in value)
            result[key] = rules.get("aliases", {}).get(key, {}).get(value, value)
            continue
        if key == KEYS["weekday"]:
            value = re.sub(LANG["week"], "", value)
            value = "7" if value in LANG["sunday"] else number(value)
        elif key == KEYS["quantity"]:
            value = number(value)
        elif key in (KEYS["time"], KEYS["previous_time"]):
            value = clock(value)
        elif key == KEYS["direction"]:
            value = re.sub(LANG["direction"], r"\1", value)
        result[key] = ALIASES.get(key, {}).get(value, value)
    if rules:
        return result
    # A gate may be expressed as one place or as two slots.
    place = result.get(KEYS["place"], "")
    if re.fullmatch(LANG["gate_pattern"], place) and result.get(KEYS["direction"], place[0]) == place[0]:
        result.update({KEYS["direction"]: place[0], KEYS["place"]: LANG["gate"]})
    if result.get(KEYS["negated"]) == "0":
        result.pop(KEYS["negated"])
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
    default = "0" if target == KEYS["negated"] else None
    return {
        "valid": int(valid),
        "exact": int(valid and pred == truth),
        "target_hit": int(valid and (rules is not None or KEYS["event"] in pred) and pred.get(target, default) == truth.get(target, default)),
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
