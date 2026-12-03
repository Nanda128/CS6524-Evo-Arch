"""Turn an experiment YAML file into a list of independent run jobs.

Settings for one job are built in layers, each overriding the one before:
    default_settings -> problem_settings_overrides[problem] -> parameter_variant settings
Nested dictionaries (e.g. ``initialiser_settings``) are merged key by key.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from ge_init.settings import RunSettings


@dataclass(frozen=True)
class RunJob:
    experiment_name: str
    problem_name: str
    algorithm_label: str      # e.g. "GE-PTC2", used in tables and plots
    algorithm_name: str       # key in ALGORITHMS_BY_NAME
    variant_label: str        # "default" unless this is a sensitivity variant
    seed: int
    settings: RunSettings

    def result_path(self, results_directory: Path) -> Path:
        return (results_directory / self.experiment_name / self.problem_name / self.algorithm_label
                / slugify(self.variant_label) / f"seed_{self.seed}.json")


def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "_", text).strip("_") or "default"


def merge_settings(base: dict, overrides: dict) -> dict:
    merged = copy.deepcopy(base)
    for key, value in (overrides or {}).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_settings(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def load_experiment_jobs(config_path: str | Path) -> list[RunJob]:
    config = yaml.safe_load(Path(config_path).read_text())
    seeds = range(config["first_seed"], config["first_seed"] + config["number_of_runs"])
    variants = config.get("parameter_variants") or [{"label": "default"}]
    jobs = []
    for problem_name in config["problems"]:
        problem_settings = merge_settings(config.get("default_settings", {}),
                                          config.get("problem_settings_overrides", {}).get(problem_name, {}))
        for algorithm in config["algorithms"]:
            for variant in variants:
                values = merge_settings(problem_settings, variant.get("settings", {}))
                values["initialiser"] = algorithm["initialiser"]
                settings = RunSettings.from_dictionary(values)
                for seed in seeds:
                    jobs.append(RunJob(config["experiment_name"], problem_name, algorithm["label"],
                                       algorithm["algorithm"], variant["label"], seed, settings))
    return jobs
