"""Export the same full-cohort, per-track results as the dashboard."""

from collections import defaultdict


def leaderboard(library):
    data = library.refresh()
    by_track = defaultdict(list)
    excluded = []
    for run in data["runs"]:
        if run["eligible"]:
            by_track[run["suite"], run["track"]].append(run)
        else:
            excluded.append(
                {k: run[k] for k in ("id", "suite", "track", "state", "reasons", "done", "total")}
            )
    boards = []
    for suite in data["suites"]:
        for track in ("native", "agent", "supervised"):
            entries = by_track.get((suite["id"], track), [])
            if not entries:
                continue
            entries.sort(key=lambda run: (-run["report"]["overall"]["pair"]["accuracy"], run["id"]))
            rows = []
            previous = rank = None
            for index, run in enumerate(entries, 1):
                report = run["report"]
                overall = report["overall"]
                pair = overall["pair"]
                # All runs within a board have the same number of pairs.
                correct = round(pair["n"] * pair["accuracy"])
                if previous != correct:
                    rank, previous = index, correct
                rows.append(
                    {
                        "id": run["id"],
                        "rank": rank,
                        "correct_pairs": correct,
                        "harbor": run["harbor"],
                        **({"sampling": report["sampling"]} if "sampling" in report else {}),
                        **{k: report[k] for k in ("by_signer", "by_view") if k in report},
                        **{
                            k: report[k]
                            for k in (
                                "agent",
                                "version",
                                "model",
                                "provider",
                                "revision",
                                "runtime",
                                "verified_artifacts",
                                "agent_seconds_mean",
                                "timed_trials",
                                "cost_usd_observed",
                                "priced_trials",
                                "overall",
                                "diagnostics",
                                "by_mode",
                                "by_dimension",
                                "by_role",
                            )
                        },
                    }
                )
            boards.append({"suite": suite["id"], "track": track, "rows": rows})
    return {
        "metric": "pair.accuracy",
        "suites": data["suites"],
        "boards": boards,
        "excluded": sorted(excluded, key=lambda item: item["id"]),
        "issues": sorted(data["issues"], key=lambda item: item["id"]),
    }
