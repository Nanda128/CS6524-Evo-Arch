# GE-Init: Test Report

This report covers the literature that shaped the benchmarks and metrics, correctness testing, and
the experimental setup. The analysis script generates `reports/results_summary.md` from the raw
run files. The [README](../README.md) lists the commands and seeds.

---

## 1. Literature review: benchmarks, measures and published results

### 1.1 What others have done

| Work | Problems | Setup | Measures reported | Main finding |
|---|---|---|---|---|
| Ryan, Collins and O'Neill (1998); O'Neill and Ryan (2001) | Symbolic regression, Santa Fe ant, others | GE with random initialisation | Fitness / success curves only (journal entry 02) | GE works, but trails GP on some problems; random initialisation was suggested as one reason |
| Koza (1992) | Santa Fe ant, 11-multiplexer, regression | Tree GP, ramped half-and-half | Probability of success, computational effort | Defines the ant (400 steps) and multiplexer benchmarks used here |
| Langdon and Poli (1998) | Santa Fe ant | GP, simulated annealing, hill climbing, random search | Success rate vs. programs evaluated | The ant landscape is deceptive: the other searches do little better than random search. This motivates our two baselines |
| Ryan and Azad (2003) | Santa Fe ant, regression, others | Chorus (a GE relative), steady-state, roulette | Fitness curves, success | Sensible (ramped) initialisation helps early, but random initialisation won on the Santa Fe ant |
| Harper (2010) | Two experimental problem sets | GE with random-bit, ramped half-and-half and PTC2 initialisation | Initial tree variety and run success, as reported in the abstract | PTC2 generated a wider variety of trees. Poor initialisation reduced the chance of success even when runs continued until stagnation. [Paper](https://doi.org/10.1109/CEC.2010.5586336) |
| White et al. (2013) | Survey of GP benchmarks | — | — | Blacklists the quartic, multiplexer, parity and ant as too easy or unrepresentative; recommends Keijzer-6 and Vladislavleva-4 |
| Nicolau (2017) | 16 problems including Keijzer-6, Vladislavleva-4 and 11-multiplexer | Six GE initialisers in the main comparison, with 100 independent runs per configuration | Initial genotype length and fitness distributions, mean best initial fitness, mean best training and test scores by generation, and ranks by generations needed to reach the reference training score | PTC2 had the best mean training rank (1.881), followed by PTC2D (2.726) and RVD (3.369). [Paper](https://doi.org/10.1007/s10710-017-9309-9) · [Table 6](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/6) |

### 1.2 How this shaped our benchmarks and metrics

* **Benchmarks.** Keijzer-6 and Vladislavleva-4 are the established external benchmarks with published
  GE initialisation results (Nicolau, 2017) and are recommended by White et al. (2013). We keep the ant
  and the multiplexer despite the blacklist because (a) they connect to the GE/GP initialisation
  literature (Koza, 1992; Ryan and Azad, 2003; Nicolau, 2017), and (b) their deceptive landscapes are
  where initial diversity should matter most. Together the four cover smooth one-dimensional
  extrapolation, five-dimensional non-separable regression, a deceptive control task and a highly
  multimodal Boolean task.
* **Measures.** Nicolau (2017) motivates tracking initial and later fitness. We report final best fitness as a
  distribution (best, worst, mean, median, standard deviation, IQR), success rate and evaluations to
  target (a budget-aware form of Koza's computational effort), convergence curves, and, for regression,
  test error. Generation-0 statistics (invalid fraction, unique programs, size and depth) answer RQ2: what each
  initialiser actually creates.
* **Statistics.** EA results are not normally distributed and often contain ties (e.g. many ant runs
  stuck at the same food count), so we use rank-based tests (Kruskal–Wallis; Mann–Whitney U), Holm's
  correction for multiple comparisons, and the A12 effect size, as recommended by Derrac et al. (2011).

### 1.3 Published comparison

Nicolau (2017) reports the following generation-zero scores and training ranks. Each generation-zero
score is the mean of the best initial individual across 100 runs. The training ranks measure how
quickly each initialiser reached the training fitness of the best approach at generation 50, with
tracking through generation 100. Lower scores and ranks are better. [Table 5](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/5)
· [Table 6](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/6)

| Published measure | RND | RVD | SI | PIGrow | PTC2 | PTC2D |
|---|---:|---:|---:|---:|---:|---:|
| Keijzer-6 g1 mean best initial fitness | 0.661 | 0.501 | 0.576 | 0.600 | 0.322 | 0.364 |
| Vladislavleva-4 g3 mean best initial fitness | 0.219 | 0.211 | 0.209 | 0.212 | 0.221 | 0.216 |
| 11-multiplexer g1 training rank | 5.5 | 5.5 | 2 | 4 | 3 | 1 |
| 11-multiplexer g2 and g3 training rank (same for both) | 5 | 5 | 3 | 5 | 2 | 1 |
| Mean training rank across 42 benchmark–grammar configurations | 4.238 | 3.369 | 4.250 | 4.536 | 1.881 | 2.726 |

The regression examples show why we track initial fitness and later performance separately.
PTC2 had the lowest initial score on Keijzer-6 g1, while SI led initially on Vladislavleva-4 g3.
PTC2 ranked first on the training measure for both. PTC2D ranked first for all three 11-multiplexer
grammars. GE-Init's depth cap makes its PTC2 implementation closer to PTC2D. Differences in
grammar, fitness scale, and run length limit the comparison to patterns within each study.
[Nicolau, Tables 5](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/5)
and [6](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/6)

For the Santa Fe ant, Langdon and Poli (1998, §4.1) estimated that uniform random search over
length-18 trees needed 450,000 program evaluations for a 99% probability of finding a solution.
They allowed 600 ant steps per program. GE-Init allows 400 and samples trees with PTC2, so the
published effort describes a different search setup. [Why Ants Are Hard](https://citeseerx.ist.psu.edu/document?doi=9bbe8af17a81624ec1bec27312b566c40120a646&repid=rep1&type=pdf#page=2)

---

## 2. Correctness tests

`pytest` runs 83 tests (all passing). They are grouped by component:

| File | What it shows |
|---|---|
| `tests/test_grammar_and_mapper.py` | Parser handles comments, continuation lines and spaces in terminals, and rejects bad grammars; minimum depths and recursion flags are right; the mapper reproduces the slide-3 example, marks codon exhaustion and over-deep trees as invalid, never wraps, and skips single-choice rules |
| `tests/test_problems.py` | Every grammar loads; protected maths never fails; Keijzer-6 is the harmonic number on the right ranges; RMSE is computed correctly; the exact Vladislavleva-4 formula scores 0; the trail has 89 food pellets on 32×32; known ant programs score 86 and 89; Koza's solution solves at 600 steps but not 400; the perfect multiplexer scores 0 and simple programs score the hand-computed 1,024 and 896 |
| `tests/test_initialisers.py` | Codon encoding selects the intended choice; **round trip** for full, grow and PTC2 on all four grammars; depth limits respected; full trees reach the maximum depth; PTC2 meets its target size; RND keeps invalid individuals; RVD/SI/PTC2 populations are valid and unique with the right tail length; SI gives up on uniqueness when the grammar is too small; initialisers are seed-reproducible |
| `tests/test_operators_and_engine.py` | Tournament size and elite count follow slide 8; tournaments pick the best / are uniform at size 1 / reject invalid; crossover cuts only in used regions, conserves codons and leaves parents unchanged; mutation touches only the used region, keeps codons in range and averages one change per child; elites are the best; cache hits and invalid individuals count against the budget; GE and both baselines use exactly the budget; same seed gives the same run; elitism makes the best monotone; the reported best fitness matches rescoring the best program |
| `tests/test_statistics.py` | A12, its magnitude labels, Holm correction and descriptive statistics against hand-computed values |

---

## 3. Experimental setup

* **Main ablation:** 4 initialisers × 4 problems × 30 runs (seeds 1000–1029), same seeds, grammars
  and evaluation budget for every method (`configs/main_ablation.yaml`).
* **Baselines:** random search and hill climber, 30 runs per problem, same budget (`configs/baselines.yaml`).
* **Sensitivity:** GE-RVD on Keijzer-6 and the Santa Fe ant, one parameter changed at a time, 30 runs per
  variant (`configs/sensitivity.yaml`).
* **Budget:** 25,250 evaluations (population 500) or 50,500 (population 1,000; Vladislavleva-4 and
  11-multiplexer). Cache hits count.

Run summaries and convergence figures are generated from the recorded runs using
`experiments/analyse_results.py`.
