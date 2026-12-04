import time

import numpy as np

from ge_init.baselines import run_hill_climber, run_random_search
from ge_init.evaluation import FitnessEvaluator
from ge_init.individual import create_individual_from_genome
from ge_init.initialisers import create_initialiser
from ge_init.mapper import map_genome_to_phenotype
from ge_init.operators import (
    effective_one_point_crossover,
    integer_flip_mutation,
    mutation_rate_for,
    select_elites,
    tournament_selection,
    tournament_size_from_fraction,
)
from ge_init.run_record import build_run_result, summarise_population


def make_child(genome, used_codons, settings, grammar, rng):
    rate = mutation_rate_for(used_codons, settings.mutation_rate, settings.mutation_rate_multiplier)
    child_genome = integer_flip_mutation(genome, used_codons, rate, settings.codon_upper_bound, rng)
    return create_individual_from_genome(child_genome, grammar, settings.maximum_tree_depth)


def used_codons_of(genome, grammar, settings):
    return map_genome_to_phenotype(genome, grammar, settings.maximum_tree_depth).used_codons


def recombine(first_parent, second_parent, settings, grammar, rng):
    if rng.random() >= settings.crossover_probability:
        return [(first_parent.genome, first_parent.used_codons),
                (second_parent.genome, second_parent.used_codons)]
    first_genome, second_genome = effective_one_point_crossover(
        first_parent.genome, first_parent.used_codons,
        second_parent.genome, second_parent.used_codons, rng)
    return [(first_genome, used_codons_of(first_genome, grammar, settings)),
            (second_genome, used_codons_of(second_genome, grammar, settings))]


def create_offspring(population, number_needed, settings, grammar, rng):
    tournament_size = tournament_size_from_fraction(settings.population_size, settings.tournament_fraction)
    offspring = []
    while len(offspring) < number_needed:
        first_parent = tournament_selection(population, tournament_size, rng)
        second_parent = tournament_selection(population, tournament_size, rng)
        for genome, used_codons in recombine(first_parent, second_parent, settings, grammar, rng):
            if len(offspring) < number_needed:
                offspring.append(make_child(genome, used_codons, settings, grammar, rng))
    return offspring


def generation_record(generation, evaluator, population):
    return {"generation": generation, "evaluations_used": evaluator.evaluations_used,
            **summarise_population(population)}


def run_grammatical_evolution(problem, grammar, settings, seed):
    start_time = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    initialiser = create_initialiser(settings.initialiser, settings.codon_upper_bound,
                                     settings.maximum_tree_depth, **settings.settings_for_chosen_initialiser())

    population = initialiser.create_population(settings.population_size, grammar, rng)
    for individual in population:
        evaluator.evaluate(individual)
    generation_zero_diagnostics = summarise_population(population)
    generation_zero_diagnostics["initialisation"] = dict(initialiser.statistics)
    history = [generation_record(0, evaluator, population)]

    for generation in range(1, settings.generations + 1):
        elites = select_elites(population, settings.elite_count)
        offspring = create_offspring(population, settings.population_size - len(elites), settings, grammar, rng)
        for child in offspring:
            evaluator.evaluate(child)
        population = elites + offspring
        history.append(generation_record(generation, evaluator, population))

    runtime = time.perf_counter() - start_time
    return build_run_result(problem, evaluator, settings, seed, "grammatical_evolution", runtime,
                            history, generation_zero_diagnostics)


ALGORITHMS_BY_NAME = {
    "grammatical_evolution": run_grammatical_evolution,
    "random_search": run_random_search,
    "hill_climber": run_hill_climber,
}
