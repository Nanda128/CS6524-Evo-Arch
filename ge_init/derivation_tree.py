"""Derivation trees, and how tree-based initialisers turn them back into genomes.

SI and PTC2 do not create codons directly. They build a derivation tree with the
grammar, then *encode* it: walking the tree in the same left-most order the mapper
uses, each choice of alternative ``i`` out of ``k`` becomes a random codon ``c``
with ``c mod k == i``. Mapping that genome therefore rebuilds the same tree, which
the tests check for every grammar ("round trip").
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ge_init.grammar import Grammar


@dataclass
class DerivationNode:
    """A non-terminal in a derivation tree. Children are nodes or terminal strings."""

    nonterminal: str
    depth: int
    chosen_production_index: int | None = None
    children: list = field(default_factory=list)

    def expand(self, grammar: Grammar, production_index: int) -> list["DerivationNode"]:
        """Apply a production; return the new non-terminal children that still need expanding."""
        self.chosen_production_index = production_index
        production = grammar.productions_for(self.nonterminal)[production_index]
        self.children = [
            DerivationNode(symbol.text, self.depth + 1) if symbol.is_nonterminal else symbol.text
            for symbol in production.symbols
        ]
        return [child for child in self.children if isinstance(child, DerivationNode)]


def random_codon_for_choice(choice_index: int, number_of_choices: int, codon_upper_bound: int, rng) -> int:
    """A uniformly random codon in [0, codon_upper_bound) that selects ``choice_index``."""
    largest_multiplier = (codon_upper_bound - 1 - choice_index) // number_of_choices
    return choice_index + number_of_choices * int(rng.integers(0, largest_multiplier + 1))


def encode_tree_as_genome(root: DerivationNode, grammar: Grammar, codon_upper_bound: int, rng) -> list[int]:
    """Emit one codon per real choice, in left-most (pre-order) order, exactly as the mapper reads them."""
    genome: list[int] = []
    nodes_still_to_visit = [root]
    while nodes_still_to_visit:
        node = nodes_still_to_visit.pop()
        number_of_choices = grammar.number_of_choices(node.nonterminal)
        if number_of_choices > 1:
            genome.append(
                random_codon_for_choice(node.chosen_production_index, number_of_choices, codon_upper_bound, rng)
            )
        child_nodes = [child for child in node.children if isinstance(child, DerivationNode)]
        nodes_still_to_visit.extend(reversed(child_nodes))
    return genome


def random_tail(length: int, codon_upper_bound: int, rng) -> list[int]:
    """Random unused codons appended after an encoded tree, so crossover and mutation
    have spare material (the "tail" used with sensible initialisation)."""
    return rng.integers(0, codon_upper_bound, size=length).tolist()


def tree_to_phenotype(root: DerivationNode) -> str:
    """Read the program text off a finished tree (used to check the round trip)."""
    fragments: list[str] = []
    items_still_to_visit: list = [root]
    while items_still_to_visit:
        item = items_still_to_visit.pop()
        if isinstance(item, str):
            fragments.append(item)
        else:
            items_still_to_visit.extend(reversed(item.children))
    return "".join(fragments)


# ------------------------------------------------------------ tree builders
def complete_with_shallowest_productions(open_nodes: list[DerivationNode], grammar: Grammar, rng) -> None:
    """Finish every open branch as quickly as the grammar allows (PTC2's last phase)."""
    while open_nodes:
        node = open_nodes.pop()
        production_index = int(rng.choice(grammar.shallowest_productions(node.nonterminal)))
        open_nodes.extend(node.expand(grammar, production_index))


def build_full_or_grow_tree(grammar: Grammar, maximum_depth: int, use_full_method: bool, rng) -> DerivationNode:
    """Ramped half-and-half on derivation trees (Koza, 1992; Ryan and Azad, 2003).

    *Grow*: at each node choose any production that can still finish within the depth limit.
    *Full*: prefer recursive productions that fit, so every branch keeps growing until it
    has to stop; this pushes branches towards the maximum depth.
    """
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes = [root]
    while open_nodes:
        node = open_nodes.pop()
        remaining_depth = maximum_depth - node.depth + 1
        productions_that_fit = grammar.productions_that_fit_depth(node.nonterminal, remaining_depth)
        if not productions_that_fit:  # only possible if maximum_depth is below the grammar's minimum
            productions_that_fit = grammar.shallowest_productions(node.nonterminal)
        candidate_productions = productions_that_fit
        if use_full_method:
            productions = grammar.productions_for(node.nonterminal)
            recursive_that_fit = [i for i in productions_that_fit if productions[i].is_recursive]
            candidate_productions = recursive_that_fit or productions_that_fit
        open_nodes.extend(node.expand(grammar, int(rng.choice(candidate_productions))))
    return root


def build_ptc2_tree(grammar: Grammar, target_expansions: int, maximum_depth: int, rng) -> DerivationNode:
    """PTC2 (Luke, 2000) applied to grammars (Harper, 2010).

    While the number of expanded nodes plus open branches is below the target size,
    pick a *random* open branch (not the left-most one) and expand it with a recursive
    production that fits the depth limit. Then close every remaining open branch with
    its shallowest productions. Closing can add extra nodes, so trees overshoot the
    target slightly (one of the "lessons so far" on slide 14).
    """
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes = [root]
    expansions_so_far = 0
    while open_nodes and expansions_so_far + len(open_nodes) < target_expansions:
        random_position = int(rng.integers(len(open_nodes)))
        open_nodes[random_position], open_nodes[-1] = open_nodes[-1], open_nodes[random_position]
        node = open_nodes.pop()
        remaining_depth = maximum_depth - node.depth + 1
        productions = grammar.productions_for(node.nonterminal)
        productions_that_fit = grammar.productions_that_fit_depth(node.nonterminal, remaining_depth)
        recursive_that_fit = [i for i in productions_that_fit if productions[i].is_recursive]
        candidate_productions = recursive_that_fit or productions_that_fit or grammar.shallowest_productions(
            node.nonterminal
        )
        open_nodes.extend(node.expand(grammar, int(rng.choice(candidate_productions))))
        expansions_so_far += 1
    complete_with_shallowest_productions(open_nodes, grammar, rng)
    return root
