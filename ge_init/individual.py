import math
from dataclasses import dataclass

from ge_init.mapper import map_genome_to_phenotype


@dataclass
class Individual:
    genome: list
    phenotype: str | None
    is_valid: bool
    used_codons: int
    derivation_tree_depth: int
    derivation_tree_nodes: int
    fitness: float = math.inf


def create_individual_from_genome(genome, grammar, maximum_tree_depth):
    mapping = map_genome_to_phenotype(genome, grammar, maximum_tree_depth)
    return Individual(
        genome=genome,
        phenotype=mapping.phenotype,
        is_valid=mapping.is_valid,
        used_codons=mapping.used_codons,
        derivation_tree_depth=mapping.derivation_tree_depth,
        derivation_tree_nodes=mapping.derivation_tree_nodes,
    )
