# GE-Init: Test Report

This report covers the literature that shaped the benchmarks and metrics, correctness testing, and
the experimental setup. The analysis script generates `reports/results_summary.md` from the raw
run files. The [README](../README.md) lists the commands and seeds. Full references for the works cited here are in the
[design documentation](design.md#references).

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
grammars. Differences in
grammar, fitness scale, and run length limit the comparison to patterns within each study.
[Nicolau, Tables 5](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/5)
and [6](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/6)

For the Santa Fe ant, Langdon and Poli (1998, §4.1) estimated that uniform random search over
length-18 trees needed 450,000 program evaluations for a 99% probability of finding a solution.
They allowed 600 ant steps per program. GE-Init allows 400 and samples trees with PTC2, so the
published effort describes a different search setup. [Why Ants Are Hard](https://citeseerx.ist.psu.edu/document?doi=9bbe8af17a81624ec1bec27312b566c40120a646&repid=rep1&type=pdf#page=2)

---

## 2. Correctness tests

`pytest` runs 106 tests (all passing). They are grouped by component:

| File | What it shows |
|---|---|
| `tests/test_grammar_and_mapping.py` | Parser handles comments, continuation lines and spaces in terminals, and rejects bad grammars; minimum depths and recursion flags are right; the mapper reproduces the slide-3 example, marks codon exhaustion and over-deep trees as invalid, never wraps, and skips single-choice rules |
| `tests/test_problems.py` | Every grammar loads; protected maths never fails; Keijzer-6 is the harmonic number on the right ranges; RMSE is computed correctly; the exact Vladislavleva-4 formula scores 0; the trail has 89 food pellets on 32×32; known ant programs score 86 and 89; Koza's solution solves at 600 steps but not 400; the perfect multiplexer scores 0 and simple programs score the hand-computed 1,024 and 896 |
| `tests/test_initialisation.py` | Codon encoding selects the intended choice; **round trip** for full, grow and PTC2 on all four grammars; depth limits respected; full trees reach the maximum depth; PTC2 never exceeds its target size; minimum expansions and codon ranges match hand counts; the calibration reproduces Nicolau's (2017) Mux11-g2 settings and gives every initialiser the same size range on each main-ablation grammar; RND keeps invalid individuals; RVD/SI/PTC2 populations are valid and unique with the right tail length; SI gives up on uniqueness when the grammar is too small; initialisers are seed-reproducible |
| `tests/test_operators_and_evolution.py` | Tournament size and elite count follow slide 8; tournaments pick the best / are uniform at size 1 / reject invalid; crossover cuts only in used regions, conserves codons and leaves parents unchanged; mutation touches only the used region, keeps codons in range and averages one change per child; elites are the best; cache hits and invalid individuals count against the budget; GE and both baselines use exactly the budget; same seed gives the same run; elitism makes the best monotone; the reported best fitness matches rescoring the best program |
| `tests/test_analyse.py` | Number and p-value formatting in the results tables; the convergence check counts a run as still improving only if its best fitness got better in the last 10 generations (a run with no valid program yet counts as infinitely bad) |
| `tests/test_statistics.py` | A12 (including a check that the SciPy-based A12 equals counting every pair), its magnitude labels, Holm correction and descriptive statistics against hand-computed values |

---

## 3. Experimental setup

* **Main ablation:** 4 initialisers × 4 problems × 100 runs (seeds 1000–1099), same seeds, grammars
  and evaluation budget for every method (`experiments/configs/main_ablation.yaml`). 100 runs matches
  Nicolau (2017).
* **Initialiser calibration:** following Nicolau (2017), each initialiser is calibrated per grammar so
  that all four sample the same range of program sizes (see "Initialiser calibration" in
  [design.md](design.md#initialiser-calibration)). Only RVD removes duplicate programs.
* **Baselines:** random search and hill climber, 100 runs per problem (seeds 1000–1099), same budget
  (`experiments/configs/baselines.yaml`).
* **Sensitivity:** GE-RVD on Keijzer-6 and the Santa Fe ant, one parameter changed at a time, 30 runs per
  variant (`experiments/configs/sensitivity.yaml`).
* **Total:** 3,000 runs (1,600 main ablation, 800 baselines, 600 sensitivity).
* **Budget:** 25,250 evaluations (population 500) or 50,500 (population 1,000; Vladislavleva-4 and
  11-multiplexer). Cache hits count.

Run summaries and convergence figures are generated from the recorded runs using
`experiments/analyse.py`.

All tables below come from `reports/results_summary.md` (3,000 runs) and the figures in
`reports/figures/`. Fitness is minimised everywhere. "Significant" always means Holm-adjusted
p < 0.05; A12 > 0.5 favours the first-named method.

---

## 4. Results

### 4.1 Final fitness (main ablation and baselines, 100 runs each)

| Problem | GE-RND | GE-RVD | GE-SI | GE-PTC2 | Random search | Hill climber |
|---|---|---|---|---|---|---|
| Keijzer-6, median training RMSE (successes /100) | 0.0166 (24) | **0.0149** (30) | 0.0173 (19) | 0.0167 (31) | 0.0865 (1) | 0.0665 (0) |
| Vladislavleva-4, median training RMSE | 0.1842 | 0.1842 | 0.1842 | 0.1842 | 0.1844 | 0.1843 |
| Santa Fe ant, median food left (successes /100) | 32 (3) | 29.5 (5) | 29 (1) | 30 (2) | **26** (0) | 47 (0) |
| 11-multiplexer, median cases wrong (successes /100) | 448 (0) | 448 (0) | 384 (1) | **370** (0) | 696 (0) | 416 (0) |

Best, worst, mean, standard deviation, IQR, evaluations-to-target and test RMSE are in
`reports/results_summary.md` §1; the distributions are in `final_fitness_boxplots.png` and the
convergence curves in `convergence.png`.

### 4.2 Hypotheses from the presentation (slide 12)

**H1: PTC2 and RVD beat RND on the regression problems and the multiplexer. Supported only for PTC2
on the multiplexer.** On the 11-multiplexer PTC2 beats RND (Holm p < 0.001, A12 = 0.75, large), and so
does SI (p < 0.001, A12 = 0.74, large). RVD does not (p = 0.57, A12 = 0.52). On Keijzer-6 the four
initialisers are indistinguishable (Kruskal–Wallis p = 0.52; every A12 between 0.48 and 0.53). On
Vladislavleva-4 the Kruskal–Wallis test finds a difference (p = 0.009), but no initialiser differs
significantly from RND after Holm correction; the closest is SI, slightly *worse* (p = 0.17, A12 = 0.42).
**This is a change from the 30-run version of this report,** where PTC2 also beat RND on
Vladislavleva-4 and the ant. That version did not calibrate the initialisers, so PTC2 started from
programs five to fourteen times larger than RND's. Once every method samples the same size range, most of
PTC2's advantage disappears, so it was probably largely an effect of starting size, the limitation we
flagged in the earlier version. The rerun also switched to Nicolau's refined PTC2 and stopped SI and
PTC2 removing duplicates, so we cannot attribute the change to size alone.

**H2: On the Santa Fe ant, RND is not worse than SI. Supported.** No initialiser differs from RND on
the ant (Kruskal–Wallis p = 0.26; SI vs RND p = 0.21, A12 = 0.57, small). This is consistent with Ryan
and Azad (2003), who found random initialisation competitive on the ant. In the 30-run version PTC2
beat RND on the ant; with calibrated initialisers and 100 runs it does not.

**H3: Better initialisers give fewer invalid and more unique individuals in generation 0. True of
generation 0, but it does not predict final results.** RND produces 52–70% invalid individuals and
only 8–16% unique programs; RVD, SI and PTC2 produce no invalid individuals, and RVD is 100% unique by
construction. Yet RVD, the most diverse method at generation 0, never beats RND at generation 50, and
SI, which now keeps duplicates and is only 37–60% unique, is one of the two winners on the multiplexer.
Generation-0 validity and uniqueness are therefore not enough to explain final performance (§4.3).

**H4: Every GE variant beats random search and a hill climber at equal budget. Not supported in full.**

| Problem | vs random search | vs hill climber |
|---|---|---|
| Keijzer-6 | all 4 GE variants better (large, A12 ≥ 0.98) | all 4 better (large, A12 = 0.99) |
| Vladislavleva-4 | all 4 better (large, A12 0.85–0.92) | all 4 better (A12 0.69–0.80) |
| Santa Fe ant | **all 4 worse** (A12 0.28–0.37) | all 4 better (large, A12 0.85–0.88) |
| 11-multiplexer | all 4 better (A12 = 1.00) | SI and PTC2 better (A12 = 0.69); RND **worse** (A12 = 0.39); RVD no significant difference |

The Santa Fe ant is the clearest failure: random search, sampling programs with PTC2, is
significantly better than every GE variant (median 26 food left against 29–32). This matches Langdon
and Poli (1998), who explain it by the ant's deceptive, needle-like landscape. About a third of GE
ant runs were still improving at generation 50 (§6), so longer runs might narrow the gap; random
search's curve flattens after about 12,000 evaluations (`convergence.png`). The hill climber starts from PTC2 programs and is competitive with RND and RVD on the
multiplexer, but loses to every GE variant on the other three problems.

### 4.3 Generation-0 diagnostics (RQ2)

From `results_summary.md` §4 (means over 100 runs):

| Problem | Method | Invalid | Unique | Mean nodes | Mean best gen-0 |
|---|---|---|---|---|---|
| Keijzer-6 | RND / RVD / SI / PTC2 | 52% / 0 / 0 / 0 | 16% / 100% / 44% / 86% | 5.4 / 13.3 / 7.4 / 15.7 | 0.495 / **0.211** / 0.308 / 0.221 |
| Vladislavleva-4 | RND / RVD / SI / PTC2 | 57% / 0 / 0 / 0 | 15% / 100% / 37% / 69% | 4.2 / 9.0 / 5.1 / 7.7 | 0.247 / **0.187** / 0.354 / 0.231 |
| Santa Fe ant | RND / RVD / SI / PTC2 | 59% / 0 / 0 / 0 | 11% / 100% / 43% / 85% | 6.8 / 20.2 / 10.6 / 25.7 | 75.4 / 59.8 / 63.7 / **56.9** |
| 11-multiplexer | RND / RVD / SI / PTC2 | 70% / 0 / 0 / 0 | 8% / 100% / 60% / 98% | 3.3 / 8.7 / 8.7 / 34.5 | 852 / 773 / 767 / **766** |

Two further observations:

* **A better start does not last.** RVD and PTC2 start with the best generation-0 programs on every
  problem, but by generation 50 the differences have disappeared except on the multiplexer. GE
  recovers from a poor start on Keijzer-6, Vladislavleva-4 and the ant, contrary to Harper's (2010)
  general claim.
* **SI and PTC2 now keep duplicate programs.** Only RVD removes duplicates, as in Nicolau (2017). SI
  produces the fewest distinct programs (37–60% unique), because a ramp of small depths can only build
  a limited number of different trees; PTC2 is 69–98% unique. Their uniqueness does not line up with their results: SI is the least diverse tree method
  yet wins on the multiplexer. Calibration equalises the *range* of program sizes each method can
  sample, not the mean: mean sizes still differ (e.g. 7.4 nodes for SI against 15.7 for PTC2 on
  Keijzer-6), because SI's grow trees and RND/RVD's genomes rarely reach the top of the range.

### 4.4 Parameter sensitivity (RQ5)

One parameter at a time, GE-RVD, 30 runs per variant (seeds 1000–1029; `results_summary.md` §5,
`sensitivity.png`). Two changes are significant after Holm correction:

* **Crossover probability 0.9 on the Santa Fe ant** (median 14.5 food left against 30 with the
  default 0.5; Holm p = 0.002, A12 = 0.78, large). Lowering it to 0.3 had the opposite, medium but
  non-significant effect on both problems (A12 = 0.32 on the ant, 0.36 on Keijzer-6).
* **The smallest tournament (0.4%, i.e. size 2) on Keijzer-6** is worse (median 0.0252 against
  0.0150; p = 0.046, A12 = 0.29, large): too little selection pressure.

Several other changes had medium effects that were not significant with 30 runs: doubling the mutation
rate (A12 = 0.65 on the ant) and spending the same budget as 250 individuals × 100 generations
(A12 = 0.65 on the ant, but 0.36 on Keijzer-6). The ant result fits §6: ant runs benefit from more
generations and more recombination. Elitism and a larger tournament had negligible or small effects.

So our Nicolau-matched defaults are reasonable for Keijzer-6 but not optimal for the ant, which prefers
more crossover. We kept the defaults for the main ablation on purpose, because tuning on the test
problems would break the comparison with Nicolau (2017) (slide 6, trade-offs).

### 4.5 Enhancement ablation

The "enhancement" in this project is the initialiser itself, so the main ablation *is* the
enhanced-vs-unenhanced comparison the brief asks for: RND is the unenhanced original GE, and RVD, SI
and PTC2 are the enhancements, each tested against it with the same seeds, grammar, size range and
budget (§4.2, H1–H2). With calibrated initialisers and 100 runs, only SI and PTC2 on the 11-multiplexer
are clear improvements (both large effects). RVD improves nothing, and no enhancement helps on the two
regression problems or the ant.

---

## 5. Comparison with the literature

**Initial populations (Nicolau, 2017, Table 5).** Our mean best generation-0 RMSE on Keijzer-6 is
RVD (0.211) < PTC2 (0.221) < SI (0.308) < RND (0.495), against Nicolau's PTC2 (0.322) < RVD (0.501) <
SI (0.576) < RND (0.661). RND is worst and SI third in both; RVD and PTC2 swap places but are close in
ours. On Vladislavleva-4 Nicolau found the methods almost equal at generation 0 (0.209–0.221); ours are
further apart, with RVD best (0.187) and SI worst (0.354).

**Final performance (Nicolau, 2017, Table 6).** On the 11-multiplexer, where our calibration is
identical to his Mux11-g2, Nicolau ranked SI and PTC2 ahead of RND and RVD, which tied. We find the
same: SI and PTC2 are significantly better than RND with large effects, and RVD is no better than RND.
Over all his problems PTC2 had the best mean rank (1.881) and RVD the third best (3.369). In our study
PTC2's advantage only appears on the multiplexer, and RVD never beats RND. On Keijzer-6 and
Vladislavleva-4 we find no significant differences between initialisers after 50 generations.

**Santa Fe ant.** The ant is not in Nicolau's study. Ryan and Azad (2003) found random initialisation
competitive on the ant; with calibrated initialisers we agree: no initialiser beats RND there (H2).
Langdon and Poli (1998) found that other search methods do little better than random search on the
ant; in our runs random search is in fact significantly *better* than GE (H4).

**Limits of these comparisons.** (1) Our grammars are written for this project and are not identical
to Nicolau's numbered grammars (g1–g3), so we compare orderings, not absolute values. (2) We now match
his main setup of 100 runs and 50 generations, but we did not repeat his extension to 100 generations,
which his Table 6 ranks rely on. (3) We report final best fitness with rank tests; Nicolau reports
ranks by generations-to-reference-score. (4) The Santa Fe ant is not in his study; our ant setup (400
steps, generational, tournament) also differs from Ryan and Azad's Chorus system and from Langdon and
Poli's 600 steps. (5) His Table 2 gives only the mutation and crossover rates (1/l per codon, 50%):
mutating only the used codons and using effective one-point crossover are our interpretation of
those settings. The depth cap of 30 during evolution is our own addition, not his.

---

## 6. Where the system succeeds and where it fails

* **The runs had not converged at generation 50.** Many runs were still improving at the end:
  87–94% of Keijzer-6 runs, 51–65% of multiplexer runs, 44–63% of Vladislavleva-4 runs and 28–37% of
  ant runs found a better program between generations 40 and 50 (`results_summary.md` §6), and
  `convergence.png` is still falling at generation 50 on Keijzer-6, the ant and the multiplexer (only
  Vladislavleva-4 is flat, because most runs are stuck at the constant predictor). We stop
  at 50 generations because that is Nicolau's (2017) main setup, so our results are directly comparable
  with his. Our results therefore describe performance after a fixed 50-generation budget, **not final
  or converged performance**; with longer runs the gaps between methods could grow, shrink or change
  order. Repeating Nicolau's 100-generation extension would be the next experiment.
* **Succeeds:** the comparison is fair by construction (same seeds, grammar, size range and budget,
  cache hits counted); every method uses exactly the stated budget (unit-tested); generation-0
  diagnostics show what each initialiser creates (§4.3).
* **Fails on Vladislavleva-4:** no run of any method gets near the 0.01 threshold, and every
  method's median (0.1842) equals the training RMSE of the constant predictor, i.e. always guessing the
  training mean. The best program was no better than that constant in 65/100 RND, 64/100 RVD, 81/100 SI
  and 66/100 PTC2 runs, and the best program of 55 runs was the same constant, `plog(psqrt(3.0))`.
  Without linear scaling (Keijzer, 2003), which we left out on purpose to keep methods comparable, GE has
  to evolve the output's offset and scale as well as its shape. Linear scaling would be the first thing to
  add.
* **Weak on the ant:** only 11 of 400 GE runs solved it at 400 steps (3 RND, 5 RVD, 1 SI, 2 PTC2), and
  random search beats every GE variant. The ant mainly tells us about initial diversity, not about GE's
  search ability.
* **Success thresholds:** 0.01 RMSE on the regression problems is our own choice; a different
  threshold would change the success counts, so we base conclusions on the rank tests, not on
  success rates.

---

## 7. Threats to validity

* **Statistical power.** Results now rest on 100 runs per configuration for the main ablation and the
  baselines, as in Nicolau (2017), so small effects are detectable; the sensitivity study still uses 30.
  Effect sizes are reported alongside p-values.
* **Fixed run length.** Many runs were still improving at generation 50 (§6), so the conclusions hold
  for a 50-generation budget only.
* **Settings not tuned per method.** All initialisers share one set of evolutionary parameters. A
  method could do better with its own tuning.
* **Implementation correctness.** Mitigated by 106 unit tests, including the round trip that checks
  every SI and PTC2 genome maps back to the exact tree it encodes, and a check that our calibration
  reproduces Nicolau's Mux11-g2 settings.
* **Floating-point reproducibility across platforms.** See the README: exact runs reproduce on the
  same platform and library versions; on another platform regression runs can diverge after a
  last-digit difference, but the distributions are what we draw conclusions from.

---

## 8. Conclusion

Once the four initialisers sample the same range of program sizes, the way GE starts matters much
less than our earlier, uncalibrated runs suggested. After 50 generations, SI and PTC2 are clearly better
than random initialisation on the 11-multiplexer, matching Nicolau (2017), but no initialiser makes a
significant difference on Keijzer-6, Vladislavleva-4 or the Santa Fe ant. RVD and PTC2 give the best
generation-0 populations, but that advantage does not last except on the multiplexer, and removing
invalid and duplicate individuals (RVD) brings no lasting benefit. Much of the advantage
we previously attributed to PTC2 was probably an effect of starting program size (the rerun also changed
PTC2's algorithm and duplicate handling, so we cannot separate these exactly). These conclusions hold for a
fixed 50-generation budget: many runs were still improving at generation 50, so we do not claim they
had converged.
