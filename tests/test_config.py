import textwrap

import pytest

from experiments.run import ALGORITHMS_BY_NAME
from ge_init.config import ALGORITHM_NAMES, ConfigError, RunSettings, SettingsError, load_experiment_jobs

VALID_CONFIG = """\
experiment_name: tiny
first_seed: 1
number_of_runs: 2
problems: [keijzer6, santa_fe_ant]
algorithms:
  - {label: GE-RVD, algorithm: grammatical_evolution, initialiser: rvd}
default_settings:
  population_size: 20
  initialiser_settings:
    rvd: {genome_length: 30}
problem_settings_overrides:
  santa_fe_ant:
    problem_settings: {step_limit: 600}
parameter_variants:
  - {label: default}
  - {label: "pc=0.9", settings: {crossover_probability: 0.9}}
"""


def write_config(tmp_path, text):
    path = tmp_path / "config.yaml"
    path.write_text(textwrap.dedent(text))
    return path


def config_problems(tmp_path, text):
    with pytest.raises(ConfigError) as caught:
        load_experiment_jobs(write_config(tmp_path, text))
    return "\n".join(caught.value.problems)


def test_valid_config_expands_to_every_problem_algorithm_variant_and_seed(tmp_path):
    jobs = load_experiment_jobs(write_config(tmp_path, VALID_CONFIG))
    assert len(jobs) == 2 * 1 * 2 * 2


@pytest.mark.parametrize("config_name", ["baselines", "main_ablation", "sensitivity", "smoke_test"])
def test_shipped_configs_follow_the_format(config_name):
    assert load_experiment_jobs(f"experiments/configs/{config_name}.yaml")


def test_config_algorithm_names_match_the_runner():
    assert set(ALGORITHM_NAMES) == set(ALGORITHMS_BY_NAME)


@pytest.mark.parametrize("text, expected", [
    ("", "file is empty"),
    ("- just\n- a list\n", "top level must be a mapping"),
    ("experiment_name: [unclosed\n", "not valid YAML"),
    ("experiment_name: a\nexperiment_name: b\n", "duplicate key 'experiment_name'"),
])
def test_unreadable_files_are_rejected(tmp_path, text, expected):
    assert expected in config_problems(tmp_path, text)


def test_missing_file_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="cannot read file"):
        load_experiment_jobs(tmp_path / "missing.yaml")


@pytest.mark.parametrize("old, new, expected", [
    ("number_of_runs: 2", "number_of_run: 2", "missing required keys ['number_of_runs']"),
    ("number_of_runs: 2", "number_of_runs: 2\nnotes: hi", "unknown top-level keys ['notes']"),
    ("number_of_runs: 2", "number_of_runs: 0", "number_of_runs must be an integer >= 1"),
    ("first_seed: 1", "first_seed: '1'", "first_seed must be an integer >= 0"),
    ("experiment_name: tiny", "experiment_name: ../tiny", "experiment_name must be"),
    ("[keijzer6, santa_fe_ant]", "[keijzer6, keijzer7]", "problems[1] is 'keijzer7'"),
    ("[keijzer6, santa_fe_ant]", "[keijzer6, keijzer6, santa_fe_ant]", "lists 'keijzer6' more than once"),
    ("algorithm: grammatical_evolution", "algorithm: ge", "algorithms[0].algorithm is 'ge'"),
    ("initialiser: rvd}", "initialiser: rvdd}", "algorithms[0].initialiser is 'rvdd'"),
    ("initialiser: rvd}", "initialiser: rvd, seed: 3}", "must have exactly the keys"),
    ("  - {label: GE-RVD, algorithm: grammatical_evolution, initialiser: rvd}",
     "  - {label: GE-RVD, algorithm: grammatical_evolution, initialiser: rvd}\n"
     "  - {label: GE-RVD, algorithm: random_search, initialiser: rvd}", "is used twice"),
    ("  santa_fe_ant:\n", "  multiplexer11:\n", "'multiplexer11', which is not in problems"),
    ("- {label: default}", '- {label: "pc 0.9"}', "same folder 'pc_0.9'"),
])
def test_structural_mistakes_are_rejected(tmp_path, old, new, expected):
    assert old in VALID_CONFIG
    assert expected in config_problems(tmp_path, VALID_CONFIG.replace(old, new, 1))


@pytest.mark.parametrize("old, new, expected", [
    ("population_size: 20", "populaton_size: 20", "unknown run settings ['populaton_size']"),
    ("population_size: 20", "population_size: 1", "population_size must be an integer >= 2"),
    ("population_size: 20", "population_size: twenty", "population_size must be an integer >= 2"),
    ("crossover_probability: 0.9", "crossover_probability: 9", "crossover_probability must be a number from 0 to 1"),
    ("crossover_probability: 0.9", "crossover_probability: yes", "crossover_probability must be a number"),
    ("rvd: {genome_length: 30}", "rvd: {genome_lenght: 30}", "unknown settings ['genome_lenght']"),
    ("rvd: {genome_length: 30}", "rvd: {}", "missing required settings ['genome_length']"),
    ("rvd: {genome_length: 30}", "rvd: {genome_length: 30}\n    pct2: {}", "unknown initialiser 'pct2'"),
    ("step_limit: 600", "steps: 600", "problem_settings for santa_fe_ant has unknown settings ['steps']"),
])
def test_bad_settings_are_rejected_before_any_run(tmp_path, old, new, expected):
    assert old in VALID_CONFIG
    assert expected in config_problems(tmp_path, VALID_CONFIG.replace(old, new, 1))


def test_every_problem_is_reported_at_once(tmp_path):
    text = VALID_CONFIG.replace("number_of_runs: 2", "number_of_runs: -1").replace("rvd}", "xyz}")
    problems = config_problems(tmp_path, text)
    assert "number_of_runs" in problems and "algorithms[0].initialiser is 'xyz'" in problems


def test_run_settings_reject_out_of_range_values_directly():
    with pytest.raises(SettingsError, match="elitism_fraction"):
        RunSettings(elitism_fraction=1.5)
    with pytest.raises(SettingsError, match="leaving no room for offspring"):
        RunSettings(population_size=2, elitism_fraction=0.9)
