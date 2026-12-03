"""Hill-climber baseline (RQ4): a (1+1) local search with random restarts, same budget as GE.

Start from one sampled program; repeatedly apply GE's int-flip mutation (forcing at
least one used codon to change) and keep the mutant if it is no worse. Accepting equal
fitness lets the search drift across plateaus. After a long run without improvement the
climber restarts from a new random program, keeping the best ever seen.
"""

from __future__ import annotations

import time

import numpy as np

from ge_init.evaluation import FitnessEvaluator
from ge_init.grammar import Grammar
from ge_init.individual import Individual, create_individual_from_genome
from ge_init.initialisers import create_initialiser
from ge_init.operators import integer_flip_mutation, mutation_rate_for
from ge_init.problems.base_problem import Problem
from ge_init.run_result import build_run_result
from ge_init.settings import RunSettings


def mutate_at_least_one_used_codon(parent: Individual, settings: RunSettings, grammar: Grammar, rng) -> Individual:
    rate = mutation_rate_for(parent.used_codons, settings.mutation_rate, settings.mutation_rate_multiplier)
    mutated_genome = integer_flip_mutation(parent.genome, parent.used_codons, rate, settings.codon_upper_bound, rng)
    if mutated_genome == parent.genome and parent.genome:
        forced_position = int(rng.integers(0, max(1, min(parent.used_codons, len(parent.genome)))))
        mutated_genome[forced_position] = int(rng.integers(0, settings.codon_upper_bound))
    return create_individual_from_genome(mutated_genome, grammar, settings.maximum_tree_depth)


def run_hill_climber(problem: Problem, grammar: Grammar, settings: RunSettings, seed: int) -> dict:
    started_at = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    sampler = create_initialiser(settings.initialiser, settings.codon_upper_bound, settings.maximum_tree_depth,
                                 **settings.settings_for_chosen_initialiser())

    def fresh_start() -> Individual:
        starting_point = sampler.create_population(1, grammar, rng)[0]
        evaluator.evaluate(starting_point)
        return starting_point

    current = fresh_start()
    evaluations_since_improvement = 0
    while evaluator.evaluations_used < settings.evaluation_budget:
        if evaluations_since_improvement >= settings.hill_climber_restart_after_stagnant_evaluations:
            current = fresh_start()
            evaluations_since_improvement = 0
            continue
        mutant = mutate_at_least_one_used_codon(current, settings, grammar, rng)
        evaluator.evaluate(mutant)
        evaluations_since_improvement = 0 if mutant.fitness < current.fitness else evaluations_since_improvement + 1
        if mutant.fitness <= current.fitness:
            current = mutant

    return build_run_result(problem, evaluator, settings, seed, algorithm="hill_climber",
                            runtime_seconds=time.perf_counter() - started_at)
