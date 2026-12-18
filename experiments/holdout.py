"""Paired outcomes on the same word sets, with every trained classifier used unchanged."""

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product

from experiments import holdout_data as data
from experiments import holdout_models as models
from experiments import newwords_data as ten
from experiments import newwords_models as prior
from experiments.newwords import paired_events, serialize, value
from experiments.transfer import line
from experiments.transfer_data import digest
from m2m.catalog import ROOT

REPORT = ROOT / "reports/holdout.json"
SCOPES = ("shared", "all", "without_e")


def paired(events, people, words):
    """Test two recordings of one person and word under the same fitted classifier."""
    if {r["actor"] for r in events} != set(people):
        raise ValueError("Different follow-up actors")
    result = {}
    for actor in people:
        local = [r for r in events if r["actor"] == actor and r["text"] in words]
        group = paired_events(local, words)
        result.update({(actor, key): v for key, v in group.items()})
    return result


def summarize(fits, reference, people, words):
    """Equal-weight omissions and allocations. The baseline uses the identical training people."""
    n = len(people) * len(words)
    omitted = Counter(h for h, _, _ in fits)
    if not omitted or omitted.keys() != reference.keys() or len(set(omitted.values())) != 1:
        raise ValueError("Unequal allocation multiplicity or omitted person")
    counts = Counter()
    previous = Counter()
    by_actor, by_word = defaultdict(Counter), defaultdict(Counter)
    changes = []
    for omit, old, current in fits:
        baseline = reference[omit]
        if set(current) != set(product(people, words)) or baseline.keys() != current.keys():
            raise ValueError("Incomparable populations")
        if set(old) != set(product([omit], words)):
            raise ValueError("Mismatched original holdout")
        delta = 0
        for (person, word), state in current.items():
            a, b = baseline[person, word]["both"], state["both"]
            counts.update(state)
            counts.update(kept=a and b, gained=b and not a, lost=a and not b)
            delta += b - a
            for table, key in [(by_actor, person), (by_word, word)]:
                table[key].update(baseline=a, both=b)
        changes.append(delta)
        for state in old.values():
            previous.update(state)
    total = len(fits)

    def divide(stats):
        return {key: value(Fraction(v, total)) for key, v in stats.items()}

    def strata(rows, denom):
        return {
            k: dict(
                divide(v),
                n=denom,
                delta_pp=value(Fraction((v["both"] - v["baseline"]) * 100, total * denom)),
            )
            for k, v in rows.items()
        }

    if (
        counts["both"] != counts["gained"] + counts["kept"]
        or sum(changes) != counts["gained"] - counts["lost"]
    ):
        raise ValueError("Unpaired changes")
    reps = next(iter(omitted.values()))
    return {
        **divide(counts),
        "n": n,
        "fits": total,
        "delta_pp": value(Fraction(sum(changes) * 100, total * n)),
        "fit_range_pp": [value(Fraction(k * 100, n)) for k in (min(changes), max(changes))],
        "fit_signs": {
            "better": sum(k > 0 for k in changes),
            "same": changes.count(0),
            "worse": sum(k < 0 for k in changes),
        },
        "prior": {"n": len(omitted) * len(words), "both": value(Fraction(previous["both"], reps))},
        "by_actor": strata(by_actor, len(words)),
        "by_word": strata(by_word, len(people)),
    }


def evaluate(old=None, new=None):
    old = ten.read() if old is None else old
    new = data.read() if new is None else new
    fits = defaultdict(list)
    n = 0
    calls = 0
    for meta, original, current in models.results(old, new):
        fits[meta["study"], meta["mode"], meta["method"]].append(
            (meta["held_out"], original, current)
        )
        n += 1
        calls += len(current)
    result = {
        "scores_sha256": digest(models.SCORES),
        "videos": len(new),
        "fits": n,
        "scored": calls,
    }
    for study, mode in product(prior.ANALYSES, data.PEOPLE):
        _, people, axis = ten.cohort(old, sensitivity=study == "drop_word")
        actors = data.PEOPLE[mode]
        eligible = [w for w in axis if w not in data.EXCLUDE[mode]]
        scopes = {"shared": [w for w in eligible if w in data.SHARED], "all": eligible}
        if study == "primary":
            scopes["without_e"] = [w for w in data.SHARED if w != "饿"]
        block = {"people": list(actors), "axis": list(axis), "omissions": list(people[mode])}
        for scope, words in scopes.items():
            rows = {}
            reference = {}
            for method in prior.METHODS:
                groups = [
                    (hold, paired(a, [hold], words), paired(b, actors, words))
                    for hold, a, b in fits[study, mode, method]
                ]
                if method == "original":
                    reference = {hold: b for hold, _, b in groups}
                    if len(reference) != len(groups) or set(reference) != set(people[mode]):
                        raise ValueError("Missing matched original fit")
                rows[method] = summarize(groups, reference, actors, words)
            block[scope] = {"words": words, "methods": rows}
        result.setdefault(study, {})[mode] = block
    result["all_positive"] = all(
        result[s][m]["shared"]["methods"]["balanced"]["delta_pp"] > 0
        for s, m in product(prior.ANALYSES, data.PEOPLE)
    )
    return result


def verify(*, refit=False):
    from scripts.verify_newwords import overlap

    old = ten.read()
    new = data.read(inspect=refit)
    overlap(new)
    report = evaluate(old, new)
    if (report["videos"], report["fits"], report["scored"]) != (120, 482, 27744):
        raise ValueError("Unexpected holdout size")
    if serialize(report) != REPORT.read_text():
        raise ValueError("Unexpected follow-up results")
    if refit:
        with models.SCORES.open(encoding="utf-8") as saved:
            for fit, row in zip(models.records(old, new), saved, strict=True):
                if line(fit) + "\n" != row:
                    raise ValueError("Different follow-up fit")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--refit", action="store_true", help="Refit and rescore every archived vector"
    )
    group.add_argument("--write", action="store_true", help="Create a new result file")
    args = parser.parse_args()
    if args.write:
        summary = evaluate()
        with REPORT.open("x", encoding="utf-8") as out:
            out.write(serialize(summary))
    else:
        summary = verify(refit=args.refit)
    print("Holdout", {k: summary[k] for k in ("videos", "fits", "scored", "all_positive")})
