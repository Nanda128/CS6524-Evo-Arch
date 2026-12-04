"""The 11-multiplexer: Boolean logic; fitness is the number of the 2,048 cases answered wrongly."""

import itertools
import math

import numpy as np

from ge_init.problems.base_problem import PROBLEM_DIRECTORY, Problem

ADDRESS_BITS = 3
DATA_BITS = 8

BOOLEAN_FUNCTIONS = {
    "AND": np.logical_and,
    "OR": np.logical_or,
    "NOT": np.logical_not,
    "IF": np.where,
}


def all_multiplexer_cases():
    cases = np.array(list(itertools.product([False, True], repeat=ADDRESS_BITS + DATA_BITS)), dtype=bool)
    address = cases[:, :ADDRESS_BITS]
    data = cases[:, ADDRESS_BITS:]
    selected_index = address[:, 0] * 1 + address[:, 1] * 2 + address[:, 2] * 4
    correct_outputs = data[np.arange(len(cases)), selected_index]

    inputs = {}
    for bit in range(ADDRESS_BITS):
        inputs[f"a{bit}"] = address[:, bit]
    for bit in range(DATA_BITS):
        inputs[f"d{bit}"] = data[:, bit]
    return inputs, correct_outputs


class Multiplexer11(Problem):
    name = "multiplexer11"
    grammar_path = PROBLEM_DIRECTORY / "multiplexer11.bnf"
    success_threshold = 0.0
    fitness_description = "cases wrong out of 2,048 (lower is better)"

    def __init__(self):
        self.inputs, self.correct_outputs = all_multiplexer_cases()
        self.namespace = {**BOOLEAN_FUNCTIONS, **self.inputs}

    def training_fitness(self, phenotype):
        try:
            outputs = eval(phenotype, {"__builtins__": {}}, self.namespace)
        except (SyntaxError, MemoryError, RecursionError):
            return math.inf
        outputs = np.broadcast_to(outputs, self.correct_outputs.shape)
        return float(np.count_nonzero(outputs != self.correct_outputs))
