"""The generational GE loop (slide 8).

    initialise -> map and evaluate -> repeat for each generation:
        keep the elites
        until enough offspring: tournament-select two parents,
            effective one-point crossover (probability p_c), int-flip mutation,
            map and evaluate each child
        next generation = elites + offspring

Every random decision draws from the single ``numpy.random.Generator`` created from
the run's seed, so a run is fully reproducible from (config, seed).
"""

from __future__ import annotations

import time

import numpy as np

from ge_init.evaluation import FitnessEvaluator
from ge_init.grammar import Grammar
from ge_init.individual import Individual, create_individual_from_genome
from ge_init.diagnostics import summarise_population
from ge_init.mapper import map_genome_to_phenotype
from ge_init.initialisers import create_initialiser
from ge_init.operators import (
    effective_one_point_crossover,
    generational_replacement_with_elitism,
    integer_flip_mutation,
    mutation_rate_for,
    select_elites,
    tournament_selection,
    tournament_size_from_fraction,
)
from ge_init.problems.base_problem import Problem
from ge_init.run_result import build_run_result
from ge_init.settings import RunSettings


def used_codons_of(genome: list[int], grammar: Grammar, settings: RunSettings) -> int:
    return map_genome_to_phenotype(genome, grammar, settings.maximum_tree_depth).used_codons


def make_child(parent_genome: list[int], parent_used_codons: int, settings: RunSettings, grammar: Grammar, rng) -> Individual:
    rate = mutation_rate_for(parent_used_codons, settings.mutation_rate, settings.mutation_rate_multiplier)
    mutated_genome = integer_flip_mutation(parent_genome, parent_used_codons, rate, settings.codon_upper_bound, rng)
    return create_individual_from_genome(mutated_genome, grammar, settings.maximum_tree_depth)


def create_offspring(population: list[Individual], number_needed: int, settings: RunSettings, grammar: Grammar, rng) -> list[Individual]:
    tournament_size = tournament_size_from_fraction(settings.population_size, settings.tournament_fraction)
    offspring: list[Individual] = []
    while len(offspring) < number_needed:
        first_parent = tournament_selection(population, tournament_size, rng)
        second_parent = tournament_selection(population, tournament_size, rng)
        if rng.random() < settings.crossover_probability:
            first_genome, second_genome = effective_one_point_crossover(
                first_parent.genome, first_parent.used_codons, second_parent.genome, second_parent.used_codons, rng
            )
            # A child's used length is only known after mapping it, and mutation must
            # stay inside the used region, so the children are mapped here first.
            first_used = used_codons_of(first_genome, grammar, settings)
            second_used = used_codons_of(second_genome, grammar, settings)
        else:
            first_genome, second_genome = first_parent.genome, second_parent.genome
            first_used, second_used = first_parent.used_codons, second_parent.used_codons
        offspring.append(make_child(first_genome, first_used, settings, grammar, rng))
        if len(offspring) < number_needed:
            offspring.append(make_child(second_genome, second_used, settings, grammar, rng))
    return offspring


def run_grammatical_evolution(problem: Problem, grammar: Grammar, settings: RunSettings, seed: int) -> dict:
    """Run one complete GE run and return a JSON-ready result dictionary."""
    started_at = time.perf_counter()
    rng = np.random.default_rng(seed)
    evaluator = FitnessEvaluator(problem)
    initialiser = create_initialiser(
        settings.initialiser, settings.codon_upper_bound, settings.maximum_tree_depth,
        **settings.settings_for_chosen_initialiser(),
    )

    population = initialiser.create_population(settings.population_size, grammar, rng)
    for individual in population:
        evaluator.evaluate(individual)
    generation_zero_diagnostics = summarise_population(population)
    generation_zero_diagnostics["initialisation"] = vars(initialiser.statistics).copy()
    generation_history = [{"generation": 0, "evaluations_used": evaluator.evaluations_used, **summarise_population(population)}]

    for generation in range(1, settings.generations + 1):
        elites = select_elites(population, settings.elite_count)
        offspring = create_offspring(population, settings.population_size - len(elites), settings, grammar, rng)
        for child in offspring:
            evaluator.evaluate(child)
        population = generational_replacement_with_elitism(elites, offspring)
        generation_history.append({"generation": generation, "evaluations_used": evaluator.evaluations_used,
                                   **summarise_population(population)})

    return build_run_result(
        problem=problem, evaluator=evaluator, settings=settings, seed=seed, algorithm="grammatical_evolution",
        runtime_seconds=time.perf_counter() - started_at,
        generation_history=generation_history, generation_zero_diagnostics=generation_zero_diagnostics,
    )
