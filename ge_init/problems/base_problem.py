"""The interface every benchmark problem implements.

A new problem is "a grammar plus a fitness function": subclass ``Problem``, point
``grammar_path`` at a BNF file and implement ``training_fitness``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
GRAMMAR_DIRECTORY = REPOSITORY_ROOT / "grammars"
DATA_DIRECTORY = REPOSITORY_ROOT / "data"


class Problem(ABC):
    """A benchmark: what to evolve (the grammar) and how to score it (the fitness)."""

    #: Short identifier used in configs and result folders.
    name: str = "problem"
    #: Path to the BNF grammar for this problem.
    grammar_path: Path
    #: A run counts as a success once its best training fitness is at or below this value.
    success_threshold: float = 0.0
    #: Human-readable description of what the fitness numbers mean.
    fitness_description: str = ""

    @abstractmethod
    def training_fitness(self, phenotype: str) -> float:
        """Score a valid program. Lower is better; return ``math.inf`` for a broken program."""

    def test_fitness(self, phenotype: str) -> float | None:
        """Score on unseen data, for problems that have a separate test set."""
        return None
