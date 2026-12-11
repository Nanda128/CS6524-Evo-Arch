"""Genotype to phenotype: the GE mapper (mod rule, wrapping off) and the Individual record.

An Individual is created unevaluated (fitness None). Only FitnessEvaluator assigns fitness, and only
once, after the individual has been fully created; selection refuses individuals without a fitness.
"""

from dataclasses import dataclass

EXPANSION_LIMIT_WITHOUT_CODONS = 100_000


@dataclass(frozen=True)
class MappingResult:
    phenotype: str | None
    is_valid: bool
    used_codons: int
    derivation_tree_depth: int
    derivation_tree_nodes: int


def invalid_result(genome, depth, nodes):
    return MappingResult(None, False, len(genome), depth, nodes)


def map_genome_to_phenotype(genome, grammar, maximum_tree_depth=None):
    program_parts = []
    symbols_to_expand = [(grammar.start_symbol, True, 1)]
    codon_index = 0
    deepest_depth = 0
    nodes_expanded = 0

    while symbols_to_expand:
        text, is_nonterminal, depth = symbols_to_expand.pop()
        if not is_nonterminal:
            program_parts.append(text)
            continue

        if maximum_tree_depth is not None and depth > maximum_tree_depth:
            return invalid_result(genome, deepest_depth, nodes_expanded)

        productions = grammar.productions_for(text)
        if len(productions) == 1:
            chosen = productions[0]
        elif codon_index < len(genome):
            chosen = productions[genome[codon_index] % len(productions)]
            codon_index += 1
        else:
            return invalid_result(genome, deepest_depth, nodes_expanded)

        nodes_expanded += 1
        if nodes_expanded > EXPANSION_LIMIT_WITHOUT_CODONS + len(genome):
            return invalid_result(genome, deepest_depth, nodes_expanded)
        deepest_depth = max(deepest_depth, depth)

        for symbol in reversed(chosen.symbols):
            symbols_to_expand.append((symbol.text, symbol.is_nonterminal, depth + 1))

    return MappingResult("".join(program_parts), True, codon_index, deepest_depth, nodes_expanded)


class EvaluationOrderError(RuntimeError):
    """An individual was selected before being evaluated, or evaluated a second time."""


@dataclass
class Individual:
    genome: list
    phenotype: str | None
    is_valid: bool
    used_codons: int
    derivation_tree_depth: int
    derivation_tree_nodes: int
    fitness: float | None = None  # None until FitnessEvaluator scores it

    @property
    def is_evaluated(self):
        return self.fitness is not None


def require_evaluated(individuals):
    for individual in individuals:
        if not individual.is_evaluated:
            raise EvaluationOrderError("an unevaluated individual reached selection; evaluate a batch of "
                                       "offspring after creating it and before selecting from it")
    return individuals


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
