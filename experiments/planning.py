"""Prospective sensitivity, not observations. One paired binary outcome per content contrast."""

import json
from functools import cache
from math import comb, fsum


def binomial(n, hits, p):
    return comb(n, hits) * p**hits * (1 - p) ** (n - hits)


@cache
def conditional_power(discordant, win_share):
    """Two-sided exact McNemar at alpha .05, conditional on the number of changes."""
    tail = 0
    probability = []
    for k in range(discordant // 2 + 1):
        tail += comb(discordant, k)
        if 40 * tail > 2**discordant:
            break
        probability.extend(binomial(discordant, h, win_share) for h in (k, discordant - k))
    return fsum(probability)


def power(n, change_rate, win_share):
    """Average the exact test's rejection probability over the binomial discordant count."""
    if type(n) is not int or n < 1 or not 0 <= change_rate <= 1 or not 0 <= win_share <= 1:
        raise ValueError("Expected positive pairs and valid probabilities")
    return fsum(binomial(n, k, change_rate) * conditional_power(k, win_share) for k in range(n + 1))


def sensitivity():
    scenarios = []
    for d, r in [(0.2, 0.75), (0.4, 0.75), (0.4, 0.625), (0.4, 0.875)]:
        # Four equally sized dimension x length strata in the private number plan.
        balanced = next(n for n in range(4, 601, 4) if power(n, d, r) >= 0.8)
        scenarios.append(
            {
                "discordant_probability": d,
                "right_win_share_among_discordant": r,
                "absolute_delta": round(d * (2 * r - 1), 6),
                "power": {
                    str(n): round(power(n, d, r), 6) for n in (6, 12, 18, 24, 48, 96, balanced)
                },
                "first_multiple_of_four_at_80_percent": balanced,
            }
        )
    return {
        "status": "prospective_assumptions_only",
        "unit": "one binary outcome per independent content pair and model",
        "test": "two-sided exact McNemar",
        "alpha": 0.05,
        "scenarios": scenarios,
    }


if __name__ == "__main__":
    print(json.dumps(sensitivity(), indent=2))
