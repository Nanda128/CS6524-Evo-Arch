"""The 11-bit Boolean multiplexer (Koza, 1992).

Three address bits a0..a2 select one of eight data bits d0..d7; the correct output
is the selected data bit. All 2,048 input combinations are tested at once as NumPy
boolean arrays.

Fitness = number of the 2,048 cases the program gets wrong, so 0 is perfect.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

from ge_init.problems.base_problem import GRAMMAR_DIRECTORY, Problem

NUMBER_OF_ADDRESS_BITS = 3
NUMBER_OF_DATA_BITS = 8

BOOLEAN_FUNCTIONS = {
    "AND": np.logical_and,
    "OR": np.logical_or,
    "NOT": np.logical_not,
    "IF": lambda condition, if_true, if_false: np.where(condition, if_true, if_false),
}


def all_multiplexer_cases() -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Every input combination and the correct output for each.

    a0 is the least significant address bit: the selected data bit is d[a0 + 2*a1 + 4*a2].
    """
    total_bits = NUMBER_OF_ADDRESS_BITS + NUMBER_OF_DATA_BITS
    cases = np.array(list(itertools.product([False, True], repeat=total_bits)), dtype=bool)
    address_bits = cases[:, :NUMBER_OF_ADDRESS_BITS]
    data_bits = cases[:, NUMBER_OF_ADDRESS_BITS:]
    selected_data_index = address_bits[:, 0] * 1 + address_bits[:, 1] * 2 + address_bits[:, 2] * 4
    correct_outputs = data_bits[np.arange(len(cases)), selected_data_index]
    inputs = {f"a{i}": address_bits[:, i] for i in range(NUMBER_OF_ADDRESS_BITS)}
    inputs.update({f"d{i}": data_bits[:, i] for i in range(NUMBER_OF_DATA_BITS)})
    return inputs, correct_outputs


class Multiplexer11(Problem):
    name = "multiplexer11"
    grammar_path = GRAMMAR_DIRECTORY / "multiplexer11.bnf"
    success_threshold = 0.0
    fitness_description = "cases wrong out of 2,048 (lower is better)"

    def __init__(self):
        self.inputs, self.correct_outputs = all_multiplexer_cases()
        self.namespace = {**BOOLEAN_FUNCTIONS, **self.inputs}

    def training_fitness(self, phenotype: str) -> float:
        try:
            outputs = eval(phenotype, {"__builtins__": {}}, self.namespace)  # noqa: S307 - grammar-generated code only
        except (SyntaxError, MemoryError, RecursionError):
            return math.inf
        outputs = np.broadcast_to(outputs, self.correct_outputs.shape)
        return float(np.count_nonzero(outputs != self.correct_outputs))
