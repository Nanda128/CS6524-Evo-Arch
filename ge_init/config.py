"""Run settings (every parameter and its default) and the expansion of a YAML config into seeded run jobs.

Every experiment config must use this format. load_experiment_jobs checks it before any run starts:

    experiment_name: <letters, digits, _ . ->                      required
    first_seed: <integer >= 0>                                       required
    number_of_runs: <integer >= 1>                                   required
    problems: [<problem name>, ...]                                  required; non-empty, no repeats
    algorithms:                                                      required; non-empty
      - {label: <letters, digits, _ . ->, algorithm: <algorithm name>, initialiser: <initialiser name>}
    default_settings: {<RunSettings field>: <value>, ...}           required; may be {}
    problem_settings_overrides:                                      optional; only problems listed above
      <problem name>: {<RunSettings field>: <value>, ...}
    parameter_variants:                                              optional; default is one "default" variant
      - {label: <text>, settings: {<RunSettings field>: <value>, ...}}

Any other key, a key written twice, a wrong type or an out-of-range value raises ConfigError, which
names the file and lists every problem found.
"""

import copy
import inspect
import math
import re
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from ge_init.initialisation import INITIALISERS_BY_NAME
from ge_init.problems import PROBLEM_CLASSES_BY_NAME

ALGORITHM_NAMES = ("grammatical_evolution", "random_search", "hill_climber")
REQUIRED_TOP_LEVEL_KEYS = ("experiment_name", "first_seed", "number_of_runs", "problems", "algorithms",
                           "default_settings")
OPTIONAL_TOP_LEVEL_KEYS = ("problem_settings_overrides", "parameter_variants")
ALGORITHM_ENTRY_KEYS = ("label", "algorithm", "initialiser")
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]+")
ARGUMENTS_SET_BY_CREATE_INITIALISER = ("codon_upper_bound", "maximum_tree_depth")


class SettingsError(ValueError):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


class ConfigError(ValueError):
    def __init__(self, source, problems):
        self.source = source
        self.problems = list(problems)
        listed = "\n".join(f"  - {problem}" for problem in self.problems)
        super().__init__(f"Invalid experiment config {source}:\n{listed}")


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value):
    return (is_integer(value) or isinstance(value, float)) and math.isfinite(value)


def is_safe_name(value):
    return isinstance(value, str) and SAFE_NAME.fullmatch(value) is not None


def type_name(value):
    return "null" if value is None else type(value).__name__


def elite_count_from_fraction(population_size, elitism_fraction):
    if elitism_fraction <= 0:
        return 0
    return max(1, round(population_size * elitism_fraction))


def constructor_arguments(cls, excluded=()):
    """(accepted names, required names, accepts **kwargs) of cls.__init__."""
    parameters = [parameter for name, parameter in inspect.signature(cls.__init__).parameters.items()
                  if name != "self" and name not in excluded]
    open_ended = any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in parameters)
    named = [parameter for parameter in parameters
             if parameter.kind not in (inspect.Parameter.VAR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)]
    accepted = {parameter.name for parameter in named}
    required = {parameter.name for parameter in named if parameter.default is inspect.Parameter.empty}
    return accepted, required, open_ended


def problems_with_keyword_settings(owner, cls, values, excluded=(), must_be_complete=False):
    if not isinstance(values, dict):
        return [f"{owner} must be a mapping, got {type_name(values)}"]
    accepted, required, open_ended = constructor_arguments(cls, excluded)
    problems = []
    unknown = sorted(set(values) - accepted, key=str)
    if unknown and not open_ended:
        problems.append(f"{owner} has unknown settings {unknown}; accepted: {sorted(accepted)}")
    missing = sorted(required - set(values))
    if must_be_complete and missing:
        problems.append(f"{owner} is missing required settings {missing}")
    return problems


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

    def __post_init__(self):
        problems = problems_with_settings(self)
        if problems:
            raise SettingsError(problems)

    @property
    def elite_count(self):
        return elite_count_from_fraction(self.population_size, self.elitism_fraction)

    @property
    def evaluation_budget(self):
        offspring_per_generation = self.population_size - self.elite_count
        return self.population_size + self.generations * offspring_per_generation

    def settings_for_chosen_initialiser(self):
        return dict(self.initialiser_settings.get(self.initialiser, {}))


# (field, test, requirement). Each test only sees values of the right type, so comparisons are safe.
SETTING_RULES = (
    ("population_size", lambda v: is_integer(v) and v >= 2, "an integer >= 2"),
    ("generations", lambda v: is_integer(v) and v >= 0, "an integer >= 0"),
    ("tournament_fraction", lambda v: is_number(v) and 0 <= v <= 1, "a number from 0 to 1"),
    ("crossover_probability", lambda v: is_number(v) and 0 <= v <= 1, "a number from 0 to 1"),
    ("mutation_rate", lambda v: v is None or (is_number(v) and 0 <= v <= 1), "null or a number from 0 to 1"),
    ("mutation_rate_multiplier", lambda v: is_number(v) and v >= 0, "a number >= 0"),
    ("elitism_fraction", lambda v: is_number(v) and 0 <= v < 1, "a number from 0 up to (not including) 1"),
    ("codon_upper_bound", lambda v: is_integer(v) and v >= 2, "an integer >= 2"),
    ("maximum_tree_depth", lambda v: v is None or (is_integer(v) and v >= 1), "null or an integer >= 1"),
    ("initialiser", lambda v: v in INITIALISERS_BY_NAME, f"one of {sorted(INITIALISERS_BY_NAME)}"),
    ("initialiser_settings", lambda v: isinstance(v, dict), "a mapping"),
    ("problem_settings", lambda v: isinstance(v, dict), "a mapping"),
    ("hill_climber_restart_after_stagnant_evaluations", lambda v: is_integer(v) and v >= 1, "an integer >= 1"),
)


def problems_with_settings(settings):
    problems = []
    for name, test, requirement in SETTING_RULES:
        value = getattr(settings, name)
        try:
            passed = test(value)
        except TypeError:  # e.g. an unhashable value tested for membership
            passed = False
        if not passed:
            problems.append(f"{name} must be {requirement}, got {value!r}")
    if not problems and settings.elite_count >= settings.population_size:
        problems.append(f"elitism_fraction {settings.elitism_fraction} keeps all {settings.population_size} "
                        "individuals as elites, leaving no room for offspring")
    if isinstance(settings.initialiser_settings, dict):
        for initialiser_name, method_settings in settings.initialiser_settings.items():
            if initialiser_name not in INITIALISERS_BY_NAME:
                problems.append(f"initialiser_settings has unknown initialiser {initialiser_name!r}; "
                                f"choose from {sorted(INITIALISERS_BY_NAME)}")
                continue
            problems.extend(problems_with_keyword_settings(
                f"initialiser_settings.{initialiser_name}", INITIALISERS_BY_NAME[initialiser_name],
                method_settings, excluded=ARGUMENTS_SET_BY_CREATE_INITIALISER))
    return problems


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
        return (Path(results_directory) / self.experiment_name / self.problem_name
                / self.algorithm_label / variant_folder_name(self.variant_label) / f"seed_{self.seed}.json")


def variant_folder_name(variant_label):
    return re.sub(r"[^A-Za-z0-9.]+", "_", variant_label).strip("_") or "default"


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
        raise ConfigError(config_path, [f"unknown run settings {sorted(unknown_names, key=str)}; "
                                        f"allowed: {sorted(allowed_names)}"])
    try:
        return RunSettings(**values)
    except SettingsError as error:
        raise ConfigError(config_path, error.problems) from error


class StrictSafeLoader(yaml.SafeLoader):
    """yaml.SafeLoader, except that a key written twice in one mapping is an error, not 'last one wins'."""


def construct_mapping_without_duplicate_keys(loader, node, deep=False):
    loader.flatten_mapping(node)
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            is_repeat = key in seen
        except TypeError:  # unhashable key: construct_mapping reports it
            continue
        if is_repeat:
            raise yaml.constructor.ConstructorError("while constructing a mapping", node.start_mark,
                                                    f"found duplicate key {key!r}", key_node.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


StrictSafeLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
                                 construct_mapping_without_duplicate_keys)


def read_config_file(config_path):
    path = Path(config_path)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ConfigError(path, ["file is not UTF-8 text"]) from error
    except OSError as error:
        raise ConfigError(path, [f"cannot read file ({error.strerror or error})"]) from error
    try:
        config = yaml.load(text, Loader=StrictSafeLoader)
    except yaml.YAMLError as error:
        raise ConfigError(path, [f"not valid YAML: {error}"]) from error
    if config is None:
        raise ConfigError(path, ["file is empty"])
    if not isinstance(config, dict):
        raise ConfigError(path, [f"top level must be a mapping of keys, got {type_name(config)}"])
    return config


def problems_with_entry_list(name, entries):
    if not isinstance(entries, list) or not entries:
        return [f"{name} must be a non-empty list, got {entries!r}"]
    return [f"{name}[{index}] must be a mapping, got {type_name(entry)}"
            for index, entry in enumerate(entries) if not isinstance(entry, dict)]


def problems_with_problem_list(problem_names):
    if not isinstance(problem_names, list) or not problem_names:
        return [f"problems must be a non-empty list of problem names, got {problem_names!r}"]
    problems = []
    for index, name in enumerate(problem_names):
        if not isinstance(name, str) or name not in PROBLEM_CLASSES_BY_NAME:
            problems.append(f"problems[{index}] is {name!r}; choose from {sorted(PROBLEM_CLASSES_BY_NAME)}")
        elif problem_names.index(name) != index:
            problems.append(f"problems lists {name!r} more than once")
    return problems


def problems_with_algorithms(algorithms):
    problems = problems_with_entry_list("algorithms", algorithms)
    if problems:
        return problems
    labels = set()
    for index, entry in enumerate(algorithms):
        where = f"algorithms[{index}]"
        if set(entry) != set(ALGORITHM_ENTRY_KEYS):
            problems.append(
                f"{where} must have exactly the keys {list(ALGORITHM_ENTRY_KEYS)}, got {sorted(entry, key=str)}")
        label = entry.get("label")
        if not is_safe_name(label):
            problems.append(f"{where}.label must be letters, digits, '_', '.' or '-', got {label!r}")
        elif label in labels:
            problems.append(f"{where}.label {label!r} is used twice; results would overwrite each other")
        labels.add(label if is_safe_name(label) else None)
        if "algorithm" in entry and entry["algorithm"] not in ALGORITHM_NAMES:
            problems.append(f"{where}.algorithm is {entry['algorithm']!r}; choose from {list(ALGORITHM_NAMES)}")
        if "initialiser" in entry and entry["initialiser"] not in INITIALISERS_BY_NAME:
            problems.append(f"{where}.initialiser is {entry['initialiser']!r}; "
                            f"choose from {sorted(INITIALISERS_BY_NAME)}")
    return problems


def problems_with_overrides(overrides, problem_names):
    if not isinstance(overrides, dict):
        return [f"problem_settings_overrides must be a mapping of problem name to settings, got {type_name(overrides)}"]
    listed = set(problem_names) if isinstance(problem_names, list) else set(PROBLEM_CLASSES_BY_NAME)
    problems = []
    for name, settings in overrides.items():
        if name not in listed:
            problems.append(f"problem_settings_overrides has {name!r}, which is not in problems")
        if not isinstance(settings, dict):
            problems.append(f"problem_settings_overrides.{name} must be a mapping, got {type_name(settings)}")
    return problems


def problems_with_variants(variants):
    problems = problems_with_entry_list("parameter_variants", variants)
    if problems:
        return problems
    folders = {}
    for index, variant in enumerate(variants):
        where = f"parameter_variants[{index}]"
        unknown = sorted(set(variant) - {"label", "settings"}, key=str)
        if unknown:
            problems.append(f"{where} has unknown keys {unknown}; allowed: ['label', 'settings']")
        label = variant.get("label")
        if not isinstance(label, str) or not label.strip():
            problems.append(f"{where}.label must be non-empty text, got {label!r}")
        else:
            folder = variant_folder_name(label)
            if folder in folders:
                problems.append(f"{where}.label {label!r} saves to the same folder {folder!r} as "
                                f"{folders[folder]!r}; results would overwrite each other")
            folders.setdefault(folder, label)
        if not isinstance(variant.get("settings", {}), dict):
            problems.append(f"{where}.settings must be a mapping, got {type_name(variant['settings'])}")
    return problems


def problems_with_config_structure(config):
    problems = []
    missing = [key for key in REQUIRED_TOP_LEVEL_KEYS if key not in config]
    if missing:
        problems.append(f"missing required keys {missing}")
    unknown = sorted(set(config) - set(REQUIRED_TOP_LEVEL_KEYS) - set(OPTIONAL_TOP_LEVEL_KEYS), key=str)
    if unknown:
        problems.append(f"unknown top-level keys {unknown}; "
                        f"allowed: {list(REQUIRED_TOP_LEVEL_KEYS + OPTIONAL_TOP_LEVEL_KEYS)}")
    if "experiment_name" in config and not is_safe_name(config["experiment_name"]):
        problems.append(f"experiment_name must be letters, digits, '_', '.' or '-', got {config['experiment_name']!r}")
    for key, minimum in (("first_seed", 0), ("number_of_runs", 1)):
        if key in config and not (is_integer(config[key]) and config[key] >= minimum):
            problems.append(f"{key} must be an integer >= {minimum}, got {config[key]!r}")
    if "problems" in config:
        problems.extend(problems_with_problem_list(config["problems"]))
    if "algorithms" in config:
        problems.extend(problems_with_algorithms(config["algorithms"]))
    if "default_settings" in config and not isinstance(config["default_settings"], dict):
        problems.append(f"default_settings must be a mapping (use {{}} for none), "
                        f"got {type_name(config['default_settings'])}")
    if "problem_settings_overrides" in config:
        problems.extend(problems_with_overrides(config["problem_settings_overrides"], config.get("problems")))
    if "parameter_variants" in config:
        problems.extend(problems_with_variants(config["parameter_variants"]))
    return problems


def problems_with_job_settings(settings, problem_name):
    problems = problems_with_keyword_settings(f"problem_settings for {problem_name}",
                                              PROBLEM_CLASSES_BY_NAME[problem_name], settings.problem_settings)
    problems.extend(problems_with_keyword_settings(
        f"initialiser_settings.{settings.initialiser}", INITIALISERS_BY_NAME[settings.initialiser],
        settings.initialiser_settings.get(settings.initialiser, {}),
        excluded=ARGUMENTS_SET_BY_CREATE_INITIALISER, must_be_complete=True))
    return problems


def describe_problem_locations(problems_by_message):
    described = []
    for message, places in problems_by_message.items():
        where = places[0] if len(places) == 1 else f"{places[0]} and {len(places) - 1} other combinations"
        described.append(f"{message} (in {where})")
    return described


def load_experiment_jobs(config_path):
    config = read_config_file(config_path)
    structure_problems = problems_with_config_structure(config)
    if structure_problems:
        raise ConfigError(config_path, structure_problems)

    first_seed = config["first_seed"]
    seeds = range(first_seed, first_seed + config["number_of_runs"])
    variants = config.get("parameter_variants") or [{"label": "default"}]
    defaults = config["default_settings"]
    overrides_by_problem = config.get("problem_settings_overrides") or {}

    jobs = []
    problems_by_message = {}
    for problem_name in config["problems"]:
        problem_values = merge_settings(defaults, overrides_by_problem.get(problem_name, {}))
        for algorithm in config["algorithms"]:
            for variant in variants:
                place = f"problem {problem_name}, algorithm {algorithm['label']}, variant {variant['label']!r}"
                values = merge_settings(problem_values, variant.get("settings", {}))
                values["initialiser"] = algorithm["initialiser"]
                try:
                    settings = make_settings(values, config_path)
                    found = problems_with_job_settings(settings, problem_name)
                except ConfigError as error:
                    found = error.problems
                for message in found:
                    problems_by_message.setdefault(message, []).append(place)
                if found:
                    continue
                for seed in seeds:
                    jobs.append(RunJob(config["experiment_name"], problem_name, algorithm["label"],
                                       algorithm["algorithm"], variant["label"], seed, settings))
    if problems_by_message:
        raise ConfigError(config_path, describe_problem_locations(problems_by_message))
    return jobs
