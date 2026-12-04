"""Symbolic regression: Keijzer-6 and Vladislavleva-4, scored by RMSE with protected maths."""

import math

import numpy as np

from ge_init.problems.base_problem import PROBLEM_DIRECTORY, Problem

VLADISLAVLEVA4_DATA_SEED = 20_091_333
EVALUATION_ERRORS = (ArithmeticError, TypeError, ValueError, SyntaxError, MemoryError, RecursionError)


# Protected operators (Koza's closure): division, sqrt and log are defined for every input.
NEAR_ZERO = 1e-6


def pdiv(numerator, denominator):
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    safe = np.abs(denominator) > NEAR_ZERO
    safe_denominator = np.where(safe, denominator, 1.0)
    return np.where(safe, numerator / safe_denominator, 1.0)


def psqrt(value):
    return np.sqrt(np.abs(value))


def plog(value):
    absolute_value = np.abs(np.asarray(value, dtype=float))
    safe = absolute_value > NEAR_ZERO
    safe_argument = np.where(safe, absolute_value, 1.0)
    return np.where(safe, np.log(safe_argument), 0.0)


def square(value):
    return np.square(value)


PROTECTED_FUNCTIONS = {"pdiv": pdiv, "psqrt": psqrt, "plog": plog, "square": square}


def root_mean_square_error(predictions, targets):
    predictions = np.broadcast_to(np.asarray(predictions, dtype=float), targets.shape)
    if not np.all(np.isfinite(predictions)):
        return math.inf
    error = math.sqrt(float(np.mean((predictions - targets) ** 2)))
    return error if math.isfinite(error) else math.inf


class SymbolicRegressionProblem(Problem):
    fitness_description = "training RMSE (lower is better)"

    def __init__(self, training_inputs, training_targets, test_inputs, test_targets):
        self.training_inputs = training_inputs
        self.training_targets = np.asarray(training_targets, dtype=float)
        self.test_inputs = test_inputs
        self.test_targets = np.asarray(test_targets, dtype=float)

    def error_on(self, phenotype, inputs, targets):
        namespace = {**PROTECTED_FUNCTIONS, **inputs}
        try:
            with np.errstate(all="ignore"):
                predictions = eval(phenotype, {"__builtins__": {}}, namespace)
            return root_mean_square_error(predictions, targets)
        except EVALUATION_ERRORS:
            return math.inf

    def training_fitness(self, phenotype):
        return self.error_on(phenotype, self.training_inputs, self.training_targets)

    def test_fitness(self, phenotype):
        return self.error_on(phenotype, self.test_inputs, self.test_targets)


def keijzer6_target_function(x_values):
    targets = []
    for x in np.atleast_1d(x_values):
        targets.append(sum(1.0 / i for i in range(1, int(x) + 1)))
    return np.array(targets)


class Keijzer6(SymbolicRegressionProblem):
    name = "keijzer6"
    grammar_path = PROBLEM_DIRECTORY / "keijzer6.bnf"
    success_threshold = 0.01

    def __init__(self):
        training_x = np.arange(1, 51, dtype=float)
        test_x = np.arange(1, 121, dtype=float)
        super().__init__({"x": training_x}, keijzer6_target_function(training_x),
                         {"x": test_x}, keijzer6_target_function(test_x))


def vladislavleva4_target_function(points):
    return 10.0 / (5.0 + np.sum((points - 3.0) ** 2, axis=1))


def as_named_inputs(points):
    return {f"x{column}": points[:, column] for column in range(points.shape[1])}


class Vladislavleva4(SymbolicRegressionProblem):
    name = "vladislavleva4"
    grammar_path = PROBLEM_DIRECTORY / "vladislavleva4.bnf"
    success_threshold = 0.01

    def __init__(self):
        data_rng = np.random.default_rng(VLADISLAVLEVA4_DATA_SEED)
        training_points = data_rng.uniform(0.05, 6.05, size=(1024, 5))
        test_points = data_rng.uniform(-0.25, 6.35, size=(5000, 5))
        super().__init__(as_named_inputs(training_points), vladislavleva4_target_function(training_points),
                         as_named_inputs(test_points), vladislavleva4_target_function(test_points))
