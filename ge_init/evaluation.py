"""Fitness evaluation with a cache and a strict evaluation budget counter.

Every call to ``evaluate`` counts as one evaluation, *including cache hits*. If cache
hits were free, initialisers that create more duplicate programs would effectively get
extra evaluations, which would make the comparison unfair (slide 14, lesson 3). The
cache therefore only saves wall-clock time, never budget.

The evaluator also records a best-so-far trace (evaluations used, best fitness), which
gives convergence curves and evaluations-to-target on the same axis for GE and the
baselines.
"""

from __future__ import annotations

import math

from ge_init.individual import Individual
from ge_init.problems.base_problem import Problem


class FitnessEvaluator:
    def __init__(self, problem: Problem):
        self.problem = problem
        self.fitness_by_phenotype: dict[str, float] = {}
        self.evaluations_used = 0
        self.cache_hits = 0
        self.best_fitness_so_far = math.inf
        self.best_individual_so_far: Individual | None = None
        # (evaluations used, best fitness) each time the best fitness improves.
        self.best_so_far_trace: list[tuple[int, float]] = []
        self.evaluations_when_target_first_reached: int | None = None

    def evaluate(self, individual: Individual) -> float:
        self.evaluations_used += 1
        if not individual.is_valid:
            fitness = math.inf
        elif individual.phenotype in self.fitness_by_phenotype:
            self.cache_hits += 1
            fitness = self.fitness_by_phenotype[individual.phenotype]
        else:
            fitness = self.problem.training_fitness(individual.phenotype)
            self.fitness_by_phenotype[individual.phenotype] = fitness
        individual.fitness = fitness
        individual.has_been_evaluated = True
        self._record_if_new_best(individual)
        return fitness

    def _record_if_new_best(self, individual: Individual) -> None:
        if individual.fitness < self.best_fitness_so_far:
            self.best_fitness_so_far = individual.fitness
            self.best_individual_so_far = individual
            self.best_so_far_trace.append((self.evaluations_used, individual.fitness))
            if self.evaluations_when_target_first_reached is None and individual.fitness <= self.problem.success_threshold:
                self.evaluations_when_target_first_reached = self.evaluations_used
