"""Check each contrast independently by enumerating pairs of correct fits in SQLite."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from check import read


def verify(raw, actual):
    data = {x["sha256"]: x for x in map(json.loads, raw["data/holdout/index.jsonl"].splitlines())}
    runs = list(map(json.loads, raw["reports/holdout-scores.jsonl"].splitlines()[1:]))
    groups = {
        channel: {x["actor"] for x in data.values() if x["mode"] == channel} | {None}
        for channel in ["lip", "sign"]
    }
    cx = sqlite3.connect(":memory:")
    # GROUP BY can otherwise spill to a temporary file on a read-only host.
    cx.execute("PRAGMA temp_store = MEMORY")
    cx.execute("create table truth (scope, channel, method, fit, actor, word, changed, correct)")
    for rid, entry in enumerate(runs):
        for row in entry["trials"]:
            x = data[row["sha256"]]
            labels = [
                k
                for k, v in zip(entry["axis"], row["scores"], strict=True)
                if max(row["scores"]) == v
            ]
            cx.execute(
                "insert into truth values (?,?,?,?,?,?,?,?)",
                (
                    entry["study"],
                    x["mode"],
                    entry["method"],
                    rid,
                    x["actor"],
                    x["text"],
                    int(x["altered"]),
                    int(labels == [x["text"]]),
                ),
            )
    cx.executescript("""
    create table good as
    select scope,channel,method,fit,actor,word from truth
     group by scope,channel,method,fit,actor,word
     having count(*)=2 and sum(correct)=2 and count(distinct changed)=2;
    create index byword on good(scope, channel, word);
    create table joint as
     select a.scope,a.method as lip,b.method as sign,a.word,a.actor as speaker,b.actor as signer,count(*) as hits
     from good as a join good as b on a.scope=b.scope and a.word=b.word
     where a.channel='lip' and b.channel='sign'
     group by a.scope,a.method,b.method,a.word,a.actor,b.actor;
    create table qty as select scope,channel,method,count(distinct fit) as nfit from truth group by scope,channel,method;
    """)
    comparisons = 0

    def agree(x, y):
        nonlocal comparisons
        assert abs(x - y) < 5.001e-7, (x, y)
        comparisons += 1

    def verify_subset(item, scope, ws):
        places = ",".join("?" for _ in ws)
        a, b = item["omit_speaker"], item["omit_signer"]
        n = len(ws) * (4 - (a is not None)) * (4 - (b is not None))
        assert item["n"] == n

        def total(lip, sign):
            return cx.execute(
                f"""
              select cast(coalesce(sum(j.hits),0) as real)/x.nfit/y.nfit
                from qty as x join qty as y on x.scope=y.scope
                left join joint as j on j.scope=x.scope and j.lip=x.method and j.sign=y.method
                  and j.speaker is not ? and j.signer is not ? and j.word in ({places})
                where x.channel='lip' and y.channel='sign' and x.scope=? and x.method=? and y.method=?
            """,
                (a, b, *ws, scope, lip, sign),
            ).fetchone()[0]

        def signed(method):
            return cx.execute(
                f"""
                select cast(count(g.fit) as real)/q.nfit from qty q left join good as g
                on g.scope=q.scope and g.method=q.method and g.channel=q.channel
                   and g.actor is not ? and g.word in ({places})
                where q.scope=? and q.channel='sign' and q.method=?
            """,
                (b, *ws, scope, method),
            ).fetchone()[0]

        initial = total("original", "original")
        fixed = total("balanced", "original")
        changed = total("balanced", "balanced")
        agree(item["joint_original"], fixed)
        agree(item["joint_balanced"], changed)
        agree(item["joint_change_pp"], 100 * (changed - fixed) / n)
        agree(item["both_changed_pp"], 100 * (changed - initial) / n)
        agree(
            item["sign_gain_pp"],
            100 * (signed("balanced") - signed("original")) / (len(ws) * (4 - (b is not None))),
        )

    assert set(actual) == {"primary-shared", "primary-without_e", "drop_word-shared"}
    for label, blocks in actual.items():
        scope, group = label.split("-")
        words = {
            z[0]
            for z in cx.execute(
                "select word from truth where scope=? group by word having count(distinct channel)=2",
                (scope,),
            )
        }
        if group == "without_e":
            words.discard("饿")
        assert len(blocks) == len(words) + 1
        assert {row["omit_word"] for row in blocks} == words | {None}
        for family in blocks:
            ws = words - {family["omit_word"]}
            exclusions = [family["full"]] + [
                a for k in ["one_speaker", "one_signer", "one_each"] for a in family[k]["details"]
            ]
            assert len(exclusions) == 25
            assert {(z["omit_speaker"], z["omit_signer"]) for z in exclusions} == {
                (x, y) for x in groups["lip"] for y in groups["sign"]
            }
            for item in exclusions:
                verify_subset(item, scope, ws)
    cx.close()
    assert comparisons == 2000
    print("SQLite direct join verified 400 subsets with 2,000 checks of recorded predictions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="v0.5 ZIP or extracted project root")
    args = parser.parse_args()
    if not __debug__:
        sys.exit("Checks require Python without -O")
    results = json.loads(Path(__file__).with_name("results.json").read_bytes())
    verify(read(args.source), results["checks"])
