import math

import numpy as np
import pytest

from experiments.run import ALGORITHMS_BY_NAME
from ge_init.config import RunSettings, elite_count_from_fraction
from ge_init.evaluation import FitnessEvaluator
from ge_init.grammar import load_grammar_file
from ge_init.mapping import EvaluationOrderError, Individual
from ge_init.operators import (
    effective_one_point_crossover,
    integer_flip_mutation,
    mutation_rate_for,
    select_elites,
    tournament_selection,
    tournament_size_from_fraction,
)
from ge_init.problems import create_problem

SMALL_INITIALISER_SETTINGS = {
    "rnd": {"genome_length": 60},
    "rvd": {"genome_length": 60},
    "si": {"minimum_depth": 3, "maximum_depth": 6, "tail_ratio": 0.5},
    "ptc2": {"minimum_size": 1, "maximum_size": 30, "maximum_depth": 6, "tail_ratio": 0.5},
}


def individual_with_fitness(fitness, phenotype="x"):
    return Individual(genome=[0], phenotype=phenotype, is_valid=True, used_codons=1,
                      derivation_tree_depth=1, derivation_tree_nodes=1, fitness=fitness)


def small_settings(**overrides):
    values = dict(population_size=40, generations=5, initialiser="ptc2",
                  initialiser_settings=SMALL_INITIALISER_SETTINGS,
                  hill_climber_restart_after_stagnant_evaluations=50)
    values.update(overrides)
    return RunSettings(**values)


def test_tournament_size_and_elite_count_follow_slide_8():
    assert tournament_size_from_fraction(500, 0.01) == 5
    assert tournament_size_from_fraction(1000, 0.01) == 10
    assert tournament_size_from_fraction(10, 0.01) == 1
    assert elite_count_from_fraction(500, 0.01) == 5
    assert elite_count_from_fraction(50, 0.01) == 1
    assert elite_count_from_fraction(500, 0.0) == 0


def test_tournament_covering_the_population_returns_the_best():
    population = [individual_with_fitness(f) for f in (5.0, 1.0, math.inf, 3.0)]
    rng = np.random.default_rng(0)
    winners = [tournament_selection(population, 200, rng).fitness for _ in range(20)]
    assert winners == [1.0] * 20


def test_invalid_individuals_lose_tournaments_against_valid_ones():
    population = [individual_with_fitness(math.inf), individual_with_fitness(1e9)]
    rng = np.random.default_rng(1)
    assert tournament_selection(population, 50, rng).fitness == 1e9


def test_tournament_of_one_is_uniform_random_selection():
    population = [individual_with_fitness(float(f)) for f in range(4)]
    rng = np.random.default_rng(2)
    picks = [tournament_selection(population, 1, rng).fitness for _ in range(4000)]
    assert all(800 < picks.count(float(f)) < 1200 for f in range(4))


def test_effective_crossover_cuts_inside_the_used_regions_and_keeps_parents():
    first_parent, second_parent = list(range(0, 10)), list(range(100, 120))
    first_copy, second_copy = list(first_parent), list(second_parent)
    rng = np.random.default_rng(3)
    for _ in range(500):
        first_child, second_child = effective_one_point_crossover(first_parent, 4, second_parent, 6, rng)
        first_cut = sum(1 for codon in first_child if codon < 100)
        second_cut = sum(1 for codon in second_child if codon >= 100)
        assert 1 <= first_cut <= 4 and 1 <= second_cut <= 6
        assert sorted(first_child + second_child) == sorted(first_parent + second_parent)
    assert first_parent == first_copy and second_parent == second_copy


def test_mutation_only_changes_the_used_region_and_respects_codon_range():
    genome = [7] * 100
    rng = np.random.default_rng(4)
    mutated = integer_flip_mutation(genome, used_codons=20, mutation_rate=1.0, codon_upper_bound=65_536, rng=rng)
    assert mutated[20:] == [7] * 80
    assert all(0 <= codon < 65_536 for codon in mutated)
    assert genome == [7] * 100


def test_default_mutation_rate_changes_about_one_codon_per_child():
    rng = np.random.default_rng(5)
    rate = mutation_rate_for(used_codons=50, configured_rate=None)
    assert rate == pytest.approx(1 / 50)
    changes = [sum(a != b for a, b in zip([0] * 50, integer_flip_mutation([0] * 50, 50, rate, 65_536, rng)))
               for _ in range(4000)]
    assert np.mean(changes) == pytest.approx(1.0, abs=0.1)
    assert mutation_rate_for(50, None, rate_multiplier=2.0) == pytest.approx(2 / 50)


def test_elites_are_the_best_individuals():
    population = [individual_with_fitness(f) for f in (4.0, math.inf, 0.5, 2.0)]
    assert [i.fitness for i in select_elites(population, 2)] == [0.5, 2.0]


def test_evaluator_counts_cache_hits_and_invalid_individuals_against_the_budget():
    evaluator = FitnessEvaluator(create_problem("keijzer6"))
    first, repeat = individual_with_fitness(None, "x"), individual_with_fitness(None, "x")
    invalid = Individual(genome=[1], phenotype=None, is_valid=False, used_codons=1,
                         derivation_tree_depth=1, derivation_tree_nodes=1)
    evaluator.evaluate(first)
    evaluator.evaluate(repeat)
    evaluator.evaluate(invalid)
    assert evaluator.evaluations_used == 3
    assert evaluator.cache_hits == 1
    assert repeat.fitness == first.fitness
    assert invalid.fitness == math.inf


def test_selection_refuses_unevaluated_individuals():
    population = [individual_with_fitness(1.0), individual_with_fitness(None)]
    with pytest.raises(EvaluationOrderError):
        select_elites(population, 1)
    with pytest.raises(EvaluationOrderError):
        for _ in range(50):
            tournament_selection(population, 2, np.random.default_rng(0))


def test_each_individual_is_evaluated_once():
    evaluator = FitnessEvaluator(create_problem("keijzer6"))
    individual = individual_with_fitness(None, "x")
    evaluator.evaluate(individual)
    with pytest.raises(EvaluationOrderError):
        evaluator.evaluate(individual)
    assert evaluator.evaluations_used == 1


def test_offspring_are_created_unevaluated_and_scored_in_one_batch_afterwards(monkeypatch):
    from ge_init import evolution
    problem = create_problem("keijzer6")
    grammar = load_grammar_file(problem.grammar_path)
    settings = small_settings(generations=2)
    batches = []
    original_evaluate_all = FitnessEvaluator.evaluate_all

    def recording_evaluate_all(self, individuals):
        batches.append([individual.is_evaluated for individual in individuals])
        return original_evaluate_all(self, individuals)

    monkeypatch.setattr(FitnessEvaluator, "evaluate_all", recording_evaluate_all)
    evolution.run_grammatical_evolution(problem, grammar, settings, seed=1)
    offspring_per_generation = settings.population_size - settings.elite_count
    assert [len(batch) for batch in batches] == [settings.population_size] + [offspring_per_generation] * 2
    assert not any(any(batch) for batch in batches)


@pytest.mark.parametrize("initialiser", ["rnd", "rvd", "si", "ptc2"])
def test_engine_uses_exactly_the_budget_and_is_reproducible(initialiser):
    problem = create_problem("keijzer6")
    grammar = load_grammar_file(problem.grammar_path)
    settings = small_settings(initialiser=initialiser)
    first = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, settings, seed=11)
    second = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, settings, seed=11)
    assert first["evaluations_used"] == settings.evaluation_budget == 40 + 5 * 39
    assert first["best_so_far_trace"] == second["best_so_far_trace"]
    assert first["best_phenotype"] == second["best_phenotype"]


def test_elitism_means_the_population_best_never_gets_worse():
    problem = create_problem("santa_fe_ant")
    grammar = load_grammar_file(problem.grammar_path)
    result = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, small_settings(generations=10), seed=12)
    best_per_generation = [g["best_fitness"] for g in result["generation_history"]]
    assert all(later <= earlier for earlier, later in zip(best_per_generation, best_per_generation[1:]))
    assert len(result["generation_history"]) == 11


def test_reported_best_matches_rescoring_the_best_program():
    problem = create_problem("multiplexer11")
    grammar = load_grammar_file(problem.grammar_path)
    result = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, small_settings(), seed=13)
    assert problem.training_fitness(result["best_phenotype"]) == result["best_training_fitness"]


@pytest.mark.parametrize("baseline", ["random_search", "hill_climber"])
def test_baselines_use_the_same_budget_as_ge(baseline):
    problem = create_problem("keijzer6")
    grammar = load_grammar_file(problem.grammar_path)
    settings = small_settings()
    result = ALGORITHMS_BY_NAME[baseline](problem, grammar, settings, seed=14)
    assert result["evaluations_used"] == settings.evaluation_budget
    assert result["best_training_fitness"] is not None


def test_ge_improves_on_a_trivial_program():
    problem = create_problem("santa_fe_ant")
    grammar = load_grammar_file(problem.grammar_path)
    result = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar,
                                                         small_settings(population_size=100, generations=10), seed=15)
    assert result["best_training_fitness"] < 86.0
