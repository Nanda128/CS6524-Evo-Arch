import dataclasses
import math
import statistics


def mean_or_none(values):
    return statistics.fmean(values) if values else None


def standard_deviation_or_none(values):
    if not values:
        return None
    if len(values) == 1:
        return 0.0
    return statistics.pstdev(values)


def summarise_population(population):
    valid = [individual for individual in population if individual.is_valid]
    unique_programs = {individual.phenotype for individual in valid}
    tree_sizes = [individual.derivation_tree_nodes for individual in valid]
    tree_depths = [individual.derivation_tree_depth for individual in valid]
    finite_fitnesses = [individual.fitness for individual in valid if math.isfinite(individual.fitness)]
    return {
        "population_size": len(population),
        "invalid_fraction": 1 - len(valid) / len(population),
        "unique_phenotypes": len(unique_programs),
        "unique_phenotype_fraction": len(unique_programs) / len(population),
        "tree_nodes_mean": mean_or_none(tree_sizes),
        "tree_nodes_std": standard_deviation_or_none(tree_sizes),
        "tree_depth_mean": mean_or_none(tree_depths),
        "tree_depth_std": standard_deviation_or_none(tree_depths),
        "used_codons_mean": mean_or_none([individual.used_codons for individual in valid]),
        "genome_length_mean": statistics.fmean(len(individual.genome) for individual in population),
        "best_fitness": min(individual.fitness for individual in population),
        "median_fitness": statistics.median(finite_fitnesses) if finite_fitnesses else None,
    }


def json_number(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def build_run_result(problem, evaluator, settings, seed, algorithm, runtime_seconds,
                     generation_history=None, generation_zero_diagnostics=None):
    best = evaluator.best_individual_so_far
    best_phenotype = best.phenotype if best is not None else None
    best_test_fitness = problem.test_fitness(best_phenotype) if best_phenotype is not None else None
    trace = [[evaluations, json_number(fitness)] for evaluations, fitness in evaluator.best_so_far_trace]
    return {
        "problem": problem.name,
        "algorithm": algorithm,
        "initialiser": settings.initialiser,
        "seed": seed,
        "settings": dataclasses.asdict(settings),
        "evaluation_budget": settings.evaluation_budget,
        "evaluations_used": evaluator.evaluations_used,
        "cache_hits": evaluator.cache_hits,
        "best_training_fitness": json_number(evaluator.best_fitness_so_far),
        "best_test_fitness": json_number(best_test_fitness),
        "best_phenotype": best_phenotype,
        "best_derivation_tree_nodes": best.derivation_tree_nodes if best is not None else None,
        "success": evaluator.best_fitness_so_far <= problem.success_threshold,
        "success_threshold": problem.success_threshold,
        "evaluations_to_target": evaluator.evaluations_to_target,
        "best_so_far_trace": trace,
        "generation_zero_diagnostics": generation_zero_diagnostics,
        "generation_history": generation_history,
        "runtime_seconds": runtime_seconds,
    }
