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

`pytest` runs 98 tests (all passing). They are grouped by component:

| File | What it shows |
|---|---|
| `tests/test_grammar_and_mapping.py` | Parser handles comments, continuation lines and spaces in terminals, and rejects bad grammars; minimum depths and recursion flags are right; the mapper reproduces the slide-3 example, marks codon exhaustion and over-deep trees as invalid, never wraps, and skips single-choice rules |
| `tests/test_problems.py` | Every grammar loads; protected maths never fails; Keijzer-6 is the harmonic number on the right ranges; RMSE is computed correctly; the exact Vladislavleva-4 formula scores 0; the trail has 89 food pellets on 32×32; known ant programs score 86 and 89; Koza's solution solves at 600 steps but not 400; the perfect multiplexer scores 0 and simple programs score the hand-computed 1,024 and 896 |
| `tests/test_initialisation.py` | Codon encoding selects the intended choice; **round trip** for full, grow and PTC2 on all four grammars; depth limits respected; full trees reach the maximum depth; PTC2 meets its target size; RND keeps invalid individuals; RVD/SI/PTC2 populations are valid and unique with the right tail length; SI gives up on uniqueness when the grammar is too small; initialisers are seed-reproducible |
| `tests/test_operators_and_evolution.py` | Tournament size and elite count follow slide 8; tournaments pick the best / are uniform at size 1 / reject invalid; crossover cuts only in used regions, conserves codons and leaves parents unchanged; mutation touches only the used region, keeps codons in range and averages one change per child; elites are the best; cache hits and invalid individuals count against the budget; GE and both baselines use exactly the budget; same seed gives the same run; elitism makes the best monotone; the reported best fitness matches rescoring the best program |
| `tests/test_statistics.py` | A12 (including a check that the SciPy-based A12 equals counting every pair), its magnitude labels, Holm correction and descriptive statistics against hand-computed values |

---

## 3. Experimental setup

* **Main ablation:** 4 initialisers × 4 problems × 30 runs (seeds 1000–1029), same seeds, grammars
  and evaluation budget for every method (`experiments/configs/main_ablation.yaml`).
* **Baselines:** random search and hill climber, 30 runs per problem, same budget (`experiments/configs/baselines.yaml`).
* **Sensitivity:** GE-RVD on Keijzer-6 and the Santa Fe ant, one parameter changed at a time, 30 runs per
  variant (`experiments/configs/sensitivity.yaml`).
* **Budget:** 25,250 evaluations (population 500) or 50,500 (population 1,000; Vladislavleva-4 and
  11-multiplexer). Cache hits count.

Run summaries and convergence figures are generated from the recorded runs using
`experiments/analyse.py`.

All tables below come from `reports/results_summary.md` (1,320 runs) and the figures in
`reports/figures/`. Fitness is minimised everywhere. "Significant" always means Holm-adjusted
p < 0.05; A12 > 0.5 favours the first-named method.

---

## 4. Results

### 4.1 Final fitness (main ablation and baselines)

| Problem | GE-RND | GE-RVD | GE-SI | GE-PTC2 | Random search | Hill climber |
|---|---|---|---|---|---|---|
| Keijzer-6, median training RMSE (successes /30) | **0.0144** (9) | 0.0175 (9) | 0.0192 (10) | 0.0171 (9) | 0.0640 (0) | 0.0391 (0) |
| Vladislavleva-4, median training RMSE | 0.1842 | 0.1819 | 0.1840 | **0.1736** | 0.1887 | 0.1793 |
| Santa Fe ant, median food left (successes /30) | 31 (0) | 29 (0) | 25 (1) | **23.5** (1) | 25 (0) | 52.5 (0) |
| 11-multiplexer, median cases wrong | 440 | 448 | **328** | 376 | 672 | 384 |

Best, worst, mean, standard deviation, IQR, evaluations-to-target and test RMSE are in
`reports/results_summary.md` §1; the distributions are in `final_fitness_boxplots.png` and the
convergence curves in `convergence.png`.

### 4.2 Hypotheses from the presentation (slide 12)

**H1: PTC2 and RVD beat RND on the regression problems and the multiplexer. Partly supported.**
PTC2 beat RND on Vladislavleva-4 (Holm p = 0.028, A12 = 0.70, medium) and the 11-multiplexer
(p = 0.018, A12 = 0.70, medium). RVD did not beat RND anywhere; its best result was a medium but
non-significant effect on Vladislavleva-4 (p = 0.061). On Keijzer-6 the four initialisers are
indistinguishable (Kruskal–Wallis p = 0.79), and RND even has the lowest median. SI, which we did not
expect to stand out, was the strongest method on the multiplexer (p = 0.001, A12 = 0.76, large).

**H2: On the Santa Fe ant, RND is not worse than SI. Not rejected, but the trend goes the other way.**
SI's median is 6 pellets better than RND's (A12 = 0.66, medium), but this misses significance after
Holm correction (p = 0.067), so formally we cannot say SI is better. PTC2, however, is clearly better
than RND (p < 0.001, A12 = 0.78, large). We therefore do not reproduce Ryan and Azad's (2003) finding
that random initialisation wins on the ant. A likely reason is that their system (Chorus,
steady-state, roulette selection) differs from ours; another is that with wrapping off, 59% of our
RND generation-0 individuals are invalid (§4.3), which their setup did not have to cope with.

**H3: Better initialisers give fewer invalid and more unique individuals in generation 0.
Supported for validity, not sufficient on its own.** RND produces 51–70% invalid individuals and
only 8–21% unique programs; RVD, SI and PTC2 produce none invalid by construction. But uniqueness alone
does not predict the winner: RVD is 100% unique on every problem yet never beats RND. What separates
the winners is program *size*: PTC2 and SI start with mean trees of 38–48 nodes on the regression
and multiplexer problems, against 8.6–22 for RVD and 3–7 for RND. RVD's redraw rule keeps the small
programs that RND would have produced, just without repeats, so crossover still has little material
to recombine. This agrees with Harper's (2010) argument that the *variety of tree shapes and sizes*,
not just validity, is what a good initialiser provides.

**H4: Every GE variant beats random search and a hill climber at equal budget. Not supported in full.**

| Problem | vs random search | vs hill climber |
|---|---|---|
| Keijzer-6 | all 4 GE variants better (large) | all 4 better (large) |
| Vladislavleva-4 | all 4 better (large) | no significant difference |
| Santa Fe ant | RND **worse** (A12 = 0.20); others no significant difference | all 4 better (large) |
| 11-multiplexer | all 4 better (large) | RVD **worse** (A12 = 0.29); others no significant difference |

The ant is the clearest failure: random search with PTC2 sampling matches or beats GE, which is the
result Langdon and Poli (1998) explained by the ant's deceptive, needle-like landscape. The hill
climber is competitive where small local edits help (Vladislavleva-4, the multiplexer) and fails on the
ant, where one changed codon usually rewires the whole program.

### 4.3 Generation-0 diagnostics (RQ2)

From `results_summary.md` §4 (means over 30 runs):

| Problem | Method | Invalid | Unique | Mean nodes | Mean best gen-0 |
|---|---|---|---|---|---|
| Keijzer-6 | RND / RVD / SI / PTC2 | 51% / 0 / 0 / 0 | 18% / 100% / 75% / 100% | 7.1 / 18.1 / 25.7 / 38.0 | 0.445 / 0.214 / 0.265 / **0.196** |
| Santa Fe ant | RND / RVD / SI / PTC2 | 59% / 0 / 0 / 0 | 12% / 100% / 43% / 100% | 7.1 / 21.9 / 10.7 / 23.0 | 74.8 / 60.6 / 65.4 / **59.3** |
| 11-multiplexer | RND / RVD / SI / PTC2 | 70% / 0 / 0 / 0 | 8% / 100% / 100% / 100% | 3.2 / 8.6 / 47.5 / 43.8 | 860 / 773 / 762 / **758** |

Two further observations:

* **A better start does not always last.** On Keijzer-6, PTC2 starts best and RND starts worst, yet the
  final results are indistinguishable. The convergence curves show RND catching up within roughly the
  first 2,000 evaluations. So on this smooth, one-input problem GE *does* recover from a poor start,
  contrary to Harper's (2010) general claim; on the ant and the multiplexer it does not.
* **SI still runs out of distinct programs.** Slide 14 reported raising SI's Santa Fe depth range to
  4–8. Even so, SI only reaches 43% unique programs on the ant and has to accept on average 284
  duplicates per run after its 50,000-candidate limit; on Keijzer-6 it accepts 126. The fix helped but
  did not solve the problem. SI is also the slowest initialiser (≈50,000–99,000 rejected candidates per
  run), which shows in the runtimes, though not in the evaluation budget, because rejected candidates
  are only mapped, never evaluated.

### 4.4 Parameter sensitivity (RQ5)

One parameter at a time, GE-RVD, 30 runs per variant (`results_summary.md` §5, `sensitivity.png`).
Only one change is significant after Holm correction: **crossover probability 0.9 on the Santa Fe
ant** (median 14.5 food left vs 29, p = 0.004, A12 = 0.77, large). Doubling the mutation rate gave a
medium but non-significant improvement on both problems (A12 = 0.65 and 0.69), and the smallest
tournament (0.4%, i.e. size 2) was a medium, non-significant loss on Keijzer-6. Elitism, the
population/generation split and the other changes had negligible or small effects.

This means our Nicolau-matched defaults are reasonable but not optimal for the ant: it benefits from
more recombination. We kept the defaults for the main ablation on purpose, because tuning on the
test problems would break the comparison with Nicolau (2017) (slide 6, trade-offs).

### 4.5 Enhancement ablation

The "enhancement" in this project is the initialiser itself, so the main ablation *is* the
enhanced-vs-unenhanced comparison the brief asks for: RND is the unenhanced original GE, and RVD, SI
and PTC2 are the enhancements, each tested against it with the same seeds and budget (§4.2, H1–H2).
In short: PTC2 is the only enhancement that helps on three of the four problems; SI helps on the
multiplexer; RVD's cheap fix does not help in our setup.

---

## 5. Comparison with the literature

**Initial populations (Nicolau, 2017, Table 5).** On Keijzer-6 our mean best generation-0 RMSE ranks
the methods in exactly Nicolau's order: PTC2 (0.196) < RVD (0.214) < SI (0.265) < RND (0.445), against
his 0.322 < 0.501 < 0.576 < 0.661. Our absolute values are lower, which we attribute to differences
in grammar and in how the data points are sampled; the ranking is the comparable part. On
Vladislavleva-4 Nicolau found the methods almost equal at generation 0 (0.209–0.221), with PTC2 the
worst. We also find PTC2 the worst at generation 0 (0.304), with a larger spread between methods.

**Final performance (Nicolau, 2017, Table 6).** On the 11-multiplexer Nicolau ranked SI and PTC2 well
ahead of RND and RVD, which tied. We see the same pattern: SI and PTC2 are significantly better than
RND, and RVD is no better than RND. Over all his problems PTC2 had the best mean rank (1.881); in our
study PTC2 is the only initialiser significantly better than RND on three problems out of four.
Where we differ is RVD: Nicolau ranked it third overall (3.369, better than SI's 4.250), whereas in
our runs it never beat RND. His results come from 100 runs (against our 30), and his ranks allow up to 100 generations to reach
the reference score, so smaller effects were detectable for him than for us.

**Santa Fe ant.** Ryan and Azad (2003) found random initialisation best on the ant; we do not (§4.2,
H2). Langdon and Poli (1998) found that other search methods do little better than random search on
the ant; our baseline comparison agrees (§4.2, H4).

**Limits of these comparisons.** (1) Our grammars are written for this project and are not identical
to Nicolau's numbered grammars (g1, g3), so absolute fitness values are not directly comparable.
(2) Our runs match Nicolau's main setup of 50 generations, but we use 30 runs instead of 100, and we
did not repeat his extension to 100 generations (his §5.3), which measures how long the other methods take
to catch up with the best one. Several of our convergence curves (ant, multiplexer, Keijzer-6) are still
falling at generation 50, so our results describe a fixed 50-generation budget, not final performance. (3) We
report final best fitness with rank tests; Nicolau reports ranks by generations-to-reference-score,
so we compare orderings rather than numbers. (4) Our Santa Fe setup (400 steps, generational,
tournament) differs from Ryan and Azad's Chorus system and from Langdon and Poli's 600 steps.
(5) Nicolau calibrated each initialiser to the grammar so that all methods sample the same
range of program sizes (e.g. for Keijzer6-g1: 15-codon RND/RVD genomes, SI depths 2–5, PTC2 1–15
expansions). We used one setting per method for every problem (100 codons; depths 3–8; 1–60
expansions), so our methods start from different program sizes (Keijzer-6 means: 7.1, 18.1, 25.7 and
38.0 nodes for RND, RVD, SI and PTC2; §4.3). Part of each method's effect may therefore be an effect of
starting size.

---

## 6. Where the system succeeds and where it fails

* **Succeeds:** the comparison is fair by construction (same seeds, grammar and budget, cache hits
  counted); every method uses exactly the stated budget (unit-tested); generation-0 diagnostics
  explain *why* methods differ (§4.3), not only *that* they differ.
* **Fails on Vladislavleva-4:** no run of any method gets near the 0.01 threshold. Medians sit around
  0.17–0.19, and the convergence curves flatten after about 2,000 evaluations. Most best programs
  are small (median 25–45 nodes), and many are plain constants (e.g. `plog(psqrt(3.0))`, the best
  program in 11 of 120 GE runs). 0.1842 is exactly the RMSE of the best constant predictor on the
  training set, and the final result was no better than that constant in 20/30 RND runs, 14 SI,
  13 RVD and 11 PTC2 runs. That ordering matches the H1 result: PTC2 escapes the constant most often. Without linear scaling
  (Keijzer, 2003), which we left out on purpose to keep methods comparable, GE has to evolve the
  output's offset and scale as well as its shape, and 50 generations is not enough. Linear scaling
  would be the first thing to add.
* **Weak on the ant:** only 2 of 120 GE runs solved it at 400 steps, and random search is
  competitive. This is in line with the literature on the ant's deceptiveness, but it means the ant
  mainly tells us about initial diversity, not about GE's search ability.
* **Success thresholds:** 0.01 RMSE on the regression problems is our own choice; a different
  threshold would change the success counts, so we base conclusions on the rank tests, not on
  success rates.

---

## 7. Threats to validity

* **Statistical power.** 30 runs per configuration (the brief's minimum) can miss medium effects
  after Holm correction; several medium effects (e.g. SI vs RND on the ant, p = 0.067) are reported
  as not significant. Effect sizes are reported alongside p-values for this reason.
* **Settings not tuned per method.** All initialisers share one set of evolutionary parameters. A
  method could do better with its own tuning; §4.4 shows the defaults are not optimal for the ant.
* **Implementation correctness.** Mitigated by 98 unit tests, including the round trip that checks
  every SI and PTC2 genome maps back to the exact tree it encodes.
* **Floating-point reproducibility across platforms.** See the README: exact runs reproduce on the
  same platform and library versions; on another platform regression runs can diverge after a
  last-digit difference, but the distributions are what we draw conclusions from.

---

## 8. Conclusion

The way GE starts *does* matter, but not on every problem and not in the way validity alone would
suggest. Initialisers that create larger, more varied trees (PTC2, and SI on the multiplexer) give
significantly better final results on three of the four benchmarks, while removing invalid and
duplicate individuals (RVD) is not enough on its own. On a smooth, simple regression problem
(Keijzer-6) GE recovers from a poor start and the initialiser makes no measurable difference.
