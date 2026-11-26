"""Genotype-to-phenotype mapping (Ryan, Collins and O'Neill, 1998).

The mapper always expands the left-most unexpanded non-terminal. For a rule with
``k`` alternatives it reads the next codon ``c`` and picks alternative ``c mod k``.

Design decisions (see docs/design.md):

* Wrapping is OFF (as in Nicolau, 2017). If the codons run out before the program is
  complete the individual is invalid, which keeps RND's invalid individuals visible.
* A rule with a single alternative does not consume a codon, because there is no
  choice to make. The SI/PTC2 encoder follows the same convention, so their genomes
  map back to exactly the tree they were built from.
* An optional maximum derivation-tree depth marks over-deep programs as invalid,
  which stops bloat from making evaluation arbitrarily slow.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ge_init.grammar import Grammar

# Safety net for grammars with chains of single-alternative rules, which consume no
# codons: without this a badly written grammar could loop forever.
MAXIMUM_EXPANSIONS_WITHOUT_CODONS = 100_000


@dataclass(frozen=True)
class MappingResult:
    """Everything the mapper learns about one genome."""

    phenotype: str | None          # program text, or None when the individual is invalid
    is_valid: bool
    used_codons: int               # codons actually read (the whole genome when invalid)
    derivation_tree_depth: int     # deepest non-terminal level reached
    derivation_tree_nodes: int     # number of non-terminals expanded


def map_genome_to_phenotype(
    genome: Sequence[int],
    grammar: Grammar,
    maximum_tree_depth: int | None = None,
) -> MappingResult:
    """Map a list of integer codons to a program using left-most derivation."""
    output_fragments: list[str] = []
    # Stack of (symbol text, is_nonterminal, depth). The top of the stack is the left-most
    # unexpanded symbol, so children are pushed in reverse order.
    symbols_still_to_expand: list[tuple[str, bool, int]] = [(grammar.start_symbol, True, 1)]
    next_codon_index = 0
    deepest_level_reached = 0
    nonterminals_expanded = 0

    while symbols_still_to_expand:
        symbol_text, is_nonterminal, depth = symbols_still_to_expand.pop()
        if not is_nonterminal:
            output_fragments.append(symbol_text)
            continue

        if maximum_tree_depth is not None and depth > maximum_tree_depth:
            return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)

        productions = grammar.productions_by_nonterminal[symbol_text]
        if len(productions) == 1:
            chosen_production = productions[0]
        else:
            if next_codon_index >= len(genome):
                return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)
            chosen_production = productions[genome[next_codon_index] % len(productions)]
            next_codon_index += 1

        nonterminals_expanded += 1
        if nonterminals_expanded > MAXIMUM_EXPANSIONS_WITHOUT_CODONS + len(genome):
            return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)
        deepest_level_reached = max(deepest_level_reached, depth)

        for child in reversed(chosen_production.symbols):
            symbols_still_to_expand.append((child.text, child.is_nonterminal, depth + 1))

    return MappingResult(
        phenotype="".join(output_fragments),
        is_valid=True,
        used_codons=next_codon_index,
        derivation_tree_depth=deepest_level_reached,
        derivation_tree_nodes=nonterminals_expanded,
    )


def _invalid_result(genome: Sequence[int], depth: int, nodes: int) -> MappingResult:
    return MappingResult(
        phenotype=None,
        is_valid=False,
        used_codons=len(genome),
        derivation_tree_depth=depth,
        derivation_tree_nodes=nodes,
    )
