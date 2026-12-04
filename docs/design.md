# GE-Init: Design Documentation

GE-Init is a Grammatical Evolution (GE) system written from scratch in Python to answer one
question: **does the way GE creates its initial population change how well it searches?** It compares
four initialisers (RND, RVD, SI and PTC2) on four benchmarks of different kinds: Keijzer-6 and
Vladislavleva-4 (regression), the Santa Fe ant (control) and the 11-multiplexer (Boolean logic). Every
method gets the same seeds, grammar and evaluation budget, so the initialiser is the only thing that
changes. Settings, run counts and the per-grammar calibration of the initialisers are copied from
Nicolau (2017) rather than tuned, so our results can be compared with his.

A problem is just *a grammar plus a fitness function*: the engine, operators and initialisers never
know which problem they are solving. An individual is a list of integer codons; the mapper turns it
into a program using the grammar, and the problem scores the program (lower is better, 0 is perfect).
Python was chosen because both of us know it well and NumPy lets each program be scored on the whole
data set in one call. No EA framework is used; NumPy, SciPy, statsmodels, pandas, matplotlib and
PyYAML handle maths, statistics, analysis, plots and configs. Results and analysis are in the
[test report](test_report.md); how to run everything is in the [README](../README.md).

## Architecture

```mermaid
flowchart LR
    cfg[experiments/configs/*.yaml] --> config[config.py] --> runner[experiments/run.py]
    bnf[problems/*.bnf] --> grammar[grammar.py] --> mapping[mapping.py]
    grammar --> init[initialisation.py]
    mapping --> init
    init --> evolution[evolution.py]
    ops[operators.py] --> evolution
    problems[problems/] --> eval[evaluation.py] --> evolution
    init --> base[baselines.py]
    eval --> base
    runner --> evolution & base --> json[(results/*.json)] --> analysis[experiments/analyse.py + stats.py]
```

```mermaid
flowchart TD
    A([seed]) --> B[Initialise: RND / RVD / SI / PTC2] --> C[Map and evaluate]
    C --> D{generation < 50?}
    D -- no --> Z([Report best program])
    D -- yes --> E[Keep best 1%] --> F[Tournament-select 2 parents]
    F --> G[Crossover with p = 0.5] --> H[Int-flip mutation] --> I[Map and evaluate child]
    I --> J{enough children?}
    J -- no --> F
    J -- yes --> K[Elites + children = next generation] --> D
```

## Evolutionary components

| Component | Design | Why / source |
|---|---|---|
| Representation | Variable-length list of integer codons in [0, 65536) | Ryan, Collins and O'Neill (1998); 16-bit codons avoid mod bias (with 8-bit codons and 11 choices, some choices would be 4% more likely) |
| Mapping | Expand the left-most non-terminal; choose alternative `codon mod k`; single-choice rules use no codon; wrapping off; codons run out or depth > 30 → invalid (fitness ∞) | Ryan et al. (1998); wrapping off as in Nicolau (2017), so RND's invalid individuals stay visible |
| Fitness | Keijzer-6, Vladislavleva-4: training RMSE (test RMSE reported, never selected on). Santa Fe ant: food left of 89 in 400 steps. 11-multiplexer: wrong cases out of 2,048. Protected `pdiv`, `psqrt`, `plog` | Keijzer (2003); Vladislavleva et al. (2009); Koza (1992). No linear scaling, so every initialiser faces the same landscape |
| Initialisation | **RND**: random fixed-length genomes. **RVD**: RND, redrawing invalid or duplicate programs. **SI**: ramped half-and-half derivation trees over a depth range. **PTC2**: Nicolau's refined PTC2, which grows a tree to a uniformly drawn number of expansions, choosing a recursive production only if it, and the minimum expansions every other open branch still needs, fit within that number; no depth limit. SI and PTC2 encode each tree as codons, add a 50% random tail and keep repeated programs (as in Nicolau's main experiments; rejecting them was his separate SIVD/PTC2VD variant, which did slightly worse, §5.6). All four are calibrated per grammar so they sample the same program sizes (see *Initialiser calibration* below) | Ryan et al. (1998); Nicolau (2017); Ryan and Azad (2003); Luke (2000), Harper (2010) |
| Selection | Tournament, size 1% of the population; invalid individuals (fitness ∞) lose to any valid one | Nicolau (2017) |
| Crossover | Effective one-point, p = 0.5: each parent is cut inside the part of the genome the mapper actually read | Rate from Nicolau (2017), Table 2; the paper does not give the crossover type, so effective one-point is our choice |
| Mutation | Int-flip on the used codons, rate 1 / used length (about one change per child) | Nicolau (2017), Table 2, gives 1 / *l* with *l* the genotype length; applying it to the used part only is our interpretation |
| Replacement | Generational with 1% elitism | Best is never lost |
| Termination | 50 generations; no early stopping (evaluations-to-target is read from the best-so-far trace) | Same budget for every run |
| Budget | 25,250 evaluations (population 500) or 50,500 (population 1,000); every evaluation counts, including cache hits | Otherwise methods with more duplicates would get free extra search |
| Baselines | Random search and a (1+1) hill climber with restarts after 2,000 evaluations without improvement, both sampling programs with PTC2 at the same budget | Langdon and Poli (1998) |

Every SI and PTC2 genome maps back to the exact tree it was built from (unit-tested for every
grammar). All randomness comes from one seeded NumPy generator, so a config and a seed reproduce a run.

## Parameter settings

| Parameter | Value | Rationale |
|---|---|---|
| Population / generations | 500 / 50 (Vladislavleva-4 and multiplexer: 1,000) | Nicolau (2017); Koza (1992) |
| Tournament / crossover / mutation / elitism | 1% / 0.5 / 1 per used length / 1% | Nicolau (2017), Table 2 |
| Wrapping, codon range | off, [0, 65536) | Nicolau (2017); avoids mod bias |
| Max derivation depth | 30 | Bounds evaluation time; set before the experiments. Not part of Nicolau's setup |
| Runs | 100 per configuration, seeds 1000–1099 (sensitivity study: 30, seeds 1000–1029) | Nicolau (2017), Table 2 |
| Hill-climber restart | 2,000 stagnant evaluations | Stops the baseline being stuck for its whole budget |

## Initialiser calibration

Different grammars need different genome lengths, depths and sizes to describe the same programs, so
Nicolau (2017, §4 and Tables 3, 11–12) set each initialiser per grammar so that all of them sample the
same range of program sizes. We follow his rule. SI ramps from the grammar's minimum depth over three
depth levels (two for Vladislavleva-4, as he did). RND and RVD genomes are as long as the largest tree
within SI's maximum depth needs, and PTC2's target size ranges from the fewest to the most codons a
tree within that depth can use. PTC2 has no depth limit of its own, as in Nicolau's setup, and never
grows past its target size (unit-tested), so every method stays within the same range. The codon
counts are computed from each grammar by `Grammar.codon_range_within_depth`, and a unit test checks that
the configs match them.

| Problem | SI depths | RND / RVD genome length | PTC2 target size | Note |
|---|---|---|---|---|
| Keijzer-6 | 2–5 | 30 | 2–30 | Nicolau's three-level span |
| Vladislavleva-4 | 2–4 | 14 | 2–14 | Nicolau's two-level span for this problem |
| Santa Fe ant | 4–8 | 51 | 3–51 | Not in Nicolau; keeps the depths chosen on slide 14 (lesson 1) |
| 11-multiplexer | 2–5 | 67 | 2–67 | Identical to Nicolau's Multiplexer11-g2 |

Depths are in our units, where a production made only of terminals has depth 1; Nicolau counts one
level more (our 2–5 is his 3–6).

## Changes from Assignment 01

The design follows the presentation (slides 7–11). Small changes: settings the slides did not give
are fixed above; the code is grouped as one module per component (`initialisation.py`, `operators.py`,
`evolution.py`, `baselines.py`) instead of folders, and each problem's grammar sits next to its fitness code, which
made it easier to read without changing behaviour; there are
105 tests rather than the 93 on slide 11; to match Nicolau (2017), the initialisers are calibrated per grammar,
every configuration has 100 runs, PTC2 is his refined version and SI and PTC2 keep repeated programs (Assignment 01
used one setting for all problems, 30 runs, a depth-limited PTC2 and duplicate rejection in SI and PTC2); the
"Wilcoxon rank-sum" test is run as SciPy's Mann–Whitney U, which is the same test; and the hill
climber restarts after 2,000 evaluations without improvement, which the slides did not specify.

## References

- Derrac, J., García, S., Molina, D. and Herrera, F. (2011) 'A practical tutorial on the use of nonparametric
  statistical tests as a methodology for comparing evolutionary and swarm intelligence algorithms', *Swarm and
  Evolutionary Computation*, 1(1), pp. 3–18. doi:10.1016/j.swevo.2011.02.002
- Harper, R. (2010) 'GE, explosive grammars and the lasting legacy of bad initialisation', *IEEE Congress on
  Evolutionary Computation (CEC 2010)*, pp. 1–8. doi:10.1109/CEC.2010.5586336
- Holm, S. (1979) 'A simple sequentially rejective multiple test procedure', *Scandinavian Journal of Statistics*, 6(2),
  pp. 65–70.
- Keijzer, M. (2003) 'Improving symbolic regression with interval arithmetic and linear scaling', *EuroGP 2003*, LNCS
  2610, pp. 70–82. doi:10.1007/3-540-36599-0_7
- Koza, J.R. (1992) *Genetic Programming: On the Programming of Computers by Means of Natural Selection*. MIT Press.
- Langdon, W.B. and Poli, R. (1998) 'Why ants are hard', *Genetic Programming 1998*, pp. 193–201.
- Luke, S. (2000) 'Two fast tree-creation algorithms for genetic programming', *IEEE Transactions on Evolutionary
  Computation*, 4(3), pp. 274–283. doi:10.1109/4235.873237
- Mann, H.B. and Whitney, D.R. (1947) 'On a test of whether one of two random variables is stochastically larger than
  the other', *Annals of Mathematical Statistics*, 18(1), pp. 50–60. doi:10.1214/aoms/1177730491
- Nicolau, M. (2017) 'Understanding grammatical evolution: initialisation', *Genetic Programming and Evolvable
  Machines*, 18, pp. 467–507. doi:10.1007/s10710-017-9309-9
- O'Neill, M. and Ryan, C. (2001) 'Grammatical evolution', *IEEE Transactions on Evolutionary Computation*, 5(4), pp.
  349–358. doi:10.1109/4235.942529
- Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in Chorus', *EuroGP 2003*, LNCS 2610, pp. 394–403. doi:
  10.1007/3-540-36599-0_37
- Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in grammatical evolution', *GECCO 2003 Bird of a Feather
  Workshops*, pp. 142–145.
- Ryan, C., Collins, J.J. and O'Neill, M. (1998) 'Grammatical evolution: evolving programs for an arbitrary language',
  *EuroGP'98*, pp. 83–96. doi:10.1007/BFb0055930
- Vargha, A. and Delaney, H.D. (2000) 'A critique and improvement of the CL common language effect size statistics of
  McGraw and Wong', *Journal of Educational and Behavioral Statistics*, 25(2), pp. 101–132. doi:
  10.3102/10769986025002101
- Vladislavleva, E.J., Smits, G.F. and den Hertog, D. (2009) 'Order of nonlinearity as a complexity measure for models
  generated by symbolic regression via Pareto genetic programming', *IEEE Transactions on Evolutionary Computation*, 13
  (2), pp. 333–349. doi:10.1109/TEVC.2008.926486
- White, D.R. et al. (2013) 'Better GP benchmarks: community survey results and proposals', *Genetic Programming and
  Evolvable Machines*, 14, pp. 3–29. doi:10.1007/s10710-012-9177-2
