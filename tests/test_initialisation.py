import numpy as np
import pytest

from ge_init.grammar import load_grammar_file
from ge_init.initialisation import (
    build_full_or_grow_tree,
    build_ptc2_tree,
    create_initialiser,
    encode_tree_as_genome,
    random_codon_for_choice,
    tree_to_phenotype,
)
from ge_init.mapping import map_genome_to_phenotype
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
def test_ptc2_stays_within_its_target_size_and_depth_limit(grammar_name):
    # Nicolau's (2017, Sect. 3.3) refined PTC2 counts the expansions every unfinished branch still
    # needs, so a tree never grows past its target. Small targets can fall short because a grammar
    # only allows certain sizes (the ant can make 3 or 6+ expansions, not 5).
    grammar = ALL_GRAMMARS[grammar_name]
    rng = np.random.default_rng(3)
    for target_size in (5, 20, 40, 67):
        sizes = []
        for _ in range(30):
            tree = build_ptc2_tree(grammar, target_size, maximum_depth=30, rng=rng)
            mapping = map_genome_to_phenotype(encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng), grammar)
            assert mapping.derivation_tree_depth <= 30
            assert mapping.derivation_tree_nodes <= target_size
            sizes.append(mapping.derivation_tree_nodes)
        if target_size >= 20:
            assert np.mean(sizes) >= 0.75 * target_size


def test_minimum_expansions_match_hand_counts():
    keijzer = ALL_GRAMMARS["keijzer6"]
    # <expr> -> <var> -> x is 2 expansions; (<expr> <op> <expr>) needs 1 + 2 + 1 + 2 = 6.
    assert keijzer.minimum_expansions_by_nonterminal["<expr>"] == 2
    assert [p.minimum_expansions_to_finish for p in keijzer.productions_for("<expr>")] == [6, 5, 4, 2]


def make(name, **settings):
    return create_initialiser(name, codon_upper_bound=CODON_UPPER_BOUND, maximum_tree_depth=30, **settings)


def test_rnd_makes_fixed_length_genomes_and_keeps_invalid_ones():
    grammar = ALL_GRAMMARS["keijzer6"]
    population = make("rnd", genome_length=50).create_population(200, grammar, np.random.default_rng(4))
    assert len(population) == 200
    assert all(len(individual.genome) == 50 for individual in population)
    assert any(not individual.is_valid for individual in population)


def test_rvd_population_is_valid_and_unique():
    grammar = ALL_GRAMMARS["keijzer6"]
    initialiser = make("rvd", genome_length=100)
    population = initialiser.create_population(200, grammar, np.random.default_rng(5))
    assert all(individual.is_valid for individual in population)
    assert len({individual.phenotype for individual in population}) == 200
    assert initialiser.statistics["invalid_candidates_rejected"] > 0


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
    initialiser = make("si", minimum_depth=3, maximum_depth=5, tail_ratio=0.5, maximum_attempts_per_individual=20)
    population = initialiser.create_population(500, ALL_GRAMMARS["santa_fe_ant"], np.random.default_rng(7))
    assert len(population) == 500
    assert initialiser.statistics["duplicates_accepted_after_giving_up"] > 0


def test_initialisers_are_reproducible_from_the_seed():
    grammar = ALL_GRAMMARS["multiplexer11"]
    first = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    second = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    genomes_a = [i.genome for i in first.create_population(50, grammar, np.random.default_rng(8))]
    genomes_b = [i.genome for i in second.create_population(50, grammar, np.random.default_rng(8))]
    assert genomes_a == genomes_b


def test_codon_range_matches_hand_counts_on_the_presentation_grammar():
    from ge_init.grammar import parse_grammar_text
    toy = parse_grammar_text("<e> ::= <e><op><e> | x | 1\n<op> ::= + | - | *")
    assert toy.codon_range_within_depth(1) == (1, 1)    # just x or 1
    assert toy.codon_range_within_depth(2) == (1, 4)    # e.g. x+x: 4 codons
    assert toy.codon_range_within_depth(3) == (1, 10)   # (x+x)+(x+x): 3 + 3 + 4 codons


def test_multiplexer_calibration_reproduces_nicolau():
    # Nicolau (2017), Table 12, Multiplexer11-g2: depths 3/6 (= our 2/5), genome length 67, PTC2 2..67.
    assert ALL_GRAMMARS["multiplexer11"].codon_range_within_depth(5) == (2, 67)


@pytest.mark.parametrize("problem_name", sorted(PROBLEM_CLASSES_BY_NAME))
def test_main_ablation_initialisers_are_calibrated_to_the_same_sizes(problem_name):
    from ge_init.config import load_experiment_jobs
    jobs = [job for job in load_experiment_jobs("experiments/configs/main_ablation.yaml")
            if job.problem_name == problem_name]
    settings = {job.algorithm_label: job.settings.settings_for_chosen_initialiser() for job in jobs}
    grammar = ALL_GRAMMARS[problem_name]
    fewest, most = grammar.codon_range_within_depth(settings["GE-SI"]["maximum_depth"])
    assert settings["GE-RND"]["genome_length"] == settings["GE-RVD"]["genome_length"] == most
    assert (settings["GE-PTC2"]["minimum_size"], settings["GE-PTC2"]["maximum_size"]) == (fewest, most)
