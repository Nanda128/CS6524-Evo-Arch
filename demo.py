"""A short live demo of GE-Init in three parts.

1. The mapper on the presentation's toy grammar: the genome [6, 4, 3, 7] becomes the program x+x.
2. Generation 0 under each initialiser (RND, RVD, SI, PTC2) on Keijzer-6: invalid rate, variety, size.
3. One small GE run on Keijzer-6, printing the best training error each generation.

Run it with:  python demo.py
"""

import numpy as np

from ge_init.config import RunSettings
from ge_init.evaluation import FitnessEvaluator, summarise_population
from ge_init.evolution import run_grammatical_evolution
from ge_init.grammar import load_grammar_file, parse_grammar_text
from ge_init.initialisation import create_initialiser
from ge_init.mapping import map_genome_to_phenotype
from ge_init.problems import create_problem

TOY_GRAMMAR = """
<e>  ::= <e><op><e> | x | 1
<op> ::= + | - | *
"""
TOY_GENOME = [6, 4, 3, 7]

# Quick, uncalibrated settings used for every problem in this demo. They are NOT the study's settings:
# the experiments calibrate each initialiser per grammar (see experiments/configs/main_ablation.yaml).
INITIALISER_SETTINGS = {
    "rnd": {"genome_length": 100},
    "rvd": {"genome_length": 100},
    "si": {"minimum_depth": 3, "maximum_depth": 8, "tail_ratio": 0.5},
    "ptc2": {"minimum_size": 1, "maximum_size": 60, "maximum_depth": 8, "tail_ratio": 0.5},
}
SEED = 1000


def heading(text):
    print(f"\n{text}\n{'-' * len(text)}")


def show_mapping_step_by_step():
    heading("1. Mapping a genome to a program (left-most derivation, codon mod number of choices)")
    grammar = parse_grammar_text(TOY_GRAMMAR)
    print(TOY_GRAMMAR.strip())
    print(f"\nGenome: {TOY_GENOME}\n")
    print(f"{'step':>4}  {'symbol':6}  {'codon':>5}  {'mod':>3}  {'choice':10}  program so far")

    sentence = [(grammar.start_symbol, True)]
    codons = iter(TOY_GENOME)
    step = 0
    while any(is_nonterminal for _, is_nonterminal in sentence):
        position = next(i for i, (_, is_nonterminal) in enumerate(sentence) if is_nonterminal)
        symbol = sentence[position][0]
        productions = grammar.productions_for(symbol)
        codon = next(codons)
        choice = codon % len(productions)
        production = productions[choice]
        sentence[position:position + 1] = [(s.text, s.is_nonterminal) for s in production.symbols]
        step += 1
        so_far = "".join(text for text, _ in sentence)
        print(f"{step:>4}  {symbol:6}  {codon:>5}  {choice:>3}  {str(production):10}  {so_far}")

    result = map_genome_to_phenotype(TOY_GENOME, grammar)
    print(f"\nThe real mapper (ge_init/mapping.py) agrees: {result.phenotype!r}, "
          f"valid={result.is_valid}, codons used={result.used_codons}")


def compare_generation_zero(problem, grammar, population_size=200):
    heading(f"2. Generation 0 on {problem.name} ({population_size} individuals, seed {SEED})")
    print(f"{'method':6}  {'invalid':>7}  {'unique programs':>15}  {'mean tree nodes':>15}  {'best RMSE':>9}")
    for name, method_settings in INITIALISER_SETTINGS.items():
        rng = np.random.default_rng(SEED)
        initialiser = create_initialiser(name, codon_upper_bound=65_536, maximum_tree_depth=30, **method_settings)
        population = initialiser.create_population(population_size, grammar, rng)
        evaluator = FitnessEvaluator(problem)
        for individual in population:
            evaluator.evaluate(individual)
        summary = summarise_population(population)
        print(f"{name.upper():6}  {summary['invalid_fraction']:>7.0%}  {summary['unique_phenotype_fraction']:>15.0%}"
              f"  {summary['tree_nodes_mean']:>15.1f}  {summary['best_fitness']:>9.4f}")


def run_small_ge(problem, grammar):
    settings = RunSettings(population_size=200, generations=15, initialiser="ptc2",
                           initialiser_settings=INITIALISER_SETTINGS)
    heading(f"3. One GE run: {problem.name}, PTC2, population {settings.population_size}, "
            f"{settings.generations} generations, budget {settings.evaluation_budget:,} evaluations")
    result = run_grammatical_evolution(problem, grammar, settings, SEED)
    for record in result["generation_history"]:
        print(f"generation {record['generation']:>2}: best RMSE {record['best_fitness']:.4f}, "
              f"unique programs {record['unique_phenotype_fraction']:.0%}")
    print(f"\nBest program: {result['best_phenotype']}")
    print(f"Training RMSE {result['best_training_fitness']:.4f}, test RMSE {result['best_test_fitness']:.4f}, "
          f"{result['evaluations_used']:,} evaluations ({result['cache_hits']:,} were cache hits, still counted)")


def main():
    show_mapping_step_by_step()
    problem = create_problem("keijzer6")
    grammar = load_grammar_file(problem.grammar_path)
    compare_generation_zero(problem, grammar)
    run_small_ge(problem, grammar)


if __name__ == "__main__":
    main()
