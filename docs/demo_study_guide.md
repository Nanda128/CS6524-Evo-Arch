# GE-Init demo study guide

A study guide for the demo, kept separate from the submitted docs. Every `file:line` points to the code you would show.
Before the demo, check that it still works: `python demo.py` (about 10 s) and `pytest` (106 passed, about 8 s).

---

## 1. The 30-second pitch

> We built a Grammatical Evolution system from scratch in Python to answer one question: **does the way you build the
> first population change how well GE searches?** We compare four initialisers (RND, RVD, SI, PTC2) on four
> benchmarks (two regression problems, the Santa Fe ant and the 11-multiplexer), with 100 seeded runs each, the same
> budget for every method and Nicolau's (2017) settings so we can compare with his results. **Main finding:** once the
> initialisers are calibrated to produce programs of the same size, the starting population matters much less than
> expected. SI and PTC2 clearly beat random initialisation only on the multiplexer. Everywhere else the head start
> fades by generation 50.

---

## 2. GE in plain English (the concepts you must be able to say)

| Term | Meaning | One-liner to say |
|---|---|---|
| **Genome / genotype** | A list of integers ("codons"), e.g. `[6, 4, 3, 7]` | "The thing evolution actually changes." |
| **Grammar (BNF)** | Rules like `<e> ::= <e><op><e> \| x \| 1` | "Defines what a legal program looks like." |
| **Mapping** | Turns the genome into a program: for the left-most `<nonterminal>`, choose rule `codon % number_of_choices` | "Integers in, program out." |
| **Phenotype** | The resulting program text, e.g. `x+x` | "What we actually score." |
| **Invalid individual** | Codons ran out before the program was finished (no wrapping) | "Gets infinite fitness, so it always loses." |
| **Fitness** | Error score, **lower is better, 0 is perfect** | — |
| **Derivation tree** | The tree of grammar choices made while mapping | "SI and PTC2 build this tree first, then turn it into a genome." |
| **Initialiser** | How generation 0 is built | "**This is our research variable.**" |

### The four initialisers (the heart of the project)

| Name | What it does | Code |
|---|---|---|
| **RND**: random | Random integer genomes of a fixed length. Many come out invalid or duplicated. | `ge_init/initialisation.py:197` |
| **RVD**: random, valid, distinct | Same as RND, but invalid or duplicate programs are thrown away and redrawn | `ge_init/initialisation.py:209` |
| **SI**: sensible initialisation | Koza's "ramped half-and-half": builds trees over a range of depths, alternating *full* (always recursive, bushy) and *grow* (random, can stop early) | `ge_init/initialisation.py:216`, tree builder at `:79` |
| **PTC2**: probabilistic tree creation 2 | Picks a random target size, then grows the tree, choosing a recursive rule only while it still fits in that size | `ge_init/initialisation.py:234`, tree builder at `:102` |

**Key trick for SI/PTC2** (`ge_init/initialisation.py:39`, `random_codon_for_choice`): once a tree is built, each grammar
choice `k` out of `n` options is encoded as a random codon `c` where `c % n == k`. Mapping that genome gives back
exactly the same tree. A test checks this round trip. A random "tail" of 50% extra codons is then appended
(`:191`) so crossover has spare material to work with.

---

## 3. One run, end to end: the order to walk through the code

The README's reading order is the right one for presenting. For each file: what to point at and what to say.

### 3.1 `ge_init/grammar.py`: reading the `.bnf` file
* `parse_grammar_text` (`:179`) splits lines on `::=` and `|` into `Production`s.
* `Grammar.__init__` (`:33`) precomputes three facts about every production:
  * `compute_minimum_depths` (`:97`): the shallowest tree that can finish it (SI uses this to stay within depth).
  * `compute_minimum_expansions` (`:113`): the fewest expansions to finish it (PTC2 uses this to stay within size).
  * `compute_recursive_productions` (`:128`): whether a production can lead back to itself (e.g. `<expr> ::= (<expr> <op> <expr>)`).
    It catches **indirect** recursion too, through `nonterminals_reachable_from`.
* `codon_range_within_depth` (`:65`): the fewest and most codons a tree within a given depth can use. **This is how
  the methods are calibrated** to the same size range (section 5).
* To say: "These are fixed-point iterations. Keep updating until nothing changes, which handles recursive grammars."

### 3.2 `ge_init/mapping.py`: genome to program (the core GE idea)
* `map_genome_to_phenotype` (`:22`). Point out:
  * A **stack**; the symbols are pushed in reverse so the **left-most** non-terminal is expanded first (`:51`).
  * **One-choice rules use no codon** (`:38`). Only real choices read a codon.
  * `genome[codon_index] % len(productions)` (`:41`) is **the mod rule**.
  * Codons run out, so the individual is **invalid** (`:44`). **No wrapping** (Nicolau's setting).
  * Depth over 30 also makes it invalid (`:34`); there is a safety expansion limit (`:47`).
* `Individual` (`:59`) records genome, phenotype, validity, codons used, tree depth and size, and fitness.
* **Demo part 1 shows this step by step** (`demo.py:41`).

### 3.3 `ge_init/initialisation.py`: the research question
* Top half: tree building. Bottom half: the four `Initialiser` classes.
* `Initialiser.create_population` (`:162`) is the shared loop:
  generate a candidate, reject it if invalid or a duplicate (if that option is on), keep going.
  **Safety valve:** after `population × 100` attempts it stops rejecting and records how many duplicates it accepted.
* Only RVD has rejection switched on for both invalid and duplicate programs. SI and PTC2 keep duplicates, as in
  Nicolau's main experiments (his reject-duplicates variants did slightly worse).
* `build_full_or_grow_tree` (`:79`): with *full*, only recursive productions are chosen while depth allows; *grow*
  picks from any production that fits the depth.
* `build_ptc2_tree` (`:102`): expand a **random** open branch; allow a recursive production only if
  `used + its minimum size + what the other open branches still need ≤ target`. So the tree grows towards its target
  size without going over.
* SI's `make_candidate` (`:224`) ramps over depths using `slot` (the individual's index) and alternates full and grow
  on each pass through the depth ramp.

### 3.4 `ge_init/operators.py`: variation and selection (48 lines)
* `tournament_selection` (`:8`): pick 1% of the population at random (5 of 500), keep the lowest fitness.
* `effective_one_point_crossover` (`:19`): cut each parent **inside the part the mapper actually read**
  (`used_codons`), then swap tails. Cutting the unused tail would change nothing, so this avoids wasted crossovers.
* `integer_flip_mutation` (`:35`): each *used* codon is replaced by a random one with probability `1/used_length`,
  so on average one change per child (`mutation_rate_for`, `:27`).
* `select_elites` (`:46`): the best 1% go to the next generation unchanged.

### 3.5 `ge_init/evolution.py`: the main loop (about 80 lines; **show this file**)
* `run_grammatical_evolution` (`:58`):
  1. Seeded RNG (`:60`), so every run is reproducible.
  2. Build generation 0 with the chosen initialiser and evaluate it (`:65-68`), then record **generation-0 diagnostics**.
  3. For each of 50 generations (`:73`): keep the elites, create `pop - elites` offspring, evaluate them, replace the population.
* `create_offspring` (`:41`): two tournaments, `recombine` (crossover with p = 0.5, `:30`), then `make_child` (mutate and map, `:20`).
* The diagram is in `docs/design.md` (Architecture section). Use it as a slide.

### 3.6 `ge_init/evaluation.py`: keeping the comparison fair
* `FitnessEvaluator.evaluate` (`:24`): **every call counts against the budget**, including cache hits and invalid individuals.
* `fitness_of` (`:31`): invalid gives ∞. The fitness cache is keyed by program text, so it saves time, not budget.
* `record_new_best` (`:41`) builds the best-so-far trace used for the convergence plots and evaluations-to-target.
* To say: "Without counting cache hits, a method that produces many duplicates (like RND) would get free extra evaluations."

### 3.7 `ge_init/config.py`: parameters and the budget
* `RunSettings` (`:18`): every parameter with its default value (pop 500, 50 generations, tournament 1%, crossover 0.5, elitism 1%, codons < 65,536, max depth 30).
* `evaluation_budget` (`:38`) = `pop + generations × (pop − elites)` = 500 + 50 × 495 = **25,250** (50,500 for pop 1,000).
* `load_experiment_jobs` (`:80`): expands a YAML file into one job per problem × method × variant × seed.

### 3.8 `ge_init/problems/`: the four benchmarks
Each problem is a `.bnf` grammar plus a `training_fitness(program) -> float` method (`base_problem.py:9`).

| Problem | Type | Fitness | Code |
|---|---|---|---|
| Keijzer-6 | Regression, target `1 + 1/2 + … + 1/x` (harmonic sum), x = 1..50 train, 1..120 test | RMSE | `symbolic_regression.py:83` |
| Vladislavleva-4 | Regression, 5 inputs, `10 / (5 + Σ(xᵢ−3)²)`, 1,024 train / 5,000 test points | RMSE | `symbolic_regression.py:103` |
| Santa Fe ant | Control: an ant on a 32×32 toroidal grid eats 89 food pellets within 400 steps | Food left | `santa_fe_ant.py:99` |
| 11-multiplexer | Boolean: 3 address bits select 1 of 8 data bits; all 2,048 cases | Cases wrong | `multiplexer.py:36` |

* Regression programs are evaluated with Python `eval` against NumPy arrays: one call scores the whole data set
  (`symbolic_regression.py:60`). `__builtins__` is emptied, so only the grammar's functions are available.
* **Protected maths** (`:17-37`): `pdiv` returns 1 when dividing by about 0, `plog` returns 0 for about 0, and `psqrt` uses `|x|`.
  So every program returns a number (Koza's "closure").
* The ant program is parsed into nested instructions (`santa_fe_ant.py:22`) and **repeated until 400 steps are used**
  (`:109`). A program with no actions exits the loop so it cannot run forever (`:115`).

### 3.9 `ge_init/baselines.py`: is GE better than something simpler?
* **Random search** (`:18`): sample programs with the initialiser until the budget is gone.
* **Hill climber** (`:45`): mutate one program, keep the mutant if it is equal or better, restart after 2,000 evaluations without improvement.
* Same budget and same seeds as GE.

### 3.10 `ge_init/stats.py`: the statistics
* **Kruskal–Wallis** (`:65`): "do *any* of the four initialisers differ?" (a non-parametric version of ANOVA).
* **Mann–Whitney U** (`:33`): "does method A differ from method B?" Non-parametric, because fitness is not normally distributed.
* **Holm correction** (`:72`): we run several tests per problem, so p-values are adjusted to avoid false positives.
* **Vargha–Delaney A12** (from the U statistic, `:39-41`): the probability that a random run of A beats a random
  run of B. 0.5 = no difference. Labels: |A12 − 0.5| < 0.06 negligible, < 0.14 small, < 0.21 medium, otherwise large (`:54`).
* Edge case (`:36`): if every value is tied, SciPy returns NaN, so we return p = 1, A12 = 0.5.

### 3.11 `experiments/`: running the study
* `run.py`: runs jobs in parallel (`multiprocessing.Pool`), **skips results already on disk** (resumable),
  writes each JSON file atomically (temporary file, then rename, `:33`) so an interrupted run never leaves a half-written file.
* `analyse.py`: loads every JSON and writes `reports/results_summary.md` and the 4 figures in `reports/figures/`.
* Configs: `main_ablation.yaml` (1,600 runs), `baselines.yaml` (800), `sensitivity.yaml` (600), `smoke_test.yaml` (quick check).

---

## 4. The live demo script (`python demo.py`)

| Part | What appears | What to say |
|---|---|---|
| 1 | Table mapping `[6,4,3,7]` to `x+x`, one row per codon | "6 mod 3 = 0 picks `<e><op><e>`; 4 mod 3 = 1 picks `x`; 3 mod 3 = 0 picks `+`; 7 mod 3 = 1 picks `x`. The real mapper agrees." |
| 2 | Generation 0 on Keijzer-6 for each initialiser | "RND: about half invalid and few unique programs. RVD: 0% invalid, 100% unique by construction. SI and PTC2 build trees, so 0% invalid. PTC2 starts with the best RMSE." (These are quick, **uncalibrated** demo settings, not the study's.) |
| 3 | One small GE run, best RMSE per generation | "Fitness only goes down because of elitism. Note the cache hits: they still count against the budget." |

Expected output from today's check: RND 48% invalid / 22% unique; PTC2 best gen-0 RMSE 0.2526; final RMSE about 0.09.

Backup if anything goes wrong: `pytest -q` (106 passed) and the figures in `reports/figures/`.

---

## 5. The research: questions, method, results

### Setup
* 4 initialisers × 4 problems × 100 seeds (1000–1099) = **1,600 GE runs**, plus 800 baseline runs and 600 sensitivity runs.
* **Calibration** (`docs/design.md`, "Initialiser calibration"): different methods naturally make programs of very
  different sizes, which would bias the comparison. Following Nicolau, all four are set per grammar to sample the
  **same size range**: SI depth range, then RND/RVD genome length = PTC2 max size = most codons a tree within SI's max
  depth can use (`Grammar.codon_range_within_depth`). The settings are in `experiments/configs/main_ablation.yaml`.

### Hypotheses and outcomes (`docs/test_report.md` §4.2)

| Hypothesis | Outcome |
|---|---|
| H1: PTC2 and RVD beat RND on regression and the multiplexer | **Only partly.** PTC2 and SI beat RND on the multiplexer (A12 ≈ 0.75, large). Nothing differs on Keijzer-6. On Vlad-4 no pairwise difference survives Holm correction. RVD never beats RND. |
| H2: On the ant, RND is not worse than SI | **Supported.** No initialiser differs on the ant. |
| H3: Better initialisers give fewer invalid and more unique programs at gen 0 | **True, but it does not predict final results.** RND: 52–70% invalid; RVD: 100% unique, yet it never wins. |
| H4: GE beats random search and a hill climber | **Mostly.** Exceptions: on the ant, **random search beats every GE variant**; on the multiplexer the hill climber beats GE-RND. |

### Headline numbers (median final fitness, `reports/results_summary.md` §1)
* Keijzer-6 RMSE: RND 0.0166, RVD 0.0149, SI 0.0173, PTC2 0.0167 (random search 0.0865).
* Multiplexer, cases wrong of 2,048: RND 448, RVD 448, **SI 384, PTC2 370** (random search 696).
* Ant, food left of 89: 29–32 for GE, **26 for random search**.
* Vlad-4: every median is 0.1842 = always predicting the mean. GE failed on this problem.

### Sensitivity (GE-RVD, 30 runs, one parameter at a time)
* Crossover 0.9 on the ant: much better (median 14.5 vs 30 food left, p = 0.002).
* Tournament size 2 on Keijzer-6: worse (too little selection pressure).
* Defaults kept anyway, so the comparison with Nicolau stays valid.

### Conclusion in one sentence
> Once sizes are matched, the initialiser mostly does not matter after 50 generations. SI and PTC2 help on the
> multiplexer (matching Nicolau), and much of PTC2's advantage in our earlier uncalibrated runs came from starting
> with bigger programs.

---

## 6. Weaknesses: say these before you are asked (`docs/test_report.md` §6)
1. **Runs had not converged**: 87–94% of Keijzer-6 runs were still improving between generations 40 and 50. Results are for a fixed budget only.
2. **Vladislavleva-4 failed**: the best program is usually a constant like `plog(psqrt(3.0))`. Fix: linear scaling (left out to stay comparable).
3. **The ant is weak**: 11 of 400 GE runs solved it, and random search wins (consistent with Langdon & Poli: the landscape is deceptive).
4. Sensitivity used 30 runs, not 100. The 0.01 success threshold is our own choice. Grammars differ from Nicolau's, so we compare orderings, not exact values.

---

## 7. Likely questions with short answers

| Question | Answer |
|---|---|
| Why not use an EA library (DEAP, PonyGE2)? | The assignment required our own implementation; it also gives full control over budget accounting. Only NumPy/SciPy/statsmodels etc. are used. |
| What happens when codons run out? | No wrapping; the individual is invalid with fitness ∞ (`mapping.py:44`). |
| Does a one-option rule consume a codon? | No (`mapping.py:38`). |
| How do SI/PTC2 trees become genomes? | Each choice k of n becomes a random codon c with c mod n = k, plus a random 50% tail (`initialisation.py:39`, `:191`). Tests confirm the round trip. |
| Is caching unfair? | No, cache hits still count as evaluations (`evaluation.py:25`). |
| Why "effective" crossover? | Cut points only in the used part of the genome, so a crossover always changes the program (`operators.py:14`). |
| How is the budget fair? | Same formula for everyone: `pop + gens × (pop − elites)` (`config.py:38`); a unit test checks it. |
| Why non-parametric tests? | Fitness distributions are skewed and bounded at 0, not normal. |
| Why Holm? | Several comparisons per problem; Holm controls the family-wise error rate and is less conservative than Bonferroni. |
| What does A12 = 0.75 mean? | A run of that method beats a run of RND 75% of the time. |
| Why does RVD start well but not finish better? | Uniqueness at gen 0 is quickly lost; selection and crossover reshape the population within a few generations (`reports/figures/diversity_over_generations.png`). |
| What if RVD cannot find distinct programs? | After pop × 100 attempts it stops rejecting and records the duplicates it kept (`initialisation.py:166-181`). |
| Is it reproducible? | One seeded `numpy.random.default_rng(seed)` per run; the same seed gives the same run on the same library versions. |
| How do you add a new problem? | Write a `.bnf` file, subclass `Problem` with `training_fitness`, register it in `problems/__init__.py`. |
| Is `eval` safe? | `__builtins__` is emptied and the program can only come from our grammar, so only our functions and variables can appear. |

---

## 8. Getting hands-on (do these tonight)

```bash
pip install -r requirements.txt
python demo.py                                   # the live demo
pytest -q                                        # 106 tests
python -m experiments.run experiments/configs/smoke_test.yaml --results results_smoke --workers 4
python -m experiments.analyse --results results_smoke --output reports_smoke \
       --treat-experiment-as smoke_test main_ablation
```

Interactive exploration, which is useful for understanding the mapper:

```python
from ge_init.grammar import parse_grammar_text
from ge_init.mapping import map_genome_to_phenotype
g = parse_grammar_text("<e> ::= <e><op><e> | x | 1\n<op> ::= + | - | *")
map_genome_to_phenotype([6, 4, 3, 7], g)   # 'x+x', valid
map_genome_to_phenotype([6, 4], g)         # codons run out, so invalid
map_genome_to_phenotype([0, 0, 0], g)      # keeps recursing, so invalid

from ge_init.problems import create_problem
create_problem("multiplexer11").training_fitness("IF(a0, d1, d0)")   # cases wrong
create_problem("santa_fe_ant").training_fitness("if_food_ahead(move(), right())")
```

Suggested study order for tonight (about 2 hours):
1. Run `demo.py` and work through part 1 by hand on paper.
2. Read `mapping.py` (78 lines), then `evolution.py` (82 lines), then `operators.py` (48 lines). That is the whole GE algorithm.
3. Read `initialisation.py` top to bottom; it is the research.
4. Read sections 5–7 of this guide aloud twice.
5. Open the 4 figures in `reports/figures/` and practise one sentence for each.
