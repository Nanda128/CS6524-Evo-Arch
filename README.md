# GE-Init

GE-Init is a Grammatical Evolution (GE) system, written from scratch, that studies **how the initial
population affects GE's search**. It compares four initialisers, RND, RVD, SI and PTC2, on four
benchmarks: Keijzer-6, Vladislavleva-4, the Santa Fe ant and the 11-multiplexer. Every configuration
gets 30 seeded runs under an equal evaluation budget. The study also includes random-search and
hill-climber baselines, generation-0 diagnostics, a parameter sensitivity study, and non-parametric
statistics (Kruskal–Wallis, Mann–Whitney U with Holm correction, Vargha–Delaney A12).

* Design documentation: [docs/design.md](docs/design.md) (architecture, operators, parameters, changes from Assignment 01)
* Test report: [docs/test_report.md](docs/test_report.md) (literature, results, analysis)
* Research journal: [journal/main.tex](journal/main.tex)

## Project structure

```
ge_init/                    the GE system (no EA frameworks used)
  grammar.py                BNF parser; minimum depths and recursion per production
  mapper.py                 genotype-to-phenotype mapping (mod rule, wrapping off)
  individual.py             the Individual record
  derivation_tree.py        full/grow and PTC2 tree builders; tree -> genome encoding
  initialisers.py           RND, RVD, SI, PTC2
  operators.py              tournament selection, effective one-point crossover,
                            int-flip mutation, elitism
  evaluation.py             fitness cache + evaluation budget counter
  run_record.py             population statistics and the JSON record of each run
  engine.py                 the generational GE loop (+ ALGORITHMS_BY_NAME)
  baselines.py              random search, hill climber
  problems/                 Keijzer-6, Vladislavleva-4, Santa Fe ant, 11-multiplexer
  config.py                 RunSettings (all parameters + defaults); YAML -> seeded run jobs
  stats.py                  descriptive statistics and significance tests (SciPy, statsmodels)
grammars/                   one BNF grammar per problem
data/santa_fe_trail.txt     the Santa Fe trail (89 food pellets, 32 x 32)
configs/                    experiment configs (main ablation, baselines, sensitivity, smoke test)
experiments/
  run_experiment.py         runs a config in parallel; resumable
  analyse_results.py        tables (reports/results_summary.md) and figures (reports/figures/)
tests/                      pytest correctness tests
results/                    raw JSON result per run (created by the runner)
reports/                    generated tables and figures
docs/                       design documentation and test report
journal/                    research and design journal (separate assessment)
```

## Requirements

* Python 3.10 or newer (developed and tested with **Python 3.12.3** on Linux)
* The packages in `requirements.txt` (numpy 2.5.5, scipy 1.18.1, matplotlib 3.11.2, PyYAML 6.0.4, pytest 9.2.0,
  pandas, statsmodels and tabulate). None of them is an EA framework.

## Installation

```bash
git clone <repository-url> && cd CS6524-Evo-Arch
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the tests

```bash
pytest
```

All 84 tests should pass in a few seconds. The tests include the presentation's worked mapping example,
round trips from SI/PTC2 trees to genomes, operator behaviour, budget accounting, reproducibility from
a seed, known programs for every fitness function, and hand-computed statistics.

## Running experiments

Quick end-to-end check (48 tiny runs, a few seconds):

```bash
python experiments/run_experiment.py configs/smoke_test.yaml --results results_smoke
python experiments/analyse_results.py --results results_smoke --output reports_smoke \
       --treat-experiment-as smoke_test main_ablation
```

Full study, which reproduces every number in the test report:

```bash
python experiments/run_experiment.py configs/main_ablation.yaml   # 480 GE runs
python experiments/run_experiment.py configs/baselines.yaml       # 240 baseline runs
python experiments/run_experiment.py configs/sensitivity.yaml     # 600 GE runs
python experiments/analyse_results.py                              # tables + figures
```

On an 8-core machine the three experiments take roughly an hour in total. Use `--workers N` to
choose the number of processes (default: all cores). The runner writes each run to its own file as
soon as it finishes and skips runs that are already on disk, so you can stop it and restart it
without losing work.

### Reproducibility and seeds

Each config sets `first_seed` and `number_of_runs`. All reported experiments use **seeds 1000–1029**,
and every method uses the same seeds. A run's whole random stream comes from
`numpy.random.default_rng(seed)`, so the same config and seed give the same run on the same library
versions. The Vladislavleva-4 data set is drawn from its own fixed seed (`20091333`), so it is
identical for every run. Each result file also stores the full settings it was run with.

Same seed, same machine and same library versions give bit-identical runs. Across platforms or NumPy
builds the regression RMSE can differ in the last floating-point digit; because selection compares
these values, a tiny difference can occasionally change which individual wins a tie and the run then
diverges. We checked this by re-running stored seeds on Linux with Python 3.10 / NumPy 2.2: the Santa Fe
ant and multiplexer runs matched exactly, while some regression runs matched only to ~1e-15 at first and
then followed a different path. The distributions (and so the statistics) are what we claim are
reproducible; the raw JSON in `results/` is the exact record of the runs we report.

## Configuration

An experiment is a YAML file in `configs/`:

```yaml
experiment_name: main_ablation
first_seed: 1000
number_of_runs: 30
problems: [keijzer6, vladislavleva4, santa_fe_ant, multiplexer11]
algorithms:
  - {label: GE-PTC2, algorithm: grammatical_evolution, initialiser: ptc2}
default_settings:            # any field of ge_init/config.py::RunSettings
  population_size: 500
  generations: 50
  crossover_probability: 0.5
  initialiser_settings:
    ptc2: {minimum_size: 1, maximum_size: 60, maximum_depth: 8, tail_ratio: 0.5}
problem_settings_overrides:  # merged on top of the defaults, per problem
  multiplexer11: {population_size: 1000}
  santa_fe_ant:  {problem_settings: {step_limit: 400}}
parameter_variants:          # optional: one-at-a-time sensitivity variants
  - {label: "pc=0.9", settings: {crossover_probability: 0.9}}
```

* `algorithm` is `grammatical_evolution`, `random_search` or `hill_climber`.
* `initialiser` is `rnd`, `rvd`, `si` or `ptc2`. For the baselines, it is the sampler used to create programs.
* Every parameter and its default value is defined in `RunSettings` in `ge_init/config.py`. Their rationale is in the "Parameter settings" section of `docs/design.md`.

**Adding a problem:** write `grammars/<name>.bnf`, subclass `ge_init.problems.base_problem.Problem`
with a `training_fitness(phenotype) -> float` method (lower is better), and register the class in
`ge_init/problems/__init__.py`.

## Interpreting the output

**Raw results**: `results/<experiment>/<problem>/<method>/<variant>/seed_<n>.json`, one per run:

| Field | Meaning |
|---|---|
| `best_training_fitness` | Best fitness found (lower is better; `null` means no valid program was found) |
| `best_test_fitness` | Test RMSE of that program (regression problems only) |
| `best_phenotype` | The best program, as text |
| `success` | Whether the best fitness reached the problem's success threshold |
| `evaluations_to_target` | Evaluations used when the threshold was first reached (`null` if it never was) |
| `best_so_far_trace` | `[evaluations, best fitness]` at every improvement (used for convergence curves) |
| `generation_zero_diagnostics` | Invalid fraction, unique programs, tree size and depth, resampling counts at generation 0 |
| `generation_history` | The same population statistics for every generation |
| `evaluations_used`, `cache_hits` | Budget accounting (cache hits count as evaluations) |

Fitness units: RMSE for Keijzer-6 and Vladislavleva-4, food pellets left (out of 89) for the Santa Fe
ant, and cases wrong (out of 2,048) for the multiplexer. 0 is perfect on every problem.

**Reports**: `reports/results_summary.md` contains every table: descriptive statistics, initialiser
tests against GE-RND, GE against the baselines, generation-0 diagnostics and sensitivity.
`reports/figures/` contains:

* `convergence.png`: median best-so-far fitness against evaluations, with an interquartile band
* `final_fitness_boxplots.png`: the distribution of final results per method
* `diversity_over_generations.png`: the fraction of unique programs in the population per generation
* `sensitivity.png`: the median and IQR for each one-at-a-time parameter variant

In the significance tables, **Holm p < 0.05** means the difference is significant after correcting for
multiple comparisons. **A12** is the probability that a run of the first method beats a run of the
second: 0.5 means no difference, and values above 0.5 favour the first method. Labels follow Vargha
and Delaney: negligible, small, medium or large.

## Authors

Daniel Moody and Nandakishore Vinayakrishnan, CS6524.
