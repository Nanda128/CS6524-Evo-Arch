"""Parent selection."""

from __future__ import annotations

from ge_init.individual import Individual


def tournament_size_from_fraction(population_size: int, tournament_fraction: float) -> int:
    """Nicolau (2017) sets tournament size as a fraction of the population (1% -> 5 of 500)."""
    return max(1, int(round(population_size * tournament_fraction)))


def tournament_selection(population: list[Individual], tournament_size: int, rng) -> Individual:
    """Sample ``tournament_size`` individuals with replacement and return the fittest.

    Invalid individuals have infinite fitness, so they only win a tournament made
    entirely of invalid individuals; this is how selection "handles infinite fitness".
    """
    contestant_positions = rng.integers(0, len(population), size=tournament_size)
    return min((population[position] for position in contestant_positions), key=lambda individual: individual.fitness)
