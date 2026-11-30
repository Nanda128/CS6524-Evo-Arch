"""Statistical tools for comparing stochastic optimisers (Derrac et al., 2011).

All fitness values are minimised, so "better" always means "lower".

* Kruskal-Wallis: do any of several methods differ? (non-parametric one-way test)
* Mann-Whitney U / Wilcoxon rank-sum (Mann and Whitney, 1947): does method A differ
  from method B? Two-sided, because we do not assume a direction in advance.
* Holm (1979) step-down correction: keeps the family-wise error rate at alpha when
  several comparisons are made on the same problem.
* Vargha-Delaney A12 (Vargha and Delaney, 2000): effect size, the probability that a
  run of A is better than a run of B (0.5 = no difference).
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

SIGNIFICANCE_LEVEL = 0.05


def descriptive_statistics(values) -> dict:
    """Best, worst, mean, median, standard deviation and quartiles of final results."""
    values = np.asarray([math.inf if value is None else value for value in values], dtype=float)
    finite_values = values[np.isfinite(values)]
    with np.errstate(invalid="ignore"):  # quartiles of samples containing infinity (failed runs)
        first_quartile, third_quartile = np.percentile(values, [25, 75])
    return {
        "runs": len(values),
        "best": float(np.min(values)),
        "worst": float(np.max(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "standard_deviation": float(np.std(values, ddof=1)) if len(finite_values) == len(values) and len(values) > 1 else math.nan,
        "first_quartile": float(first_quartile),
        "third_quartile": float(third_quartile),
    }


def probability_first_is_better_a12(first_values, second_values) -> float:
    """Vargha-Delaney A12 for minimisation: P(first < second) + 0.5 * P(first == second)."""
    first = np.asarray(first_values, dtype=float)[:, None]
    second = np.asarray(second_values, dtype=float)[None, :]
    return float(np.mean(first < second) + 0.5 * np.mean(first == second))


def a12_magnitude(a12: float) -> str:
    """Vargha and Delaney's (2000) thresholds on |A12 - 0.5|."""
    distance_from_no_effect = abs(a12 - 0.5)
    if distance_from_no_effect < 0.06:
        return "negligible"
    if distance_from_no_effect < 0.14:
        return "small"
    if distance_from_no_effect < 0.21:
        return "medium"
    return "large"


def mann_whitney_p_value(first_values, second_values) -> float:
    first, second = np.asarray(first_values, dtype=float), np.asarray(second_values, dtype=float)
    if np.array_equal(np.sort(first), np.sort(second)) or (np.all(first == first[0]) and np.all(second == first[0])):
        return 1.0  # identical samples: scipy would warn, and there is clearly no difference
    return float(stats.mannwhitneyu(first, second, alternative="two-sided").pvalue)


def kruskal_wallis_p_value(*groups) -> float:
    all_values = np.concatenate([np.asarray(group, dtype=float) for group in groups])
    if np.all(all_values == all_values[0]):
        return 1.0
    return float(stats.kruskal(*groups).pvalue)


def holm_adjusted_p_values(p_values: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, returned in the original order.

    Sort ascending; the i-th smallest (0-based) is multiplied by (m - i); adjusted values
    are made non-decreasing and capped at 1. Reject where adjusted p < alpha.
    """
    number_of_tests = len(p_values)
    order = np.argsort(p_values)
    adjusted = [0.0] * number_of_tests
    running_maximum = 0.0
    for rank, original_position in enumerate(order):
        candidate = min(1.0, (number_of_tests - rank) * p_values[original_position])
        running_maximum = max(running_maximum, candidate)
        adjusted[original_position] = running_maximum
    return adjusted


def compare_against_reference(results_by_method: dict[str, list[float]], reference_method: str) -> list[dict]:
    """Every other method against one reference, Holm-corrected within this family."""
    reference_values = results_by_method[reference_method]
    other_methods = [method for method in results_by_method if method != reference_method]
    raw_p_values = [mann_whitney_p_value(results_by_method[m], reference_values) for m in other_methods]
    adjusted_p_values = holm_adjusted_p_values(raw_p_values) if raw_p_values else []
    comparisons = []
    for method, raw_p, adjusted_p in zip(other_methods, raw_p_values, adjusted_p_values):
        a12 = probability_first_is_better_a12(results_by_method[method], reference_values)
        comparisons.append({
            "method": method,
            "reference": reference_method,
            "p_value": raw_p,
            "holm_adjusted_p_value": adjusted_p,
            "significant": adjusted_p < SIGNIFICANCE_LEVEL,
            "a12_method_better": a12,
            "effect_size": a12_magnitude(a12),
            "direction": "better" if a12 > 0.5 else ("worse" if a12 < 0.5 else "equal"),
        })
    return comparisons
