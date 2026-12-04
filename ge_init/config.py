"""Run settings (every parameter and its default) and the expansion of a YAML config into seeded run jobs."""

import copy
import re
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml


def elite_count_from_fraction(population_size, elitism_fraction):
    if elitism_fraction <= 0:
        return 0
    return max(1, round(population_size * elitism_fraction))


@dataclass
class RunSettings:
    population_size: int = 500
    generations: int = 50
    tournament_fraction: float = 0.01
    crossover_probability: float = 0.5
    mutation_rate: float | None = None
    mutation_rate_multiplier: float = 1.0
    elitism_fraction: float = 0.01
    codon_upper_bound: int = 65_536
    maximum_tree_depth: int | None = 30
    initialiser: str = "rvd"
    initialiser_settings: dict = field(default_factory=dict)
    problem_settings: dict = field(default_factory=dict)
    hill_climber_restart_after_stagnant_evaluations: int = 2_000

    @property
    def elite_count(self):
        return elite_count_from_fraction(self.population_size, self.elitism_fraction)

    @property
    def evaluation_budget(self):
        offspring_per_generation = self.population_size - self.elite_count
        return self.population_size + self.generations * offspring_per_generation

    def settings_for_chosen_initialiser(self):
        return dict(self.initialiser_settings.get(self.initialiser, {}))


@dataclass(frozen=True)
class RunJob:
    experiment_name: str
    problem_name: str
    algorithm_label: str
    algorithm_name: str
    variant_label: str
    seed: int
    settings: RunSettings

    def result_path(self, results_directory):
        variant_folder = re.sub(r"[^A-Za-z0-9.]+", "_", self.variant_label).strip("_") or "default"
        return (Path(results_directory) / self.experiment_name / self.problem_name
                / self.algorithm_label / variant_folder / f"seed_{self.seed}.json")


def merge_settings(base, overrides):
    merged = copy.deepcopy(base)
    for key, value in (overrides or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_settings(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def make_settings(values, config_path):
    allowed_names = {setting.name for setting in fields(RunSettings)}
    unknown_names = set(values) - allowed_names
    if unknown_names:
        raise ValueError(f"Unknown run settings in {config_path}: {sorted(unknown_names)}")
    return RunSettings(**values)


def load_experiment_jobs(config_path):
    config = yaml.safe_load(Path(config_path).read_text())
    first_seed = config["first_seed"]
    seeds = range(first_seed, first_seed + config["number_of_runs"])
    variants = config.get("parameter_variants") or [{"label": "default"}]
    defaults = config.get("default_settings", {})
    overrides_by_problem = config.get("problem_settings_overrides", {})

    jobs = []
    for problem_name in config["problems"]:
        problem_values = merge_settings(defaults, overrides_by_problem.get(problem_name, {}))
        for algorithm in config["algorithms"]:
            for variant in variants:
                values = merge_settings(problem_values, variant.get("settings", {}))
                values["initialiser"] = algorithm["initialiser"]
                settings = make_settings(values, config_path)
                for seed in seeds:
                    jobs.append(RunJob(config["experiment_name"], problem_name, algorithm["label"],
                                       algorithm["algorithm"], variant["label"], seed, settings))
    return jobs
