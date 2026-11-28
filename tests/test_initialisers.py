"""Tests for the derivation-tree encoder and the four initialisers."""

import numpy as np
import pytest

from ge_init.derivation_tree import (
    build_full_or_grow_tree,
    build_ptc2_tree,
    encode_tree_as_genome,
    random_codon_for_choice,
    tree_to_phenotype,
)
from ge_init.grammar import load_grammar_file
from ge_init.mapper import map_genome_to_phenotype
from ge_init.initialisers import create_initialiser
from ge_init.problems import PROBLEM_CLASSES_BY_NAME, create_problem

CODON_UPPER_BOUND = 65_536
ALL_GRAMMARS = {name: load_grammar_file(create_problem(name).grammar_path) for name in PROBLEM_CLASSES_BY_NAME}


def test_random_codon_selects_the_requested_choice_and_stays_in_range():
    rng = np.random.default_rng(0)
    for number_of_choices in (2, 3, 4, 11):
        for choice in range(number_of_choices):
            for _ in range(200):
                codon = random_codon_for_choice(choice, number_of_choices, CODON_UPPER_BOUND, rng)
                assert 0 <= codon < CODON_UPPER_BOUND
                assert codon % number_of_choices == choice


@pytest.mark.parametrize("grammar_name", sorted(ALL_GRAMMARS))
@pytest.mark.parametrize("builder", ["full", "grow", "ptc2"])
def test_encoded_trees_map_back_to_the_same_program(grammar_name, builder):
    """Round trip (slide 9): every SI and PTC2 genome maps back to the exact tree it encodes."""
    grammar = ALL_GRAMMARS[grammar_name]
    rng = np.random.default_rng(42)
    for _ in range(100):
        if builder == "ptc2":
            tree = build_ptc2_tree(grammar, int(rng.integers(1, 60)), maximum_depth=10, rng=rng)
        else:
            tree = build_full_or_grow_tree(grammar, int(rng.integers(3, 9)), builder == "full", rng)
        genome = encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng)
        mapping = map_genome_to_phenotype(genome, grammar)
        assert mapping.is_valid
        assert mapping.used_codons == len(genome)
        assert mapping.phenotype == tree_to_phenotype(tree)


@pytest.mark.parametrize("grammar_name", sorted(ALL_GRAMMARS))
def test_full_and_grow_trees_respect_the_depth_limit(grammar_name):
    grammar = ALL_GRAMMARS[grammar_name]
    rng = np.random.default_rng(1)
    for maximum_depth in range(3, 9):
        for use_full_method in (True, False):
            tree = build_full_or_grow_tree(grammar, maximum_depth, use_full_method, rng)
            genome = encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng)
            assert map_genome_to_phenotype(genome, grammar).derivation_tree_depth <= maximum_depth


def test_full_method_reaches_the_maximum_depth():
    grammar = ALL_GRAMMARS["multiplexer11"]
    rng = np.random.default_rng(2)
    for maximum_depth in range(3, 9):
        tree = build_full_or_grow_tree(grammar, maximum_depth, use_full_method=True, rng=rng)
        genome = encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng)
        assert map_genome_to_phenotype(genome, grammar).derivation_tree_depth == maximum_depth


@pytest.mark.parametrize("grammar_name", sorted(ALL_GRAMMARS))
def test_ptc2_reaches_its_target_size_and_depth_limit(grammar_name):
    grammar = ALL_GRAMMARS[grammar_name]
    rng = np.random.default_rng(3)
    for target_size in (5, 20, 40):
        tree = build_ptc2_tree(grammar, target_size, maximum_depth=12, rng=rng)
        mapping = map_genome_to_phenotype(encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng), grammar)
        assert mapping.derivation_tree_depth <= 12
        # PTC2 stops growing once expanded + open >= target, then closes open branches,
        # so the finished tree is at least as big as the target (it may overshoot).
        assert mapping.derivation_tree_nodes >= target_size


def make(name, **settings):
    return create_initialiser(name, codon_upper_bound=CODON_UPPER_BOUND, maximum_tree_depth=30, **settings)


def test_rnd_makes_fixed_length_genomes_and_keeps_invalid_ones():
    grammar = ALL_GRAMMARS["keijzer6"]
    population = make("rnd", genome_length=50).create_population(200, grammar, np.random.default_rng(4))
    assert len(population) == 200
    assert all(len(individual.genome) == 50 for individual in population)
    assert any(not individual.is_valid for individual in population)  # explosive grammar


def test_rvd_population_is_valid_and_unique():
    grammar = ALL_GRAMMARS["keijzer6"]
    initialiser = make("rvd", genome_length=100)
    population = initialiser.create_population(200, grammar, np.random.default_rng(5))
    assert all(individual.is_valid for individual in population)
    assert len({individual.phenotype for individual in population}) == 200
    assert initialiser.statistics.invalid_candidates_rejected > 0


@pytest.mark.parametrize("name, settings", [
    ("si", dict(minimum_depth=3, maximum_depth=8, tail_ratio=0.5)),
    ("ptc2", dict(minimum_size=1, maximum_size=60, maximum_depth=8, tail_ratio=0.5)),
])
def test_tree_initialisers_make_valid_unique_individuals_with_a_tail(name, settings):
    grammar = ALL_GRAMMARS["vladislavleva4"]
    population = make(name, **settings).create_population(200, grammar, np.random.default_rng(6))
    assert all(individual.is_valid for individual in population)
    assert len({individual.phenotype for individual in population}) == 200
    for individual in population:
        assert len(individual.genome) == individual.used_codons + round(individual.used_codons * 0.5)


def test_si_gives_up_on_uniqueness_when_grammar_is_too_small():
    """Slide 14: at depth 3-5 SI cannot build 500 distinct Santa Fe programs."""
    initialiser = make("si", minimum_depth=3, maximum_depth=5, tail_ratio=0.5, maximum_attempts_per_individual=20)
    population = initialiser.create_population(500, ALL_GRAMMARS["santa_fe_ant"], np.random.default_rng(7))
    assert len(population) == 500
    assert initialiser.statistics.duplicates_accepted_after_giving_up > 0


def test_initialisers_are_reproducible_from_the_seed():
    grammar = ALL_GRAMMARS["multiplexer11"]
    first = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    second = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    genomes_a = [i.genome for i in first.create_population(50, grammar, np.random.default_rng(8))]
    genomes_b = [i.genome for i in second.create_population(50, grammar, np.random.default_rng(8))]
    assert genomes_a == genomes_b
