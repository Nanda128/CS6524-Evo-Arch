"""Survivor selection: generational replacement with elitism."""

from __future__ import annotations

from ge_init.individual import Individual


def elite_count_from_fraction(population_size: int, elitism_fraction: float) -> int:
    """1% elitism keeps the 5 best of 500. Any positive fraction keeps at least one
    individual, so the best is never lost; a fraction of 0 switches elitism off."""
    if elitism_fraction <= 0:
        return 0
    return max(1, int(round(population_size * elitism_fraction)))


def select_elites(population: list[Individual], elite_count: int) -> list[Individual]:
    """The ``elite_count`` fittest individuals, best first."""
    return sorted(population, key=lambda individual: individual.fitness)[:elite_count]


def generational_replacement_with_elitism(elites: list[Individual], offspring: list[Individual]) -> list[Individual]:
    """The next generation is the elites plus enough offspring to restore the population size."""
    return elites + offspring
