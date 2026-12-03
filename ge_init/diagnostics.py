"""Population statistics, used every generation and for the generation-0 diagnostics (RQ2)."""

from __future__ import annotations

import math
import statistics

from ge_init.individual import Individual


def _mean_and_standard_deviation(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    return statistics.fmean(values), (statistics.pstdev(values) if len(values) > 1 else 0.0)


def summarise_population(population: list[Individual]) -> dict:
    """Validity, diversity, size and fitness of one population."""
    valid_individuals = [individual for individual in population if individual.is_valid]
    finite_fitnesses = [individual.fitness for individual in valid_individuals if math.isfinite(individual.fitness)]
    tree_nodes_mean, tree_nodes_std = _mean_and_standard_deviation([i.derivation_tree_nodes for i in valid_individuals])
    tree_depth_mean, tree_depth_std = _mean_and_standard_deviation([i.derivation_tree_depth for i in valid_individuals])
    return {
        "population_size": len(population),
        "invalid_fraction": 1 - len(valid_individuals) / len(population),
        "unique_phenotypes": len({individual.phenotype for individual in valid_individuals}),
        "unique_phenotype_fraction": len({individual.phenotype for individual in valid_individuals}) / len(population),
        "tree_nodes_mean": tree_nodes_mean,
        "tree_nodes_std": tree_nodes_std,
        "tree_depth_mean": tree_depth_mean,
        "tree_depth_std": tree_depth_std,
        "used_codons_mean": statistics.fmean(i.used_codons for i in valid_individuals) if valid_individuals else None,
        "genome_length_mean": statistics.fmean(len(i.genome) for i in population),
        "best_fitness": min((i.fitness for i in population), default=math.inf),
        "median_fitness": statistics.median(finite_fitnesses) if finite_fitnesses else None,
    }
