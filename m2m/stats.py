"""Exact binomial, cluster-bootstrap and paired McNemar statistics using only the standard library."""

import math
import random
from collections import defaultdict
from fractions import Fraction


def wilson_ci(k, n, z=1.959963984540054):
    """95% Wilson score interval for a binomial proportion k/n."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError("Expected 0 <= k <= n with n > 0")
    p = k / n
    z2 = z * z
    denom = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z2 / (4 * n)) / n) / denom
    return [round(max(0.0, center - half), 6), round(min(1.0, center + half), 6)]


def _binom_cdf(k, n, p):
    """Exact P(X <= k) for X ~ Binomial(n, p), stable in log-space."""
    if p <= 0.0:
        return 1.0 if k >= 0 else 0.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    log_p, log_q = math.log(p), math.log1p(-p)
    lg_n1 = math.lgamma(n + 1)
    total = 0.0
    for i in range(k + 1):
        log_pmf = lg_n1 - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * log_p + (n - i) * log_q
        total += math.exp(log_pmf)
    return min(1.0, total)


def clopper_pearson_ci(k, n, alpha=0.05):
    """Exact two-sided (1 - alpha) Clopper-Pearson confidence interval."""
    if n <= 0 or not 0 <= k <= n or not 0 < alpha < 1:
        raise ValueError("Invalid binomial parameters")
    half = alpha / 2.0
    if k == 0:
        low = 0.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2.0
            # P(X >= k) = 1 - P(X <= k - 1) = alpha / 2
            if 1.0 - _binom_cdf(k - 1, n, mid) < half:
                lo = mid
            else:
                hi = mid
        low = (lo + hi) / 2.0
    if k == n:
        high = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2.0
            # P(X <= k) = alpha / 2
            if _binom_cdf(k, n, mid) > half:
                lo = mid
            else:
                hi = mid
        high = (lo + hi) / 2.0
    return [round(low, 6), round(high, 6)]


def cluster_bootstrap_ci(groups, *, resamples=2000, seed=0, alpha=0.05):
    """Resample whole semantic clusters (pair IDs) with replacement.

    Each element of ``groups`` is a non-empty list of 0/1 outcomes belonging to
    one content cluster (for example, all takes/views/modes of a pair ID).
    """
    if not groups or any(not g for g in groups) or resamples < 100:
        raise ValueError("Expected non-empty outcome clusters and >= 100 resamples")
    m = len(groups)
    sums = [sum(g) for g in groups]
    sizes = [len(g) for g in groups]
    rng = random.Random(seed)
    estimates = []
    for _ in range(resamples):
        num = den = 0
        for _ in range(m):
            idx = rng.randrange(m)
            num += sums[idx]
            den += sizes[idx]
        estimates.append(num / den)
    estimates.sort()
    lo_idx = max(0, min(resamples - 1, math.floor((alpha / 2.0) * resamples)))
    hi_idx = max(0, min(resamples - 1, math.ceil((1.0 - alpha / 2.0) * resamples) - 1))
    point = sum(sums) / sum(sizes)
    return {
        "estimate": round(point, 6),
        "ci_95": [round(estimates[lo_idx], 6), round(estimates[hi_idx], 6)],
        "clusters": m,
        "units": sum(sizes),
        "resamples": resamples,
    }


def _group_outcomes(rows, group_by):
    buckets = defaultdict(list)
    for r in rows:
        buckets[tuple(r[k] for k in group_by)].append(r)
    return {key: int(all(item["exact"] for item in group)) for key, group in buckets.items()}


def confidence_intervals(rows, triads=False, *, views=False):
    """Compute exact binomial and pair-clustered 95% confidence intervals for a cohort."""
    n = len(rows)
    exact_hits = sum(int(bool(r["exact"])) for r in rows)
    target_hits = sum(int(bool(r["target_hit"])) for r in rows)

    pair_map = _group_outcomes(rows, ("pair", "take", "mode"))
    pair_hits = sum(pair_map.values())
    pair_n = len(pair_map)

    by_pair_cluster = defaultdict(list)
    for (pid, _, _), outcome in sorted(pair_map.items()):
        by_pair_cluster[pid].append(outcome)
    ordered_clusters = [by_pair_cluster[k] for k in sorted(by_pair_cluster)]

    result = {
        "pair": {
            "k": pair_hits,
            "n": pair_n,
            "clopper_pearson_95": clopper_pearson_ci(pair_hits, pair_n),
            "wilson_95": wilson_ci(pair_hits, pair_n),
            "cluster_bootstrap_95": cluster_bootstrap_ci(ordered_clusters)["ci_95"],
            "clusters": len(ordered_clusters),
        },
        "accuracy": {
            "k": exact_hits,
            "n": n,
            "clopper_pearson_95": clopper_pearson_ci(exact_hits, n),
            "wilson_95": wilson_ci(exact_hits, n),
        },
        "target_accuracy": {
            "k": target_hits,
            "n": n,
            "clopper_pearson_95": clopper_pearson_ci(target_hits, n),
            "wilson_95": wilson_ci(target_hits, n),
        },
    }
    if triads:
        tri_map = _group_outcomes(rows, ("pair", "take", "side"))
        tri_hits = sum(tri_map.values())
        tri_n = len(tri_map)
        result["three_way"] = {
            "k": tri_hits,
            "n": tri_n,
            "clopper_pearson_95": clopper_pearson_ci(tri_hits, tri_n),
            "wilson_95": wilson_ci(tri_hits, tri_n),
        }
    if views:
        view_map = _group_outcomes(rows, ("pair", "side", "signer"))
        view_hits = sum(view_map.values())
        view_n = len(view_map)
        result["two_view"] = {
            "k": view_hits,
            "n": view_n,
            "clopper_pearson_95": clopper_pearson_ci(view_hits, view_n),
            "wilson_95": wilson_ci(view_hits, view_n),
        }
    return result


def mcnemar_exact(left_outcomes, right_outcomes, *, resamples=2000, seed=0):
    """Exact two-sided paired McNemar test and bootstrap CI on (right - left)."""
    if not left_outcomes or len(left_outcomes) != len(right_outcomes):
        raise ValueError("Paired binary outcome lists must have identical non-zero length")
    n = len(left_outcomes)
    both = left_only = right_only = neither = 0
    diffs = []
    for a, b in zip(left_outcomes, right_outcomes, strict=True):
        la, rb = int(bool(a)), int(bool(b))
        if la and rb:
            both += 1
        elif la:
            left_only += 1
        elif rb:
            right_only += 1
        else:
            neither += 1
        diffs.append(rb - la)
    discordant = left_only + right_only
    # All 2**discordant allocations are equiprobable. Keep the tail rational
    # through decimal rounding, including half-way values such as 37/128.
    ways = 1 << discordant
    tail = sum(math.comb(discordant, k) for k in range(min(left_only, right_only) + 1))
    p_value = Fraction(min(ways, 2 * tail), ways)
    rng = random.Random(seed)
    boot = []
    for _ in range(resamples):
        boot.append(sum(diffs[rng.randrange(n)] for _ in range(n)) / n)
    boot.sort()
    lo_idx = max(0, min(resamples - 1, math.floor(0.025 * resamples)))
    hi_idx = max(0, min(resamples - 1, math.ceil(0.975 * resamples) - 1))
    left_acc = (both + left_only) / n
    right_acc = (both + right_only) / n
    return {
        "n": n,
        "left_accuracy": round(left_acc, 6),
        "right_accuracy": round(right_acc, 6),
        "delta": round(right_acc - left_acc, 6),
        "delta_bootstrap_95": [round(boot[lo_idx], 6), round(boot[hi_idx], 6)],
        "both": both,
        "left_only": left_only,
        "right_only": right_only,
        "neither": neither,
        "discordant": discordant,
        "mcnemar_p_two_sided": float(round(p_value, 6)),
    }


def compare_runs(library, left_id, right_id):
    """Compare two finished runs on the same cohort or matched synthetic writing splits."""
    from .content import content_keys, paired_content, source_blocks
    from .grade import canonical, score
    from .numbers import PROFILE as NUMBER_PROFILE

    library.refresh()
    if left_id == right_id:
        raise ValueError("Choose two distinct runs to compare")
    if left_id not in library.runs or right_id not in library.runs:
        raise KeyError(f"Run not found: {left_id if left_id not in library.runs else right_id}")
    left_info, left_rec = library.runs[left_id]
    right_info, right_rec = library.runs[right_id]
    for info in (left_info, right_info):
        if info["state"] != "finished" or not info["report"] or not info["report"]["complete"]:
            raise ValueError(f"Complete finished runs required: {info['id']}")
    left_suite = library.suites[left_rec["suite"]]
    right_suite = library.suites[right_rec["suite"]]

    def signature(suite):
        return {
            (r["pair"], r["side"], r["mode"], r["take"]): (
                r["split"],
                r["text"],
                canonical(r["facts"], r.get("rules")),
            )
            for r in suite.cases.values()
        }

    if left_suite.id != right_suite.id and (
        left_suite.info["source"] != "synthetic"
        or right_suite.info["source"] != "synthetic"
        or signature(left_suite) != signature(right_suite)
    ):
        raise ValueError("Runs belong to incompatible cohorts")

    def graded_rows(suite, rec):
        by_name = {t["name"]: t for t in rec["trials"] if "error" not in t}
        rows = []
        for name, row in suite.cases.items():
            trial = by_name.get(name)
            metrics = trial["metrics"] if trial else score(row, b"")
            rows.append(dict(row, **metrics))
        return rows

    l_rows = graded_rows(left_suite, left_rec)
    r_rows = graded_rows(right_suite, right_rec)
    l_pairs = _group_outcomes(l_rows, ("pair", "take", "mode"))
    r_pairs = _group_outcomes(r_rows, ("pair", "take", "mode"))
    keys = sorted(l_pairs)
    if keys != sorted(r_pairs):
        raise ValueError("Mismatched A/B pair keys")

    l_tasks = {(r["pair"], r["side"], r["mode"], r["take"]): int(bool(r["exact"])) for r in l_rows}
    r_tasks = {(r["pair"], r["side"], r["mode"], r["take"]): int(bool(r["exact"])) for r in r_rows}
    labels = content_keys(l_rows)
    blocks, linked = source_blocks(l_rows, labels)

    def comparison(left, right):
        ordered = sorted(left)
        result = {
            **mcnemar_exact([left[k] for k in ordered], [right[k] for k in ordered]),
            "by_fact_contrast": paired_content(left, right, labels),
        }
        if linked["shared_recordings"]:
            result["source_linkage"] = linked
            result["by_source_component"] = (
                paired_content(left, right, blocks) if linked["components"] > 1 else None
            )
        return result

    result = {
        "left": left_id,
        "right": right_id,
        "left_suite": left_suite.id,
        "right_suite": right_suite.id,
        "pair": comparison(l_pairs, r_pairs),
        "task": comparison(l_tasks, r_tasks),
    }
    if left_suite.info["profile"] in ("words-v1", "digits-v1", NUMBER_PROFILE):
        # A/B, all modes and all recording roles constitute one binary outcome.
        result["all_cells"] = comparison(
            _group_outcomes(l_rows, ("pair",)), _group_outcomes(r_rows, ("pair",))
        )
    return result
