"""Random search baseline (RQ4): sample programs and keep the best, at the same budget as GE.

Programs are sampled with one of the GE initialisers (PTC2 by default, without the
uniqueness check), so random search explores the same program space that GE starts from.
"""

from __future__ import annotations

import time

import numpy as np

from ge_init.evaluation import FitnessEvaluator
from ge_init.grammar import Grammar
from ge_init.initialisers import create_initialiser
from ge_init.problems.base_problem import Problem
from ge_init.run_result import build_run_result
from ge_init.settings import RunSettings


def run_random_search(problem: Problem, grammar: Grammar, settings: RunSettings, seed: int) -> dict:
    started_at = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    sampler = create_initialiser(settings.initialiser, settings.codon_upper_bound, settings.maximum_tree_depth,
                                 **settings.settings_for_chosen_initialiser())
    # Uniqueness only makes sense within one population; random search samples independently.
    sampler.reject_duplicate_phenotypes = False

    while evaluator.evaluations_used < settings.evaluation_budget:
        batch_size = min(settings.population_size, settings.evaluation_budget - evaluator.evaluations_used)
        for individual in sampler.create_population(batch_size, grammar, rng):
            evaluator.evaluate(individual)

    return build_run_result(problem, evaluator, settings, seed, algorithm="random_search",
                            runtime_seconds=time.perf_counter() - started_at)
