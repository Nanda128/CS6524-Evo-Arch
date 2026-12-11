"""Variation and selection: tournament selection, effective one-point crossover, int-flip mutation, elitism.

Variation works on genomes only and never reads fitness. Selection only accepts evaluated individuals.
"""

from ge_init.mapping import require_evaluated


def tournament_size_from_fraction(population_size, tournament_fraction):
    return max(1, round(population_size * tournament_fraction))


def tournament_selection(population, tournament_size, rng):
    contestant_positions = rng.integers(0, len(population), size=tournament_size)
    contestants = require_evaluated([population[position] for position in contestant_positions])
    return min(contestants, key=lambda individual: individual.fitness)


def random_cut_in_used_region(genome, used_codons, rng):
    last_possible_cut = max(1, min(used_codons, len(genome)))
    return int(rng.integers(1, last_possible_cut + 1))


def effective_one_point_crossover(first_genome, first_used, second_genome, second_used, rng):
    first_cut = random_cut_in_used_region(first_genome, first_used, rng)
    second_cut = random_cut_in_used_region(second_genome, second_used, rng)
    first_child = first_genome[:first_cut] + second_genome[second_cut:]
    second_child = second_genome[:second_cut] + first_genome[first_cut:]
    return first_child, second_child


def mutation_rate_for(used_codons, configured_rate, rate_multiplier=1.0):
    if configured_rate is None:
        rate = 1.0 / max(1, used_codons)
    else:
        rate = configured_rate
    return min(1.0, rate * rate_multiplier)


def integer_flip_mutation(genome, used_codons, mutation_rate, codon_upper_bound, rng):
    child = list(genome)
    used_length = min(used_codons, len(genome))
    if used_length == 0:
        return child
    positions_to_mutate = (rng.random(used_length) < mutation_rate).nonzero()[0]
    for position in positions_to_mutate:
        child[position] = int(rng.integers(0, codon_upper_bound))
    return child


def select_elites(population, elite_count):
    ranked = sorted(require_evaluated(population), key=lambda individual: individual.fitness)
    return ranked[:elite_count]
