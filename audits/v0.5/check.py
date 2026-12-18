"""Independent, post hoc person and word omission checks for the v0.5 release.

No project imports. Use recorded candidates only, with fixed training fits.
"""

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction
from hashlib import file_digest, sha256
from itertools import product
from math import isfinite
from pathlib import Path
from zipfile import ZipFile

ARCHIVE = "a0f109623d6c90720839af187869163a11b9899ae3ff31d57f3ccdb61ef86e71"
FILES = {
    "data/holdout/index.jsonl": "cd1ccf54187974e44a68292d7667ee12646bb10b8e33f71790bdd0c18604ae6b",
    "reports/holdout-scores.jsonl": "8b8153974c67d8de6ea73b52ab2e3707f3e3ffcbd44f777c166f1e072ba91244",
    "reports/holdout-overlap.json": "ccbbca0dfd9a47b0298fe96793f5fca87dd5a0d1a56305e5026541314710fd63",
    "reports/holdout.json": "3437714f9b396fa44ef66e108d8eb43f72dfaf4767f38e135d535d510eaf2db8",
}


def read(source):
    """Read a release ZIP without extracting it or consult just the four local files."""
    if source.is_dir():
        data = {name: (source / name).read_bytes() for name in FILES}
    else:
        with source.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != ARCHIVE:
                raise ValueError("Unexpected v0.5 ZIP digest")
            stream.seek(0)
            with ZipFile(stream) as bundle:
                data = {name: bundle.read("Motion2Meaning-Bench/" + name) for name in FILES}
    for name, content in data.items():
        if sha256(content).hexdigest() != FILES[name]:
            raise ValueError(f"Not a v0.5 input: {name}")
    return data


def classify(raw):
    index = {i["sha256"]: i for i in map(json.loads, raw["data/holdout/index.jsonl"].splitlines())}
    scores = list(map(json.loads, raw["reports/holdout-scores.jsonl"].splitlines()))
    header = scores.pop(0)
    published = json.loads(raw["reports/holdout-overlap.json"])
    assert header["index_sha256"] == FILES["data/holdout/index.jsonl"]
    assert published["scores_sha256"] == FILES["reports/holdout-scores.jsonl"]
    assert published["single_report_sha256"] == FILES["reports/holdout.json"]
    people = {
        m: sorted({i["actor"] for i in index.values() if i["mode"] == m}) for m in ("lip", "sign")
    }
    assert len(index) == 120 and all(len(a) == 4 for a in people.values())
    assert len(scores) == 482
    tally = Counter()
    fits = Counter()
    seen = set()
    classified = 0
    for row in scores:
        m = row["mode"]
        name = (row["study"], m, row["method"])
        fit = (*name, row["held_out"], tuple(sorted(row["changed_actors"])))
        assert fit not in seen
        seen.add(fit)
        fits[name] += 1
        axis = row["axis"]
        assert len(axis) == len(set(axis))
        conditions = {}
        eligible = {k for k, i in index.items() if i["mode"] == m and i["text"] in axis}
        for obs in row["trials"]:
            key = obs["sha256"]
            eligible.remove(key)
            tag, vector = index[key], obs["scores"]
            assert len(vector) == len(axis) and all(map(isfinite, vector))
            real = axis.index(tag["text"])
            distinct = all(vector[real] > value for j, value in enumerate(vector) if j != real)
            cell = (tag["actor"], tag["text"], tag["altered"])
            assert cell not in conditions
            conditions[cell] = distinct
            classified += 1
        assert not eligible
        for person, word, altered in conditions:
            if not altered:
                tally[name, person, word] += (
                    conditions[person, word, True] and conditions[person, word, False]
                )
        assert all((p, w, not a) in conditions for p, w, a in conditions)
    assert classified == 27744
    return people, fits, tally, classified


def present(x):
    return round(float(x), 6)


def check(x, y):
    assert abs(float(x) - y) < 5.01e-7, (float(x), y)


def calculate(raw):
    people, fits, tally, classified = classify(raw)
    published = json.loads(raw["reports/holdout-overlap.json"])
    single = json.loads(raw["reports/holdout.json"])
    methods = ("original", "balanced")
    modes = ("lip", "sign")

    def summarize(study, scope):
        frozen = published[study][scope]
        words = frozen["words"]

        def rate(m, method, actor, word):
            key = (study, m, method)
            return Fraction(tally[key, actor, word], fits[key])

        for m, method in product(modes, methods):
            base = single[study][m][scope]["methods"][method]
            check(sum(rate(m, method, a, w) for a, w in product(people[m], words)), base["both"])

        def rows(w_omit, lip_omit, sign_omit):
            subset = [w for w in words if w != w_omit]
            speakers = [a for a in people["lip"] if a != lip_omit]
            signers = [a for a in people["sign"] if a != sign_omit]
            n = len(subset) * len(speakers) * len(signers)
            by_method = {}
            for a, b in product(methods, repeat=2):
                val = sum(
                    rate("lip", a, x, w) * rate("sign", b, y, w)
                    for w, x, y in product(subset, speakers, signers)
                )
                if lip_omit is None and sign_omit is None:
                    ref = frozen["methods"][a + "-" + b]["single"]
                    check(val, ref["observed"] if w_omit is None else ref["drop_one"][w_omit])
                by_method[a, b] = val
            old = by_method["balanced", "original"]
            new = by_method["balanced", "balanced"]
            gain = sum(
                rate("sign", "balanced", a, w) - rate("sign", "original", a, w)
                for a, w in product(signers, subset)
            )
            return {
                "omit_speaker": lip_omit,
                "omit_signer": sign_omit,
                "n": n,
                "sign_gain_pp": present(100 * gain / (len(subset) * len(signers))),
                "joint_original": present(old),
                "joint_balanced": present(new),
                "joint_change_pp": present(100 * (new - old) / n),
                "both_changed_pp": present(100 * (new - by_method["original", "original"]) / n),
            }

        out = []
        for word in [None, *words]:
            entry = {"omit_word": word, "full": rows(word, None, None)}
            for label, left, right in (
                ("one_speaker", people["lip"], [None]),
                ("one_signer", [None], people["sign"]),
                ("one_each", people["lip"], people["sign"]),
            ):
                results = [rows(word, x, y) for x, y in product(left, right)]
                d = [r["joint_change_pp"] for r in results]
                entry[label] = {
                    "n": len(d),
                    "joint_lower": sum(v < 0 for v in d),
                    "joint_tied": d.count(0),
                    "joint_higher": sum(v > 0 for v in d),
                    "sign_higher": sum(r["sign_gain_pp"] > 0 for r in results),
                    "reversal": sum(
                        r["sign_gain_pp"] > 0 and r["joint_change_pp"] < 0 for r in results
                    ),
                    "both_higher": sum(r["both_changed_pp"] > 0 for r in results),
                    "change_pp": [min(d), max(d)],
                    "details": results,
                }
            out.append(entry)
        return out

    checks = {
        study + "-" + scope: summarize(study, scope)
        for study, scope in [
            ("primary", "shared"),
            ("primary", "without_e"),
            ("drop_word", "shared"),
        ]
    }
    return {
        "inputs": FILES,
        "predictions": classified,
        "fits": sum(fits.values()),
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="v0.5 ZIP or extracted project root")
    parser.add_argument(
        "--json", action="store_true", help="print the recomputed tables after verification"
    )
    args = parser.parse_args()
    if not __debug__:
        sys.exit("Checks require Python without -O")
    result = calculate(read(args.source))
    expected = Path(__file__).with_name("results.json").read_bytes()
    content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if expected != content.encode("utf-8"):
        sys.exit("results.json differs from the recomputed tables")
    if args.json:
        sys.stdout.buffer.write(content.encode("utf-8"))
    else:
        print("Verified 482 fits, 27,744 predictions and 400 person and word subsets.")


if __name__ == "__main__":
    main()
