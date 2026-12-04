"""Non-parametric statistics: descriptive stats, Kruskal-Wallis, Mann-Whitney U + Holm, Vargha-Delaney A12."""

import math

import numpy as np
from scipy import stats
from statsmodels.stats.multitest import multipletests

SIGNIFICANCE_LEVEL = 0.05


def descriptive_statistics(values):
    values = np.array([math.inf if value is None else value for value in values], dtype=float)
    every_run_finite = np.all(np.isfinite(values))
    with np.errstate(invalid="ignore"):
        first_quartile, third_quartile = np.percentile(values, [25, 75])
    if every_run_finite and len(values) > 1:
        standard_deviation = float(np.std(values, ddof=1))
    else:
        standard_deviation = math.nan
    return {
        "runs": len(values),
        "best": float(np.min(values)),
        "worst": float(np.max(values)),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "standard_deviation": standard_deviation,
        "first_quartile": float(first_quartile),
        "third_quartile": float(third_quartile),
    }


def mann_whitney(first_values, second_values):
    combined = np.concatenate([np.array(first_values, dtype=float), np.array(second_values, dtype=float)])
    if np.all(combined == combined[0]):
        # Every value tied: no evidence of a difference. SciPy would return a NaN p-value here.
        return 1.0, 0.5
    result = stats.mannwhitneyu(first_values, second_values, alternative="two-sided")
    pairs = len(first_values) * len(second_values)
    pairs_where_first_is_lower = pairs - float(result.statistic)
    return float(result.pvalue), pairs_where_first_is_lower / pairs


def mann_whitney_p_value(first_values, second_values):
    p_value, _ = mann_whitney(first_values, second_values)
    return p_value


def probability_first_is_better_a12(first_values, second_values):
    _, a12 = mann_whitney(first_values, second_values)
    return a12


def a12_magnitude(a12):
    distance_from_no_effect = abs(a12 - 0.5)
    if distance_from_no_effect < 0.06:
        return "negligible"
    if distance_from_no_effect < 0.14:
        return "small"
    if distance_from_no_effect < 0.21:
        return "medium"
    return "large"


def kruskal_wallis_p_value(*groups):
    combined = np.concatenate([np.array(group, dtype=float) for group in groups])
    if np.all(combined == combined[0]):
        return 1.0
    return float(stats.kruskal(*groups).pvalue)


def holm_adjusted_p_values(p_values):
    if len(p_values) == 0:
        return []
    _, adjusted, _, _ = multipletests(p_values, alpha=SIGNIFICANCE_LEVEL, method="holm")
    return adjusted.tolist()


def direction_of(a12):
    if a12 > 0.5:
        return "better"
    if a12 < 0.5:
        return "worse"
    return "equal"


def compare_against_reference(results_by_method, reference_method):
    reference_values = results_by_method[reference_method]
    other_methods = [method for method in results_by_method if method != reference_method]
    tests = [mann_whitney(results_by_method[method], reference_values) for method in other_methods]
    raw_p_values = [p_value for p_value, _ in tests]
    adjusted_p_values = holm_adjusted_p_values(raw_p_values)

    comparisons = []
    for method, (raw_p, a12), adjusted_p in zip(other_methods, tests, adjusted_p_values):
        comparisons.append({
            "method": method,
            "reference": reference_method,
            "p_value": raw_p,
            "holm_adjusted_p_value": adjusted_p,
            "significant": adjusted_p < SIGNIFICANCE_LEVEL,
            "a12_method_better": a12,
            "effect_size": a12_magnitude(a12),
            "direction": direction_of(a12),
        })
    return comparisons
