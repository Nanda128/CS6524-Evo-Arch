"""SI and PTC2: initialisers that build derivation trees and encode them as genomes.

Both always produce valid individuals (the tree is complete before it is encoded),
reject duplicate programs, and append a random tail of unused codons whose length
is ``tail_ratio`` times the encoded length.
"""

from __future__ import annotations

from ge_init.derivation_tree import (
    build_full_or_grow_tree,
    build_ptc2_tree,
    encode_tree_as_genome,
    random_tail,
)
from ge_init.grammar import Grammar
from ge_init.individual import Individual, create_individual_from_genome
from ge_init.initialisers.base_initialiser import Initialiser


class TreeBasedInitialiser(Initialiser):
    def __init__(self, codon_upper_bound: int, maximum_tree_depth: int | None, tail_ratio: float,
                 reject_duplicate_phenotypes: bool = True, maximum_attempts_per_individual: int = 100):
        super().__init__(codon_upper_bound, maximum_tree_depth, reject_invalid=True,
                         reject_duplicate_phenotypes=reject_duplicate_phenotypes,
                         maximum_attempts_per_individual=maximum_attempts_per_individual)
        self.tail_ratio = tail_ratio

    def individual_from_tree(self, tree, grammar: Grammar, rng) -> Individual:
        encoded_genome = encode_tree_as_genome(tree, grammar, self.codon_upper_bound, rng)
        tail = random_tail(int(round(len(encoded_genome) * self.tail_ratio)), self.codon_upper_bound, rng)
        return create_individual_from_genome(encoded_genome + tail, grammar, self.maximum_tree_depth)


class SensibleInitialiser(TreeBasedInitialiser):
    """SI (Ryan and Azad, 2003): ramped half-and-half over derivation-tree depths.

    Population slots cycle through every depth in [minimum_depth, maximum_depth]; for each
    depth, alternate slots use the full and the grow method, giving an even ramp.
    """

    name = "si"

    def __init__(self, minimum_depth: int, maximum_depth: int, codon_upper_bound: int,
                 maximum_tree_depth: int | None, tail_ratio: float, reject_duplicate_phenotypes: bool = True,
                 maximum_attempts_per_individual: int = 100):
        super().__init__(codon_upper_bound, maximum_tree_depth, tail_ratio,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.ramp_depths = list(range(minimum_depth, maximum_depth + 1))

    def create_candidate(self, grammar: Grammar, rng, population_slot: int) -> Individual:
        depth_for_this_slot = self.ramp_depths[population_slot % len(self.ramp_depths)]
        use_full_method = (population_slot // len(self.ramp_depths)) % 2 == 0
        depth_for_this_slot = max(depth_for_this_slot, grammar.minimum_depth_by_nonterminal[grammar.start_symbol])
        tree = build_full_or_grow_tree(grammar, depth_for_this_slot, use_full_method, rng)
        return self.individual_from_tree(tree, grammar, rng)


class PTC2Initialiser(TreeBasedInitialiser):
    """PTC2 (Luke, 2000; Harper, 2010): trees grown to a target size drawn uniformly
    from [minimum_size, maximum_size] expanded non-terminals, within a depth limit."""

    name = "ptc2"

    def __init__(self, minimum_size: int, maximum_size: int, maximum_depth: int, codon_upper_bound: int,
                 maximum_tree_depth: int | None, tail_ratio: float, reject_duplicate_phenotypes: bool = True,
                 maximum_attempts_per_individual: int = 100):
        super().__init__(codon_upper_bound, maximum_tree_depth, tail_ratio,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.minimum_size = minimum_size
        self.maximum_size = maximum_size
        self.maximum_depth = maximum_depth

    def create_candidate(self, grammar: Grammar, rng, population_slot: int) -> Individual:
        target_size = int(rng.integers(self.minimum_size, self.maximum_size + 1))
        tree = build_ptc2_tree(grammar, target_size, self.maximum_depth, rng)
        return self.individual_from_tree(tree, grammar, rng)
