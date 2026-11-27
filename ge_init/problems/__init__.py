"""Benchmark problems, looked up by the names used in the experiment configs."""

from ge_init.problems.base_problem import Problem
from ge_init.problems.multiplexer import Multiplexer11
from ge_init.problems.santa_fe_ant import SantaFeAnt
from ge_init.problems.symbolic_regression import Keijzer6, Vladislavleva4

PROBLEM_CLASSES_BY_NAME = {
    "keijzer6": Keijzer6,
    "vladislavleva4": Vladislavleva4,
    "santa_fe_ant": SantaFeAnt,
    "multiplexer11": Multiplexer11,
}


def create_problem(problem_name: str, **problem_settings) -> Problem:
    """Build a problem by name, e.g. ``create_problem("santa_fe_ant", step_limit=600)``."""
    if problem_name not in PROBLEM_CLASSES_BY_NAME:
        raise ValueError(f"Unknown problem {problem_name!r}; choose from {sorted(PROBLEM_CLASSES_BY_NAME)}")
    return PROBLEM_CLASSES_BY_NAME[problem_name](**problem_settings)
