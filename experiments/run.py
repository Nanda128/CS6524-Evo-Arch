"""Run every job in an experiment config in parallel, skipping runs whose result file already exists.

Usage: python -m experiments.run experiments/configs/smoke_test.yaml --results results_smoke
       python -m experiments.run experiments/configs/*.yaml --check   # validate only, run nothing
"""

import argparse
import json
import multiprocessing
import os
import time
from functools import lru_cache
from pathlib import Path

from ge_init.baselines import run_hill_climber, run_random_search
from ge_init.config import ConfigError, load_experiment_jobs
from ge_init.evolution import run_grammatical_evolution
from ge_init.grammar import load_grammar_file
from ge_init.problems import create_problem

ALGORITHMS_BY_NAME = {
    "grammatical_evolution": run_grammatical_evolution,
    "random_search": run_random_search,
    "hill_climber": run_hill_climber,
}


@lru_cache(maxsize=None)
def problem_and_grammar(problem_name, problem_settings):
    problem = create_problem(problem_name, **dict(problem_settings))
    return problem, load_grammar_file(problem.grammar_path)


def save_json_atomically(data, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(data))
    temporary_path.replace(output_path)


def run_one_job(job_and_path):
    job, output_path = job_and_path
    problem_settings = tuple(sorted(job.settings.problem_settings.items()))
    problem, grammar = problem_and_grammar(job.problem_name, problem_settings)
    algorithm = ALGORITHMS_BY_NAME[job.algorithm_name]
    result = algorithm(problem, grammar, job.settings, job.seed)
    result["experiment"] = job.experiment_name
    result["algorithm_label"] = job.algorithm_label
    result["variant"] = job.variant_label
    save_json_atomically(result, output_path)
    return (f"{job.problem_name:15s} {job.algorithm_label:13s} {job.variant_label:18s} "
            f"seed {job.seed}: best {result['best_training_fitness']}")


def main():
    parser = argparse.ArgumentParser(description="Run every job in an experiment config, skipping finished runs.")
    parser.add_argument("config", type=Path, nargs="+")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--check", action="store_true", help="validate the configs and exit without running")
    args = parser.parse_args()

    jobs_by_config = {}
    errors = []
    for config_path in args.config:
        try:
            jobs_by_config[config_path] = load_experiment_jobs(config_path)
        except ConfigError as error:
            errors.append(str(error))
    if errors:
        parser.exit(2, "\n".join(errors) + "\n")
    if args.check:
        for config_path, jobs in jobs_by_config.items():
            print(f"{config_path}: valid, {len(jobs)} runs")
        return
    for config_path, jobs in jobs_by_config.items():
        run_config(config_path, jobs, args)


def run_config(config_path, jobs, args):
    unfinished = []
    for job in jobs:
        output_path = job.result_path(args.results)
        if not output_path.exists():
            unfinished.append((job, output_path))
    print(f"{len(jobs)} runs in {config_path}; {len(jobs) - len(unfinished)} already done; "
          f"running {len(unfinished)} on {args.workers} workers", flush=True)

    start_time = time.perf_counter()
    with multiprocessing.Pool(args.workers) as pool:
        for count, message in enumerate(pool.imap_unordered(run_one_job, unfinished), start=1):
            elapsed = time.perf_counter() - start_time
            print(f"[{count}/{len(unfinished)} {elapsed:6.0f}s] {message}", flush=True)


if __name__ == "__main__":
    main()
