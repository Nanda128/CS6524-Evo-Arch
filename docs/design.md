# GE-Init: Design Documentation

GE-Init is a Grammatical Evolution (GE) system we wrote from scratch in Python. We use it to test
whether the way GE builds its initial population affects how well it searches. We compare four
initialisers (RND, RVD, SI and PTC2) on four benchmarks: Keijzer-6 and Vladislavleva-4 (regression),
the Santa Fe ant (control) and the 11-multiplexer (Boolean logic). In the main comparison, the methods use the same seeds, grammar and evaluation budget
for each problem. We took the settings, run counts and calibration approach from Nicolau [1] as references for the
main study. The comparison uses project-specific grammars and fitness settings.

Each problem is defined by a grammar and a fitness function, and the engine, operators and
initialisers do not depend on which problem is being run. An individual is a list of integer codons.
The mapper turns it into a program using the grammar, and the problem scores the program (lower is
better, 0 is perfect). We used Python because we both know it well, and NumPy lets us score a program
on the whole data set in one call. We did not use an EA framework; NumPy, SciPy, statsmodels, pandas,
matplotlib and PyYAML handle maths, statistics, analysis, plots and configs. Results and analysis are in the
[test report](test_report.md); how to run everything is in the [README](../README.md).

## Architecture

```mermaid
flowchart LR
    cfg[experiments/configs/*.yaml] --> config[config.py] --> runner[experiments/run.py]
    bnf[ge_init/problems/*.bnf] --> grammar[grammar.py]
    grammar --> mapping[mapping.py] & init[initialisation.py] & runner
    mapping --> init & evolution[evolution.py] & base[baselines.py]
    init --> evolution & base
    ops[operators.py] --> evolution & base
    problems[ge_init/problems/] --> eval[evaluation.py] --> evolution & base
    problems --> runner
    runner --> evolution & base --> json[(results/**/seed_*.json)] --> analysis[experiments/analyse.py + ge_init/stats.py]
    problems --> analysis
    analysis --> reports[(reports/ tables + figures)]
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

| Component      | Design                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Why / source                                                                                                                                                                                                                            |
|----------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Representation | Variable-length list of integer codons in [0, 65536)                                                                                                                                                                                                                                                                                                                                                                                                                                           | Ryan, Collins and O'Neill [2]; 16-bit codons make mod bias negligible (with 8-bit codons and 11 choices, some choices would be 4% more likely; with 16-bit codons, under 0.02%)                                                         |
| Mapping        | Expand the left-most non-terminal; choose alternative `codon mod k`; single-choice rules use no codon; wrapping off; codons run out or depth > 30 → invalid (fitness ∞)                                                                                                                                                                                                                                                                                                                        | Ryan et al. [2]; no codon for single-choice rules and worst fitness for invalids as in Nicolau [1, §2.1]; wrapping off as in Nicolau [1, Table 2], so RND's invalid individuals stay visible                                            |
| Fitness        | Keijzer-6, Vladislavleva-4: training RMSE (test RMSE reported, never selected on). Santa Fe ant: food left of 89 in 400 steps. 11-multiplexer: wrong cases out of 2,048. Protected `pdiv`, `psqrt`, `plog`                                                                                                                                                                                                                                                                                     | Keijzer [3]; Vladislavleva et al. [4]; ant as in Langdon and Poli [9, Table 1] but with 400 steps instead of 600 (our choice); multiplexer cases as in Nicolau [1, Table 4]. No linear scaling [3], to keep the initialisers comparable |
| Initialisation | **RND**: random fixed-length genomes. **RVD**: like RND, but invalid or duplicate programs are redrawn. **SI**: ramped half-and-half derivation trees over a range of depths. **PTC2**: Nicolau's refined PTC2, which grows a tree towards a randomly drawn size and only picks a recursive production if the tree can still be finished within that size. SI and PTC2 trees are encoded as codons with a 50% random tail. All four are calibrated per grammar (see *Initialiser calibration*) | RND: Ryan et al. [2]; RVD: Nicolau [1, §3.5]; SI: Ryan and Azad [5], [6]; PTC2: Luke [7], Harper [8], Nicolau [1, §3.3]; 50% tail: Nicolau [1, Table 2]                                                                                 |
| Selection      | Tournament, size 1% of the population; invalid individuals (fitness ∞) lose to any valid one                                                                                                                                                                                                                                                                                                                                                                                                   | Nicolau [1, Table 2]                                                                                                                                                                                                                    |
| Crossover      | Effective one-point, p = 0.5: each parent is cut inside the part of the genome the mapper actually read                                                                                                                                                                                                                                                                                                                                                                                        | Rate from Nicolau [1, Table 2]; the paper does not give the crossover type, so effective one-point is our choice                                                                                                                        |
| Mutation       | Int-flip on the used codons, rate 1 / used length (about one change per child)                                                                                                                                                                                                                                                                                                                                                                                                                 | Nicolau [1, Table 2] gives 1 / *l* with *l* the genotype length; applying it to the used part only is our interpretation                                                                                                                |
| Replacement    | Generational with 1% elitism                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Nicolau [1, Table 2]; the best individual always survives                                                                                                                                                                               |
| Termination    | 50 generations; no early stopping (evaluations-to-target is read from the best-so-far trace)                                                                                                                                                                                                                                                                                                                                                                                                   | Fixed budget within each main comparison                                                                                                                                                                                                               |
| Budget         | 25,250 evaluations (population 500) or 50,500 (population 1,000); every evaluation counts, including cache hits                                                                                                                                                                                                                                                                                                                                                                                | Methods that produce more duplicates would otherwise get extra search for free                                                                                                                                                          |
| Baselines      | Random search and a (1+1) hill climber that accepts equal-or-better neighbours and restarts after 2,000 evaluations without improvement, both sampling programs with PTC2 at the same budget                                                                                                                                                                                                                                                                                                   | Langdon and Poli [9] found other searches barely beat random search on the ant                                                                                                                                                          |

SI and PTC2 keep duplicate programs, as in Nicolau's main experiments. He also tried versions that
reject duplicates (SIVD and PTC2VD), which did slightly worse [1, §5.6]. Our tests check that every SI
and PTC2 genome maps back to the exact tree it was built from, for every grammar. All randomness
comes from one seeded NumPy generator, so rerunning a config with the same seed gives the same result.

## Worked examples and figures

These six pictures explain the parts of the system that are hardest to describe in words. The three
drawn figures and the PTC2 table are produced by [`figures/make_design_figures.py`](figures/make_design_figures.py)
(`python docs/figures/make_design_figures.py`), which runs the project's own operators and initialiser code, so they
cannot drift from the implementation.

### 1. Mapping a genome to a program

Grammar (the Santa Fe ant grammar, `ge_init/problems/santa_fe_ant.bnf`):

```
<code>      ::= <line> | <code> <line>
<line>      ::= <condition> | <action>
<condition> ::= if_food_ahead(<code>, <code>)
<action>    ::= left() | right() | move()
```

Genome `[7, 4, 1, 1, 2, 4, 1, 5, 4, 1, 3, 9, 9]`. The mapper always expands the left-most non-terminal, and picks
alternative `codon mod k`, where `k` is the number of alternatives for that rule.

| Step | Left-most non-terminal | Codon read | `codon mod k` | Expansion |
|------|------------------------|------------|---------------|-----------|
| 1 | `<code>` | 7 | 7 mod 2 = 1 | `<code> <line>` |
| 2 | `<code>` | 4 | 4 mod 2 = 0 | `<line>` |
| 3 | `<line>` | 1 | 1 mod 2 = 1 | `<action>` |
| 4 | `<action>` | 1 | 1 mod 3 = 1 | `right()` |
| 5 | `<line>` | 2 | 2 mod 2 = 0 | `<condition>` |
| 6 | `<condition>` | **none** (one alternative) | – | `if_food_ahead(<code>, <code>)` |
| 7 | `<code>` | 4 | 4 mod 2 = 0 | `<line>` |
| 8 | `<line>` | 1 | 1 mod 2 = 1 | `<action>` |
| 9 | `<action>` | 5 | 5 mod 3 = 2 | `move()` |
| 10 | `<code>` | 4 | 4 mod 2 = 0 | `<line>` |
| 11 | `<line>` | 1 | 1 mod 2 = 1 | `<action>` |
| 12 | `<action>` | 3 | 3 mod 3 = 0 | `left()` |

The program is `right() if_food_ahead(move(), left())`. Three things to notice:

- **Step 6 uses no codon.** A rule with a single alternative has nothing to choose, so it consumes nothing.
- **Only 11 of the 13 codons were read.** The last two (`9, 9`) are the unused tail. The mapper reports
  `used_codons = 11`, and crossover and mutation only touch codons before that point (figure 4).
- **Running out of codons makes the individual invalid.** With only the first 8 codons, step 10 has a `<code>` to
  expand and no codon left. Wrapping is off, so the individual is invalid and gets fitness ∞. The same happens if the
  tree goes deeper than 30.

I checked this trace against `map_genome_to_phenotype` (valid, 11 codons used; truncated genome invalid).

### 2. The four initialisers

```mermaid
flowchart TD
    subgraph Genome["RND and RVD: start from a random genome"]
        direction TB
        r1["Draw L random codons in 0..65535<br/>(L set per grammar, see Initialiser calibration)"] --> r2[Map to a program]
        r2 --> r3{"RVD only:<br/>invalid or duplicate?"}
        r3 -- yes --> r1
        r3 -- no --> r4[Keep]
        r2 -. RND keeps everything .-> r4
    end
    subgraph Tree["SI and PTC2: start from a derivation tree"]
        direction TB
        t1["SI: pick a depth from the ramp, build a full or grow tree<br/>PTC2: draw a target size, grow a tree towards it"] --> t2[Derivation tree]
        t2 --> t3["Encode: one codon for every rule with more than one alternative<br/>(codon mod k equals the choice made)"]
        t3 --> t4["Append a random tail, 50% of the encoded length"]
        t4 --> t5[Mapping this genome rebuilds exactly the same tree]
    end
```

RND and RVD sample genomes, so many are invalid or duplicates (RVD redraws those). SI and PTC2 sample trees, so every
individual is valid by construction, and the genome is just the tree written down as codons.

![Generation-0 invalid rate and program size per initialiser](figures/initialiser_generation0.png)

Figure data are the generation-0 means in `reports/results_summary.md` (section 4), over 100 runs per method.
RND starts with 52–70% invalid individuals (Keijzer-6 51.9%, Vladislavleva-4 56.6%, Santa Fe ant 58.7%, multiplexer
69.9%); the other three start with none. RND's valid programs are also the smallest (3.3 nodes on the multiplexer
against 34.5 for PTC2), so the starting populations differ in what they contain, not only in how many are valid.
Whether that changes the final result is what the results overview below shows.

### 3. PTC2 growth with the minimum-expansion reserve

Refined PTC2 [1, §3.3] grows a tree towards a target size by repeatedly expanding a random open branch. Every open
branch still needs a minimum number of expansions to become terminals. That is the **reserve**. A recursive
production, which would make the tree bigger, is allowed only if the expansions used so far, its own minimum, and the
reserve of every other open branch all fit within the target.

Minimum expansions to finish in the ant grammar: `<action>` 1, `<line>` 2, `<code>` 3, `<condition>` 7.
Target size 8, random seed 0 (printed by the figure script):

| Step | Open branch expanded | Budget for it | Recursive choice allowed | Production chosen | Reserve | Open branches left |
|---|---|---|---|---|---|---|
| 1 | `<code>` | 8 | `<line>`, `<code> <line>` | `<code> <line>` | 5 | `<code>`, `<line>` |
| 2 | `<line>` | 4 | none | `<action>` | 4 | `<code>`, `<action>` |
| 3 | `<action>` | 3 | none | `left()` | 3 | `<code>` |
| 4 | `<code>` | 5 | `<line>` | `<line>` | 2 | `<line>` |
| 5 | `<line>` | 4 | none | `<action>` | 1 | `<action>` |
| 6 | `<action>` | 3 | none | `left()` | 0 | none |

*Budget for it* is the target minus expansions used, minus the reserve of the *other* open branches. In step 2 the
`<line>` branch has a budget of 4, but choosing `<condition>` would need 8 more expansions, so only the
non-recursive `<action>` is allowed. That check is what stops the tree overshooting its target. The tree ends at 6
expansions, under the target of 8; the ant grammar cannot build a tree of exactly that size. The earlier PTC2 had no
reserve and overshot (up to 109 codons against a target of 67 on the multiplexer, see C4).

### 4. Effective crossover and mutation

![Effective one-point crossover and int-flip mutation on example genomes](figures/crossover_mutation.png)

Blue codons were read by the mapper, grey ones were not. Crossover cuts each parent at a random point inside its own
blue region and swaps the tails (orange from parent A, green from parent B). Mutation replaces each blue codon with a
random one with probability 1 / used length. The figure applies the real `effective_one_point_crossover` and
`integer_flip_mutation` functions with a fixed seed. The script asserts the children it draws are what the operator
returns.

### 5. Results overview

The convergence figure and the summary tables come from `experiments/analyse.py`; the effect-size heatmap restates
the report's table 2 as a picture.

![Median best-so-far fitness with interquartile band, all methods, all four benchmarks](../reports/figures/convergence.png)

![A12 effect size of each initialiser against GE-RND](figures/initialiser_effect_sizes.png)

A12 is the probability that a run of the method beats a run of GE-RND; 0.5 means no difference. After Holm
correction, only SI (A12 0.74) and PTC2 (0.75) on the 11-multiplexer differ from RND (Holm p < 0.001). Every other
initialiser/benchmark pair is not significant, with small or negligible effects. The heatmap is generated from
`reports/results_summary.md`, so it always matches the report.

### 6. Data flow of one run

```mermaid
flowchart LR
    cfg["YAML config<br/>(problem, method, variant, seed)"] --> job[Job]
    job --> exists{"seed_N.json<br/>already exists?"}
    exists -- yes --> skip[Skip: this is the resume rule]
    exists -- no --> rng["One seeded NumPy generator"]
    rng --> algo["GE, random search or hill climber<br/>(same grammar, same budget)"]
    algo --> rec["Run record<br/>best fitness and program, success flag,<br/>best-so-far trace, generation-0 diagnostics,<br/>generation history, settings, runtime"]
    rec --> file[("results/experiment/problem/<br/>method/variant/seed_N.json<br/>written atomically")]
    file --> load["analyse.py loads every file"]
    load --> tables["reports/results_summary.md"]
    load --> figs["reports/figures/*.png"]
```

Each run writes its own JSON file, written to a temporary file first and then renamed, so an interrupted experiment
never leaves a half-written result. Rerunning the same config skips any run whose file exists. The check uses the
file name only, so if you change a setting you must use a new results folder (see B3). The record holds the seed, the
full settings and the best-so-far trace, which is enough to reproduce the run and to read evaluations-to-target
without any early stopping.

## Parameter settings

| Parameter                                   | Value                                                                           | Rationale                                                                       |
|---------------------------------------------|---------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| Population / generations                    | 500 / 50 (Vladislavleva-4 and multiplexer: 1,000)                               | Nicolau [1, Table 2]                                                            |
| Tournament / crossover / mutation / elitism | 1% / 0.5 / 1 per used length / 1%                                               | Nicolau [1, Table 2]                                                            |
| Wrapping, codon range                       | off, [0, 65536)                                                                 | Nicolau [1, Table 2]; negligible mod bias                                       |
| Max derivation depth                        | 30                                                                              | Bounds evaluation time; set before the experiments. Not part of Nicolau's setup |
| Runs                                        | 100 per configuration, seeds 1000–1099 (sensitivity study: 30, seeds 1000–1029) | Nicolau [1, Table 2]                                                            |
| Hill-climber restart                        | 2,000 stagnant evaluations                                                      | Stops the baseline being stuck for its whole budget                             |

## Initialiser calibration

Different grammars need different genome lengths, depths and sizes to describe the same programs, so
Nicolau [1, §4.1 and Tables 3, 11–12] gives initialisation settings per grammar. We use SI's
depth range as a reference. RND and RVD genome lengths equal the largest codon count possible
within SI's maximum depth. The minimum and maximum codon counts at that depth set the bounds
for PTC2's target, which counts nonterminal expansions. Single-choice productions consume no
codon, so these calibrated settings do not guarantee identical realised tree sizes. PTC2 has no
separate initialisation depth limit below this project's global cap of 30.
`Grammar.codon_range_within_depth` computes these codon counts from each grammar, and a test checks
that the configs match.

| Problem         | SI depths | RND / RVD genome length | PTC2 target size | Note                                                           |
|-----------------|-----------|-------------------------|------------------|----------------------------------------------------------------|
| Keijzer-6       | 2–5       | 30                      | 2–30             | Nicolau's three-level span                                     |
| Vladislavleva-4 | 2–4       | 14                      | 2–14             | Nicolau's two-level span for this problem                      |
| Santa Fe ant    | 4–8       | 51                      | 3–51             | Not in Nicolau; keeps the depths chosen on slide 14 (lesson 1) |
| 11-multiplexer  | 2–5       | 67                      | 2–67             | Identical to Nicolau's Multiplexer11-g2                        |

Depths are in our units, where a production made only of terminals has depth 1; Nicolau counts one
level more (our 2–5 is his 3–6).

## Changes from Assignment 01

The design follows the presentation (slides 7–11), with these changes:

- Settings the slides did not give are now fixed (see the tables above).
- The code has one module per component (`initialisation.py`, `operators.py`, `evolution.py`,
  `baselines.py`) instead of folders, and each problem's grammar sits next to its fitness code. This
  is easier to read and does not change behaviour.
- There are 106 tests instead of the 93 on slide 11.
- To align with Nicolau [1], the initialisers are calibrated per grammar, the main ablation and
  baselines use 100 runs per configuration, PTC2 follows his refined version, and SI and PTC2
  keep duplicate programs. The earlier implementation used shared settings across benchmarks,
  30 runs, a lower PTC2 depth cap and duplicate rejection in SI and PTC2.
- The "Wilcoxon rank-sum" test is run with SciPy's Mann–Whitney U [10], which is the same test.
- The hill climber restarts after 2,000 evaluations without improvement. The slides did not specify this.

## References

The [test report](test_report.md) uses the same numbers. References [11]–[15] are cited only there.

1. Nicolau, M. (2017) 'Understanding grammatical evolution: initialisation', *Genetic Programming and Evolvable
   Machines*, 18, pp. 467–507. doi:10.1007/s10710-017-9309-9
2. Ryan, C., Collins, J.J. and O'Neill, M. (1998) 'Grammatical evolution: evolving programs for an arbitrary language',
   *EuroGP'98*, LNCS 1391, pp. 83–95. doi:10.1007/BFb0055930
3. Keijzer, M. (2003) 'Improving symbolic regression with interval arithmetic and linear scaling', *EuroGP 2003*, LNCS
   2610, pp. 70–82. doi:10.1007/3-540-36599-0_7
4. Vladislavleva, E.J., Smits, G.F. and den Hertog, D. (2009) 'Order of nonlinearity as a complexity measure for models
   generated by symbolic regression via Pareto genetic programming', *IEEE Transactions on Evolutionary Computation*, 13
   (2), pp. 333–349. doi:10.1109/TEVC.2008.926486
5. Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in Chorus', *EuroGP 2003*, LNCS 2610, pp. 394–403. doi:
   10.1007/3-540-36599-0_37
6. Ryan, C. and Azad, R.M.A. (2003) 'Sensible initialisation in grammatical evolution', *GECCO 2003 Bird of a Feather
   Workshops*, pp. 142–145.
7. Luke, S. (2000) 'Two fast tree-creation algorithms for genetic programming', *IEEE Transactions on Evolutionary
   Computation*, 4(3), pp. 274–283. doi:10.1109/4235.873237
8. Harper, R. (2010) 'GE, explosive grammars and the lasting legacy of bad initialisation', *IEEE Congress on
   Evolutionary Computation (CEC 2010)*, pp. 2602–2609. doi:10.1109/CEC.2010.5586336
9. Langdon, W.B. and Poli, R. (1998) 'Why ants are hard', *Genetic Programming 1998*, pp. 193–201.
10. Mann, H.B. and Whitney, D.R. (1947) 'On a test of whether one of two random variables is stochastically larger than
    the other', *Annals of Mathematical Statistics*, 18(1), pp. 50–60. doi:10.1214/aoms/1177730491
11. Derrac, J., García, S., Molina, D. and Herrera, F. (2011) 'A practical tutorial on the use of nonparametric
    statistical tests as a methodology for comparing evolutionary and swarm intelligence algorithms', *Swarm and
    Evolutionary Computation*, 1(1), pp. 3–18. doi:10.1016/j.swevo.2011.02.002
12. Holm, S. (1979) 'A simple sequentially rejective multiple test procedure', *Scandinavian Journal of Statistics*, 6
    (2),
    pp. 65–70.
13. O'Neill, M. and Ryan, C. (2001) 'Grammatical evolution', *IEEE Transactions on Evolutionary Computation*, 5(4), pp.
    349–358. doi:10.1109/4235.942529
14. Vargha, A. and Delaney, H.D. (2000) 'A critique and improvement of the CL common language effect size statistics of
    McGraw and Wong', *Journal of Educational and Behavioral Statistics*, 25(2), pp. 101–132. doi:
    10.3102/10769986025002101
15. White, D.R. et al. (2013) 'Better GP benchmarks: community survey results and proposals', *Genetic Programming and
    Evolvable Machines*, 14, pp. 3–29. doi:10.1007/s10710-012-9177-2

# Appendix: AI usage declaration

## Part A. Tools and scope

OpenAI Codex assisted with the literature check, documentation, Git organisation and validation described in Part B. Claude Code (Claude Opus 5.5) assisted with the later restructuring, calibration and results review described in Part C, items C1–C7. A later Claude Code session, running Claude Sonnet 5.5, added the worked examples and figures described in C8.

Codex work was carried out by MrMoody098. The Claude Code work in C1–C7 was carried out by Nanda128, with the resulting changes committed by the developer.

The commit messages were not annotated to flag AI assistance; they carry ordinary descriptive messages. This appendix is the record of which changes were AI-assisted and how they were validated.

## Part B. Codex activity supported by saved conversations

### B1. Literature and submission documentation

**Prompt.** "check the design settings against Nicolau and fill the literature gaps in the test report."

**Output.** Codex updated the README, design document and test report. It checked the shared settings in Table 2 and the grammar-specific settings in Tables 11–12. The report uses Harper's abstract for its qualitative summary.

**Kept.** The literature comparison and citations as proposed. **Changed.** Minor wording edits during review. **Rejected.** None. **Validated.** The settings were checked against Tables 2, 11 and 12 of the paper.

### B2. Repository organisation and documentation

**Prompt.** "group the existing documentation into a logical order and consolidate the appendix."

**Output.** Codex reviewed the repository layout and documentation and consolidated the appendix and supporting documents. The implementation commits (`805001d`–`1e93aa3`) predate this review; the documentation commits follow it.

**Kept.** The documentation structure. **Changed.** None. **Rejected.** None. **Validated.** The documentation commit history matches the repository record.

### B3. Reproducibility and reporting checks

**Prompt.** "run a smoke experiment and generate the report and figures."

**Output.** The session recorded 83 passing tests on the earlier implementation. A later workflow review ran a 48-job smoke experiment and generated the report and figures. Changing the crossover probability and reusing the output directory caused the runner to skip all 48 jobs, exposing a filename-only resume check.

**Kept.** The smoke workflow as a manual check. **Changed.** None. **Rejected.** None. **Validated.** The 83 tests and the 48-job skip were reproduced in the session.

### B4. Historical snapshot checks and declaration cleanup

**Prompt.** "run the tests against an exported copy of `1e93aa3` and check resume behaviour."

**Output.** On 4 December, Codex ran 83 tests against the exported snapshot. A separate resume check ran one job on the first invocation and zero on the second, exercising skipping an existing result file. A later declaration edit moved the appendix into this document in `ee4a3fb`.

**Kept.** The snapshot and resume checks. **Changed.** None. **Rejected.** None. **Validated.** The 83 tests passed and the resume check behaved as recorded.

### B5. Technical explanations

**Prompt.** "explain the project for the viva" and later "explain Mann–Whitney U, Holm correction, A12 and the convergence results."

**Output.** Codex produced explanation sessions covering the project overview and the statistical tests.

**Kept.** The explanations as reference material. **Changed.** None. **Rejected.** None. **Validated.** Not applicable; these were explanation-only sessions.

### B6. Grammar parsing, genotype mapping and mapper tests

**Prompt.** Build a small Grammatical Evolution system from scratch in Python. Read grammars from BNF files and turn integer genomes into programs using modulo production selection. Disable wrapping and handle invalid mappings. Implement tournament selection, one-point crossover, integer mutation, and elitism.

**Output.** Commit `805001d` added grammar parsing, genotype mapping and mapper tests.

**Kept.** The mapper and tests as proposed. **Changed.** None. **Rejected.** None. **Validated.** The mapper tests pass.

### B7. Benchmarks and fitness tests

**Prompt.** Add Keijzer-6, Vladislavleva-4, the Santa Fe ant trail, and the 11-bit multiplexer. Define the fitness function for each problem and use fixed data or exhaustive inputs where appropriate. Add random search and a restart hill climber, using the same evaluation budget as GE for each benchmark.

**Output.** Commit `b0f0330` added Keijzer-6, Vladislavleva-4, Santa Fe ant and 11-multiplexer, with their grammars and fitness tests.

**Kept.** The four benchmarks and their fitness tests. **Changed.** None. **Rejected.** None. **Validated.** The benchmark fitness tests pass.

### B8. Four initialisation strategies

**Prompt.** I want to compare four ways of creating the starting population. Implement standard random initialisation, random initialisation that rejects invalid and duplicate programs, sensible initialisation using ramped full and grow, and a depth-limited PTC2 variant. Record invalid candidates, duplicates, tree sizes, and depths so I can compare the starting populations.

**Output.** Commit `b39dafb` added four initialisation strategies (RND, RVD, SI and PTC2) and round-trip tests.

**Kept.** The four initialisers as proposed. **Changed.** None. **Rejected.** None. **Validated.** The round-trip tests pass.

### B9. Evolutionary engine and diagnostics

**Prompt.** Build the evolutionary engine, random search, hill climbing, run records and diversity diagnostics on top of the mapper and initialisers.

**Output.** Commit `9d2a7d8` added the evolutionary engine, random search, hill climbing, run records and diversity diagnostics.

**Kept.** The engine and diagnostics as proposed. **Changed.** None. **Rejected.** None. **Validated.** The engine tests pass.

### B10. Experiment configuration and runner

**Prompt.** Make the experiments reproducible with YAML configs. Run the initialiser comparison, the baseline comparison, and a parameter sensitivity study using 30 seeds per configuration. Run jobs in parallel, save each completed run to its own JSON file, and allow interrupted experiments to resume. Add a small smoke-test config.

**Output.** Commit `61d04f0` added YAML experiment configuration, parallel runner and result-file resume.

**Kept.** The configs and runner as proposed. **Changed.** None. **Rejected.** None. **Validated.** The smoke-test config runs.

### B11. Statistical helpers, report generation and plots

**Prompt.** Read the saved runs and generate Markdown tables and plots. Report final fitness, success rates, evaluations to target, and population diversity. Plot median convergence with an interquartile band. Compare methods using Kruskal–Wallis, Mann–Whitney U with Holm correction, and Vargha–Delaney A12.

**Output.** Commit `a225c82` added statistical helpers, report generation and plots.

**Kept.** The analysis pipeline as proposed. **Changed.** None. **Rejected.** None. **Validated.** The report and figures are generated from the saved runs.

### B12. Main-ablation result snapshot

**Prompt.** Save a snapshot of the main-ablation result files for the report.

**Output.** Commit `f89d50f` saved a snapshot of 375 main-ablation result files.

**Kept.** The result snapshot. **Changed.** None. **Rejected.** None. **Validated.** The snapshot contains 375 result files.

### B13. Documentation and published comparisons

**Prompt.** Test the genome mapper against a worked example, verify that generated trees map back to the same programs, check benchmark fitness on known solutions, and confirm that seeded runs are reproducible and respect their evaluation budgets. Document how to run everything and cite the published settings and figures used for comparison.

**Output.** Commit `1e93aa3` added the README, design documentation and test report with published comparisons.

**Kept.** The documentation as proposed. **Changed.** None. **Rejected.** None. **Validated.** The historical snapshot had 83 passing tests.

Codex directly edited `README.md`, `docs/design.md` and `docs/test_report.md` during documentation review.

#### Automated coverage gaps identified in the audit

The smoke and resume checks above were manual integration checks. The current test suite checks calibration, the shared evaluation budget, statistics helpers, number formatting and late-run improvement. The audit found no dedicated automated coverage for an interrupted run followed by resume, job counts across all YAML configs, complete report and figure generation, the convergence quartile helper, Kruskal–Wallis, or direct assertions on population-summary and run-record fields. The baseline budget test does not independently check random search's best-so-far selection or the hill climber's acceptance rule. The hill climber accepts ties and improvements.

## Part C. Claude Code (Claude Opus 5.5): restructuring, matching Nicolau [1] and the rerun

Late in the project we used Claude Code, Anthropic's coding agent, running Claude Opus 5.5 in our repository. Claude-assisted changes are in commits `61350c4` (restructure and Mann–Whitney fix), `9175dc8` (calibration, refined PTC2, 100 runs) and `814b181` (convergence section). Claude also authored `ce31b44` (demo study guide). The other three commits were committed by the developer from Claude-assisted changes.

### C1. Restructure the codebase for readability

**Prompt.** The saved Claude session summary records: "not yet i need a suggestion not based on the slides that is the best way to structure this codebase you can merge things together ect i dont car just it needs to be in a way that its easy to understand everything and show off". The transcript records the follow-up "yes please" approving the restructure.

**Output.** A file map that merges modules by EA concept: `mapper.py` + `individual.py` → `mapping.py`; `derivation_tree.py` + `initialisers.py` → `initialisation.py`; `engine.py` → `evolution.py` (algorithm registry moved to `experiments/run.py`); `run_record.py` into `evaluation.py`; `safe_math.py` into `symbolic_regression.py`; grammars and data next to their problem; configs and scripts under `experiments/`; module docstrings, `demo.py` and the README reading guide.

**Kept.** The module grouping. `base_problem.py` stayed separate to avoid a circular import.

**Validated.** The session recorded matching results for the 48 smoke runs before and after restructuring, with runtime excluded from the comparison. The first test run after restructuring had 97 passes and one pre-existing Mann–Whitney failure. C2 records the follow-up fix.

### C2. Fix the failing Mann–Whitney test

**Prompt.** "fix the failing test".

**Output.** The saved test run showed a NaN p-value for the all-tied case. `ge_init/stats.py::mann_whitney` now returns p = 1 and A12 = 0.5 in that case (no evidence of a difference).

**Kept.** As proposed. **Validated.** The previously failing test passes; `test_statistics.py` checks the tied case.

### C3. Compare our setup with Nicolau [1] and match it

**Prompts.** "what did nicolau do" (we supplied the paper's PDF); "is there even anything novel about our project"; "fix the things that needed to be fixed partically match our number runs to nicalaus and the paramerts so its direct,y comparible".

**Output.** A section-by-section comparison with the paper (Table 2, §3.3, §4.1, Tables 3, 6, 11 and 12) showing that we used 30 runs instead of 100, one initialiser setting for all problems instead of per-grammar calibration, the original PTC2 instead of his refined version, and duplicate removal in SI and PTC2, unlike his main experiments. It then changed the main ablation and baseline configs to 100 runs per configuration (seeds 1000–1099) and added `Grammar.codon_range_within_depth`, which applies his calibration rule (RND/RVD genome length and PTC2's size range from the codons a tree within SI's maximum depth can use).

**Kept.** 100 runs per main-ablation and baseline configuration, and the calibration. **Rejected.** Suggestions for extra novel features (no time to evaluate them), and a 200-generation rerun, which we stopped because it was too slow; the report lists the missing 100-generation extension as a limitation instead.

**Validated.** `test_multiplexer_calibration_reproduces_nicolau` checks that our multiplexer grammar gives exactly his Mux11-g2 settings (depths 3/6 in his units, genome length 67, PTC2 2–67); hand-counted codon ranges on the slide-3 grammar; a test that every main-ablation config is calibrated to the same size range; and a check against the Keijzer-6 and Vladislavleva-4 data specifications in Table 4.

### C4. Validate the changes against the paper: refined PTC2 and duplicates

**Prompts.** "please validate your own thinking here and ensure that the change we made were essential", "i mean against the paper", "is this change essential".

**Output.** Two further mismatches. Our PTC2 overshot its target size (up to 109 codons against a target of 67 on the multiplexer), unlike Nicolau's refined PTC2 (§3.3), which reserves the minimum expansions every open branch still needs. And SI and PTC2 rejected duplicate programs, which in his paper is the separate SIVD/PTC2VD variant (§5.6). Claude added minimum-expansion labels to `grammar.py`, rewrote `build_ptc2_tree` as the refined PTC2 with no depth limit of its own, and set `reject_duplicate_phenotypes: false` for SI and PTC2.

**Changed.** The first version still overshot on Vladislavleva-4 through `<var> → <const>`; it now prefers a non-recursive production that fits the remaining budget, which is our interpretation where the paper is silent. A size test was relaxed for small targets, because the ant grammar cannot make every size (3 or 6+ expansions, not 5). The SI and PTC2 runs made before this fix were discarded and rerun.

**Validated.** `test_ptc2_stays_within_its_target_size_and_depth_limit` (never above target, mean at least 75% of it for targets of 20 or more), `test_minimum_expansions_match_hand_counts` (Keijzer-6 values checked by hand), and an empirical check that all four initialisers stay within the calibrated size range on every grammar.

### C5. Add the convergence and run-outcome section to the analysis

**Prompt.** "surely tahat should have been in the actual code ?" (about one-off numbers the report quoted that no script in the repository produced).

**Output.** `run_outcomes_section` in `experiments/analyse.py`: per problem and method, the runs still improving in the last 10 generations, solve counts, median best-program size and, for regression, runs no better than the constant predictor (the training mean); plus `improved_in_last_generations` and its unit test.

**Changed.** Claude's first draft crashed on the smoke test, because baseline runs have no generation history, and listed long one-off programs in its notes. Both were fixed before use: only GE runs are counted, and only programs found by several runs are listed.

**Validated.** The session recorded 106 passing tests and a smoke report containing the new section. The session also compared the generated values against an earlier calculation on the full run data.

### C6. Check the results and the report

**Prompts.** "please ensure the task was completed correctlt", "please check the actual results to see that nothing looks fishy".

**Output.** The session checked 3,000 runs: 1,600 main-ablation, 800 baseline and 600 sensitivity runs. It checked the main-ablation evaluation budgets, success flags and best-so-far traces. It recorded matching GE-RND and GE-RVD results from the two machines and found that all 60 default sensitivity runs matched their same-seed main-ablation GE-RVD runs. It compared the report with the generated summary.

**Changed.** Two statements in the test report were wrong and were corrected: the old PTC2 started from programs three (not five) to fourteen times larger than RND's, and SI, not RVD, had the second-best generation-0 programs on the multiplexer.

**Validated.** The numbers in the report were checked against the generated results (see above).

### C7. Documentation edits

**Prompt.** "update the README, the declaration document and the test report to match the final setup."

**Output.** Claude wrote edits to `README.md`, this document (the initialiser calibration section, parameter rows and changes from Assignment 01) and `docs/test_report.md` (setup, limitations and the comparison with Nicolau).

**Kept.** The edits, after our review and corrections. **Validated.** The report numbers were checked against the generated results (C6).

### C8. Worked examples and figures in this document

**Prompts.** "is there any nice diagrams in our design.md that woul help" and "is there anything else that would be nice". Claude proposed six visuals; the follow-up approved all of them by pasting the list: "A grammar-mapping walkthrough … A comparison of the four initialisers … A crossover and mutation picture … A PTC2 growth diagram … A results overview … A data-flow diagram of one run's JSON", with "you can add a declaration for this prompt also in the design.md". This session ran Claude Sonnet 5.5, not Opus 5.5, and it was run by MrMoody098, who committed its changes as `ea88e8c`.

**Output.** The section "Worked examples and figures" in this document, and `docs/figures/make_design_figures.py` with three generated images (`crossover_mutation.png`, `initialiser_generation0.png`, `initialiser_effect_sizes.png`). The section holds a step-by-step mapping table on the Santa Fe ant grammar, a Mermaid diagram of the four initialisers, a step-by-step PTC2 trace, the crossover and mutation picture, the results overview (the existing `reports/figures/convergence.png` reused, plus a new A12 heatmap) and a Mermaid data-flow diagram of one run.

**Kept.** All six visuals. The mapping example is the ant grammar, because it has a single-choice rule (`<condition>`) and so shows the no-codon rule.

**Changed.** The two data figures read the tables in `reports/results_summary.md` instead of `results/`, because the local `results/` folder holds only the GE-RND, GE-RVD and sensitivity runs; the SI, PTC2 and baseline runs are not in this working copy. The PTC2 growth is a trace table, not a drawn tree, so every number in it is a value the real code produces. The crossover figure uses a fixed seed (19), picked so that the cuts fall mid-genome and exactly one used codon mutates. The generated figure does not claim anything about unused codons beyond what the operators do.

**Rejected.** Adding a unit test for the worked mapping example, because the document and README state a test count (106) and we did not want to change it at this stage.

**Validated.** The mapping trace was run through `map_genome_to_phenotype` (valid with 11 of 13 codons used; the 8-codon prefix is invalid). The figure script asserts that its crossover children equal the output of `effective_one_point_crossover`, that every mutated codon lies in the used region, and that its PTC2 trace builds the same program as `build_ptc2_tree`. Numbers quoted in the text (invalid rates, node counts, A12 values) were checked against the generated results summary. The Mermaid diagrams were not rendered by a Mermaid tool in the session, so they should be previewed once. The mapping example has no automated test, so it could go stale if the grammar file changes.
