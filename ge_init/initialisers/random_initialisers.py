"""RND and RVD: initialisers that create codons directly at random.

RND (Ryan, Collins and O'Neill, 1998): random genomes of a fixed length. Many map to
invalid individuals or to the same tiny program, which is what this project studies.

RVD (Nicolau, 2017): RND, but invalid individuals and duplicate programs are
redrawn. Only mapping is needed to check this, so no fitness evaluations are spent.
"""

from __future__ import annotations

from ge_init.grammar import Grammar
from ge_init.individual import Individual, create_individual_from_genome
from ge_init.initialisers.base_initialiser import Initialiser


class RandomInitialiser(Initialiser):
    name = "rnd"

    def __init__(self, genome_length: int, codon_upper_bound: int, maximum_tree_depth: int | None,
                 reject_invalid: bool = False, reject_duplicate_phenotypes: bool = False,
                 maximum_attempts_per_individual: int = 100):
        super().__init__(codon_upper_bound, maximum_tree_depth, reject_invalid,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.genome_length = genome_length

    def create_candidate(self, grammar: Grammar, rng, population_slot: int) -> Individual:
        genome = rng.integers(0, self.codon_upper_bound, size=self.genome_length).tolist()
        return create_individual_from_genome(genome, grammar, self.maximum_tree_depth)


class RandomValidDistinctInitialiser(RandomInitialiser):
    """RVD is RND with both rejection rules switched on."""

    name = "rvd"

    def __init__(self, genome_length: int, codon_upper_bound: int, maximum_tree_depth: int | None,
                 maximum_attempts_per_individual: int = 100):
        super().__init__(genome_length, codon_upper_bound, maximum_tree_depth,
                         reject_invalid=True, reject_duplicate_phenotypes=True,
                         maximum_attempts_per_individual=maximum_attempts_per_individual)
