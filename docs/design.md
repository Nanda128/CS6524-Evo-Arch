# GE-Init: Design Documentation

GE-Init is a Grammatical Evolution (GE) system we wrote from scratch in Python. We use it to test
whether the way GE builds its initial population affects how well it searches. We compare four
initialisers (RND, RVD, SI and PTC2) on four benchmarks: Keijzer-6 and Vladislavleva-4 (regression),
the Santa Fe ant (control) and the 11-multiplexer (Boolean logic). Each method runs with the same
seeds, grammar and evaluation budget. We took the settings, run counts and per-grammar calibration of
the initialisers from Nicolau [1] instead of tuning them, so our results can be compared with his.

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
| Termination    | 50 generations; no early stopping (evaluations-to-target is read from the best-so-far trace)                                                                                                                                                                                                                                                                                                                                                                                                   | Same budget for every run                                                                                                                                                                                                               |
| Budget         | 25,250 evaluations (population 500) or 50,500 (population 1,000); every evaluation counts, including cache hits                                                                                                                                                                                                                                                                                                                                                                                | Methods that produce more duplicates would otherwise get extra search for free                                                                                                                                                          |
| Baselines      | Random search and a (1+1) hill climber that accepts equal-or-better neighbours and restarts after 2,000 evaluations without improvement, both sampling programs with PTC2 at the same budget                                                                                                                                                                                                                                                                                                   | Langdon and Poli [9] found other searches barely beat random search on the ant                                                                                                                                                          |

SI and PTC2 keep duplicate programs, as in Nicolau's main experiments. He also tried versions that
reject duplicates (SIVD and PTC2VD), which did slightly worse [1, §5.6]. Our tests check that every SI
and PTC2 genome maps back to the exact tree it was built from, for every grammar. All randomness
comes from one seeded NumPy generator, so rerunning a config with the same seed gives the same result.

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
Nicolau [1, §4.1 and Tables 3, 11–12] set each initialiser per grammar so that all of them sample the
same range of program sizes. We follow his rule. SI ramps from the grammar's minimum depth over three
depth levels (two for Vladislavleva-4, as he did). RND and RVD genomes are as long as the largest tree
within SI's maximum depth needs, and PTC2's target size ranges from the fewest to the most codons a
tree within that depth can use. PTC2 has no depth limit of its own, as in Nicolau's setup, but it
never grows past its target size, so all four methods stay in the same size range.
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
- To match Nicolau [1], the initialisers are calibrated per grammar, every configuration has 100
  runs, PTC2 is his refined version, and SI and PTC2 keep duplicate programs. Assignment 01 used one
  setting for all problems, 30 runs, a depth-limited PTC2 and duplicate rejection in SI and PTC2.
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

## Appendix: AI usage declaration

### Part A. Tools and scope

We pair-programmed all of the code, so this declaration covers both of us. We used OpenAI Codex (GPT-6.2 Sol) to prepare
it from the repository. Codex drafted the 21 entries below from the
repository history: nine cover implementation or refinement work and twelve cover validation or
reporting. We do not have the session records from when the original code was written, so we cannot
say exactly how much AI was used at that stage.

### Part B. Implementation and validation record

**Prompt and output provenance.** The Prompt and Output fields are reconstructions based on the cited commits, because
we no longer have the original prompts and responses. The Kept field describes what the code does. A Rejected field
appears only where the code replaced or ruled out a real alternative. The source excerpts are committed code, and the
Recorded results fields summarise the documented checks.

**Paths.** All source and test paths are relative to the cited commit. The following files have since moved.

| Path in the cited commit             | Current path                                                                        |
|--------------------------------------|-------------------------------------------------------------------------------------|
| `ge_init/mapper.py`                  | [`ge_init/mapping.py`](../ge_init/mapping.py)                                       |
| `ge_init/engine.py`                  | [`ge_init/evolution.py`](../ge_init/evolution.py)                                   |
| `ge_init/analysis/statistics.py`     | [`ge_init/stats.py`](../ge_init/stats.py)                                           |
| `experiments/run_experiment.py`      | [`experiments/run.py`](../experiments/run.py)                                       |
| `tests/test_grammar_and_mapper.py`   | [`tests/test_grammar_and_mapping.py`](../tests/test_grammar_and_mapping.py)         |
| `tests/test_initialisers.py`         | [`tests/test_initialisation.py`](../tests/test_initialisation.py)                   |
| `tests/test_operators_and_engine.py` | [`tests/test_operators_and_evolution.py`](../tests/test_operators_and_evolution.py) |

### B1. Implement leftmost genome mapping

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you write the genome mapper? It needs to expand the leftmost symbol first. Only use up a codon when the
BNF rule actually has a choice. If the genome runs out halfway through, bail out instead of wrapping. Keep track of
depth and how many codons we actualy used.

**Output.** Use a stack for pending symbols and push the selected production's children in reverse order. Copy terminals
straight to the output. For a nonterminal, pick the sole production directly or index the alternatives using
`codon % len(productions)`. Return an invalid mapping if a choice needs a missing codon or a nonterminal exceeds the
depth limit. Return the joined terminals and the counters once the stack is empty.

**Kept.** The mapper consumes a codon only at a production choice. It uses the codon modulo the number of choices and
stops when the derivation is complete. Keeping the unused-tail example makes the difference between genome length and
used codons visible.

**Code excerpt from `ge_init/mapper.py`.**

```python
def map_genome_to_phenotype(
    genome: Sequence[int],
    grammar: Grammar,
    maximum_tree_depth: int | None = None,
) -> MappingResult:
    """Map a list of integer codons to a program using left-most derivation."""
    output_fragments: list[str] = []
    # Stack of (symbol text, is_nonterminal, depth). The top of the stack is the left-most
    # unexpanded symbol, so children are pushed in reverse order.
    symbols_still_to_expand: list[tuple[str, bool, int]] = [(grammar.start_symbol, True, 1)]
    next_codon_index = 0
    deepest_level_reached = 0
    nonterminals_expanded = 0

    while symbols_still_to_expand:
        symbol_text, is_nonterminal, depth = symbols_still_to_expand.pop()
        if not is_nonterminal:
            output_fragments.append(symbol_text)
            continue

        if maximum_tree_depth is not None and depth > maximum_tree_depth:
            return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)

        productions = grammar.productions_by_nonterminal[symbol_text]
        if len(productions) == 1:
            chosen_production = productions[0]
        else:
            if next_codon_index >= len(genome):
                return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)
            chosen_production = productions[genome[next_codon_index] % len(productions)]
            next_codon_index += 1

        nonterminals_expanded += 1
        if nonterminals_expanded > MAXIMUM_EXPANSIONS_WITHOUT_CODONS + len(genome):
            return _invalid_result(genome, deepest_level_reached, nonterminals_expanded)
        deepest_level_reached = max(deepest_level_reached, depth)

        for child in reversed(chosen_production.symbols):
            symbols_still_to_expand.append((child.text, child.is_nonterminal, depth + 1))

    return MappingResult(
        phenotype="".join(output_fragments),
        is_valid=True,
        used_codons=next_codon_index,
        derivation_tree_depth=deepest_level_reached,
        derivation_tree_nodes=nonterminals_expanded,
    )
```

**Rejected.** Wrapping depleted genomes, charging forced expansions a codon, and counting the unused tail as consumed.
Each changes the mapping or its reported statistics.

**Validated.** Ran the full `tests/test_grammar_and_mapper.py` file. The worked example checks four used codons, four
nonterminal expansions, and depth two. The tail test appends two unused codons.

**Recorded results.**

```text
[6, 4, 3, 7] -> x+x (4 codons used)
[6, 4, 3, 7, 99, 98] -> x+x (4 codons used)
14 passed
```

### B2. Implement Santa Fe ant fitness

**Source commit.** `b0f0330d140451e60d158ef6c296a252f75df572`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you put together the ant fitness function for this trail? The ant starts at the top left facing east.
Moves and turns each use up a step, and the grid wraps around. Start from the same trail each time. We're minimising so
I need food still on the trail as the score.

**Output.** Keep a fresh set of food cells for each evaluation. Wrap the row and column in `cell_ahead()` and consume a
step in `perform()`, including on a turn. Run the parsed instructions repeatedly until the food or step budget runs out.
Break if a pass uses no steps, then return the starting pellet count minus the amount eaten.

**Kept.** The benchmark scores pellets left uneaten. The trail has 89 pellets. A move-only program leaves 86 and a
turn-only program leaves all 89. The description retains the score as recorded and gives the pellets eaten separately.

**Implementation excerpt from `ge_init/problems/santa_fe_ant.py`.**

```python
    def training_fitness(self, phenotype: str) -> float:
        instructions = parse_ant_program(phenotype)
        simulation = AntSimulation(self.food_cells, self.grid_rows, self.grid_columns, self.step_limit)
        # Every grammar-generated program contains at least one action on every path,
        # so each pass through the program uses at least one step and the loop ends.
        while not simulation.is_finished():
            steps_left_before_this_pass = simulation.steps_left
            simulation.run_instructions(instructions)
            if simulation.steps_left == steps_left_before_this_pass:
                break  # defensive: a program with no actions would otherwise loop forever
        return float(len(self.food_cells) - simulation.food_eaten)
```

**Code excerpt from `tests/test_problems.py`.**

```python
def test_ant_that_only_moves_eats_the_three_pellets_in_its_row():
    assert create_problem("santa_fe_ant").training_fitness("move()") == 86.0


def test_ant_that_only_turns_eats_nothing():
    assert create_problem("santa_fe_ant").training_fitness("left()") == 89.0
```

**Validated.** Ran the full `tests/test_problems.py` file. The two examples use complete benchmark programs and test
their exact training fitness.

**Recorded results.**

```text
move(): 86.0 left uneaten (3 eaten)
left(): 89.0 left uneaten (0 eaten)
17 passed
```

### B3. Implement tree initialisation and genome encoding

**Source commit.** `b39dafbf0f9618e6ad2de808736450424dee125f`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** I need the tree builders to work with the same mapper as the random initialisers. Can we build the tree
first and then turn it into codons? For full vs grow keep the depth rules separate. Also check that nothing changes
after mapping the genome back.

**Output.** Build grammar derivation trees using full, grow, or PTC2 and then encode the chosen productions in leftmost
expansion order. For a rule with multiple alternatives, use a codon whose remainder equals the chosen production index.
Skip forced productions. Feed the encoded genome into the same mapper and compare the resulting phenotype with the
tree's terminal text.

**Kept.** Full initialisation reached each requested depth from 3 to 8 in the multiplexer example. Depth equality
applies to the full case here. Phenotype equivalence was checked separately for full, grow and PTC2 after encoding each
generated tree as a genome.

**Code excerpt from `tests/test_initialisers.py`.**

```python
def test_full_method_reaches_the_maximum_depth():
    grammar = ALL_GRAMMARS["multiplexer11"]
    rng = np.random.default_rng(2)
    for maximum_depth in range(3, 9):
        tree = build_full_or_grow_tree(grammar, maximum_depth, use_full_method=True, rng=rng)
        genome = encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng)
        assert map_genome_to_phenotype(genome, grammar).derivation_tree_depth == maximum_depth


def test_encoded_trees_map_back_to_the_same_program(grammar_name, builder):
    """Round trip (slide 9): every SI and PTC2 genome maps back to the exact tree it encodes."""
    grammar = ALL_GRAMMARS[grammar_name]
    rng = np.random.default_rng(42)
    for _ in range(100):
        if builder == "ptc2":
            tree = build_ptc2_tree(grammar, int(rng.integers(1, 60)), maximum_depth=10, rng=rng)
        else:
            tree = build_full_or_grow_tree(grammar, int(rng.integers(3, 9)), builder == "full", rng)
        genome = encode_tree_as_genome(tree, grammar, CODON_UPPER_BOUND, rng)
        mapping = map_genome_to_phenotype(genome, grammar)
        assert mapping.is_valid
        assert mapping.used_codons == len(genome)
        assert mapping.phenotype == tree_to_phenotype(tree)
```

**Validated.** Ran the full `tests/test_initialisers.py` file. The round-trip check covered four grammars and three
initialisation builders. Each parameter combination uses 100 seeded iterations.

**Recorded results.**

```text
Full initialiser depths checked: 3, 4, 5, 6, 7, 8
28 passed
```

### B4. Implement the GE loop and evaluation budget

**Source commit.** `9d2a7d8cf1ea40e5ce30de6f3b9d82edc3071bdc`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you wire up the actual GE run now? Start with the generated population, keep the elites and fill the
other slots with tournament-selected offspring. Cache fitness for repeats but keep the budget fair with the baselines.
It needs to give the same trace if I reuse the seed.

**Output.** Create one RNG per run and pass it to the initialiser and variation operators. Evaluate the full initial
population. In each generation, select elites, create only enough offspring to fill the vacant slots, evaluate those
offspring and keep a generation record. Map crossover offspring before mutation to find their effective codon length.
Put accounting and phenotype caching inside the evaluator and charge every evaluation request.

**Kept.** The evaluator increments the budget counter before deciding whether to reuse cached fitness, reject an invalid
individual, or score a new phenotype. The cache reduces scoring work. Each request still spends one evaluation.

**Implementation excerpt from `ge_init/engine.py`.**

```python
    for generation in range(1, settings.generations + 1):
        elites = select_elites(population, settings.elite_count)
        offspring = create_offspring(population, settings.population_size - len(elites), settings, grammar, rng)
        for child in offspring:
            evaluator.evaluate(child)
        population = generational_replacement_with_elitism(elites, offspring)
        generation_history.append({"generation": generation, "evaluations_used": evaluator.evaluations_used,
                                   **summarise_population(population)})
```

**Code excerpt from `ge_init/evaluation.py`.**

```python
def evaluate(self, individual: Individual) -> float:
    self.evaluations_used += 1
    if not individual.is_valid:
        fitness = math.inf
    elif individual.phenotype in self.fitness_by_phenotype:
        self.cache_hits += 1
        fitness = self.fitness_by_phenotype[individual.phenotype]
    else:
        fitness = self.problem.training_fitness(individual.phenotype)
        self.fitness_by_phenotype[individual.phenotype] = fitness
    individual.fitness = fitness
    individual.has_been_evaluated = True
    self._record_if_new_best(individual)
    return fitness
```

**Code excerpt from `tests/test_operators_and_engine.py`.**

```python
def test_evaluator_counts_cache_hits_and_invalid_individuals_against_the_budget():
    evaluator = FitnessEvaluator(create_problem("keijzer6"))
    first, repeat = individual_with_fitness(math.inf, "x"), individual_with_fitness(math.inf, "x")
    invalid = Individual(genome=[1], phenotype=None, is_valid=False, used_codons=1,
                         derivation_tree_depth=1, derivation_tree_nodes=1)
    evaluator.evaluate(first)
    evaluator.evaluate(repeat)
    evaluator.evaluate(invalid)
    assert evaluator.evaluations_used == 3
    assert evaluator.cache_hits == 1
    assert repeat.fitness == first.fitness
    assert invalid.fitness == math.inf
```

**Rejected.** Re-evaluating the preserved elites or charging only cache misses and valid mappings. Either would change
the configured evaluation budget.

**Validated.** Ran the full `tests/test_operators_and_engine.py` file, including the evaluator case, exact-budget checks
for GE and both baselines, and the same-seed reproducibility checks. The focused case evaluates a phenotype, the same
phenotype again, and an invalid individual.

**Recorded results.**

```text
evaluations_used == 3
cache_hits == 1
repeat.fitness == first.fitness
invalid.fitness == math.inf
18 passed
```

### B5. Implement resumable experiment runs

**Source commit.** `61d04f026d0f4d4c7ef949ab289e4ade5fce5698`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you make the YAML runner pick up after I stop a batch? There's a lot of seeds and I dont want to rerun
the ones that finished. One JSON file per job is fine. Make sure a partial write doesn't look like a finished run next
time.

**Output.** Derive a deterministic output path from each job and schedule jobs whose final paths are absent. Serialise a
completed result to a sibling temporary file and replace the final path when the write completes. Keep the existing path
on rerun so finished jobs are skipped.

**Kept.** Completed results are written to a temporary file and renamed to their final path. On startup, the runner only
schedules jobs whose final paths are absent. The command below exercises skipping a finished run. It does not exercise a
process interruption during a write.

**Code excerpt from `experiments/run_experiment.py`.**

```python
def run_one_job(job_and_output_path: tuple[RunJob, Path]) -> str:
    job, output_path = job_and_output_path
    problem, grammar = problem_and_grammar(job.problem_name, tuple(sorted(job.settings.problem_settings.items())))
    result = ALGORITHMS_BY_NAME[job.algorithm_name](problem, grammar, job.settings, job.seed)
    result.update(experiment=job.experiment_name, algorithm_label=job.algorithm_label, variant=job.variant_label)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(result))
    temporary_path.replace(output_path)  # atomic: a half-written file is never left behind
    return f"{job.problem_name:15s} {job.algorithm_label:13s} {job.variant_label:18s} seed {job.seed}: best {result['best_training_fitness']}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", type=Path)
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    parser.add_argument("--results", type=Path, default=Path("results"))
    arguments = parser.parse_args()

    all_jobs = load_experiment_jobs(arguments.config)
    jobs_to_run = [(job, job.result_path(arguments.results)) for job in all_jobs
                   if not job.result_path(arguments.results).exists()]
    print(f"{len(all_jobs)} runs in {arguments.config}; {len(all_jobs) - len(jobs_to_run)} already done; "
          f"running {len(jobs_to_run)} on {arguments.workers} workers", flush=True)

    started_at = time.perf_counter()
    with multiprocessing.Pool(arguments.workers) as pool:
        for finished_count, message in enumerate(pool.imap_unordered(run_one_job, jobs_to_run), start=1):
            elapsed = time.perf_counter() - started_at
            print(f"[{finished_count}/{len(jobs_to_run)} {elapsed:6.0f}s] {message}", flush=True)
```

**Rejected.** Writing directly to the final result file, which could leave a half-written result that looks finished.

**Validated.** In a temporary snapshot, reduced the smoke config to one Keijzer-6 GE-RND run, seed 1000, population 10,
and one generation. Ran the same command twice with one worker and the same results directory.

**Recorded results.**

```text
$ python experiments/run_experiment.py configs/review_resume.yaml --workers 1 --results review-results
1 runs in configs/review_resume.yaml; 0 already done; running 1 on 1 workers
[1/1      0s] keijzer6        GE-RND        default            seed 1000: best 2.716787068646266
$ python experiments/run_experiment.py configs/review_resume.yaml --workers 1 --results review-results
1 runs in configs/review_resume.yaml; 1 already done; running 0 on 1 workers
```

### B6. Implement Holm correction and A12 for minimisation

**Source commit.** `a225c824d1bdced2a3ed456fe33d054952866503`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you do the stats helpers for the comparisons? The order in the report has to stay the same after Holm.
For A12 lower fitness wins and ties count half, I keep getting that backwards.

**Output.** Sort the p-values while retaining their original indices. Multiply each by the number of hypotheses still at
or above its rank, cap at one, and carry forward the largest adjusted value. Write each result back to its original
position. For A12, compare each value from the first group with every value from the second. Return the share of lower
values plus half the share of ties.

**Kept.** The Holm check preserves the order of the comparisons after adjustment. The A12 example keeps the minimisation
direction explicit. The first sample has A12 of 1.0 when every value is lower than every value in the second sample.

**Implementation excerpt from `ge_init/analysis/statistics.py`.**

```python
def holm_adjusted_p_values(p_values: list[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values, returned in the original order.

    Sort ascending; the i-th smallest (0-based) is multiplied by (m - i); adjusted values
    are made non-decreasing and capped at 1. Reject where adjusted p < alpha.
    """
    number_of_tests = len(p_values)
    order = np.argsort(p_values)
    adjusted = [0.0] * number_of_tests
    running_maximum = 0.0
    for rank, original_position in enumerate(order):
        candidate = min(1.0, (number_of_tests - rank) * p_values[original_position])
        running_maximum = max(running_maximum, candidate)
        adjusted[original_position] = running_maximum
    return adjusted
```

**Code excerpt from `tests/test_statistics.py`.**

```python
def test_holm_correction_textbook_example():
    # p = 0.01, 0.04, 0.03 with m = 3: sorted 0.01*3=0.03, 0.03*2=0.06, 0.04*1=0.04 -> monotone 0.06
    assert holm_adjusted_p_values([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    # 0.5 * 2 = 1.0 caps at 1, and the next value cannot be smaller than that.
    assert holm_adjusted_p_values([0.5, 0.9]) == pytest.approx([1.0, 1.0])


def test_a12_for_minimisation():
    assert probability_first_is_better_a12([1, 2], [3, 4]) == 1.0
    assert probability_first_is_better_a12([3, 4], [1, 2]) == 0.0
    assert probability_first_is_better_a12([1, 2], [1, 2]) == 0.5
    # pairs: (1,1)=tie, (1,3)=win, (2,1)=loss, (2,3)=win -> (2 + 0.5) / 4
    assert probability_first_is_better_a12([1, 2], [1, 3]) == pytest.approx(0.625)
```

**Validated.** Ran the full `tests/test_statistics.py` file. The Holm example was also checked by hand. Sorting the
input gives 0.01, 0.03 and 0.04. Scaling by 3, 2 and 1 and taking cumulative maxima gives 0.03, 0.06 and 0.06.

**Recorded results.**

```text
Holm([0.01, 0.04, 0.03]) -> [0.03, 0.06, 0.06]
A12([1, 2], [3, 4]) -> 1.0
A12([3, 4], [1, 2]) -> 0.0
6 passed
```

### B7. Verify the documented test count

**Source commit.** `1e93aa3a1883ba3b84549c22d1ad3236d4b6e5eb`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** The test report says 83 tests for this version. Can you check the actual commit? Running the current branch
would give me a different number.

**Output.** Export the named revision and run `python -m pytest -q tests` from its root. The recorded result for that
snapshot is 83 passing tests.

**Kept.** The historical `docs/test_report.md` reports 83 passing tests. The number applies to this snapshot and can
change as new tests are added.

**Validated.** Reran the entire test suite in a temporary export of this commit and reproduced the documented count.

**Recorded results.**

```text
$ python -m pytest -q tests
83 passed in 11.76s
```

### B8. Handle the all-tied Mann–Whitney case

**Source commit.** `61350c4bc1660b72e172d2b3d9b623eea41f4c31`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** The rank test has a weird case when both groups are all the same value. Can you handle that in the helper
and leave the normal two sided call there for everything else?

**Output.** Pool the observations and check whether they all equal the first value. If so, return a p-value of 1.0 and
neutral A12 of 0.5. Otherwise, compute two-sided Mann–Whitney U with SciPy and convert the first group's statistic to
the minimisation effect size using `(pairs - U) / pairs`.

**Kept.** The commit adds an early return for an input where every pooled value is equal. The return is a p-value of 1.0
and A12 of 0.5. Inputs with different values still go through the two-sided SciPy test and the A12 conversion.

**Code excerpt from `ge_init/stats.py`.**

```python
def mann_whitney(first_values, second_values):
    combined = np.concatenate([np.array(first_values, dtype=float), np.array(second_values, dtype=float)])
    if np.all(combined == combined[0]):
        # Every value tied: no evidence of a difference. SciPy would return a NaN p-value here.
        return 1.0, 0.5
    result = stats.mannwhitneyu(first_values, second_values, alternative="two-sided")
    pairs = len(first_values) * len(second_values)
    pairs_where_first_is_lower = pairs - float(result.statistic)
    return float(result.pvalue), pairs_where_first_is_lower / pairs
```

**Rejected.** Passing an all-tied input straight to SciPy, which returns a NaN p-value.

**Validated.** Ran the full `tests/test_statistics.py` file. Also evaluated `mann_whitney([5.0] * 10, [5.0] * 10)` to
check both returned values and `mann_whitney([1, 2, 3], [4, 5, 6])` to exercise the other path. The separated example
has A12 of 1.0 yet a two-sided p-value of 0.1 with only three observations per group.

**Recorded results.**

```text
all_equal = (1.0, 0.5)
separated = (0.1, 1.0)
7 passed
```

### B9. Reserve minimum expansions in PTC2

**Source commit.** `9175dc854d83664328434227771babaad3e0264e`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** PTC2 still overshoots some of the targt sizes. Counting an open node as one seems wrong if it needs another
rule to finish. Can you fix the budget without taking away the depth cap?

**Output.** Track the minimum expansions required for unfinished branches. When randomly selecting a branch, subtract
its own minimum from that total and reserve the rest. Filter its depth-valid recursive productions by the remaining node
budget. If none fit, prefer a fitting non-recursive production, then use the existing termination fallback. Add each new
unfinished child's minimum to the reserve.

**Kept.** The old size check counted each unfinished node once. This commit reserves the minimum expansions required for
the other unfinished branches before choosing a production. The code prefers a recursive production within budget, then
a fitting non-recursive production. The observed target matches below are specific to the tested grammar and seed. Other
grammars may only admit some sizes.

**Code excerpt from `ge_init/initialisation.py`.**

```python
def build_ptc2_tree(grammar, target_size, maximum_depth, rng):
    """Nicolau's (2017, Sect. 3.3) refined PTC2.

    Expand a randomly chosen open branch each step. A recursive production is chosen only if the
    expansions used so far, its own minimum expansions and the minimum expansions every other open
    branch still needs all fit within target_size; otherwise a random non-recursive production is
    chosen (preferring ones that also fit, e.g. <var> -> x0 over <var> -> <const> when the budget is
    spent; Nicolau's text does not say, and this keeps every tree within its target size). So the tree
    grows towards its target size without overshooting it. Nicolau's PTC2 has no
    depth limit; maximum_depth here is only the global safety cap (30 in every experiment).
    """
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes = [root]
    expansions_used = 0
    expansions_still_needed = grammar.minimum_expansions_by_nonterminal[grammar.start_symbol]
    while open_nodes:
        node = take_random_open_node(open_nodes, rng)
        expansions_still_needed -= grammar.minimum_expansions_by_nonterminal[node.nonterminal]
        budget_for_this_branch = target_size - expansions_used - expansions_still_needed
        remaining_depth = maximum_depth - node.depth + 1
        productions = grammar.productions_for(node.nonterminal)
        within_depth = grammar.productions_that_fit_depth(node.nonterminal, remaining_depth)
        recursive_within_budget = [index for index in recursive_only(grammar, node.nonterminal, within_depth)
                                   if productions[index].minimum_expansions_to_finish <= budget_for_this_branch]
        non_recursive = [index for index in within_depth if not productions[index].is_recursive]
        non_recursive_within_budget = [index for index in non_recursive
                                       if productions[index].minimum_expansions_to_finish <= budget_for_this_branch]
        candidates = (recursive_within_budget or non_recursive_within_budget or non_recursive
                      or grammar.shallowest_productions(node.nonterminal))
        new_open_nodes = expand_with_random_choice(node, candidates, grammar, rng)
        expansions_used += 1
        expansions_still_needed += sum(grammar.minimum_expansions_by_nonterminal[child.nonterminal]
                                       for child in new_open_nodes)
        open_nodes.extend(new_open_nodes)
    return root
```

**Rejected.** Charging each unfinished branch exactly one node, which let trees overshoot their target size.

**Validated.** Ran the full `tests/test_initialisation.py` file. A second check used seed 3 to build 30 Multiplexer11
trees for each target, with depth capped at 30 and codons below 65,536. Each tree was encoded and mapped back. The check
asserted that every mapping was valid and within both its node budget and depth cap. It also checked the grammar’s codon
range at depth 5.

**Recorded results.**

```text
codon_range = (2, 67)
target=5, nodes=5..5, max_depth=5
target=20, nodes=20..20, max_depth=9
target=40, nodes=40..40, max_depth=13
target=67, nodes=67..67, max_depth=13
35 passed
```

### B10. Implement convergence and mean-target baselines

**Source commit.** `814b18160c5867720960afed62a82bdf47cd0fd4`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you add two small things to the analysis report? Say if best fitness has gone down in the last ten
generations and show the rmse if we just predict a constant for the regression ones. Some of the history rows have
missing fitness.

**Output.** Compare the final best fitness with the value ten generations earlier using strict improvement for
minimisation. Map missing fitness to infinity and retain the existing true convention for histories too short to
compare. For regression, use the mean of the training targets as the constant and calculate its training RMSE.

**Kept.** The convergence report adds a last-window improvement check and a mean-target baseline for regression. The
improvement helper compares two best-fitness values and treats missing fitness as infinite. Histories with too few
observations return true by convention. A reported true value in that case does not establish a measured decrease.

**Code excerpt from `experiments/analyse.py`.**

```python
def as_fitness(value):
    return math.inf if value is None else value


def improved_in_last_generations(generation_history, window=10):
    """True if the best fitness got better during the last `window` generations of the run."""
    if len(generation_history) <= window:
        return True
    last = as_fitness(generation_history[-1]["best_fitness"])
    earlier = as_fitness(generation_history[-1 - window]["best_fitness"])
    return last < earlier


def constant_predictor_rmse(problem_name):
    """Training RMSE of always predicting the mean target: the score of a program that learnt nothing."""
    targets = create_problem(problem_name).training_targets
    return float(np.sqrt(np.mean((targets - targets.mean()) ** 2)))
```

**Validated.** Ran the full `tests/test_analyse.py` file. A separate probe checked a flat ten-generation tail, a final
drop from 2 to 1, an earlier missing value, and a short flat history. The constant predictor was evaluated directly on
the Keijzer-6 training targets. These checks cover the helpers rather than regenerating the full ablation report.

**Recorded results.**

```text
flat False
late_improvement True
missing_earlier True
short_history True
keijzer6 constant predictor RMSE = 0.8228
15 passed
```

### B11. Detect indirect grammar recursion

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you check this parser against a cycle that goes through two rules? Try a -> b -> a with a terminal
beside it, I want to know what gets flagged.

**Output.** In `<a> ::= <b> | x` and `<b> ::= (<a>) | y`, the first alternative of each rule can lead back to its own
nonterminal through the other rule. The terminal alternative `y` is nonrecursive.

**Kept.** The alternatives `<a> ::= <b>` and `<b> ::= (<a>)` are flagged as recursive through their dependency cycle.
The terminal `y` remains nonrecursive.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_indirect_recursion_is_detected():
    grammar = parse_grammar_text("<a> ::= <b> | x\n<b> ::= (<a>) | y")
    assert grammar.productions_for("<a>")[0].is_recursive
    assert grammar.productions_for("<b>")[0].is_recursive
    assert not grammar.productions_for("<b>")[1].is_recursive
```

**Validated.** The full mapper test file passed all 14 cases.

**Recorded results.**

```text
<a> -> <b>: recursive
<b> -> (<a>): recursive
<b> -> y: nonrecursive
14 passed in the mapper suite
```

### B12. Reject codon exhaustion and disable wrapping

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** What happens if I chop the last codon off the worked example? Check it actually fails, I dont want it
looping back through the same list.

**Output.** The genome [6, 4, 3] is invalid with no phenotype and three codons used. The separate [0] case also becomes
invalid. The mapper does not wrap.

**Kept.** An incomplete genome `[6, 4, 3]` returns no phenotype and reports three used codons. The adjacent wrapping
test rejects `[0]` instead of continually rereading the codon.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_running_out_of_codons_makes_individual_invalid(toy_grammar):
    result = map_genome_to_phenotype([6, 4, 3], toy_grammar)
    assert not result.is_valid
    assert result.phenotype is None
    assert result.used_codons == 3
```

**Validated.** The exhaustion and wrapping cases both passed in the 14-case mapper suite.

**Recorded results.**

```text
[6, 4, 3]: invalid, phenotype=None, used_codons=3
[0]: invalid without wrapping
14 passed in the mapper suite
```

### B13. Distinguish single-choice expansion from codon use

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Does the mapper skip a forced rule properly? Try `<s> -> <a>` and then x or y with just one codon.

**Output.** The forced `<s>` expansion consumes zero codons. Codon 1 selects `y` at `<a>`. The result records one used
codon and two nonterminal expansions.

**Kept.** For `<s> ::= <a>` and `<a> ::= x | y`, genome `[1]` produces `y` using one codon and expanding two
nonterminals.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_single_choice_rules_do_not_consume_codons():
    grammar = parse_grammar_text("<s> ::= <a>\n<a> ::= x | y")
    result = map_genome_to_phenotype([1], grammar)
    assert result.phenotype == "y"
    assert result.used_codons == 1
    assert result.derivation_tree_nodes == 2
```

**Validated.** The single-choice case passed in the full mapper suite.

**Recorded results.**

```text
[1] -> y, used_codons=1, derivation_tree_nodes=2
14 passed in the mapper suite
```

### B14. Apply a derivation-depth limit

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you use the same genome with and without the depth cap? I want a check that shows it's the cap making it
fail.

**Output.** Use [0, 0, 1, 0, 1, 0, 1]. With the cap omitted it maps to `x+x+x` at depth three. With the cap set to two,
the same genome is invalid.

**Kept.** Genome `[0, 0, 1, 0, 1, 0, 1]` produces `x+x+x` at depth 3. The same genome is invalid with a depth cap of 2.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_maximum_tree_depth_marks_deep_programs_invalid(toy_grammar):
    genome = [0, 0, 1, 0, 1, 0, 1]  # x+x+x, whose left-most <e> sits at depth 3
    result = map_genome_to_phenotype(genome, toy_grammar)
    assert result.phenotype == "x+x+x" and result.derivation_tree_depth == 3
    assert not map_genome_to_phenotype(genome, toy_grammar, maximum_tree_depth=2).is_valid
```

**Validated.** The test performs both calls and passed in the full mapper suite.

**Recorded results.**

```text
Without depth cap: x+x+x, depth=3
Depth cap 2: invalid
14 passed in the mapper suite
```

### B15. Compare Keijzer-6 targets to harmonic sums

**Source commit.** `b0f0330d140451e60d158ef6c296a252f75df572`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can we check the Keijzer targets by hand at 1, 2 and 4? Just the exact sums.

**Output.** The targets are 1, 1 + 1/2 = 1.5, and 1 + 1/2 + 1/3 + 1/4 = 25/12.

**Kept.** Inputs 1, 2, and 4 produce 1.0, 1.5, and 25/12. The expected values come from the finite harmonic sums.

**Test excerpt from `tests/test_problems.py`.**

```python
def test_keijzer6_target_is_the_harmonic_number():
    assert keijzer6_target_function([1, 2, 4]) == pytest.approx([1.0, 1.5, 25 / 12])
```

**Validated.** The harmonic-target comparison passed in the 17-case benchmark suite.

**Recorded results.**

```text
Keijzer-6 targets for [1, 2, 4]: [1.0, 1.5, 25/12]
17 passed in the benchmark suite
```

### B16. Check the exact Vladislavleva-4 expression

**Source commit.** `b0f0330d140451e60d158ef6c296a252f75df572`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Try the known Vladislavleva formula on both splits. Do we get basically zero, and does the train set stay
the same if I make the problem again?

**Output.** Evaluate the exact expression on 1,024 training targets and 5,000 test targets. Both RMSEs should be within
10⁻¹² of zero. Compare training targets from two fresh instances to check reproducibility.

**Kept.** The reference expression scores zero to an absolute tolerance of 10⁻¹² on both data sets. The training and
test sets contain 1,024 and 5,000 targets respectively.

**Test excerpt from `tests/test_problems.py`.**

```python
def test_vladislavleva4_exact_formula_scores_zero_and_data_is_fixed():
    problem = create_problem("vladislavleva4")
    assert problem.training_fitness(EXACT_VLADISLAVLEVA4) == pytest.approx(0.0, abs=1e-12)
    assert problem.test_fitness(EXACT_VLADISLAVLEVA4) == pytest.approx(0.0, abs=1e-12)
    assert len(problem.training_targets) == 1024 and len(problem.test_targets) == 5000
    assert np.array_equal(problem.training_targets, create_problem("vladislavleva4").training_targets)
```

**Validated.** The test also compares training targets from two fresh problem instances. All 17 benchmark cases passed.

**Recorded results.**

```text
Training RMSE and test RMSE: 0 within absolute tolerance 1e-12
Training targets: 1024, identical across two instances
Test targets: 5000
17 passed in the benchmark suite
```

### B17. Compare the Santa Fe step limits

**Source commit.** `b0f0330d140451e60d158ef6c296a252f75df572`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you run the reference ant program with 400 steps and then 600? I keep mixing up which one actually
finishes.

**Output.** At 600 steps, it eats all 89 pellets and scores zero. At 400 steps, it leaves pellets uneaten and the score
is positive.

**Kept.** The reference ant program leaves zero pellets at 600 steps and a positive number at 400. The comparison
preserves the step budget as part of the fitness definition.

**Test excerpt from `tests/test_problems.py`.**

```python
def test_koza_solution_needs_more_than_400_steps():
    """Koza's published solution eats all 89 pellets at 600 steps but not at 400."""
    assert create_problem("santa_fe_ant", step_limit=600).training_fitness(KOZA_SANTA_FE_SOLUTION) == 0.0
    assert create_problem("santa_fe_ant", step_limit=400).training_fitness(KOZA_SANTA_FE_SOLUTION) > 0.0
```

**Validated.** The reference-program test passed in the full benchmark suite.

**Recorded results.**

```text
600 steps: 0 pellets left
400 steps: positive number of pellets left
17 passed in the benchmark suite
```

### B18. Check multiplexer errors by hand

**Source commit.** `b0f0330d140451e60d158ef6c296a252f75df572`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Could you work out what a0 and d3 should score before we trust the multiplexer test? I dont think they
should be the same.

**Output.** Predicting `a0` is wrong on half the rows, giving 1,024 errors. The predictor `d3` is correct on the 256
rows that select it and wrong on half of the other 1,792 rows, giving 896 errors.

**Kept.** An address-bit predictor `a0` makes 1,024 errors over 2,048 inputs. `d3` fits the 256 rows in which it is
selected and misses half of the 1,792 other rows, giving 896 errors.

**Test excerpt from `tests/test_problems.py`.**

```python
def test_single_input_multiplexer_error_counts():
    problem = create_problem("multiplexer11")
    # An address bit is unrelated to the output, so it is wrong in exactly half the cases.
    assert problem.training_fitness("a0") == 1024.0
    # d3 is always right when the address selects d3 (256 cases) and right half the
    # time otherwise, so it is wrong in 1792 / 2 = 896 cases.
    assert problem.training_fitness("d3") == 896.0
```

**Validated.** The two scores and the separate perfect-program zero-error test passed in the full benchmark suite.

**Recorded results.**

```text
a0: 1024 errors out of 2048
d3: 896 errors out of 2048
Reference program: 0 errors
17 passed in the benchmark suite
```

### B19. Distinguish RND and RVD population behaviour

**Source commit.** `b39dafbf0f9618e6ad2de808736450424dee125f`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you compare what comes out of RND vs RVD? Check for duplicates by program, because the codons can be
different and still map to the same thing.

**Output.** For the RVD case with seed 5, check all 200 individuals are valid, that all 200 phenotypes are distinct, and
that at least one invalid candidate was rejected. The separate RND case checks fixed-length genomes and retains invalid
individuals.

**Kept.** With seed 5, RVD produced 200 distinct valid Keijzer-6 phenotypes and recorded at least one invalid rejection.
The adjacent RND case keeps fixed-length genomes and retains invalid individuals.

**Test excerpt from `tests/test_initialisers.py`.**

```python
def test_rvd_population_is_valid_and_unique():
    grammar = ALL_GRAMMARS["keijzer6"]
    initialiser = make("rvd", genome_length=100)
    population = initialiser.create_population(200, grammar, np.random.default_rng(5))
    assert all(individual.is_valid for individual in population)
    assert len({individual.phenotype for individual in population}) == 200
    assert initialiser.statistics.invalid_candidates_rejected > 0
```

**Validated.** Both cases passed in the 28-test initialisation suite.

**Recorded results.**

```text
RVD: 200 valid, distinct phenotypes and at least one invalid rejection
RND: fixed-length genomes, invalid individuals retained
28 passed in the initialisation suite
```

### B20. Check that initialisation is seed-reproducible

**Source commit.** `b39dafbf0f9618e6ad2de808736450424dee125f`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you make sure PTC2 gives me the same genomes if I start it twice with seed 8? Compare the actual lists.

**Output.** Create two independent initialisers with the same settings. Start separate random number generators at seed
8, produce 50 multiplexer individuals from each, and compare the ordered genome lists.

**Kept.** Two independently constructed PTC2 initialisers with seed 8 produce the same ordered list of 50 multiplexer
genomes.

**Test excerpt from `tests/test_initialisers.py`.**

```python
def test_initialisers_are_reproducible_from_the_seed():
    grammar = ALL_GRAMMARS["multiplexer11"]
    first = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    second = make("ptc2", minimum_size=1, maximum_size=40, maximum_depth=8, tail_ratio=0.5)
    genomes_a = [i.genome for i in first.create_population(50, grammar, np.random.default_rng(8))]
    genomes_b = [i.genome for i in second.create_population(50, grammar, np.random.default_rng(8))]
    assert genomes_a == genomes_b
```

**Validated.** The test compares entire genome lists and passed in the full initialisation suite.

**Recorded results.**

```text
PTC2, seed 8: both ordered lists contain the same 50 genomes
28 passed in the initialisation suite
```

### B21. Check the exact GE budget across initialisers

**Source commit.** `9d2a7d8cf1ea40e5ce30de6f3b9d82edc3071bdc`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you sanity check that small GE run for all four initialisers? It starts with 40, keeps an elite each
time, and runs five generations. Check the trace too.

**Output.** An initial population of 40 and five batches of 39 produce a budget of 235. Run each initialiser twice with
seed 11. Compare the budget, best-so-far trace, and final best phenotype.

**Kept.** For four methods, the expected budget is 40 initial evaluations plus 5 batches of 39, for 235 evaluations.
Repeating a method at seed 11 gives identical best-so-far traces and final phenotypes.

**Test excerpt from `tests/test_operators_and_engine.py`.**

```python
def test_engine_uses_exactly_the_budget_and_is_reproducible(initialiser):
    problem = create_problem("keijzer6")
    grammar = load_grammar_file(problem.grammar_path)
    settings = small_settings(initialiser=initialiser)
    first = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, settings, seed=11)
    second = ALGORITHMS_BY_NAME["grammatical_evolution"](problem, grammar, settings, seed=11)
    assert first["evaluations_used"] == settings.evaluation_budget == 40 + 5 * 39
    assert first["best_so_far_trace"] == second["best_so_far_trace"]
    assert first["best_phenotype"] == second["best_phenotype"]
```

**Validated.** All four parameter cases passed in the 18-case operator and engine suite.

**Recorded results.**

```text
RND, RVD, SI and PTC2: 235 evaluations each
Both seed-11 runs per method: identical best-so-far traces and final phenotypes
18 passed in the operator and engine suite
```
