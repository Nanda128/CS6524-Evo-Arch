"""Non-GE baselines at the same evaluation budget: random search and a restarting hill climber."""

import time

import numpy as np

from ge_init.evaluation import FitnessEvaluator, build_run_result
from ge_init.initialisation import create_initialiser
from ge_init.mapping import create_individual_from_genome
from ge_init.operators import integer_flip_mutation, mutation_rate_for


def create_sampler(settings):
    return create_initialiser(settings.initialiser, settings.codon_upper_bound,
                              settings.maximum_tree_depth, **settings.settings_for_chosen_initialiser())


def run_random_search(problem, grammar, settings, seed):
    start_time = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    sampler = create_sampler(settings)
    sampler.reject_duplicate_phenotypes = False

    while evaluator.evaluations_used < settings.evaluation_budget:
        evaluations_left = settings.evaluation_budget - evaluator.evaluations_used
        batch_size = min(settings.population_size, evaluations_left)
        for individual in sampler.create_population(batch_size, grammar, rng):
            evaluator.evaluate(individual)

    runtime = time.perf_counter() - start_time
    return build_run_result(problem, evaluator, settings, seed, "random_search", runtime)


def mutate_at_least_one_used_codon(parent, settings, grammar, rng):
    rate = mutation_rate_for(parent.used_codons, settings.mutation_rate, settings.mutation_rate_multiplier)
    genome = integer_flip_mutation(parent.genome, parent.used_codons, rate, settings.codon_upper_bound, rng)
    if genome == parent.genome and len(parent.genome) > 0:
        used_length = max(1, min(parent.used_codons, len(parent.genome)))
        position = int(rng.integers(0, used_length))
        genome[position] = int(rng.integers(0, settings.codon_upper_bound))
    return create_individual_from_genome(genome, grammar, settings.maximum_tree_depth)


def run_hill_climber(problem, grammar, settings, seed):
    start_time = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    sampler = create_sampler(settings)

    def random_restart():
        start_point = sampler.create_population(1, grammar, rng)[0]
        evaluator.evaluate(start_point)
        return start_point

    current = random_restart()
    evaluations_without_improvement = 0
    while evaluator.evaluations_used < settings.evaluation_budget:
        if evaluations_without_improvement >= settings.hill_climber_restart_after_stagnant_evaluations:
            current = random_restart()
            evaluations_without_improvement = 0
            continue
        neighbour = mutate_at_least_one_used_codon(current, settings, grammar, rng)
        evaluator.evaluate(neighbour)
        if neighbour.fitness < current.fitness:
            evaluations_without_improvement = 0
        else:
            evaluations_without_improvement += 1
        if neighbour.fitness <= current.fitness:
            current = neighbour

    runtime = time.perf_counter() - start_time
    return build_run_result(problem, evaluator, settings, seed, "hill_climber", runtime)
