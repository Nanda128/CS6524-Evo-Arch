# GE-Init

GE-Init is a Grammatical Evolution (GE) system, written from scratch, that studies **how the initial
population affects GE's search**. It compares four initialisers, RND, RVD, SI and PTC2, on four
benchmarks: Keijzer-6, Vladislavleva-4, the Santa Fe ant and the 11-multiplexer. Every configuration
gets 100 seeded runs under an equal evaluation budget, and the run count, parameters and per-grammar
initialiser calibration all follow Nicolau (2017), so the results can be compared with his. The study also includes random-search and
hill-climber baselines, generation-0 diagnostics, a parameter sensitivity study, and non-parametric
statistics (Kruskal–Wallis, Mann–Whitney U with Holm correction, Vargha–Delaney A12).

* Design documentation: [docs/design.md](docs/design.md) (architecture, operators, parameters, changes from Assignment 01)
* AI usage declaration: [design documentation appendix](docs/design.md#appendix-ai-usage-declaration)
* Test report: [docs/test_report.md](docs/test_report.md) (literature, results, analysis)
* Research journal: [docs/journal/main.tex](docs/journal/main.tex)
* Presentation: [docs/presentation/](docs/presentation/)

## Quick demo

```bash
python demo.py
```

This takes a few seconds. It maps the presentation's genome `[6, 4, 3, 7]` to `x+x` step by step,
compares generation 0 under RND, RVD, SI and PTC2 on Keijzer-6, and then runs a small GE run.

## Project structure

```
demo.py                       live demo (see above)
ge_init/                      the GE system (no EA frameworks used)
  grammar.py                  BNF parser; minimum depth and recursion of every production
  mapping.py                  genome -> program (mod rule, wrapping off) and the Individual record
  initialisation.py           derivation-tree builders, then the four initialisers: RND, RVD, SI, PTC2
  operators.py                tournament selection, effective one-point crossover, int-flip mutation, elitism
  evolution.py                the generational GE loop
  baselines.py                random search and hill climber, at the same budget
  evaluation.py               fitness cache, evaluation-budget counter, run record (JSON)
  config.py                   RunSettings (every parameter and its default); YAML -> seeded run jobs
  stats.py                    descriptive statistics and significance tests (SciPy, statsmodels)
  problems/                   one benchmark = fitness code + .bnf grammar (+ data) side by side
    symbolic_regression.py    Keijzer-6, Vladislavleva-4, protected maths   keijzer6.bnf, vladislavleva4.bnf
    santa_fe_ant.py           Santa Fe ant                                  santa_fe_ant.bnf, santa_fe_trail.txt
    multiplexer.py            11-multiplexer                                multiplexer11.bnf
experiments/
  configs/                    experiment configs (main ablation, baselines, sensitivity, smoke test)
  run.py                      runs a config in parallel; resumable
  analyse.py                  tables (reports/results_summary.md) and figures (reports/figures/)
tests/                        pytest correctness tests, one file per module
reports/                      generated tables and figures
results/                      raw JSON result per run (created by the runner, not committed)
docs/                         design document, test report, research journal, presentation
```

## How to read the code

Read the files in the order one run happens. Each step only depends on the ones before it.

1. `ge_init/grammar.py`: how a `.bnf` file becomes rules, and which rules are recursive or shallow.
2. `ge_init/mapping.py`: how a list of integers becomes a program (`codon % number_of_choices`).
3. `ge_init/initialisation.py`: the research question. How each method builds generation 0.
4. `ge_init/operators.py`: selection, crossover and mutation.
5. `ge_init/evolution.py`: the loop that puts it all together (about 80 lines).
6. `ge_init/evaluation.py`: how runs are kept fair (cache hits and invalid individuals still use budget).
7. `ge_init/problems/`: the four fitness functions and their grammars.
8. `ge_init/baselines.py`, then `experiments/run.py` and `experiments/analyse.py`.

Where to find the design decisions you are most likely to be asked about:

| Question | Answer | Where |
|---|---|---|
| Does a rule with one option use a codon? | No, codons are only read when there is a real choice | `mapping.py`, `map_genome_to_phenotype` |
| What happens when codons run out? | No wrapping: the individual is invalid and gets infinite fitness | `mapping.py`, `evaluation.py` |
| How do SI/PTC2 trees become genomes? | Each choice gets a random codon `c` with `c % n == choice`, then a random tail | `initialisation.py`, `random_codon_for_choice` |
| What if RVD cannot find distinct programs? | It stops rejecting once population × 100 candidates have been drawn for the whole population (100 per individual on average), keeps what it gets and records it | `initialisation.py`, `Initialiser.create_population` |
| Is caching unfair to methods with duplicates? | No, every cache hit still counts as an evaluation | `evaluation.py`, `FitnessEvaluator.evaluate` |
| Why "effective" crossover? | Cut points are only chosen in the used part of each genome | `operators.py` |
| How is the budget set? | population + generations x (population - elites), the same for every method | `config.py`, `RunSettings.evaluation_budget` |
| What do the baselines sample from? | The configured initialiser (duplicates allowed) | `baselines.py` |

## Requirements

* Python 3.10 or newer (developed and tested with **Python 3.12.3** on Linux)
* The packages in `requirements.txt` (numpy, scipy, matplotlib, PyYAML, pytest,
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

All 106 tests should pass in a few seconds. The tests include the presentation's worked mapping example,
round trips from SI/PTC2 trees to genomes, operator behaviour, budget accounting, reproducibility from
a seed, known programs for every fitness function, and hand-computed statistics.

## Running experiments

Quick end-to-end check (48 tiny runs, a few seconds):

```bash
python -m experiments.run experiments/configs/smoke_test.yaml --results results_smoke
python -m experiments.analyse --results results_smoke --output reports_smoke --treat-experiment-as smoke_test main_ablation
```

Full study, which reproduces every number in the test report:

```bash
python -m experiments.run experiments/configs/main_ablation.yaml   # 1,600 GE runs
python -m experiments.run experiments/configs/baselines.yaml       # 800 baseline runs
python -m experiments.run experiments/configs/sensitivity.yaml     # 600 GE runs
python -m experiments.analyse                                       # tables + figures
```

On a 16-core desktop the main ablation took about 9 minutes and the baselines about 9 minutes
(18 minutes for 2,400 runs); the sensitivity study (600 runs) was run separately. Use `--workers N` to
choose the number of processes (default: all cores). The runner writes each run to its own file as
soon as it finishes and skips runs that are already on disk, so you can stop it and restart it
without losing work.

### Reproducibility and seeds

Each config sets `first_seed` and `number_of_runs`. The main ablation and the baselines use **seeds 1000–1099** (100 runs);
the sensitivity study uses seeds 1000–1029 (30 runs). Every method uses the same seeds. A run's whole random stream comes from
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

An experiment is a YAML file in `experiments/configs/`:

```yaml
experiment_name: main_ablation
first_seed: 1000
number_of_runs: 100
problems: [keijzer6, vladislavleva4, santa_fe_ant, multiplexer11]
algorithms:
  - {label: GE-PTC2, algorithm: grammatical_evolution, initialiser: ptc2}
default_settings:            # any field of ge_init/config.py::RunSettings
  population_size: 500
  generations: 50
  crossover_probability: 0.5
problem_settings_overrides:  # merged on top of the defaults, per problem
  multiplexer11:
    population_size: 1000
    initialiser_settings:    # calibrated per grammar (docs/design.md)
      ptc2: {minimum_size: 2, maximum_size: 67, maximum_depth: 30, tail_ratio: 0.5}
  santa_fe_ant:  {problem_settings: {step_limit: 600}}
parameter_variants:          # optional: one-at-a-time sensitivity variants
  - {label: "pc=0.9", settings: {crossover_probability: 0.9}}
```

* `algorithm` is `grammatical_evolution`, `random_search` or `hill_climber`.
* `initialiser` is `rnd`, `rvd`, `si` or `ptc2`. For the baselines, it is the sampler used to create programs.
* Every parameter and its default value is defined in `RunSettings` in `ge_init/config.py`. Their rationale is in the "Parameter settings" section of `docs/design.md`.

**Required format.** Every config is checked before any run starts (format spec at the top of `ge_init/config.py`):

* `experiment_name`, `first_seed`, `number_of_runs`, `problems`, `algorithms` and `default_settings` are required
  (`default_settings: {}` if there is nothing to set); `problem_settings_overrides` and `parameter_variants` are optional.
  Any other top-level key is an error, so a typo such as `number_of_run` cannot silently fall back to a default.
* Each `algorithms` entry has exactly `label`, `algorithm` and `initialiser`. Labels and `experiment_name` use only
  letters, digits, `_`, `.` and `-`, since they become folder names.
* Settings are checked by name, type and range (e.g. probabilities in [0, 1], `population_size` >= 2); initialiser
  and problem settings are checked against their constructors, and the chosen initialiser must get every
  setting it needs.
* Duplicate keys, repeated problems, repeated algorithm labels and variant labels that map to the same results folder
  are rejected.

All problems are listed at once. To check configs without running anything:
`python -m experiments.run experiments/configs/*.yaml --check`.

**Adding a problem:** write `ge_init/problems/<name>.bnf`, subclass `ge_init.problems.base_problem.Problem`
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
