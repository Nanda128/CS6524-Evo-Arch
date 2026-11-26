# AI usage declaration

### Part A. Tools, contributors and scope

| Contributor | Tool and model | Purpose and extent |
| --- | --- | --- |
| Daniel Moody | OpenAI Codex (GPT-6.2 Sol) | The available session records cover preparation of this declaration in Daniel's local checkout. Codex drafted the 21 entries below from repository evidence, covering nine implementation or refinement cases and twelve validation or reporting cases. The extent of any AI use while writing the original project code is unverified. |
| Nandakishore Vinayakrishnan | Unverified | The repository identifies Nandakishore as a contributor. The available records do not establish which tools or models he used or how much of his work was assisted. |

### Part B. Implementation and validation record

**Prompt and output provenance.** The Prompt and Output fields are reconstructions based on the cited commits. Original prompts and AI responses for those implementation and validation tasks are unavailable. The Kept and Rejected fields describe design choices supported or ruled out by the code and checks. They do not establish which suggestions either contributor accepted or rejected during an AI session. The source excerpts are committed code, and the Recorded results fields summarise the documented checks.

**Paths.** All source and test paths are relative to the cited commit. The following files have since moved.

| Path in the cited commit | Current path |
| --- | --- |
| `ge_init/mapper.py` | [`ge_init/mapping.py`](ge_init/mapping.py) |
| `ge_init/engine.py` | [`ge_init/evolution.py`](ge_init/evolution.py) |
| `ge_init/analysis/statistics.py` | [`ge_init/stats.py`](ge_init/stats.py) |
| `experiments/run_experiment.py` | [`experiments/run.py`](experiments/run.py) |
| `tests/test_grammar_and_mapper.py` | [`tests/test_grammar_and_mapping.py`](tests/test_grammar_and_mapping.py) |
| `tests/test_initialisers.py` | [`tests/test_initialisation.py`](tests/test_initialisation.py) |
| `tests/test_operators_and_engine.py` | [`tests/test_operators_and_evolution.py`](tests/test_operators_and_evolution.py) |

### B1. Implement leftmost genome mapping

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you write the genome mapper? It needs to expand the leftmost symbol first. Only use up a codon when the BNF rule actually has a choice. If the genome runs out halfway through, bail out instead of wrapping. Keep track of depth and how many codons we actualy used.

**Output.** Use a stack for pending symbols and push the selected production's children in reverse order. Copy terminals straight to the output. For a nonterminal, pick the sole production directly or index the alternatives using `codon % len(productions)`. Return an invalid mapping if a choice needs a missing codon or a nonterminal exceeds the depth limit. Return the joined terminals and the counters once the stack is empty.

**Kept.** The mapper consumes a codon only at a production choice. It uses the codon modulo the number of choices and stops when the derivation is complete. Keeping the unused-tail example makes the difference between genome length and used codons visible.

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

**Rejected.** Wrapping depleted genomes, charging forced expansions a codon, and counting the unused tail as consumed. Each changes the mapping or its reported statistics.

**Validated.** Ran the full `tests/test_grammar_and_mapper.py` file. The worked example checks four used codons, four nonterminal expansions, and depth two. The tail test appends two unused codons.

**Recorded results.**

```text
[6, 4, 3, 7] -> x+x (4 codons used)
[6, 4, 3, 7, 99, 98] -> x+x (4 codons used)
14 passed
```

### B11. Detect indirect grammar recursion

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you check this parser against a cycle that goes through two rules? Try a -> b -> a with a terminal beside it, I want to know what gets flagged.

**Output.** In `<a> ::= <b> | x` and `<b> ::= (<a>) | y`, the first alternative of each rule can lead back to its own nonterminal through the other rule. The terminal alternative `y` is nonrecursive.

**Kept.** The alternatives `<a> ::= <b>` and `<b> ::= (<a>)` are flagged as recursive through their dependency cycle. The terminal `y` remains nonrecursive.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_indirect_recursion_is_detected():
    grammar = parse_grammar_text("<a> ::= <b> | x\n<b> ::= (<a>) | y")
    assert grammar.productions_for("<a>")[0].is_recursive
    assert grammar.productions_for("<b>")[0].is_recursive
    assert not grammar.productions_for("<b>")[1].is_recursive
```

**Rejected.** Looking only for a direct self-reference in the production. That would miss the cycle.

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

**Prompt.** What happens if I chop the last codon off the worked example? Check it actually fails, I dont want it looping back through the same list.

**Output.** The genome [6, 4, 3] is invalid with no phenotype and three codons used. The separate [0] case also becomes invalid. The mapper does not wrap.

**Kept.** An incomplete genome `[6, 4, 3]` returns no phenotype and reports three used codons. The adjacent wrapping test rejects `[0]` instead of continually rereading the codon.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_running_out_of_codons_makes_individual_invalid(toy_grammar):
    result = map_genome_to_phenotype([6, 4, 3], toy_grammar)
    assert not result.is_valid
    assert result.phenotype is None
    assert result.used_codons == 3
```

**Rejected.** Reusing the first codon after exhaustion or returning a partial program as valid.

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

**Prompt.** Does the mapper skip a forced rule properly? Try <s> -> <a> and then x or y with just one codon.

**Output.** The forced `<s>` expansion consumes zero codons. Codon 1 selects `y` at `<a>`. The result records one used codon and two nonterminal expansions.

**Kept.** For `<s> ::= <a>` and `<a> ::= x | y`, genome `[1]` produces `y` using one codon and expanding two nonterminals.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_single_choice_rules_do_not_consume_codons():
    grammar = parse_grammar_text("<s> ::= <a>\n<a> ::= x | y")
    result = map_genome_to_phenotype([1], grammar)
    assert result.phenotype == "y"
    assert result.used_codons == 1
    assert result.derivation_tree_nodes == 2
```

**Rejected.** Consuming a codon even when there is only one possible production.

**Validated.** The single-choice case passed in the full mapper suite.

**Recorded results.**

```text
[1] -> y, used_codons=1, derivation_tree_nodes=2
14 passed in the mapper suite
```

### B14. Apply a derivation-depth limit

**Source commit.** `805001d983d49a5f7757b62150bf257956c21956`

**Reconstruction tool and model.** OpenAI Codex (GPT-6.2 Sol)

**Prompt.** Can you use the same genome with and without the depth cap? I want a check that shows it's the cap making it fail.

**Output.** Use [0, 0, 1, 0, 1, 0, 1]. With the cap omitted it maps to `x+x+x` at depth three. With the cap set to two, the same genome is invalid.

**Kept.** Genome `[0, 0, 1, 0, 1, 0, 1]` produces `x+x+x` at depth 3. The same genome is invalid with a depth cap of 2.

**Test excerpt from `tests/test_grammar_and_mapper.py`.**

```python
def test_maximum_tree_depth_marks_deep_programs_invalid(toy_grammar):
    genome = [0, 0, 1, 0, 1, 0, 1]  # x+x+x, whose left-most <e> sits at depth 3
    result = map_genome_to_phenotype(genome, toy_grammar)
    assert result.phenotype == "x+x+x" and result.derivation_tree_depth == 3
    assert not map_genome_to_phenotype(genome, toy_grammar, maximum_tree_depth=2).is_valid
```

**Rejected.** Inferring depth from genome length. The paired calls keep the genome fixed and vary the depth cap.

**Validated.** The test performs both calls and passed in the full mapper suite.

**Recorded results.**

```text
Without depth cap: x+x+x, depth=3
Depth cap 2: invalid
14 passed in the mapper suite
```
