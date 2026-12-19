"""Private sentence readings. Count a whole set of facts, never a mosaic of three answers."""

from .grade import KEYS
from collections import Counter, defaultdict
from typing import NamedTuple

from .grade import canonical, characters, distance

PROFILE = "messages-reading-v1"


class Reading(NamedTuple):
    facts: tuple
    transcript: str


def parse(value):
    if (
        not isinstance(value, dict)
        or value.keys() != {"text", "facts"}
        or not isinstance(value["text"], str)
        or len(value["text"]) > 512
        or not any(c.isalnum() for c in characters(value["text"]))
        or not isinstance(value["facts"], dict)
        or not {KEYS["event"], "event"}.intersection(value["facts"])
        or value["facts"].get(KEYS["negated"], value["facts"].get("negated")) not in ("0", "1")
        or any(not isinstance(v, str) or len(v) > 64 for v in value["facts"].values())
    ):
        raise ValueError("Provide a transcript, action and explicit polarity, or abstain")
    facts = canonical(value["facts"])
    return Reading(tuple(sorted(facts.items())), characters(value["text"]))


def reference(row):
    facts = canonical(row["facts"], row.get("rules"))
    if row["profile"] == PROFILE:
        return tuple(sorted(facts.items()))
    return facts[row["target"]]


def choice(value):
    return value.facts if isinstance(value, Reading) else value


def details(rows, groups):
    """Target accuracy is diagnostic. Different paraphrases can share the same facts."""
    dimensions = defaultdict(
        lambda: Counter(
            clips=0,
            judgments=0,
            abstained=0,
            target_hits=0,
            majority_target_hits=0,
            majority_facts_hits=0,
        )
    )
    transcription = defaultdict(lambda: Counter(judgments=0, characters=0, edits=0, exact=0))
    for name, row in rows.items():
        fact_set = reference(row)
        target = row["target"]
        default = "0" if target == KEYS["negated"] else None
        expected = dict(fact_set).get(target, default)
        if expected is None:
            raise ValueError("Missing target fact")
        votes = [v for _, v, _ in groups[name]]
        hits = sum(v is not None and dict(v.facts).get(target, default) == expected for v in votes)
        dimensions[row["dimension"]].update(
            clips=1,
            judgments=len(votes),
            abstained=votes.count(None),
            target_hits=hits,
            majority_target_hits=int(hits >= 2),
            majority_facts_hits=int(sum(choice(v) == fact_set for v in votes) >= 2),
        )
        if row["mode"] != "sign":
            ref = characters(row["text"])
            for vote in votes:
                text = vote.transcript if vote is not None else ""
                transcription[row["mode"]].update(
                    judgments=1,
                    characters=len(ref),
                    edits=distance(ref, text),
                    exact=int(ref == text),
                )
    return {"by_dimension": dict(dimensions), "transcription": dict(transcription)}
