"""Hand-traced tests for the grammar parser and the genotype-to-phenotype mapper."""


import pytest

from ge_init.grammar import parse_grammar_text
from ge_init.mapper import map_genome_to_phenotype

# The toy grammar from slide 3 of the Assignment 01 presentation.
PRESENTATION_TOY_GRAMMAR = """
<e>  ::= <e><op><e> | x | 1
<op> ::= + | - | *
"""


@pytest.fixture
def toy_grammar():
    return parse_grammar_text(PRESENTATION_TOY_GRAMMAR)


def test_parser_reads_rules_and_start_symbol(toy_grammar):
    assert toy_grammar.start_symbol == "<e>"
    assert toy_grammar.number_of_choices("<e>") == 3
    assert toy_grammar.number_of_choices("<op>") == 3
    assert [str(p) for p in toy_grammar.productions_for("<op>")] == ["+", "-", "*"]


def test_parser_keeps_spaces_inside_terminals():
    grammar = parse_grammar_text("<a> ::= move() <a> | left()")
    first = grammar.productions_for("<a>")[0]
    assert [s.text for s in first.symbols] == ["move() ", "<a>"]


def test_parser_supports_continuation_lines_and_comments():
    grammar = parse_grammar_text("# comment\n<a> ::= x\n    | y\n    | z")
    assert grammar.number_of_choices("<a>") == 3


def test_parser_rejects_undefined_nonterminal():
    with pytest.raises(ValueError, match="never defined"):
        parse_grammar_text("<a> ::= <b> | x")


def test_parser_rejects_grammar_that_cannot_terminate():
    with pytest.raises(ValueError, match="never finish"):
        parse_grammar_text("<a> ::= (<a>) | [<a>]")


def test_minimum_depths_and_recursion_flags(toy_grammar):
    assert toy_grammar.minimum_depth_by_nonterminal == {"<e>": 1, "<op>": 1}
    recursive_production, x_production, one_production = toy_grammar.productions_for("<e>")
    assert recursive_production.minimum_depth_to_finish == 2
    assert recursive_production.is_recursive
    assert not x_production.is_recursive and not one_production.is_recursive
    assert toy_grammar.productions_that_fit_depth("<e>", 1) == [1, 2]
    assert toy_grammar.shallowest_productions("<e>") == [1, 2]


def test_indirect_recursion_is_detected():
    grammar = parse_grammar_text("<a> ::= <b> | x\n<b> ::= (<a>) | y")
    assert grammar.productions_for("<a>")[0].is_recursive
    assert grammar.productions_for("<b>")[0].is_recursive
    assert not grammar.productions_for("<b>")[1].is_recursive


def test_presentation_worked_example(toy_grammar):
    """Slide 3: genome [6, 4, 3, 7] maps to x+x using all four codons."""
    result = map_genome_to_phenotype([6, 4, 3, 7], toy_grammar)
    assert result.is_valid
    assert result.phenotype == "x+x"
    assert result.used_codons == 4
    assert result.derivation_tree_nodes == 4
    assert result.derivation_tree_depth == 2


def test_unused_tail_codons_are_ignored(toy_grammar):
    result = map_genome_to_phenotype([6, 4, 3, 7, 99, 98], toy_grammar)
    assert result.phenotype == "x+x"
    assert result.used_codons == 4


def test_running_out_of_codons_makes_individual_invalid(toy_grammar):
    result = map_genome_to_phenotype([6, 4, 3], toy_grammar)
    assert not result.is_valid
    assert result.phenotype is None
    assert result.used_codons == 3


def test_wrapping_is_off(toy_grammar):
    # With wrapping, [0] would re-read itself forever; without it the genome is invalid.
    assert not map_genome_to_phenotype([0], toy_grammar).is_valid


def test_single_choice_rules_do_not_consume_codons():
    grammar = parse_grammar_text("<s> ::= <a>\n<a> ::= x | y")
    result = map_genome_to_phenotype([1], grammar)
    assert result.phenotype == "y"
    assert result.used_codons == 1
    assert result.derivation_tree_nodes == 2


def test_maximum_tree_depth_marks_deep_programs_invalid(toy_grammar):
    genome = [0, 0, 1, 0, 1, 0, 1]  # x+x+x, whose left-most <e> sits at depth 3
    result = map_genome_to_phenotype(genome, toy_grammar)
    assert result.phenotype == "x+x+x" and result.derivation_tree_depth == 3
    assert not map_genome_to_phenotype(genome, toy_grammar, maximum_tree_depth=2).is_valid


def test_modulo_rule_uses_large_codons(toy_grammar):
    # 65534 mod 3 = 2, which selects the third alternative, "1".
    assert map_genome_to_phenotype([65_534], toy_grammar).phenotype == "1"
