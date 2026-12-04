import math

import numpy as np
import pytest

from ge_init.stats import (
    a12_magnitude,
    compare_against_reference,
    descriptive_statistics,
    holm_adjusted_p_values,
    mann_whitney_p_value,
    probability_first_is_better_a12,
)


def test_a12_for_minimisation():
    assert probability_first_is_better_a12([1, 2], [3, 4]) == 1.0
    assert probability_first_is_better_a12([3, 4], [1, 2]) == 0.0
    assert probability_first_is_better_a12([1, 2], [1, 2]) == 0.5
    assert probability_first_is_better_a12([1, 2], [1, 3]) == pytest.approx(0.625)


def test_a12_from_mann_whitney_matches_counting_every_pair():
    rng = np.random.default_rng(0)
    for _ in range(50):
        first = rng.integers(0, 6, size=12).astype(float).tolist()
        second = rng.integers(0, 6, size=9).astype(float).tolist()
        first_lower = sum(a < b for a in first for b in second)
        ties = sum(a == b for a in first for b in second)
        expected = (first_lower + 0.5 * ties) / (len(first) * len(second))
        assert probability_first_is_better_a12(first, second) == pytest.approx(expected)


def test_a12_magnitude_thresholds():
    assert a12_magnitude(0.52) == "negligible"
    assert a12_magnitude(0.60) == "small"
    assert a12_magnitude(0.33) == "medium"
    assert a12_magnitude(0.95) == "large"


def test_holm_correction_textbook_example():
    assert holm_adjusted_p_values([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm_adjusted_p_values([0.5, 0.9]) == pytest.approx([1.0, 1.0])


def test_mann_whitney_detects_clear_difference_and_handles_identical_samples():
    assert mann_whitney_p_value(list(range(30)), list(range(100, 130))) < 1e-6
    assert mann_whitney_p_value([5.0] * 10, [5.0] * 10) == 1.0


def test_descriptive_statistics():
    summary = descriptive_statistics([1.0, 2.0, 3.0, 4.0])
    assert (summary["best"], summary["worst"], summary["mean"], summary["median"]) == (1.0, 4.0, 2.5, 2.5)
    assert summary["standard_deviation"] == pytest.approx(math.sqrt(5 / 3))
    assert descriptive_statistics([1.0, None])["worst"] == math.inf


def test_compare_against_reference_reports_direction():
    comparisons = compare_against_reference({"ref": [5.0] * 10 + [6.0] * 10, "good": [1.0] * 20}, "ref")
    assert comparisons[0]["direction"] == "better"
    assert comparisons[0]["significant"]
    assert comparisons[0]["effect_size"] == "large"
