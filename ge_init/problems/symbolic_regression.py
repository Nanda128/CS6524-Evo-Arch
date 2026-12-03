"""Symbolic regression problems: Keijzer-6 and Vladislavleva-4.

Programs are Python expressions over NumPy arrays, so one ``eval`` scores a
program on every data point at once (the "fitness is vectorised" constraint on
slide 6). Fitness is the root-mean-square error (RMSE) on the training set; the
test RMSE of the best program is reported separately, never used for selection.

Linear scaling (Keijzer, 2003) is deliberately not used, so results stay comparable
across initialisers (journal entry 02).
"""

from __future__ import annotations

import math

import numpy as np

from ge_init.problems.base_problem import GRAMMAR_DIRECTORY, Problem
from ge_init.problems.safe_math import PROTECTED_FUNCTIONS

# The data for Vladislavleva-4 is random, but must be identical for every run and
# every method, so it is drawn from its own fixed seed, independent of run seeds.
VLADISLAVLEVA4_DATA_SEED = 20_091_333


def root_mean_square_error(predictions, targets) -> float:
    predictions = np.broadcast_to(np.asarray(predictions, dtype=float), targets.shape)
    if not np.all(np.isfinite(predictions)):
        return math.inf
    error = math.sqrt(float(np.mean((predictions - targets) ** 2)))
    return error if math.isfinite(error) else math.inf


class SymbolicRegressionProblem(Problem):
    """Shared machinery: compile a phenotype once and evaluate it on a data set."""

    def __init__(self, training_inputs: dict, training_targets, test_inputs: dict, test_targets):
        self.training_inputs = training_inputs
        self.training_targets = np.asarray(training_targets, dtype=float)
        self.test_inputs = test_inputs
        self.test_targets = np.asarray(test_targets, dtype=float)
        self.fitness_description = "training RMSE (lower is better)"

    def predict(self, phenotype: str, variable_values: dict):
        namespace = {**PROTECTED_FUNCTIONS, **variable_values}
        with np.errstate(all="ignore"):
            return eval(phenotype, {"__builtins__": {}}, namespace)  # noqa: S307 - grammar-generated code only

    def _error_on(self, phenotype: str, inputs: dict, targets) -> float:
        try:
            return root_mean_square_error(self.predict(phenotype, inputs), targets)
        except (ArithmeticError, TypeError, ValueError, SyntaxError, MemoryError, RecursionError):
            return math.inf

    def training_fitness(self, phenotype: str) -> float:
        return self._error_on(phenotype, self.training_inputs, self.training_targets)

    def test_fitness(self, phenotype: str) -> float | None:
        return self._error_on(phenotype, self.test_inputs, self.test_targets)


def keijzer6_target_function(x):
    """Keijzer-6: f(x) = sum_{i=1..x} 1/i, i.e. the x-th harmonic number."""
    return np.array([sum(1.0 / i for i in range(1, int(value) + 1)) for value in np.atleast_1d(x)])


class Keijzer6(SymbolicRegressionProblem):
    """Keijzer (2003), recommended by White et al. (2013).

    Training: x = 1, 2, ..., 50. Test: x = 1, 2, ..., 120, so the test set checks
    extrapolation beyond the training range.
    """

    name = "keijzer6"
    grammar_path = GRAMMAR_DIRECTORY / "keijzer6.bnf"
    success_threshold = 0.01

    def __init__(self):
        training_x = np.arange(1, 51, dtype=float)
        test_x = np.arange(1, 121, dtype=float)
        super().__init__(
            training_inputs={"x": training_x},
            training_targets=keijzer6_target_function(training_x),
            test_inputs={"x": test_x},
            test_targets=keijzer6_target_function(test_x),
        )


def vladislavleva4_target_function(inputs: np.ndarray) -> np.ndarray:
    """Vladislavleva-4: f(x) = 10 / (5 + sum_{i=1..5} (x_i - 3)^2)."""
    return 10.0 / (5.0 + np.sum((inputs - 3.0) ** 2, axis=1))


class Vladislavleva4(SymbolicRegressionProblem):
    """Vladislavleva, Smits and den Hertog (2009), recommended by White et al. (2013).

    Training: 1,024 points uniform in [0.05, 6.05]^5.
    Test: 5,000 points uniform in [-0.25, 6.35]^5 (a slightly wider box).
    """

    name = "vladislavleva4"
    grammar_path = GRAMMAR_DIRECTORY / "vladislavleva4.bnf"
    success_threshold = 0.01

    def __init__(self):
        data_generator = np.random.default_rng(VLADISLAVLEVA4_DATA_SEED)
        training_points = data_generator.uniform(0.05, 6.05, size=(1024, 5))
        test_points = data_generator.uniform(-0.25, 6.35, size=(5000, 5))
        super().__init__(
            training_inputs={f"x{i}": training_points[:, i] for i in range(5)},
            training_targets=vladislavleva4_target_function(training_points),
            test_inputs={f"x{i}": test_points[:, i] for i in range(5)},
            test_targets=vladislavleva4_target_function(test_points),
        )
