# GE-Init: Test Report

This report covers how the benchmarks and metrics were chosen, the correctness tests, the experimental setup, and the
results and their analysis.
`reports/results_summary.md` is generated from the raw run files; commands and seeds are in the [README](../README.md),
and numbers in square brackets refer to the reference list in the [design documentation](design.md#references).

---

## 1. Benchmarks and metrics

### 1.1 Related work

| Work                                                      | Problems                                                            | Finding relevant here                                                                                                                                                      |
|-----------------------------------------------------------|---------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Ryan, Collins and O'Neill [2]; O'Neill and Ryan [13]       | Symbolic regression, Santa Fe ant, others                           | GE trails GP on some problems; random initialisation was suggested as one reason (journal entry 02)                                                                        |
| Langdon and Poli [9]                                     | Santa Fe ant                                                        | GP, simulated annealing and hill climbing do little better than random search on the ant's deceptive landscape. This motivates our two baselines                           |
| Ryan and Azad [5]                                         | Quartic regression, Santa Fe ant, 6-multiplexer                     | In Chorus, sensible (ramped) initialisation gives fitter populations early, but random initialisation was the clear winner on the ant (§4.1–4.2)                           |
| Harper [8]                                                | Sextic regression and the Santa Fe ant                              | PTC2 gives a wider variety of trees; a poor initialiser lowered the success rate even when runs continued to stagnation. [Paper](https://doi.org/10.1109/CEC.2010.5586336) |
| White et al. [15]                                         | Survey of GP benchmarks                                             | Blacklists the quartic, multiplexer, parity and ant as too easy or unrepresentative; recommends Keijzer-6 and Vladislavleva-4                                              |
| Nicolau [1]                                               | 16 problems including Keijzer-6, Vladislavleva-4 and 11-multiplexer | Six GE initialisers, 100 runs each; PTC2 has the best mean training rank (1.881), then PTC2D (2.726) and RVD (3.369). [Paper](https://doi.org/10.1007/s10710-017-9309-9)   |

### 1.2 Choices

#### Benchmarks

Keijzer-6 and Vladislavleva-4 are recommended by White et al. [15] and have published GE initialisation results
[1].
The ant and the multiplexer are on White et al.'s blacklist, but we kept them: they link this work to the GE
initialisation literature [1], [5], [8], and their deceptive landscapes are where
initial diversity should matter most.
Together the four cover smooth one-dimensional extrapolation, five-dimensional non-separable regression, a deceptive
control task and a highly multimodal Boolean task.
The ant follows Langdon and Poli [9, Table 1] but allows 400 steps instead of 600, which is our own choice.
The 11-multiplexer is scored on all 2,048 input cases [1, Table 4].

#### Metrics

Following Nicolau [1], we track fitness at generation 0 and at the end of the run.
Final best fitness is reported as a distribution (best, worst, mean, median, standard deviation, IQR), together with
success rate, evaluations to target (a budget-aware version of the effort Langdon and Poli [9, §4] compute),
convergence curves and, for regression, test error.
Generation-0 statistics (invalid fraction, unique programs, size, depth) answer RQ2: what each initialiser actually
creates.

#### Statistics

EA results are not normal and contain many ties, so we use rank tests [11, §1, §3].
Runs are independent within each problem, so we use Kruskal–Wallis across the four initialisers and Mann–Whitney U [10] for
pairs, as Ryan and Azad [5, §4.1] did.
P-values are Holm-corrected [12], as Derrac et al. [11, §4.3, §6.2] recommend, and the effect size is Vargha and
Delaney's A12 [14].

### 1.3 Published reference values

From Nicolau [1, [Table 5](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/5)
and [Table 6](https://link.springer.com/article/10.1007/s10710-017-9309-9/tables/6)].
The initial-fitness rows give the best initial individual, averaged over 100 runs.
The rank rows show how quickly each method reached the training fitness that the best method had at generation 50,
tracked to generation 100.
Lower is better throughout.

| Published measure                                             |   RND |   RVD |    SI | PIGrow |  PTC2 | PTC2D |
|---------------------------------------------------------------|------:|------:|------:|-------:|------:|------:|
| Keijzer-6 g1 mean best initial fitness                        | 0.661 | 0.501 | 0.576 |  0.600 | 0.322 | 0.364 |
| Vladislavleva-4 g3 mean best initial fitness                  | 0.219 | 0.211 | 0.209 |  0.212 | 0.221 | 0.216 |
| 11-multiplexer g1 training rank                               |   5.5 |   5.5 |     2 |      4 |     3 |     1 |
| 11-multiplexer g2 and g3 training rank (same for both)        |     5 |     5 |     3 |      5 |     2 |     1 |
| Mean training rank across 42 benchmark–grammar configurations | 4.238 | 3.369 | 4.250 |  4.536 | 1.881 | 2.726 |

A good start and a good finish are not the same thing: SI starts best on Vladislavleva-4 g3, yet PTC2 ranks first on
training there, as it does on Keijzer-6 g1.
This is why we report both.

---

## 2. Correctness tests

`pytest` runs 106 tests, all passing:

| File                                    | What it shows                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
|-----------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `tests/test_grammar_and_mapping.py`     | Parser handles comments, continuation lines and spaces in terminals, and rejects bad grammars; minimum depths and recursion flags are right; the mapper maps the worked example `[6, 4, 3, 7]` to `x+x` using 4 codons at depth 2, marks codon exhaustion and over-deep trees as invalid, never wraps, and skips single-choice rules                                                                                                                                                                                                 |
| `tests/test_problems.py`                | Every grammar loads; protected maths never fails; Keijzer-6 is the harmonic number; RMSE is correct; the exact Vladislavleva-4 formula scores 0; the trail has 89 pellets on 32×32; known ant programs score 86 and 89; a known reference solution solves at 600 steps but not 400; the perfect multiplexer scores 0 and simple programs score the hand-computed 1,024 and 896                                                                                                            |
| `tests/test_initialisation.py`          | Codon encoding selects the intended choice; **round trip** for full, grow and PTC2 on all four grammars; depth and size limits respected; minimum expansions and codon ranges match hand counts; calibration reproduces Nicolau's [1] Mux11-g2 settings and gives every initialiser the same size range; RND keeps invalids; RVD/SI/PTC2 populations are valid with the right tail length; SI gives up on uniqueness when the grammar is too small; initialisers are seed-reproducible |
| `tests/test_operators_and_evolution.py` | Tournament size and elite count are 1% of the population, rounded, with a minimum of 1 (5 at 500, 10 at 1,000), and an elitism rate of 0 gives no elites; selection picks the best and rejects invalids; crossover cuts only in used regions and conserves codons; mutation stays in the used region and averages one change per child; cache hits and invalids count against the budget; GE and both baselines use exactly the budget; same seed gives the same run; elitism makes the best monotone; reported best fitness matches rescoring                                                      |
| `tests/test_analyse.py`                 | Number and p-value formatting; a run counts as still improving only if its best fitness improved in the last 10 generations                                                                                                                                                                                                                                                                                                                                                               |
| `tests/test_statistics.py`              | A12 (SciPy version equals counting every pair), its magnitude labels, Holm correction and descriptive statistics against hand-computed values                                                                                                                                                                                                                                                                                                                                             |

---

## 3. Experimental setup

* **Main ablation:** 4 initialisers × 4 problems × 100 runs (seeds 1000–1099), with the same seeds, grammars and budget
  for every method (`experiments/configs/main_ablation.yaml`).
* **Calibration:** as in Nicolau [1, §4.1 and Tables 3, 11–12], each initialiser is calibrated per grammar to
  sample the same range of program sizes ([design.md](design.md#initialiser-calibration)).
  Only RVD removes duplicates, as in Nicolau's main runs (§3.5); his de-duplicated SI and PTC2 did slightly worse
  (§5.6).
* **Baselines:** random search and a hill climber, 100 runs per problem, same seeds and budget
  (`experiments/configs/baselines.yaml`).
* **Sensitivity:** GE-RVD on Keijzer-6 and the ant, one parameter changed at a time, 30 runs per variant
  (`experiments/configs/sensitivity.yaml`).
* **Budget:** 25,250 evaluations (population 500) or 50,500 (population 1,000; Vladislavleva-4 and 11-multiplexer),
  cache hits included.
  3,000 runs in total.

Tables come from `reports/results_summary.md`, figures from `reports/figures/`.
Fitness is minimised throughout.
"Significant" means Holm-adjusted p < 0.05; A12 > 0.5 favours the first-named method.

---

## 4. Results

### 4.1 Final fitness (100 runs each)

| Problem                                             | GE-RND      | GE-RVD          | GE-SI       | GE-PTC2     | Random search | Hill climber |
|-----------------------------------------------------|-------------|-----------------|-------------|-------------|---------------|--------------|
| Keijzer-6, median training RMSE (successes /100)    | 0.0166 (24) | **0.0149** (30) | 0.0173 (19) | 0.0167 (31) | 0.0865 (1)    | 0.0665 (0)   |
| Vladislavleva-4, median training RMSE               | 0.1842      | 0.1842          | 0.1842      | 0.1842      | 0.1844        | 0.1843       |
| Santa Fe ant, median food left (successes /100)     | 32 (3)      | 29.5 (5)        | 29 (1)      | 30 (2)      | **26** (0)    | 47 (0)       |
| 11-multiplexer, median cases wrong (successes /100) | 448 (0)     | 448 (0)         | 384 (1)     | **370** (0) | 696 (0)       | 416 (0)      |

Full distributions, evaluations-to-target and test RMSE are in `results_summary.md` §1, `final_fitness_boxplots.png` and
`convergence.png`.

### 4.2 Hypotheses (slide 12)

#### H1: PTC2 and RVD beat RND on the regression problems and the multiplexer

Supported only for PTC2 on the multiplexer.
On the 11-multiplexer, PTC2 beats RND (p < 0.001, A12 = 0.75, large), and so does SI (p < 0.001, A12 = 0.74, large); RVD
does not (p = 0.57, A12 = 0.52).
On Keijzer-6 the initialisers are indistinguishable (Kruskal–Wallis p = 0.52; all A12 0.48–0.53).
On Vladislavleva-4, Kruskal–Wallis finds a difference (p = 0.009), but no initialiser differs from RND after Holm
correction; the closest is SI, slightly *worse* (p = 0.17, A12 = 0.42).

The 30-run version of this report also had PTC2 beating RND on Vladislavleva-4 and the ant.
Those initialisers were uncalibrated, and PTC2's generation-0 programs were 3–14 times larger than RND's on
average (3.2× on the ant, 5.0× on Vladislavleva-4, 5.3× on Keijzer-6, 13.5× on the multiplexer).
Once sizes are matched, most of that advantage disappears.
The rerun also switched to Nicolau's refined PTC2 and stopped SI and PTC2 removing duplicates, so size cannot take all
the credit.

#### H2: On the ant, RND is not worse than SI

Supported.
No initialiser differs from RND (Kruskal–Wallis p = 0.26; SI vs RND p = 0.21, A12 = 0.57, small), consistent with Ryan
and Azad [5].

#### H3: Better initialisers give fewer invalid and more unique individuals at generation 0

True, but it does not predict final results.
RND produces 52–70% invalid and only 8–16% unique programs; RVD, SI and PTC2 produce no invalids, and RVD is 100%
unique.
Yet RVD never beats RND by generation 50, while SI (only 37–60% unique) is one of the two multiplexer winners.

#### H4: Every GE variant beats random search and a hill climber at equal budget

Not fully supported.

| Problem         | vs random search                             | vs hill climber                                                                            |
|-----------------|----------------------------------------------|--------------------------------------------------------------------------------------------|
| Keijzer-6       | all 4 GE variants better (large, A12 ≥ 0.98) | all 4 better (large, A12 = 0.99)                                                           |
| Vladislavleva-4 | all 4 better (large, A12 0.85–0.92)          | all 4 better (A12 0.69–0.80)                                                               |
| Santa Fe ant    | **all 4 worse** (A12 0.28–0.37)              | all 4 better (large, A12 0.85–0.88)                                                        |
| 11-multiplexer  | all 4 better (A12 = 1.00)                    | SI and PTC2 better (A12 = 0.69); RND **worse** (A12 = 0.39); RVD no significant difference |

On the ant, random search (sampling with PTC2) beats every GE variant: median 26 food left against 29–32.
Langdon and Poli [9] attribute this to the ant's rugged, highly deceptive landscape.
About a third of GE ant runs were still improving at generation 50, whereas random search flattens after about 12,000
evaluations, so longer runs might narrow the gap.

### 4.3 Generation-0 diagnostics (RQ2)

Means over 100 runs (`results_summary.md` §4):

| Problem         | Method                | Invalid         | Unique                 | Mean nodes               | Mean best gen-0                   |
|-----------------|-----------------------|-----------------|------------------------|--------------------------|-----------------------------------|
| Keijzer-6       | RND / RVD / SI / PTC2 | 52% / 0 / 0 / 0 | 16% / 100% / 44% / 86% | 5.4 / 13.3 / 7.4 / 15.7  | 0.495 / **0.211** / 0.308 / 0.221 |
| Vladislavleva-4 | RND / RVD / SI / PTC2 | 57% / 0 / 0 / 0 | 15% / 100% / 37% / 69% | 4.2 / 9.0 / 5.1 / 7.7    | 0.247 / **0.187** / 0.354 / 0.231 |
| Santa Fe ant    | RND / RVD / SI / PTC2 | 59% / 0 / 0 / 0 | 11% / 100% / 43% / 85% | 6.8 / 20.2 / 10.6 / 25.7 | 75.4 / 59.8 / 63.7 / **56.9**     |
| 11-multiplexer  | RND / RVD / SI / PTC2 | 70% / 0 / 0 / 0 | 8% / 100% / 60% / 98%  | 3.3 / 8.7 / 8.7 / 34.5   | 852 / 773 / 767 / **766**         |

RVD starts best on the two regression problems and PTC2 on the ant and the multiplexer.
PTC2 is second on both regression problems and RVD second on the ant, but on the multiplexer SI (767) is second, just
behind PTC2 (766) and ahead of RVD (773).
By generation 50 the differences are gone except on the multiplexer.
GE recovers from a poor start on Keijzer-6, Vladislavleva-4 and the ant, unlike in Harper [8], who found on the ant
that a poor initialiser still lowered success after stagnation.
SI is the least diverse method (a ramp of small depths can only build so many trees) and still wins on the multiplexer.
Calibration matches the *range* of sizes, not the mean: SI's grow trees and RND/RVD's genomes rarely reach the top of
the range (7.4 nodes for SI against 15.7 for PTC2 on Keijzer-6).

### 4.4 Parameter sensitivity (RQ5)

GE-RVD, 30 runs per variant (seeds 1000–1029; `results_summary.md` §5, `sensitivity.png`).
Two changes are significant:

* **Crossover 0.9 on the ant:** median 14.5 food left against 30 at the default 0.5 (p = 0.002, A12 = 0.78, large).
* **Smallest tournament (0.4%, size 2) on Keijzer-6:** worse, median 0.0252 against 0.0150 (p = 0.046, A12 = 0.29,
  large), from too little selection pressure.

Medium but non-significant effects: crossover 0.3 (A12 = 0.32 on the ant, 0.36 on Keijzer-6), double mutation (0.65 on
the ant), and 250 individuals × 100 generations (0.65 on the ant).
Elitism and a larger tournament had little effect.
The defaults suit Keijzer-6 but not the ant, which benefits from more crossover.
We kept them anyway, because tuning on the test problems would break the comparison with Nicolau [1].

### 4.5 Enhancement ablation

The initialiser is the enhancement, so the main ablation is the enhanced-vs-unenhanced comparison: RND is unenhanced GE,
and RVD, SI and PTC2 are tested against it with matched seeds, grammars, sizes and budget.
The only clear improvements are SI and PTC2 on the 11-multiplexer (both large).
RVD improves nothing, and nothing helps on the regression problems or the ant.

---

## 5. Comparison with the literature

### Initial populations (Nicolau [1, Table 5])

On Keijzer-6 our order is RVD (0.211) < PTC2 (0.221) < SI (0.308) < RND (0.495); Nicolau's is PTC2 < RVD < SI < RND.
RND is last and SI third in both.
On Vladislavleva-4 his methods were almost level (0.209–0.221); ours range from 0.187 (RVD) to 0.354 (SI).

### Final performance (Nicolau [1, Table 6])

Our multiplexer calibration matches his Mux11-g2 (Appendix 5, Table 12: genome length 67, SI depths 3–6 in his units and
2–5 in ours, PTC2 2–67 expansions).
Like him, we find SI and PTC2 ahead of RND, with RVD no better than RND.
Elsewhere we differ: across all his problems PTC2 ranked best and removing invalids and repeats gave RVD a substantial
gain over RND (§5.5), while we find no initialiser differences on either regression problem.

### Santa Fe ant

Ryan and Azad [5] found random initialisation did best on the ant, and no initialiser beats RND in our runs.
Langdon and Poli [9] found other searches barely beat random search; in our runs random search is significantly
*better* than GE.

### Limits of these comparisons

1. Our grammars differ from Nicolau's g1–g3, so we compare orderings, not values.
2. We report final fitness at 50 generations with rank tests, while his Table 6 ranks rely on a 100-generation extension
   that we did not repeat.
3. Our ant setup (400 steps, generational, tournament) differs from Ryan and Azad's Chorus and from Langdon and Poli's
   600 steps.
4. Mutating only used codons, effective one-point crossover and a depth cap of 30 are our reading of, or additions to,
   his Table 2.

---

## 6. Strengths, weaknesses and threats to validity

### The runs had not converged

Between generations 40 and 50, a better program was still found in 87–94% of Keijzer-6, 51–65% of multiplexer, 44–63% of
Vladislavleva-4 and 28–37% of ant runs (`results_summary.md` §6).
We stop at 50 generations to match Nicolau [1], so the results describe a fixed budget, **not converged
performance**.
Longer runs could change the gaps or the order; repeating his 100-generation extension is the next experiment.

### Vladislavleva-4 fails

No run approaches the 0.01 threshold.
Every median (0.1842) equals the constant predictor's RMSE.
The best program was no better than that constant in 65/100 RND, 64/100 RVD, 81/100 SI and 66/100 PTC2 runs, and in 55
runs it *was* the constant `plog(psqrt(3.0))`.
We left out linear scaling [3] to keep methods comparable, so GE must evolve offset and scale as well as
shape.
Adding it is the first fix.

### The ant is weak

Only 11 of 400 GE runs solved it (3 RND, 5 RVD, 1 SI, 2 PTC2), and random search beats every GE variant.
It says more about initial diversity than about GE's search ability.

### What holds up

The comparison is fair by construction: same seeds, grammar, size range and budget, with the budget unit-tested.
106 tests, including the SI/PTC2 round trip and the Mux11-g2 calibration check, guard implementation correctness.

### Other threats to validity

The sensitivity study uses 30 runs, against 100 elsewhere.
All initialisers share one parameter set, so per-method tuning could help some.
The 0.01 success threshold is our choice, so conclusions rest on rank tests, not success counts.
Regression runs can diverge across platforms after a last-digit floating-point difference (see the README), but the
conclusions come from distributions.

---

## 7. Conclusion

Once the initialisers sample the same size range, how GE starts matters much less than our earlier 30-run results, from before calibration, suggested.
After 50 generations, SI and PTC2 beat random initialisation on the 11-multiplexer, as in Nicolau [1], and no
initialiser makes a significant difference on Keijzer-6, Vladislavleva-4 or the ant.
RVD and PTC2 build the best generation-0 populations on most problems, but the head start fades.
Much of PTC2's earlier advantage was probably starting size, though the rerun's other changes mean we cannot separate
the causes exactly.
These conclusions hold for a fixed 50-generation budget only.
