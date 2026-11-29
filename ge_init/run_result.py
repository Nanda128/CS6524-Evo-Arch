"""One JSON-ready result format for GE runs and baseline runs, so analysis treats them alike."""

from __future__ import annotations

import dataclasses
import math

from ge_init.evaluation import FitnessEvaluator
from ge_init.problems.base_problem import Problem
from ge_init.settings import RunSettings


def json_safe_number(value):
    """JSON has no infinity; store it as None and convert back when loading."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def build_run_result(problem: Problem, evaluator: FitnessEvaluator, settings: RunSettings, seed: int,
                     algorithm: str, runtime_seconds: float, generation_history: list | None = None,
                     generation_zero_diagnostics: dict | None = None) -> dict:
    best_individual = evaluator.best_individual_so_far
    best_phenotype = best_individual.phenotype if best_individual else None
    best_test_fitness = problem.test_fitness(best_phenotype) if best_phenotype is not None else None
    return {
        "problem": problem.name,
        "algorithm": algorithm,
        "initialiser": settings.initialiser,
        "seed": seed,
        "settings": dataclasses.asdict(settings),
        "evaluation_budget": settings.evaluation_budget,
        "evaluations_used": evaluator.evaluations_used,
        "cache_hits": evaluator.cache_hits,
        "best_training_fitness": json_safe_number(evaluator.best_fitness_so_far),
        "best_test_fitness": json_safe_number(best_test_fitness),
        "best_phenotype": best_phenotype,
        "best_derivation_tree_nodes": best_individual.derivation_tree_nodes if best_individual else None,
        "success": evaluator.best_fitness_so_far <= problem.success_threshold,
        "success_threshold": problem.success_threshold,
        "evaluations_to_target": evaluator.evaluations_when_target_first_reached,
        "best_so_far_trace": [[evaluations, json_safe_number(fitness)] for evaluations, fitness in evaluator.best_so_far_trace],
        "generation_zero_diagnostics": generation_zero_diagnostics,
        "generation_history": generation_history,
        "runtime_seconds": runtime_seconds,
    }
