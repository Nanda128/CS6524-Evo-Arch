"""Draw the three figures in docs/design.md that are not already produced by experiments/analyse.py.

Usage (from the repository root):  python docs/figures/make_design_figures.py

- crossover_mutation.png        the real operators in ge_init/operators.py applied to two example genomes
- initialiser_generation0.png   generation-0 invalid rate and program size (results_summary.md, section 4)
- (printed)                     the step-by-step PTC2 growth table used in the design document
- initialiser_effect_sizes.png  A12 against GE-RND with Holm significance, (results_summary.md, section 2)
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT))

from experiments.analyse import COLOURS, GE_METHODS, PROBLEMS, TITLES  # noqa: E402
from ge_init.grammar import load_grammar_file  # noqa: E402
from ge_init.initialisation import (  # noqa: E402
    DerivationNode, build_ptc2_tree, expand_with_random_choice, recursive_only, take_random_open_node,
    tree_to_phenotype,
)
from ge_init.operators import (  # noqa: E402
    effective_one_point_crossover, integer_flip_mutation, mutation_rate_for, random_cut_in_used_region,
)

OUTPUT_FOLDER = Path(__file__).resolve().parent
USED_COLOUR, UNUSED_COLOUR = "#cfe3f7", "#eeeeee"
PARENT_COLOURS = {"A": "#f6c28b", "B": "#9fd8c9"}
CODON_UPPER_BOUND = 65536


# ---------------------------------------------------------------- crossover and mutation

def draw_strip(axes, row, genome, colours, label, outlined=(), cut=None):
    axes.text(-0.4, row + 0.4, label, ha="right", va="center", fontsize=9, fontweight="bold")
    for position, codon in enumerate(genome):
        axes.add_patch(Rectangle((position, row), 1, 0.8, facecolor=colours[position],
                                 edgecolor="#c0392b" if position in outlined else "#555555",
                                 linewidth=2.6 if position in outlined else 0.8))
        axes.text(position + 0.5, row + 0.4, str(codon), ha="center", va="center", fontsize=8)
    if cut is not None:
        axes.plot([cut, cut], [row - 0.12, row + 0.92], color="#c0392b", linewidth=2, linestyle="--")


def plot_crossover_and_mutation():
    parent_a = [7, 4, 1, 1, 2, 4, 1, 5, 9, 9, 2, 6]
    parent_b = [3, 8, 0, 5, 1, 2, 7, 1, 4, 6]
    used_a, used_b = 8, 6  # codons the mapper actually read (the rest are the unused tail)
    seed = 19  # chosen so the cuts fall mid-genome and exactly one used codon mutates

    cut_rng = np.random.default_rng(seed)
    cut_a = random_cut_in_used_region(parent_a, used_a, cut_rng)
    cut_b = random_cut_in_used_region(parent_b, used_b, cut_rng)
    child_1 = parent_a[:cut_a] + parent_b[cut_b:]
    child_2 = parent_b[:cut_b] + parent_a[cut_a:]
    # The picture must be what the operator really does, not a redrawing of it.
    assert (child_1, child_2) == effective_one_point_crossover(parent_a, used_a, parent_b, used_b,
                                                               np.random.default_rng(seed))

    rate = mutation_rate_for(used_a, None)
    mutated = integer_flip_mutation(parent_a, used_a, rate, CODON_UPPER_BOUND, np.random.default_rng(seed))
    changed = {position for position, (old, new) in enumerate(zip(parent_a, mutated)) if old != new}
    assert changed and all(position < used_a for position in changed)

    figure, axes = plt.subplots(figsize=(10, 6.2))
    shade = lambda used, length: [USED_COLOUR if position < used else UNUSED_COLOUR for position in range(length)]
    draw_strip(axes, 6.4, parent_a, shade(used_a, len(parent_a)), "Parent A", cut=cut_a)
    draw_strip(axes, 5.2, parent_b, shade(used_b, len(parent_b)), "Parent B", cut=cut_b)
    draw_strip(axes, 3.4, child_1, [PARENT_COLOURS["A"]] * cut_a + [PARENT_COLOURS["B"]] * (len(child_1) - cut_a),
               "Child 1")
    draw_strip(axes, 2.2, child_2, [PARENT_COLOURS["B"]] * cut_b + [PARENT_COLOURS["A"]] * (len(child_2) - cut_b),
               "Child 2")
    draw_strip(axes, 0.0, mutated, shade(used_a, len(mutated)), "Parent A\nmutated", outlined=changed)

    axes.text(0, 7.45, "Crossover: each parent is cut at a random point inside its used (blue) codons; "
              "the tails swap", fontsize=9.5, va="bottom")
    axes.text(0, 4.6, f"Cut after codon {cut_a} of A and codon {cut_b} of B. Grey codons were never read, "
              "so cutting there would change nothing.", fontsize=8.5, color="#555555", va="top")
    axes.text(0, 1.55, "Mutation: each used codon is replaced by a random one with probability 1 / used length "
              f"(here 1/{used_a}); red = changed.", fontsize=9.5, va="bottom")
    axes.text(0, -0.25, "Unused (grey) codons are never mutated.", fontsize=8.5, color="#555555", va="top")
    axes.set_xlim(-2.3, 12.4)
    axes.set_ylim(-0.7, 8.0)
    axes.axis("off")
    figure.savefig(OUTPUT_FOLDER / "crossover_mutation.png", dpi=150, bbox_inches="tight")
    plt.close(figure)


# ---------------------------------------------------------------- generation 0 and effect sizes
# Both figures read the tables of reports/results_summary.md (written by experiments/analyse.py from the
# full 3,000-run set), so they show exactly the numbers the report quotes.

def summary_table(section_heading):
    """Rows (lists of cell strings) of the first Markdown table after the given '## ' heading."""
    lines = (REPOSITORY_ROOT / "reports" / "results_summary.md").read_text(encoding="utf-8").splitlines()
    start = next(index for index, line in enumerate(lines) if line.startswith(section_heading))
    rows = []
    for line in lines[start + 1:]:
        if line.startswith("## ") and rows:
            break
        if line.startswith("|") and not line.startswith("|:"):
            rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows[1:]  # drop the header row


def plot_generation_zero():
    rows = summary_table("## 4. Generation-0 diagnostics")
    table = {(row[0], row[1]): row for row in rows}
    measures = [(2, "Invalid individuals in generation 0 (%); RVD, SI, PTC2 have none", lambda cell: float(cell.rstrip("%"))),
                (4, "Mean derivation-tree nodes (valid individuals)", float)]
    figure, all_axes = plt.subplots(1, 2, figsize=(11, 4))
    width = 0.2
    for axes, (column, title, convert) in zip(all_axes, measures):
        for offset, method in enumerate(GE_METHODS):
            values = [convert(table[(problem, method)][column]) for problem in PROBLEMS]
            axes.bar(np.arange(len(PROBLEMS)) + (offset - 1.5) * width, values, width, label=method,
                     color=COLOURS[method])
        axes.set_xticks(np.arange(len(PROBLEMS)), [TITLES[problem].split(" (")[0] for problem in PROBLEMS],
                        fontsize=8)
        axes.set_title(title, fontsize=10, loc="left")
        axes.grid(True, axis="y", color="#e5e5e5", linewidth=0.6)
        axes.set_axisbelow(True)
        axes.spines[["top", "right"]].set_visible(False)
    all_axes[0].legend(frameon=False, fontsize=8)
    figure.tight_layout()
    figure.savefig(OUTPUT_FOLDER / "initialiser_generation0.png", dpi=150)
    plt.close(figure)


def plot_effect_sizes():
    rows = summary_table("## 2. Do the initialisers differ?")
    methods = [method for method in GE_METHODS if method != "GE-RND"]
    a12 = np.zeros((len(PROBLEMS), len(methods)))
    significant = np.zeros_like(a12, dtype=bool)
    for row in rows:
        a12[PROBLEMS.index(row[0]), methods.index(row[2])] = float(row[6])
        significant[PROBLEMS.index(row[0]), methods.index(row[2])] = row[5] == "yes"

    figure, axes = plt.subplots(figsize=(7, 3.8))
    image = axes.imshow(a12, cmap="RdBu", vmin=0.2, vmax=0.8)
    for row in range(len(PROBLEMS)):
        for column in range(len(methods)):
            star = " *" if significant[row, column] else ""
            axes.text(column, row, f"{a12[row, column]:.2f}{star}", ha="center", va="center", fontsize=10,
                      fontweight="bold" if star else "normal")
    axes.set_xticks(range(len(methods)), methods, fontsize=9)
    axes.set_yticks(range(len(PROBLEMS)), [TITLES[problem].split(" (")[0] for problem in PROBLEMS], fontsize=9)
    axes.set_title("A12 against GE-RND (above 0.5 = better than RND)\n* = Holm-adjusted p < 0.05", fontsize=9, loc="center")
    figure.colorbar(image, ax=axes, fraction=0.04)
    figure.tight_layout()
    figure.savefig(OUTPUT_FOLDER / "initialiser_effect_sizes.png", dpi=150)
    plt.close(figure)


# ---------------------------------------------------------------- PTC2 growth trace

def print_ptc2_trace(target_size=8, seed=0):
    """Print, as a Markdown table, every step of the refined PTC2 in ge_init/initialisation.py.

    The loop below repeats build_ptc2_tree with extra bookkeeping, and the assertion at the end checks that
    it builds the same program, so the table is what the real code does.
    """
    grammar = load_grammar_file(REPOSITORY_ROOT / "ge_init" / "problems" / "santa_fe_ant.bnf")
    rng = np.random.default_rng(seed)
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes, expansions_used = [root], 0
    reserve = grammar.minimum_expansions_by_nonterminal[grammar.start_symbol]
    rows = ["| Step | Open branch expanded | Budget for it | Recursive choice allowed | Production chosen "
            "| Reserve | Open branches left |", "|---|---|---|---|---|---|---|"]
    while open_nodes:
        node = take_random_open_node(open_nodes, rng)
        reserve -= grammar.minimum_expansions_by_nonterminal[node.nonterminal]
        budget = target_size - expansions_used - reserve
        productions = grammar.productions_for(node.nonterminal)
        within_depth = grammar.productions_that_fit_depth(node.nonterminal, 30 - node.depth + 1)
        recursive_ok = [index for index in recursive_only(grammar, node.nonterminal, within_depth)
                        if productions[index].minimum_expansions_to_finish <= budget]
        non_recursive = [index for index in within_depth if not productions[index].is_recursive]
        non_recursive_ok = [index for index in non_recursive
                            if productions[index].minimum_expansions_to_finish <= budget]
        candidates = (recursive_ok or non_recursive_ok or non_recursive
                      or grammar.shallowest_productions(node.nonterminal))
        new_nodes = expand_with_random_choice(node, candidates, grammar, rng)
        expansions_used += 1
        reserve += sum(grammar.minimum_expansions_by_nonterminal[child.nonterminal] for child in new_nodes)
        open_nodes.extend(new_nodes)
        rows.append(f"| {expansions_used} | `{node.nonterminal}` | {budget} "
                    f"| {', '.join(f'`{productions[i]}`' for i in recursive_ok) or 'none'} "
                    f"| `{productions[node.chosen_production_index]}` | {reserve} "
                    f"| {', '.join(f'`{n.nonterminal}`' for n in open_nodes) or 'none'} |")
    reference = build_ptc2_tree(grammar, target_size, 30, np.random.default_rng(seed))
    assert tree_to_phenotype(root) == tree_to_phenotype(reference)
    print(f"PTC2 trace, Santa Fe ant grammar, target {target_size}, seed {seed}: {tree_to_phenotype(root)}")
    print("\n".join(rows))


def main():
    print_ptc2_trace()
    plot_crossover_and_mutation()
    plot_generation_zero()
    plot_effect_sizes()
    print(f"Wrote figures to {OUTPUT_FOLDER}")


if __name__ == "__main__":
    main()
