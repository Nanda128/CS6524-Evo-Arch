"""The ``Individual`` record shared by the engine, operators and baselines."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ge_init.grammar import Grammar
from ge_init.mapper import map_genome_to_phenotype


@dataclass
class Individual:
    """A genome together with what mapping and evaluation found out about it.

    Fitness is always minimised (0 is perfect). Invalid individuals get infinity,
    so they lose every tournament against a valid one.
    """

    genome: list[int]
    phenotype: str | None
    is_valid: bool
    used_codons: int
    derivation_tree_depth: int
    derivation_tree_nodes: int
    fitness: float = math.inf
    has_been_evaluated: bool = False


def create_individual_from_genome(
    genome: list[int],
    grammar: Grammar,
    maximum_tree_depth: int | None,
) -> Individual:
    """Map a genome and wrap the result in a not-yet-evaluated ``Individual``."""
    mapping = map_genome_to_phenotype(genome, grammar, maximum_tree_depth)
    return Individual(
        genome=genome,
        phenotype=mapping.phenotype,
        is_valid=mapping.is_valid,
        used_codons=mapping.used_codons,
        derivation_tree_depth=mapping.derivation_tree_depth,
        derivation_tree_nodes=mapping.derivation_tree_nodes,
    )
