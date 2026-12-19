"""Host-side definitions for licensed visual communication benchmarks.

Raw asset IDs, compositing recipes and contrast labels never enter /app.
"""

import json
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from .grade import KEYS, VOCAB, canonical, clean

DATA = Path(__file__).resolve().parent.parent / "data/scenes"
# The same ordered response vocabulary appears in all three modalities and both splits.
WORD_BANK = tuple(VOCAB["words"])
SYLLABLE_BANK = VOCAB["syllables"]
EXAMPLES = json.loads(Path(__file__).with_name("examples.json").read_text())


def response_guide(name):
    """Public format examples and fixed word banks never depend on the answer."""
    guide = {"example": EXAMPLES[name]}
    if name == "word":
        guide["vocabulary"] = WORD_BANK
    elif name == "syllables-v1":
        guide["vocabulary"] = SYLLABLE_BANK
    elif name == "gesture-v1":
        guide["vocabulary"] = VOCAB["gestures"]
    return guide


def example(name):
    return json.dumps(EXAMPLES[name], ensure_ascii=False, separators=(",", ":"))


CSL_PROFILES = ("csl-v1", "csl-sparse-v1")
SCENES = {
    "digits-v1": {
        "family": "tasks-digits",
        "title": "Digits across three modalities",
        "coverage": "all",
        "slots": [KEYS["number"]],
        "targets": {"digit": KEYS["number"], "substitution": KEYS["number"], "order": KEYS["number"]},
        "language": "Mandarin, Taiwan Sign Language and Chinese writing",
        "note": "Single digits come from isolated speech and sign recordings. Longer sequences concatenate individual digits. Writing is synthetic. Joint accuracy requires all three modalities to match the same number.",
        "contrast": "Single change",
    },
    "words-v1": {
        "family": "tasks-words",
        "title": "Words across three modalities",
        "coverage": "all",
        "slots": [KEYS["meaning"]],
        "targets": {k: KEYS["meaning"] for k in ("animal", "quality", "activity", "material", "sensation")},
        "language": "Mandarin, Chinese National Sign Language and Chinese writing",
        "note": "Each word has a recorded syllable, frontal sign frames and simulated pen motion. Answer each clip independently using the same 16 words. The two splits use different targets, speakers and signers.",
        "contrast": "Within-category contrast",
    },
    "syllables-v1": {
        "family": "tasks-syllables",
        "title": "Mandarin syllables",
        "coverage": "lip",
        "slots": [KEYS["meaning"]],
        "targets": {f"final_{c}": KEYS["meaning"] for c in "mlnr"},
        "language": "Spoken Mandarin",
        "note": "A speaker reads two characters with the same initial and tone but different finals. Both splits use the same 12 characters and different speakers.",
        "contrast": "Final contrast",
    },
    "mandarin-v1": {
        "family": "tasks-lip",
        "title": "Mandarin lip reading",
        "coverage": "lip",
        "slots": [KEYS["action"]],
        "targets": {"verb": KEYS["action"]},
        "language": "Mandarin",
        "note": "Transcribe the sentence from the mouth crop and extract the main verb. Subjects and objects may also differ. The two recordings use different speakers.",
        "contrast": "Semantic contrast",
    },
    "csl-v1": {
        "family": "tasks-csl",
        "title": "Chinese National Sign Language",
        "coverage": "sign",
        "slots": [KEYS["meaning"]],
        "targets": {k: KEYS["meaning"] for k in ("activity", "orientation", "concept")},
        "language": "Two views",
        "note": "The same signer performs each word from the front and left. The splits share vocabulary but use different signers. Both views must be correct for joint credit. Signs may differ in more than one detail.",
        "contrast": "Meaning contrast",
    },
    "csl-sparse-v1": {
        "family": "tasks-csl-sparse",
        "title": "Chinese National Sign Language with sparse frames",
        "coverage": "sign",
        "slots": [KEYS["meaning"]],
        "targets": {
            k: KEYS["meaning"] for k in ("temporal", "person", "orientation", "place", "object", "activity")
        },
        "language": "Sparse frames",
        "note": "Each public 256 × 256 frame appears for 0.4 seconds. The splits use different signers with the same vocabulary. Since the full videos use different words, sampling alone cannot explain score differences.",
        "contrast": "Meaning contrast",
    },
    "tsl-v1": {
        "family": "tasks-sign",
        "title": "Taiwan Sign Language",
        "coverage": "sign",
        "slots": [KEYS["meaning"]],
        "targets": {
            k: KEYS["meaning"] for k in ("activity", "concept", "temporal", "numeral", "place", "person")
        },
        "language": "Taiwan Sign Language (TSL)",
        "note": "Isolated signs show the face and both hands. Scoring accepts the listed meanings and synonyms. Results do not establish performance on continuous sentences or other sign languages.",
        "contrast": "Meaning contrast",
    },
    "gesture-v1": {
        "family": "tasks-gesture",
        "title": "Touchless gestures",
        "coverage": "gesture",
        "slots": [KEYS["action"], KEYS["direction"]],
        "targets": {k: KEYS["direction"] for k in ("swipe", "fingers", "vertical", "depth")},
        "language": "Nonlinguistic gestures",
        "note": "Identify handshape and motion from the viewer’s perspective. One person performs both gestures in each pair. The splits use different people. Score gestures separately from sign language.",
        "contrast": "Direction contrast",
    },
    "grid-v1": {
        "family": "tasks-grid",
        "title": "English commands",
        "coverage": "lip",
        "slots": [KEYS["action"], KEYS["color"], KEYS["letter"], KEYS["digit"]],
        "targets": {"coordinate": KEYS["digit"]},
        "language": "English GRID corpus",
        "note": "Each clip contains a six-word command. Only the digit differs in a pair, and the speakers differ. Score the action, color, letter and digit.",
        "contrast": "Word contrast",
    },
}
BY_FAMILY = {s["family"]: p for p, s in SCENES.items()}
DIGIT_TASKS = {
    "lip": "Lip-read the Mandarin digits in order.",
    "write": "Read the inkless writing from left to right. The orange tip means pen down and gray means pen up.",
    "sign": "Read the Taiwan Sign Language digits in order.",
}
WORD_TASKS = {
    "lip": "Lip-read one monosyllabic Mandarin word.",
    "sign": "Identify one Chinese National Sign Language word from ordered frontal frames.",
    "write": "Identify one character from inkless writing. The orange tip means pen down and gray means pen up.",
}
QUESTIONS = {
    "syllables-v1": (
        "Lip-read one Mandarin syllable. Choose one character from this fixed vocabulary. "
        "The final digit in each pinyin reading indicates tone. "
        "Write the character in text. Use only meaning in facts, with the same character, without pinyin. "
        "The example is outside the vocabulary."
    ),
    "mandarin-v1": (
        "Lip-read the silent Mandarin sentence and transcribe it verbatim in Simplified Chinese. "
        "Use only action in facts. Copy the main verb without subjects, objects, aspect particles or complements."
    ),
    "tsl-v1": (
        "Translate the isolated Taiwan Sign Language word or phrase into Simplified Chinese. "
        "For numbers, use Chinese numerals or Arabic digits. Use only meaning in facts. "
        "Give a concise translation without describing the hands."
    ),
    "gesture-v1": (
        "Describe the main touchless gesture briefly in Chinese from the viewer's perspective. "
        "Ignore preparation and retraction. Use only action and direction in facts. "
        "A palm swipe moves across the image with the palm facing the camera. A two-finger swipe "
        "uses the index and middle fingers. A flat palm facing up or down moves vertically for "
        "a lift or drop. A push or pull moves along the camera axis. Use the Chinese values in the supplied vocabulary."
    ),
    "grid-v1": (
        "Lip-read the complete six-word English command. Write the verb, color, preposition, letter, "
        "number word and final word in order. Use only action, color, letter and digit in facts. "
        "Give the spoken verb, color word, single letter and one Arabic digit respectively."
    ),
}


def scene_prompt(row):
    profile = row["profile"]
    if profile == "digits-v1":
        return DIGIT_TASKS[row["mode"]] + (
            " There may be one digit or several separately presented digits, including repeats. "
            "Write consecutive Chinese numerals in text. Use only number in facts. "
            "Write Arabic digits in order without spaces or separators."
        ), "digit"
    if profile == "words-v1":
        return WORD_TASKS[row["mode"]] + (
            " Choose one character from the fixed vocabulary. "
            "Write the character in text. Use only meaning in facts, with the same character. "
            "The example is outside the vocabulary."
        ), "word"
    if profile in CSL_PROFILES:
        question = (
            "Translate one isolated Chinese National Sign Language word or phrase, viewed from "
            "the front or left, into Simplified Chinese. Use only meaning in facts. "
            "Give a concise translation without describing the hands."
        )
        if profile == "csl-sparse-v1":
            question += " The clip consists of sparse frames in chronological order."
        return question, "csl"
    return QUESTIONS[profile], profile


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
            if k in asset and (k != "title" or asset["dataset"] != "tsl"):
                citation[k] = asset[k]
        if row["stimulus"] == "sequence":
            citation["change"] += " Digit clips were concatenated in the specified order."
        if asset["dataset"] in {"csl", "csl_sparse"}:
            side = {"front": "front", "left": "left"}[asset["view"]]
            citation["change"] += f" Gloss {asset['gloss']}, signer {asset['signer']}, {side} view."
        refs.append(citation)
    return refs


def credits(row):
    blocks = ["# Motion2Meaning · Sources"]
    if row["mode"] == "write":
        blocks.append(
            "Synthetic pen motion uses stroke medians from hanzi-writer-data 2.0.1 (Make Me a Hanzi) under the Arphic Public License. Source: https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz"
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
            or row["facts"] != {KEYS["meaning"]: text}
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
                        digits = canonical({KEYS["number"]: text}, rules)[KEYS["number"]]
                        if digits != facts[KEYS["number"]] or (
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
                        if text not in WORD_BANK or text != facts[KEYS["meaning"]] or len(takes) != 1:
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
                            or facts[KEYS["meaning"]] != text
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
