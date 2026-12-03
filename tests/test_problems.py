"""Tests showing each fitness function scores known programs correctly."""

import math

import numpy as np
import pytest

from ge_init.grammar import load_grammar_file
from ge_init.problems import PROBLEM_CLASSES_BY_NAME, create_problem
from ge_init.problems.safe_math import pdiv, plog, psqrt
from ge_init.problems.santa_fe_ant import parse_ant_program
from ge_init.problems.symbolic_regression import keijzer6_target_function

# Koza's (1992) published Santa Fe solution, written in our grammar's syntax.
KOZA_SANTA_FE_SOLUTION = (
    "if_food_ahead(move(), left() if_food_ahead(move(), right()) right() left() right() "
    "if_food_ahead(move(), left()) move())"
)
PERFECT_MULTIPLEXER = "IF(a2, IF(a1, IF(a0, d7, d6), IF(a0, d5, d4)), IF(a1, IF(a0, d3, d2), IF(a0, d1, d0)))"
EXACT_VLADISLAVLEVA4 = (
    "pdiv((5.0 + 5.0), (5.0 + (((square((x0 - 3.0)) + square((x1 - 3.0))) + "
    "(square((x2 - 3.0)) + square((x3 - 3.0)))) + square((x4 - 3.0)))))"
)


@pytest.mark.parametrize("problem_name", sorted(PROBLEM_CLASSES_BY_NAME))
def test_every_problem_grammar_loads(problem_name):
    grammar = load_grammar_file(create_problem(problem_name).grammar_path)
    assert grammar.productions_by_nonterminal


def test_protected_functions_never_fail():
    with np.errstate(all="raise"):
        assert pdiv(1.0, 0.0) == 1.0
        assert pdiv(6.0, 3.0) == 2.0
        assert psqrt(-4.0) == 2.0
        assert plog(0.0) == 0.0
        assert plog(-math.e) == pytest.approx(1.0)


def test_keijzer6_target_is_the_harmonic_number():
    assert keijzer6_target_function([1, 2, 4]) == pytest.approx([1.0, 1.5, 25 / 12])


def test_keijzer6_data_ranges():
    problem = create_problem("keijzer6")
    assert problem.training_inputs["x"].tolist() == list(range(1, 51))
    assert problem.test_inputs["x"].tolist() == list(range(1, 121))


def test_regression_fitness_is_rmse():
    problem = create_problem("keijzer6")
    expected_rmse = math.sqrt(np.mean((1.0 - problem.training_targets) ** 2))
    assert problem.training_fitness("1.0") == pytest.approx(expected_rmse)


def test_vladislavleva4_exact_formula_scores_zero_and_data_is_fixed():
    problem = create_problem("vladislavleva4")
    assert problem.training_fitness(EXACT_VLADISLAVLEVA4) == pytest.approx(0.0, abs=1e-12)
    assert problem.test_fitness(EXACT_VLADISLAVLEVA4) == pytest.approx(0.0, abs=1e-12)
    assert len(problem.training_targets) == 1024 and len(problem.test_targets) == 5000
    assert np.array_equal(problem.training_targets, create_problem("vladislavleva4").training_targets)


def test_broken_or_overflowing_programs_get_worst_fitness():
    problem = create_problem("keijzer6")
    assert problem.training_fitness("pdiv(x,") == math.inf
    assert problem.training_fitness("square(square(square(square(square(square(square(square(square(x)))))))))") == math.inf


def test_santa_fe_trail_has_89_food_on_32_by_32_grid():
    problem = create_problem("santa_fe_ant")
    assert len(problem.food_cells) == 89
    assert (problem.grid_rows, problem.grid_columns) == (32, 32)


def test_ant_program_parser():
    assert parse_ant_program("move() if_food_ahead(left(), right() move())") == [
        "move",
        ("if", ["left"], ["right", "move"]),
    ]


def test_ant_that_only_moves_eats_the_three_pellets_in_its_row():
    assert create_problem("santa_fe_ant").training_fitness("move()") == 86.0


def test_ant_that_only_turns_eats_nothing():
    assert create_problem("santa_fe_ant").training_fitness("left()") == 89.0


def test_koza_solution_needs_more_than_400_steps():
    """Koza's published solution eats all 89 pellets at 600 steps but not at 400."""
    assert create_problem("santa_fe_ant", step_limit=600).training_fitness(KOZA_SANTA_FE_SOLUTION) == 0.0
    assert create_problem("santa_fe_ant", step_limit=400).training_fitness(KOZA_SANTA_FE_SOLUTION) > 0.0


def test_perfect_multiplexer_scores_zero():
    assert create_problem("multiplexer11").training_fitness(PERFECT_MULTIPLEXER) == 0.0


def test_single_input_multiplexer_error_counts():
    problem = create_problem("multiplexer11")
    # An address bit is unrelated to the output, so it is wrong in exactly half the cases.
    assert problem.training_fitness("a0") == 1024.0
    # d3 is always right when the address selects d3 (256 cases) and right half the
    # time otherwise, so it is wrong in 1792 / 2 = 896 cases.
    assert problem.training_fitness("d3") == 896.0
