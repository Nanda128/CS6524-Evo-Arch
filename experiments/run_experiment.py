"""Run every job in an experiment config, in parallel, skipping runs already on disk.

Usage:
    python experiments/run_experiment.py configs/main_ablation.yaml [--workers 8] [--results results]

Each run is written to its own JSON file as soon as it finishes, so an interrupted
experiment can simply be started again and will carry on where it stopped.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import sys
import time
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ge_init.algorithms import ALGORITHMS_BY_NAME  # noqa: E402
from ge_init.experiment_config import RunJob, load_experiment_jobs  # noqa: E402
from ge_init.grammar import load_grammar_file  # noqa: E402
from ge_init.problems import create_problem  # noqa: E402


@lru_cache(maxsize=None)
def problem_and_grammar(problem_name: str, problem_settings_as_tuple: tuple):
    """Build each problem once per worker process (data sets are reused across runs)."""
    problem = create_problem(problem_name, **dict(problem_settings_as_tuple))
    return problem, load_grammar_file(problem.grammar_path)


def run_one_job(job_and_output_path: tuple[RunJob, Path]) -> str:
    job, output_path = job_and_output_path
    problem, grammar = problem_and_grammar(job.problem_name, tuple(sorted(job.settings.problem_settings.items())))
    result = ALGORITHMS_BY_NAME[job.algorithm_name](problem, grammar, job.settings, job.seed)
    result.update(experiment=job.experiment_name, algorithm_label=job.algorithm_label, variant=job.variant_label)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(result))
    temporary_path.replace(output_path)  # atomic: a half-written file is never left behind
    return f"{job.problem_name:15s} {job.algorithm_label:13s} {job.variant_label:18s} seed {job.seed}: best {result['best_training_fitness']}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", type=Path)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--results", type=Path, default=Path("results"))
    arguments = parser.parse_args()

    all_jobs = load_experiment_jobs(arguments.config)
    jobs_to_run = [(job, job.result_path(arguments.results)) for job in all_jobs
                   if not job.result_path(arguments.results).exists()]
    print(f"{len(all_jobs)} runs in {arguments.config}; {len(all_jobs) - len(jobs_to_run)} already done; "
          f"running {len(jobs_to_run)} on {arguments.workers} workers", flush=True)

    started_at = time.perf_counter()
    with multiprocessing.Pool(arguments.workers) as pool:
        for finished_count, message in enumerate(pool.imap_unordered(run_one_job, jobs_to_run), start=1):
            elapsed = time.perf_counter() - started_at
            print(f"[{finished_count}/{len(jobs_to_run)} {elapsed:6.0f}s] {message}", flush=True)


if __name__ == "__main__":
    main()
