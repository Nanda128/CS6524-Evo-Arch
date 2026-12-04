"""The Problem interface: a problem is a grammar plus a fitness function (lower is better)."""

from pathlib import Path

# Each problem's grammar (.bnf) and data files sit next to its code in this folder.
PROBLEM_DIRECTORY = Path(__file__).resolve().parent


class Problem:
    name = "problem"
    grammar_path = None
    success_threshold = 0.0
    fitness_description = ""

    def training_fitness(self, phenotype):
        raise NotImplementedError

    def test_fitness(self, phenotype):
        return None
