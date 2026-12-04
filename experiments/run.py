"""Run every job in an experiment config in parallel, skipping runs whose result file already exists.

Usage: python -m experiments.run experiments/configs/smoke_test.yaml --results results_smoke
"""

import argparse
import json
import multiprocessing
import os
import time
from functools import lru_cache
from pathlib import Path

from ge_init.baselines import run_hill_climber, run_random_search
from ge_init.config import load_experiment_jobs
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
    parser.add_argument("config", type=Path)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()

    jobs = load_experiment_jobs(args.config)
    unfinished = []
    for job in jobs:
        output_path = job.result_path(args.results)
        if not output_path.exists():
            unfinished.append((job, output_path))
    print(f"{len(jobs)} runs in {args.config}; {len(jobs) - len(unfinished)} already done; "
          f"running {len(unfinished)} on {args.workers} workers", flush=True)

    start_time = time.perf_counter()
    with multiprocessing.Pool(args.workers) as pool:
        for count, message in enumerate(pool.imap_unordered(run_one_job, unfinished), start=1):
            elapsed = time.perf_counter() - start_time
            print(f"[{count}/{len(unfinished)} {elapsed:6.0f}s] {message}", flush=True)


if __name__ == "__main__":
    main()
