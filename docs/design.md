# GE-Init: Design Documentation

GE-Init is a Grammatical Evolution (GE) system, written from scratch, built to answer one question:
**how does the method used to create GE's initial population affect search performance, across
problems of different kinds?** It compares four initialisers (RND, RVD, SI, PTC2) on four benchmarks
(Keijzer-6, Vladislavleva-4, the Santa Fe ant and the 11-multiplexer) under equal evaluation budgets.

This document covers the architecture, the rationale and sources for each evolutionary component,
the parameter settings, and the changes from the Assignment 01 presentation. See the [test report](test_report.md) for the experimental setup and results.

---

## 1. Language and dependencies

**Python 3.12** (tested with 3.12.3). Python was chosen because both team members use it, NumPy
makes the fitness functions fast enough for 1,000+ runs (programs are evaluated on all data points
in one vectorised call), and SciPy provides the statistical tests. Python is slow per operation, so
the design makes up for it with (a) vectorised fitness, (b) a phenotype cache, and (c) one process
per run via `multiprocessing` (slide 6, "Constraints").

| Package | Version | Used for |
|---|---|---|
| numpy | 2.5.5 | vectorised fitness, random number generation |
| scipy | 1.18.1 | Kruskal–Wallis and Mann–Whitney U tests |
| matplotlib | 3.11.2 | figures |
| PyYAML | 6.0.4 | experiment configs |
| pytest | 9.2.0 | correctness tests |

No EA framework (DEAP, PonyGE2, PyGAD, pymoo, ...) is used anywhere. Every evolutionary
component (mapper, initialisers, operators, engine, baselines) is in `ge_init/`.

---

## 2. Architecture

### 2.1 Module structure

```mermaid
flowchart TB
    subgraph inputs[Inputs]
        cfg[configs/*.yaml<br/>experiment settings]
        bnf[grammars/*.bnf<br/>one grammar per problem]
        data[data/santa_fe_trail.txt]
    end

    subgraph core[ge_init package]
        grammar[grammar.py<br/>BNF parser, min depths, recursion]
        mapper[mapper.py<br/>genome to program]
        individual[individual.py]
        tree[derivation_tree.py<br/>build and encode trees]
        init[initialisers/<br/>RND, RVD, SI, PTC2]
        ops[operators/<br/>selection, crossover,<br/>mutation, replacement]
        evaluator[evaluation.py<br/>cache + budget counter]
        engine[engine.py<br/>generational loop]
        problems[problems/<br/>4 fitness functions]
        baselines[baselines/<br/>random search, hill climber]
        settings[settings.py + experiment_config.py]
        stats[analysis/statistics.py]
    end

    subgraph exp[experiments/]
        runner[run_experiment.py<br/>parallel, resumable]
        results[(results/*.json)]
        analysis[analyse_results.py<br/>tables and plots]
    end

    cfg --> settings --> runner
    bnf --> grammar
    data --> problems
    grammar --> mapper --> individual
    grammar --> tree --> init
    individual --> init
    init --> engine
    ops --> engine
    evaluator --> engine
    problems --> evaluator
    init --> baselines
    evaluator --> baselines
    runner --> engine
    runner --> baselines
    runner --> results --> analysis
    stats --> analysis
```

The key design property is that **a problem is a grammar plus a fitness function** (slide 6). The
engine, operators and initialisers never know which problem they are solving; adding a fifth
benchmark means writing one `.bnf` file and one `Problem` subclass with a `training_fitness` method.

| Module | Responsibility |
|---|---|
| `grammar.py` | Parse BNF; pre-compute each production's minimum depth and whether it is recursive |
| `mapper.py` | Left-most derivation with the mod rule; reports validity, used codons, depth and size |
| `derivation_tree.py` | Build full/grow and PTC2 trees; encode a tree as codons |
| `initialisers/` | RND, RVD, SI, PTC2; shared resampling for invalid/duplicate individuals |
| `operators/` | Tournament selection, effective one-point crossover, int-flip mutation, elitism |
| `evaluation.py` | Fitness cache, evaluation counter (cache hits count), best-so-far trace |
| `engine.py` | The generational loop |
| `problems/` | Keijzer-6, Vladislavleva-4, Santa Fe ant, 11-multiplexer, protected maths |
| `baselines/` | Random search and hill climber at the same budget |
| `settings.py`, `experiment_config.py` | Run parameters; YAML → list of seeded jobs |
| `analysis/statistics.py` | Descriptive stats, Kruskal–Wallis, Mann–Whitney U, Holm, A12 |
| `experiments/` | Command-line runner and analysis |

### 2.2 Algorithm flow

```mermaid
flowchart TD
    start([seed → numpy Generator]) --> initialise[Initialise population<br/>RND / RVD / SI / PTC2]
    initialise --> map0[Map each genome to a program]
    map0 --> eval0[Evaluate: cache lookup or fitness function<br/>every call counts against the budget]
    eval0 --> diag[Record generation-0 diagnostics]
    diag --> check{generation < G?}
    check -- no --> done([Report best program, test fitness,<br/>success, evaluations-to-target])
    check -- yes --> elites[Keep the best 1% unchanged]
    elites --> select[Tournament-select two parents]
    select --> cx{random < p_c?}
    cx -- yes --> crossover[Effective one-point crossover<br/>cut points inside used regions]
    cx -- no --> copy[Copy parents]
    crossover --> mutate[Int-flip mutation, rate 1/used length,<br/>used region only]
    copy --> mutate
    mutate --> mapc[Map and evaluate child]
    mapc --> enough{enough offspring?}
    enough -- no --> select
    enough -- yes --> replace[Next generation = elites + offspring]
    replace --> record[Record generation statistics]
    record --> check
```

All randomness comes from one `numpy.random.Generator` seeded with the run's seed, so
`(config file, seed)` reproduces a run exactly (tested in `test_engine_uses_exactly_the_budget_and_is_reproducible`).

---

## 3. Evolutionary components

### 3.1 Representation

An individual is a **variable-length list of integer codons** in `[0, 65536)` (Ryan, Collins and
O'Neill, 1998). Codons are 16-bit rather than 8-bit so that `c mod k` is close to uniform for every
rule size `k` (slide 6, "Trade-offs"); with 8-bit codons and `k = 11` (the multiplexer's `<input>`
rule) the first 3 choices would be 4% more likely than the others.

### 3.2 Genotype-to-phenotype mapping

`mapper.py`, following Ryan, Collins and O'Neill (1998):

1. Start with the grammar's start symbol.
2. Repeatedly expand the **left-most** non-terminal. For a rule with `k > 1` alternatives, read the
   next codon `c` and choose alternative `c mod k`.
3. A rule with a single alternative consumes **no codon**, since there is nothing to choose.
4. **Wrapping is off** (as in Nicolau, 2017): if codons run out before the program is finished, the
   individual is **invalid** and gets fitness `∞`. This keeps RND's invalid individuals visible, which
   is part of what we measure (RQ2).
5. If the derivation tree becomes deeper than `maximum_tree_depth` (30), the individual is invalid.
   This caps bloat so that evaluation time stays bounded.

The mapper reproduces the worked example from slide 3 (`[6, 4, 3, 7]` → `x+x`), which is a unit test.

### 3.3 Grammars

One BNF file per problem in `grammars/`. The regression grammars use protected operators so every
program can be evaluated (closure; Koza, 1992):

```bnf
<expr>  ::= (<expr> <op> <expr>) | pdiv(<expr>, <expr>) | <func>(<expr>) | <var>
<op>    ::= + | - | *
<func>  ::= psqrt | plog | square
<var>   ::= x | 1.0                                   # Keijzer-6
<var>   ::= x0 | x1 | x2 | x3 | x4 | <const>          # Vladislavleva-4
<const> ::= 1.0 | 2.0 | 3.0 | 5.0
```

`pdiv` returns 1 when the denominator is near zero, `psqrt` takes the absolute value first and `plog`
returns 0 near zero. This `<expr>` rule is "explosive" in Harper's (2010) sense: three of its four
alternatives are recursive, and a random derivation has on average 1.25 `<expr>` children, so
random genomes often never finish. That is exactly the weakness the tree-based initialisers address.

The Santa Fe grammar is the one commonly used for GE (`<code>`, `<line>`, `if_food_ahead(...)`,
`left()`, `right()`, `move()`); the multiplexer grammar uses Koza's (1992) AND, OR, NOT and IF.

### 3.4 Fitness functions (all minimised, 0 = perfect)

| Problem | Fitness | Data | Success |
|---|---|---|---|
| Keijzer-6: f(x) = Σᵢ₌₁ˣ 1/i (Keijzer, 2003) | training RMSE | train x = 1..50, test x = 1..120 | RMSE ≤ 0.01 |
| Vladislavleva-4: f = 10 / (5 + Σ (xᵢ − 3)²) (Vladislavleva et al., 2009) | training RMSE | 1,024 train points U[0.05, 6.05]⁵, 5,000 test points U[−0.25, 6.35]⁵, fixed data seed | RMSE ≤ 0.01 |
| Santa Fe ant (Koza, 1992) | food left out of 89 | 32×32 toroidal trail, 400 time steps | 0 food left |
| 11-multiplexer (Koza, 1992) | cases wrong out of 2,048 | all 2,048 input combinations | 0 wrong |

Regression programs are compiled Python/NumPy expressions evaluated on the whole data set at once.
Any non-finite prediction (e.g. overflow in `square`) gives fitness `∞`. Test RMSE is only measured
for the final best program, never used for selection. Linear scaling (Keijzer, 2003) is **not** used,
so that the four initialisers face the same fitness landscape (journal entry 02).

The ant program is parsed once into nested lists and repeated until the step limit is used up or all
food is eaten. As a check, Koza's own published solution scores 0 at 600 steps but leaves 9 pellets at
400 steps. This known effect matters when comparing Santa Fe results across papers (see test report).

### 3.5 Initialisation (the variable under study)

| Method | How it works | Source |
|---|---|---|
| **RND** | Random genomes of 100 codons. Invalid and duplicate individuals are kept. | Ryan, Collins and O'Neill (1998) |
| **RVD** | RND, but a genome that maps to an invalid individual or to a program already in the population is redrawn. Checking needs only the mapper, so it costs no fitness evaluations. | Nicolau (2017) |
| **SI** | Ramped half-and-half on derivation trees: population slots cycle through depths `[min, max]`; alternate slots use *full* (prefer recursive productions that still fit the depth) and *grow* (any production that fits). The tree is encoded as codons, a random tail of 50% of the encoded length is appended, and duplicate programs are redrawn. | Koza (1992); Ryan and Azad (2003) |
| **PTC2** | Draw a target size `s ~ U[1, 60]` non-terminal expansions. While expanded + open branches < `s`, pick a **random** open branch and expand it with a recursive production that fits the depth limit (8); then close all open branches with their shallowest productions. Encode, add a 50% tail, and redraw duplicates. | Luke (2000); Harper (2010) |

Tree-based methods need two facts the grammar module pre-computes: the **minimum depth** needed to
finish each production (so a branch is never started that cannot close within the limit), and whether a
production is **recursive** (so *full* and PTC2 can keep growing).

**Encoding.** A tree is turned into a genome by walking it in the same left-most order the mapper
uses; choosing alternative `i` of `k` becomes a random codon `c` with `c mod k = i`. Mapping the
genome therefore rebuilds exactly the same tree. This "round trip" is unit-tested for every grammar and
every tree builder (slide 9).

**Resampling limit.** If a grammar cannot supply enough distinct programs (e.g. SI at depth 3–5 on the
ant grammar can produce only ~40 distinct programs), the initialiser stops rejecting duplicates after
`population size × 100` candidates and records how many duplicates it had to keep, rather than looping
forever. This count appears in the generation-0 diagnostics.

### 3.6 Selection

**Tournament selection** with size = 1% of the population (5 of 500, 10 of 1,000), with replacement
(Nicolau, 2017, slide 8). Tournaments only compare fitness ranks, so invalid individuals (fitness `∞`)
are handled naturally: they lose to any valid individual.

### 3.7 Variation

* **Effective one-point crossover**, probability 0.5. Each parent's cut point is chosen independently
  inside the part of its genome the mapper actually read, so every crossover changes the programs (a cut
  in the unused tail would be a no-op). The tails swap, so genome lengths can change.
* **Integer-flip mutation**: each codon in the used region is replaced by a new random codon with
  probability `1 / used length`, so on average one meaningful codon changes per child. For a child
  made by crossover the used length is found by mapping it before mutation.

### 3.8 Replacement

**Generational replacement with elitism**: the best 1% are copied unchanged into the next generation,
and the rest of the population is replaced by offspring. Elitism guarantees the best-so-far is never
lost (tested); elites are not re-evaluated, so they cost no budget.

### 3.9 Evaluation budget and caching

All methods, including the baselines, get the same budget:
`population + generations × (population − elites)` = 25,250 evaluations for a population of 500, or
50,500 for 1,000. **Every evaluation call counts, including cache hits and invalid individuals.** If
cache hits were free, methods producing more duplicates would get extra search for nothing (slide 14,
lesson 3). The cache only saves time.

### 3.10 Termination

A run stops after a fixed number of generations (50), i.e. when the evaluation budget is used. Runs
are **not** stopped early on success: evaluations-to-target is recorded from the best-so-far trace
instead, which keeps the budget identical for every run.

### 3.11 Baselines

* **Random search**: sample programs with the PTC2 tree generator (uniqueness check off) until the
  budget is used; keep the best.
* **Hill climber**: (1+1) search from a PTC2 program, using the same int-flip mutation (forcing at
  least one used codon to change), accepting the mutant if it is no worse. After 2,000 evaluations
  without improvement it restarts from a new random program, keeping the best ever seen.

---

## 4. Parameter settings

| Parameter | Value | Rationale |
|---|---|---|
| Population | 500 (Vladislavleva-4, 11-multiplexer: 1,000) | Nicolau (2017), as presented on slide 8 |
| Generations | 50 | Nicolau (2017); Koza's (1992) default |
| Tournament size | 1% of population | Nicolau (2017) |
| Crossover probability | 0.5 | Nicolau (2017) |
| Mutation | int-flip, 1 / used length per codon | Nicolau (2017), Table 2, gives an integer mutation probability of 1 / l |
| Elitism | 1% | Nicolau (2017), Table 2 |
| Wrapping | off | Nicolau (2017); keeps RND's invalid individuals visible |
| Codon range | [0, 65536) | Avoids mod bias (§3.1) |
| Runs | 30 per configuration, seeds 1000–1029 | Assignment minimum (Nicolau used 100 independent runs) |
| Santa Fe step limit | 400 | Koza (1992), as presented (slide 10) |
| Max derivation depth during evolution | 30 | Bounds the depth of programs produced during evolution |
| RND/RVD genome length | 100 codons | Common run setting across the four benchmarks |
| SI depth ramp | 3–8 (Santa Fe 4–8) | Santa Fe follows slide 14 |
| PTC2 target size / depth | U[1, 60] expansions, depth ≤ 8 | Uses the same depth ceiling as SI and a size target as in Nicolau's depth-limited PTC2D |
| Tail ratio for SI/PTC2 | 50% of encoded length | Nicolau (2017), Table 2 |
| Resampling attempts | 100 × population | Bounds initialisation time |
| Hill-climber restart | 2,000 stagnant evaluations | Lets the baseline restart after a plateau |

Nicolau (2017) gives shared settings in Table 2, an initial grammar study in Table 3, and grammar-specific
benchmark settings in Tables 11–12. For the benchmarks common to both studies, the published values
below follow the paper's g1, g2 and g3 order. The published PTC2D variant also caps depth at the SI
maximum shown for each grammar. Table 2 gives no evolutionary depth cap, resampling limit or
hill-climber restart setting. [Table 2](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/2)
· [Table 3](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/3)
· [Tables 11](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/11) and [12](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/12)

| Benchmark | RND/RVD genome length (codons) | SI depth range | PTC2 and PTC2D expansion range |
|---|---|---|---|
| Keijzer-6 | 15 / 23 / 38 | 2–5 / 3–6 / 4–7 | 1–15 / 2–23 / 3–38 |
| Vladislavleva-4 | 7 / 15 / 22 | 2–4 / 3–5 / 4–6 | 1–7 / 2–15 / 3–22 |
| 11-multiplexer | 40 / 67 / 80 | 2–5 / 3–6 / 3–6 | 1–40 / 2–67 / 2–80 |

The run settings in `configs/main_ablation.yaml` describe the experiment reported here.

The sensitivity study (`configs/sensitivity.yaml`) varies crossover probability, mutation rate,
tournament size, elitism and the population/generation split, one at a time.

---

## 5. Changes from the Assignment 01 design

| Area | A01 (presentation) | Implementation | Reason |
|---|---|---|---|
| Statistical test name | "Wilcoxon rank-sum" | Mann–Whitney U (same test) | Same test under its other name; SciPy's `mannwhitneyu` |
| Parameters not on the slides | not specified | Run settings in §4 | Makes the experiment reproducible |
| Max derivation depth | not specified | 30 | Bounds evaluation time if crossover grows programs; set before the experiments, not tuned |
| Single-choice rules | not specified | consume no codon | No choice to encode; makes SI/PTC2 encoding exact |
| Early stopping | not specified | none; evaluations-to-target from trace | Keeps every run on the same budget |
| Hill climber | "hill climber" | (1+1) with restarts after 2,000 stagnant evaluations | So the baseline is not trapped in one local optimum for its whole budget; set before the experiments, not tuned |
| Test count | "93 pytest tests" (slide 11) | see README for the current count | Tests were rewritten together with the code |

The architecture (slide 7), loop and parameters (slide 8), initialisers (slide 9), benchmarks (slide 10)
and experimental method (slide 11) are otherwise implemented as presented.

---

## 6. Links to the literature

| Design choice | Source |
|---|---|
| Linear genome, BNF grammar, mod rule | Ryan, Collins and O'Neill (1998); O'Neill and Ryan (2001) |
| Closure / protected operators, ramped half-and-half, ant and multiplexer | Koza (1992) |
| SI and the "random wins on the ant" hypothesis | Ryan and Azad (2003) |
| RVD, parameter settings, wrapping off, effective crossover | Nicolau (2017) |
| PTC2 | Luke (2000); Harper (2010) |
| Benchmark choice (Keijzer-6, Vladislavleva-4 instead of the quartic) | White et al. (2013) |
| The ant is deceptive; random search and hill climbing as baselines | Langdon and Poli (1998) |
| Non-parametric tests, Holm, A12 | Derrac et al. (2011); Mann and Whitney (1947); Holm (1979); Vargha and Delaney (2000) |

---

## References

- Derrac, J., García, S., Molina, D. and Herrera, F. (2011) 'A practical tutorial on the use of nonparametric statistical tests as a methodology for comparing evolutionary and swarm intelligence algorithms', *Swarm and Evolutionary Computation*, 1(1), pp. 3–18. doi:10.1016/j.swevo.2011.02.002
- Harper, R. (2010) 'GE, explosive grammars and the lasting legacy of bad initialisation', *IEEE Congress on Evolutionary Computation (CEC 2010)*, pp. 1–8. doi:10.1109/CEC.2010.5586336
- Holm, S. (1979) 'A simple sequentially rejective multiple test procedure', *Scandinavian Journal of Statistics*, 6(2), pp. 65–70.
- Keijzer, M. (2003) 'Improving symbolic regression with interval arithmetic and linear scaling', *EuroGP 2003*, LNCS 2610, pp. 70–82. doi:10.1007/3-540-36599-0_7
- Koza, J.R. (1992) *Genetic Programming: On the Programming of Computers by Means of Natural Selection*. MIT Press.
- Langdon, W.B. and Poli, R. (1998) 'Why ants are hard', *Genetic Programming 1998*, pp. 193–201.
- Luke, S. (2000) 'Two fast tree-creation algorithms for genetic programming', *IEEE Transactions on Evolutionary Computation*, 4(3), pp. 274–283. doi:10.1109/4235.873237
- Mann, H.B. and Whitney, D.R. (1947) 'On a test of whether one of two random variables is stochastically larger than the other', *Annals of Mathematical Statistics*, 18(1), pp. 50–60. doi:10.1214/aoms/1177730491
- Nicolau, M. (2017) 'Understanding grammatical evolution: initialisation', *Genetic Programming and Evolvable Machines*, 18, pp. 467–507. doi:10.1007/s10710-017-9309-9
- O'Neill, M. and Ryan, C. (2001) 'Grammatical evolution', *IEEE Transactions on Evolutionary Computation*, 5(4), pp. 349–358. doi:10.1109/4235.942529
- Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in Chorus', *EuroGP 2003*, LNCS 2610, pp. 394–403. doi:10.1007/3-540-36599-0_37
- Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in grammatical evolution', *GECCO 2003 Bird of a Feather Workshops*, pp. 142–145.
- Ryan, C., Collins, J.J. and O'Neill, M. (1998) 'Grammatical evolution: evolving programs for an arbitrary language', *EuroGP'98*, pp. 83–96. doi:10.1007/BFb0055930
- Vargha, A. and Delaney, H.D. (2000) 'A critique and improvement of the CL common language effect size statistics of McGraw and Wong', *Journal of Educational and Behavioral Statistics*, 25(2), pp. 101–132. doi:10.3102/10769986025002101
- Vladislavleva, E.J., Smits, G.F. and den Hertog, D. (2009) 'Order of nonlinearity as a complexity measure for models generated by symbolic regression via Pareto genetic programming', *IEEE Transactions on Evolutionary Computation*, 13(2), pp. 333–349. doi:10.1109/TEVC.2008.926486
- White, D.R. et al. (2013) 'Better GP benchmarks: community survey results and proposals', *Genetic Programming and Evolvable Machines*, 14, pp. 3–29. doi:10.1007/s10710-012-9177-2
