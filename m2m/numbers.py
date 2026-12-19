"""Separate, private continuous number study. No single-digit footage or splicing."""

from .grade import KEYS, LANG
import hashlib
import json
import random
import re
import tempfile
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import number_design
from .catalog import ROOT, load, plan, schedule

PROFILE = "continuous-digits-v1"
DIMENSIONS = ("order", "substitution")
LENGTHS = (3, 4)
SIZES = {"dev": 2, "test": 6}
RULES = {"slots": [KEYS["number"]]}
CHINESE = str.maketrans("0123456789", LANG["digits"])


def instruction(mode):
    task = {
        "lip": "Lip-read the continuous Mandarin number.",
        "write": "Read the continuous Chinese number from the hand and pen motion in this inkless writing clip.",
        "sign": "Read the continuous number in Taiwan Sign Language.",
    }[mode]
    return (
        task + " Preserve leading zeros and repeated digits. Write consecutive Chinese numerals in text. "
        "Use only number in facts. Write Arabic digits in order without spaces or separators.",
        "digit",
    )


def _public():
    return {
        item["facts"][KEYS["number"]]
        for pair in load(ROOT / "data/scenes/tasks-digits.jsonl")
        for item in pair["variants"]
    }


def _valid_change(a, b, dim):
    diff = [j for j in range(len(a)) if a[j] != b[j]]
    if dim == "order":
        return len(diff) == 2 and diff[1] == diff[0] + 1 and sorted(a) == sorted(b)
    return dim == "substitution" and len(diff) == 1


def validate_index(rows):
    """A missing whole pair or take must not quietly shrink a private denominator."""
    groups = {}
    for row in rows:
        number = row["facts"].get(KEYS["number"])
        if (
            row.get("rules") != RULES
            or not isinstance(number, str)
            or len(number) not in LENGTHS
            or not re.fullmatch("[0-9]+", number)
            or number.translate(CHINESE) != row["text"]
            or row["take"] not in (1, 2)
        ):
            raise ValueError("Invalid continuous number")
        sides = groups.setdefault(row["pair"], {})
        sides[row["side"]] = number
    split = rows[0]["split"]
    counts = Counter()
    used = _public()
    for pid, sides in groups.items():
        if set(sides) != {"A", "B"}:
            raise ValueError("Missing side")
        a, b = sides["A"], sides["B"]
        dim = next(r["dimension"] for r in rows if r["pair"] == pid)
        if a in used or b in used or len(a) != len(b) or not _valid_change(a, b, dim):
            raise ValueError("Incorrect or repeated continuous number contrast")
        counts[dim, len(a)] += 1
        used.update((a, b))
    if len(rows) != 12 * len(groups) or counts != {
        (d, n): SIZES[split] for d, n in product(DIMENSIONS, LENGTHS)
    }:
        raise ValueError("Incomplete continuous number split")


def _items(pairs):
    """Validate the exact design as well as individual, blinded contrasts."""
    used = _public()
    counts = Counter()
    items = []
    for i, pair in enumerate(pairs, 1):
        a, b = pair["numbers"]
        dim, split = pair["dimension"], pair["split"]
        if (
            len(a) not in LENGTHS
            or len(a) != len(b)
            or not re.fullmatch("[0-9]+", a + b)
            or a in used
            or b in used
            or a == b
        ):
            raise ValueError("Invalid or reused number")
        if not _valid_change(a, b, dim):
            raise ValueError("Expected an adjacent swap or a single replacement")
        counts[split, dim, len(a)] += 1
        used.update((a, b))
        for side, number in zip("AB", (a, b), strict=True):
            items.append(
                {
                    "pair": f"continuous-{i:02}",
                    "side": side,
                    "split": split,
                    "dimension": dim,
                    "target": KEYS["number"],
                    "takes": 2,
                    "text": number.translate(CHINESE),
                    "facts": {KEYS["number"]: number},
                    "profile": PROFILE,
                    "rules": RULES,
                }
            )
    if counts != {(s, d, n): SIZES[s] for s, d, n in product(SIZES, DIMENSIONS, LENGTHS)}:
        raise ValueError("Wrong continuous number design")
    return items


def _cue_pages(items):
    """Create separate offline prompts without disclosing other roles or pair labels."""
    instructions = {
        "lip": (
            "Mandarin lip reading",
            "Read the number continuously, digit by digit. Face the camera. Speak naturally with your mouth clearly visible.",
        ),
        "write": (
            "Inkless handwriting",
            "Write the characters below from left to right on blank paper with an inkless pen. Keep your hand and pen tip visible and leave no marks.",
        ),
        "sign": (
            "Taiwan Sign Language (TSL)",
            "Sign the full number continuously as agreed with a Taiwan Sign Language user. Keep your face, hands and upper body in frame.",
        ),
    }
    template = Path(__file__).with_name("templates") / "cues.html"
    cards = defaultdict(list)
    for row in schedule(items):
        if row.get("profile") != PROFILE:
            raise ValueError("Expected continuous number cues")
        cards[row["actor"]].append(
            {"clip": row["clip"], "number": row["facts"][KEYS["number"]], "word": row["text"]}
        )
    template_text = template.read_text(encoding="utf-8")
    for role, cues in cards.items():
        title, guide = instructions[role.split("-")[0]]
        payload = {
            "title": title + " · " + role,
            "guide": guide,
            "items": sorted(cues, key=lambda item: item["clip"]),
        }
        raw = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
        yield role + ".html", template_text.replace("@@DATA@@", raw)


def write_cues(items, folder):
    folder.mkdir(mode=0o700)
    for name, page in _cue_pages(items):
        (folder / name).write_text(page, encoding="utf-8")


def random_pairs(rng, public):
    """Original position rotation. The public exclusions must not be modified in place."""
    pairs = []
    used = set(public)
    for split, dim, n in product(SIZES, DIMENSIONS, LENGTHS):
        for j in range(SIZES[split]):
            pos = j % (n - 1 if dim == "order" else n)
            while True:
                a = "".join(str(rng.randrange(10)) for _ in range(n))
                chars = list(a)
                if dim == "order":
                    chars[pos], chars[pos + 1] = chars[pos + 1], chars[pos]
                else:
                    chars[pos] = str(rng.randrange(10))
                b = "".join(chars)
                if a != b and a not in used and b not in used:
                    break
            used.update((a, b))
            pairs.append({"split": split, "dimension": dim, "numbers": [a, b]})
    return pairs


def make_plan(folder, *, balanced=False):
    if folder.exists():
        raise ValueError("Use a new private directory")
    rng = random.SystemRandom()
    public = _public()
    pairs = (number_design.generate if balanced else random_pairs)(rng, public)
    if balanced and not number_design.meets_design(pairs, public):
        raise ValueError("Unexpected coverage in generated number plan")
    items = _items(pairs)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "plan"
        stage.mkdir(mode=0o700)
        counts = plan(items, stage)
        write_cues(items, stage / "cues")
        (stage / "numbers.json").write_text(json.dumps(pairs, indent=2) + "\n")
        fingerprint = hashlib.sha256((stage / "numbers.json").read_bytes()).hexdigest()
        (stage / "numbers.sha256").write_text(fingerprint + "\n")
        stage.rename(folder)
    return {
        "catalog_sha256": fingerprint,
        "planned": sum(counts.values()),
        **{s: sum(v for (split, _), v in counts.items() if split == s) for s in SIZES},
    }


def _read_plan(folder, expected=None):
    blob = (folder / "numbers.json").read_bytes()
    fingerprint = hashlib.sha256(blob).hexdigest()
    if fingerprint != (folder / "numbers.sha256").read_text().strip():
        raise ValueError("Number plan digest changed")
    if expected is not None and expected != fingerprint:
        raise ValueError("Number plan differs from the external checksum")
    pairs = json.loads(blob)
    items = _items(pairs)
    if items != load(folder / "messages.jsonl") or schedule(items) != load(
        folder / "schedule.jsonl"
    ):
        raise ValueError("Number plan and recording cues disagree")
    return items, pairs, fingerprint


def read_plan(folder):
    return _read_plan(folder)[0]


def audit_plan(folder, *, expected=None, require_balanced=False):
    """Report the planned contrasts once, without printing any target or reader key."""
    items, pairs, fingerprint = _read_plan(folder, expected)
    cards = folder / "cues"
    pages = dict(_cue_pages(items))
    if cards.is_symlink() or {p.name for p in cards.glob("*.html")} != pages.keys():
        raise ValueError("Cue cards do not cover exactly the planned roles")
    for name, content in pages.items():
        page = cards / name
        if page.is_symlink() or not page.is_file() or page.read_text(encoding="utf-8") != content:
            raise ValueError(f"Recording card has changed: {name}")
    groups = {s: [p for p in pairs if p["split"] == s] for s in SIZES}
    public = _public()
    balanced = number_design.meets_design(pairs, public)
    if require_balanced and not balanced:
        raise ValueError("Number plan does not satisfy the balanced design")
    runs = {
        split: number_design.triples(n for p in pairs for n in p["numbers"])
        for split, pairs in groups.items()
    }
    return {
        "catalog_sha256": fingerprint,
        "externally_checked": expected is not None,
        "verified_cards": len(pages),
        "balanced": balanced,
        "shared_triples": len(runs["dev"] & runs["test"]),
        "public_triples": len((runs["dev"] | runs["test"]) & number_design.triples(public)),
        "splits": {split: number_design.coverage(pairs) for split, pairs in groups.items()},
    }
