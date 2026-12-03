"""Shared machinery for the four initialisation methods.

Every initialiser produces one candidate individual at a time; this module fills a
population from those candidates, optionally rejecting invalid ones and duplicate
programs (the "V" and "D" of RVD, also used by SI and PTC2).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from ge_init.grammar import Grammar
from ge_init.individual import Individual


@dataclass
class InitialisationStatistics:
    """How hard the initialiser had to work, reported in the generation-0 diagnostics."""

    candidates_generated: int = 0
    invalid_candidates_rejected: int = 0
    duplicate_candidates_rejected: int = 0
    duplicates_accepted_after_giving_up: int = 0


class Initialiser(ABC):
    """Base class: subclasses only describe how to make one candidate."""

    name = "initialiser"

    def __init__(
        self,
        codon_upper_bound: int,
        maximum_tree_depth: int | None,
        reject_invalid: bool,
        reject_duplicate_phenotypes: bool,
        maximum_attempts_per_individual: int = 100,
    ):
        self.codon_upper_bound = codon_upper_bound
        self.maximum_tree_depth = maximum_tree_depth
        self.reject_invalid = reject_invalid
        self.reject_duplicate_phenotypes = reject_duplicate_phenotypes
        self.maximum_attempts_per_individual = maximum_attempts_per_individual
        self.statistics = InitialisationStatistics()

    @abstractmethod
    def create_candidate(self, grammar: Grammar, rng, population_slot: int) -> Individual:
        """Make one individual. ``population_slot`` lets ramped methods spread depths evenly."""

    def create_population(self, population_size: int, grammar: Grammar, rng) -> list[Individual]:
        """Fill a population, resampling rejected candidates.

        If a grammar cannot supply enough unique programs (e.g. SI at small depths on the
        Santa Fe ant, slide 14), the method gives up after
        ``population_size * maximum_attempts_per_individual`` candidates and accepts
        duplicates, counting how many it had to accept rather than looping forever.
        """
        self.statistics = InitialisationStatistics()
        population: list[Individual] = []
        phenotypes_already_in_population: set[str] = set()
        attempt_limit = population_size * self.maximum_attempts_per_individual

        while len(population) < population_size:
            candidate = self.create_candidate(grammar, rng, population_slot=len(population))
            self.statistics.candidates_generated += 1
            out_of_attempts = self.statistics.candidates_generated > attempt_limit

            if self.reject_invalid and not candidate.is_valid and not out_of_attempts:
                self.statistics.invalid_candidates_rejected += 1
                continue
            is_duplicate = candidate.phenotype in phenotypes_already_in_population
            if self.reject_duplicate_phenotypes and is_duplicate:
                if not out_of_attempts:
                    self.statistics.duplicate_candidates_rejected += 1
                    continue
                self.statistics.duplicates_accepted_after_giving_up += 1

            population.append(candidate)
            if candidate.phenotype is not None:
                phenotypes_already_in_population.add(candidate.phenotype)
        return population
