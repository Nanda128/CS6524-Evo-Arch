import math

import numpy as np
import pytest

from experiments.analyse import format_number, format_p, improved_in_last_generations


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "–"),
        (math.nan, "–"),
        (np.float32("nan"), "–"),
        (math.inf, "∞"),
        (np.float32("-inf"), "∞"),
        (0.0, "0"),
        (1.23456, "1.235"),
        (np.float32(0.0001), "1.00e-04"),
        (10000.0, "1.00e+04"),
        (np.int64(10000), "1e+04"),
    ],
)
def test_format_number(value, expected):
    assert format_number(value) == expected


def test_format_number_uses_requested_precision():
    assert format_number(1.23456, 3) == "1.23"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.0009, "<0.001"), (0.001, "0.001"), (0.12345, "0.123")],
)
def test_format_p(value, expected):
    assert format_p(value) == expected


def test_improved_in_last_generations():
    history = [{"best_fitness": value} for value in [5, 4, 3] + [2] * 11]
    assert not improved_in_last_generations(history)  # flat for the last 10 generations
    history[-1]["best_fitness"] = 1
    assert improved_in_last_generations(history)
    history[-11]["best_fitness"] = None  # no valid program yet counts as infinitely bad
    assert improved_in_last_generations(history)
