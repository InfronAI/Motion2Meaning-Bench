"""Sensitivity analysis grouped by unordered normalized reference facts, within one suite."""

from collections import Counter, defaultdict

from .grade import canonical
from .stats import cluster_bootstrap_ci


def content_keys(rows):
    labels = defaultdict(dict)
    for row in rows:
        facts = canonical(row["facts"], row.get("rules"))
        value = tuple(sorted(facts.items()))
        sides = labels[row["pair"]]
        if sides.setdefault(row["side"], value) != value:
            raise ValueError("Inconsistent reference within a pair")
    if any(set(sides) != {"A", "B"} for sides in labels.values()):
        raise ValueError("Missing reference side")
    return {pid: tuple(sorted(sides.values())) for pid, sides in labels.items()}


def source_blocks(rows, labels=None):
    """Join content contrasts transitively if a recorded clip occurs in both.

    These conservative blocks diagnose dependence. They do not measure the
    number of statistically independent observations.
    """
    labels = labels or content_keys(rows)
    parents = {key: key for key in set(labels.values())}

    def root(key):
        while parents[key] != key:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    sources = defaultdict(set)
    for row in rows:
        label = labels[row["pair"]]
        for clip in row.get("clips", []):
            touched = sources[clip]
            if touched:
                left, right = sorted([root(label), root(next(iter(touched)))])
                parents[right] = left
            touched.add(label)
    blocks = {pid: root(label) for pid, label in labels.items()}
    sizes = Counter(root(label) for label in parents)
    linked = {
        "fact_contrasts": len(parents),
        "components": len(sizes),
        "component_sizes": sorted(sizes.values(), reverse=True),
        "shared_recordings": sum(len(values) > 1 for values in sources.values()),
    }
    return blocks, linked


def content_interval(rows):
    """Retain the original pair weighting, changing only the resampling unit."""
    labels = content_keys(rows)
    groups = defaultdict(list)
    for row in rows:
        groups[row["pair"], row["take"], row["mode"]].append(row["exact"])
    clusters = defaultdict(list)
    for (pid, _, _), values in sorted(groups.items()):
        if len(values) != 2:
            raise ValueError("Expected two outcomes in each pair")
        clusters[labels[pid]].append(int(all(values)))
    result = cluster_bootstrap_ci([clusters[k] for k in sorted(clusters)])
    _, linked = source_blocks(rows, labels)
    if linked["shared_recordings"]:
        result["source_linkage"] = linked
    return result


def paired_content(left, right, labels):
    """Exact, two-sided sign flip of all differences in each content block together."""
    if not left or left.keys() != right.keys():
        raise ValueError("Expected matched outcomes")
    groups = defaultdict(list)
    for key in sorted(left):
        groups[labels[key[0]]].append(right[key] - left[key])
    distribution = {0: 1}
    observed = informative = 0
    for diffs in groups.values():
        delta = sum(diffs)
        if not delta:
            continue
        observed += delta
        informative += 1
        nxt = Counter()
        for value, weight in distribution.items():
            nxt[value + delta] += weight
            nxt[value - delta] += weight
        distribution = nxt
    tail = sum(weight for x, weight in distribution.items() if abs(x) >= abs(observed))
    # Shift differences into [0,1] for the weighted cluster bootstrap.
    shifted = [[(d + 1) / 2 for d in groups[k]] for k in sorted(groups)]
    ci = cluster_bootstrap_ci(shifted)["ci_95"]
    return {
        "clusters": len(groups),
        "nonzero_clusters": informative,
        "delta_bootstrap_95": [round(2 * x - 1, 6) for x in ci],
        "sign_flip_p_two_sided": round(tail / sum(distribution.values()), 8)
        if informative
        else None,
    }
