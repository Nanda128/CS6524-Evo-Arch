"""The generational GE loop, in separate stages each generation:

1. selection   - elites and tournament parents are chosen from the evaluated population;
2. variation   - crossover and mutation create every offspring (mapped, but unevaluated);
3. evaluation  - the evaluator scores the whole offspring batch once variation has finished;
4. replacement - elites + evaluated offspring become the next population.

Variation never reads or assigns fitness, so no child's score can influence the creation of its
siblings, and the evaluation stage is the single place to change how a batch is scored.
"""

import time

import numpy as np

from ge_init.evaluation import FitnessEvaluator, build_run_result, summarise_population
from ge_init.initialisation import create_initialiser
from ge_init.mapping import create_individual_from_genome, map_genome_to_phenotype
from ge_init.operators import (
    effective_one_point_crossover,
    integer_flip_mutation,
    mutation_rate_for,
    select_elites,
    tournament_selection,
    tournament_size_from_fraction,
)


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
    """Variation stage: returns unevaluated children; the caller evaluates them afterwards."""
    tournament_size = tournament_size_from_fraction(settings.population_size, settings.tournament_fraction)
    offspring = []
    while len(offspring) < number_needed:
        first_parent = tournament_selection(population, tournament_size, rng)
        second_parent = tournament_selection(population, tournament_size, rng)
        for genome, used_codons in recombine(first_parent, second_parent, settings, grammar, rng):
            if len(offspring) < number_needed:
                offspring.append(make_child(genome, used_codons, settings, grammar, rng))
    return offspring


def next_generation(population, settings, grammar, evaluator, rng):
    elites = select_elites(population, settings.elite_count)
    offspring = create_offspring(population, settings.population_size - len(elites), settings, grammar, rng)
    evaluator.evaluate_all(offspring)
    return elites + offspring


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
    evaluator.evaluate_all(population)
    generation_zero_diagnostics = summarise_population(population)
    generation_zero_diagnostics["initialisation"] = dict(initialiser.statistics)
    history = [generation_record(0, evaluator, population)]

    for generation in range(1, settings.generations + 1):
        population = next_generation(population, settings, grammar, evaluator, rng)
        history.append(generation_record(generation, evaluator, population))

    runtime = time.perf_counter() - start_time
    return build_run_result(problem, evaluator, settings, seed, "grammatical_evolution", runtime,
                            history, generation_zero_diagnostics)
