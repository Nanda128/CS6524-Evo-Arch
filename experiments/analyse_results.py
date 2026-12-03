"""Turn the raw run files in results/ into the tables and figures used in the test report.

Usage:
    python experiments/analyse_results.py [--results results] [--output reports]

Writes:
    reports/results_summary.md      every table (descriptive statistics, tests, diagnostics)
    reports/figures/*.png           convergence curves, box plots, diversity and sensitivity plots

Every figure has a table with the same numbers in results_summary.md.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write files only; no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ge_init.analysis.statistics import (  # noqa: E402
    compare_against_reference,
    descriptive_statistics,
    holm_adjusted_p_values,
    kruskal_wallis_p_value,
)

PROBLEM_ORDER = ["keijzer6", "vladislavleva4", "santa_fe_ant", "multiplexer11"]
PROBLEM_TITLES = {
    "keijzer6": "Keijzer-6 (training RMSE)",
    "vladislavleva4": "Vladislavleva-4 (training RMSE)",
    "santa_fe_ant": "Santa Fe ant (food left of 89)",
    "multiplexer11": "11-multiplexer (cases wrong of 2,048)",
}
REGRESSION_PROBLEMS = {"keijzer6", "vladislavleva4"}
GE_METHODS = ["GE-RND", "GE-RVD", "GE-SI", "GE-PTC2"]
BASELINE_METHODS = ["RandomSearch", "HillClimber"]

# Categorical slots 1-4 of the reference palette (validated: adjacent CVD dE >= 11.8)
# for the four initialisers; the baselines are neutral grey and told apart by dash style.
METHOD_STYLES = {
    "GE-RND": dict(color="#257de0", linestyle="-"),
    "GE-RVD": dict(color="#f47230", linestyle="-"),
    "GE-SI": dict(color="#00b894", linestyle="-"),
    "GE-PTC2": dict(color="#f2a600", linestyle="-"),
    "RandomSearch": dict(color="#666666", linestyle="--"),
    "HillClimber": dict(color="#666666", linestyle=":"),
}
TEXT_COLOUR, GRID_COLOUR = "#191919", "#e5e5e5"


# ---------------------------------------------------------------------- loading
def load_runs(results_directory: Path, experiment_renames: dict[str, str] | None = None) -> list[dict]:
    runs = []
    for result_file in sorted(results_directory.rglob("seed_*.json")):
        run = json.loads(result_file.read_text())
        # JSON stored infinity as null; restore it so a run that never found a valid
        # program ranks as the worst in every statistic.
        if run["best_training_fitness"] is None:
            run["best_training_fitness"] = math.inf
        run["experiment"] = (experiment_renames or {}).get(run["experiment"], run["experiment"])
        runs.append(run)
    return runs


def group_final_fitness(runs, experiment_names, variant="default", key="best_training_fitness"):
    """{problem: {method: [value per run, ordered by seed]}}"""
    grouped = defaultdict(lambda: defaultdict(list))
    for run in sorted(runs, key=lambda r: r["seed"]):
        if run["experiment"] in experiment_names and run["variant"] == variant and run[key] is not None:
            grouped[run["problem"]][run["algorithm_label"]].append(run[key])
    return grouped


# ------------------------------------------------------------------ formatting
def number(value, digits=4) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    if isinstance(value, float) and math.isinf(value):
        return "∞"
    if isinstance(value, float) and (abs(value) >= 1e4 or (0 < abs(value) < 1e-3)):
        return f"{value:.2e}"
    return f"{value:.{digits}g}"


def p_value_text(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def markdown_table(header: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def ordered_methods(methods_present) -> list[str]:
    order = GE_METHODS + BASELINE_METHODS
    return [m for m in order if m in methods_present] + sorted(set(methods_present) - set(order))


# ------------------------------------------------------------------- sections
def descriptive_section(runs) -> str:
    training = group_final_fitness(runs, {"main_ablation", "baselines"})
    testing = group_final_fitness(runs, {"main_ablation", "baselines"}, key="best_test_fitness")
    by_method_runs = defaultdict(list)
    for run in runs:
        if run["experiment"] in {"main_ablation", "baselines"}:
            by_method_runs[(run["problem"], run["algorithm_label"])].append(run)

    text = ["## 1. Final best training fitness (lower is better; Runs = seeded runs per method)\n"]
    for problem in [p for p in PROBLEM_ORDER if p in training]:
        rows = []
        for method in ordered_methods(training[problem]):
            summary = descriptive_statistics(training[problem][method])
            method_runs = by_method_runs[(problem, method)]
            successes = [r for r in method_runs if r["success"]]
            evaluations_to_target = [r["evaluations_to_target"] for r in successes]
            row = [method, summary["runs"], number(summary["best"]), number(summary["worst"]), number(summary["mean"]),
                   number(summary["median"]), number(summary["standard_deviation"]),
                   f"{number(summary['first_quartile'])}–{number(summary['third_quartile'])}",
                   f"{len(successes)}/{len(method_runs)}",
                   number(float(np.median(evaluations_to_target))) if evaluations_to_target else "–"]
            if problem in REGRESSION_PROBLEMS:
                row.append(number(float(np.median(testing[problem][method]))) if testing[problem][method] else "–")
            rows.append(row)
        header = ["Method", "Runs", "Best", "Worst", "Mean", "Median", "Std", "IQR", "Successes",
                  "Median evals to target"]
        if problem in REGRESSION_PROBLEMS:
            header.append("Median test RMSE")
        success_threshold = by_method_runs[(problem, ordered_methods(training[problem])[0])][0]["success_threshold"]
        text.append(f"### {PROBLEM_TITLES[problem]}\n\nSuccess = best training fitness ≤ {success_threshold}.\n")
        text.append(markdown_table(header, rows) + "\n")
    return "\n".join(text)


def initialiser_tests_section(runs) -> str:
    training = group_final_fitness(runs, {"main_ablation"})
    text = ["## 2. Do the initialisers differ? (RQ1)\n",
            "Kruskal–Wallis across the four initialisers, then each initialiser against GE-RND with a two-sided "
            "Mann–Whitney U (Wilcoxon rank-sum) test, Holm-corrected within each problem. A12 is the probability "
            "that a run of the method beats a run of GE-RND (0.5 = no difference).\n"]
    rows = []
    for problem in [p for p in PROBLEM_ORDER if p in training]:
        groups = {m: training[problem][m] for m in GE_METHODS if m in training[problem]}
        kruskal_p = kruskal_wallis_p_value(*groups.values())
        for comparison in compare_against_reference(groups, "GE-RND"):
            rows.append([problem, p_value_text(kruskal_p), comparison["method"], p_value_text(comparison["p_value"]),
                         p_value_text(comparison["holm_adjusted_p_value"]), "yes" if comparison["significant"] else "no",
                         f"{comparison['a12_method_better']:.2f}", f"{comparison['effect_size']} ({comparison['direction']})"])
    text.append(markdown_table(["Problem", "Kruskal–Wallis p", "Method vs GE-RND", "p", "Holm p",
                                "Significant (α=0.05)", "A12", "Effect"], rows) + "\n")
    return "\n".join(text)


def baseline_tests_section(runs) -> str:
    training = group_final_fitness(runs, {"main_ablation", "baselines"})
    text = ["## 3. Does GE beat the baselines? (RQ4)\n",
            "Each GE variant against random search and against the hill climber (same budget, same seeds), "
            "Mann–Whitney U with Holm correction over the 8 comparisons per problem.\n"]
    rows = []
    for problem in [p for p in PROBLEM_ORDER if p in training]:
        comparisons = []
        for baseline in BASELINE_METHODS:
            if baseline not in training[problem]:
                continue
            groups = {m: training[problem][m] for m in GE_METHODS if m in training[problem]}
            groups[baseline] = training[problem][baseline]
            comparisons += compare_against_reference(groups, baseline)
        adjusted = holm_adjusted_p_values([c["p_value"] for c in comparisons]) if comparisons else []
        for comparison, holm_p in zip(comparisons, adjusted):
            rows.append([problem, comparison["method"], comparison["reference"], p_value_text(holm_p),
                         "yes" if holm_p < 0.05 else "no", f"{comparison['a12_method_better']:.2f}",
                         f"{comparison['effect_size']} ({comparison['direction']})"])
    text.append(markdown_table(["Problem", "GE method", "Baseline", "Holm p", "Significant", "A12 (GE better)", "Effect"],
                               rows) + "\n")
    return "\n".join(text)


def generation_zero_section(runs) -> str:
    text = ["## 4. Generation-0 diagnostics (RQ2), mean over all runs\n",
            "Invalid and unique fractions are of the whole population; size and depth are of valid individuals. "
            "'Resampled' is the mean number of candidates rejected per run (invalid + duplicate); 'Duplicates kept' "
            "counts duplicates accepted after the attempt limit.\n"]
    rows = []
    grouped = defaultdict(list)
    for run in runs:
        if run["experiment"] == "main_ablation" and run["generation_zero_diagnostics"]:
            grouped[(run["problem"], run["algorithm_label"])].append(run["generation_zero_diagnostics"])
    for problem in PROBLEM_ORDER:
        for method in GE_METHODS:
            diagnostics = grouped.get((problem, method))
            if not diagnostics:
                continue

            def mean_of(key):
                values = [d[key] for d in diagnostics if d[key] is not None]
                return float(np.mean(values)) if values else None

            rejected = np.mean([d["initialisation"]["invalid_candidates_rejected"] + d["initialisation"]["duplicate_candidates_rejected"]
                                for d in diagnostics])
            duplicates_kept = np.mean([d["initialisation"]["duplicates_accepted_after_giving_up"] for d in diagnostics])
            median_best = float(np.median([d["best_fitness"] if d["best_fitness"] is not None else math.inf for d in diagnostics]))
            rows.append([problem, method, f"{mean_of('invalid_fraction'):.1%}", f"{mean_of('unique_phenotype_fraction'):.1%}",
                         number(mean_of("tree_nodes_mean"), 3), number(mean_of("tree_nodes_std"), 3),
                         number(mean_of("tree_depth_mean"), 3), number(mean_of("genome_length_mean"), 3),
                         number(median_best), number(float(rejected), 3), number(float(duplicates_kept), 3)])
    text.append(markdown_table(["Problem", "Method", "Invalid", "Unique", "Nodes (mean)", "Nodes (sd)", "Depth (mean)",
                                "Genome length", "Median best gen-0 fitness", "Resampled", "Duplicates kept"], rows) + "\n")
    return "\n".join(text)


def sensitivity_section(runs) -> str:
    grouped = defaultdict(lambda: defaultdict(list))
    variant_order = []
    for run in sorted(runs, key=lambda r: r["seed"]):
        if run["experiment"] == "sensitivity":
            grouped[run["problem"]][run["variant"]].append(run["best_training_fitness"])
            if run["variant"] not in variant_order:
                variant_order.append(run["variant"])
    if not grouped:
        return ""
    text = ["## 5. Parameter sensitivity (RQ5), GE-RVD, one parameter changed at a time\n",
            "Each variant against the default setting: Mann–Whitney U, Holm-corrected within each problem. "
            "A12 is the probability that a run of the variant beats a run with the defaults.\n"]
    rows = []
    for problem in [p for p in PROBLEM_ORDER if p in grouped]:
        comparisons = {c["method"]: c for c in compare_against_reference(dict(grouped[problem]), "default")}
        for variant in variant_order:
            values = grouped[problem][variant]
            summary = descriptive_statistics(values)
            comparison = comparisons.get(variant)
            rows.append([problem, variant, number(summary["median"]),
                         f"{number(summary['first_quartile'])}–{number(summary['third_quartile'])}",
                         p_value_text(comparison["holm_adjusted_p_value"]) if comparison else "–",
                         f"{comparison['a12_method_better']:.2f}" if comparison else "–",
                         f"{comparison['effect_size']} ({comparison['direction']})" if comparison else "reference"])
    text.append(markdown_table(["Problem", "Variant", "Median", "IQR", "Holm p vs default", "A12", "Effect"], rows) + "\n")
    return "\n".join(text)


# ---------------------------------------------------------------------- figures
def style_axes(axes, title: str) -> None:
    axes.set_title(title, fontsize=10, color=TEXT_COLOUR, loc="left")
    axes.grid(True, color=GRID_COLOUR, linewidth=0.6)
    axes.set_axisbelow(True)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color("#9c9c9c")
    axes.tick_params(colors="#666666", labelsize=8)


def best_so_far_on_grid(trace, evaluation_grid) -> np.ndarray:
    """Turn a (evaluations, best) improvement trace into best-so-far values on a fixed grid."""
    trace_evaluations = np.array([point[0] for point in trace])
    trace_fitness = np.array([math.inf if point[1] is None else point[1] for point in trace], dtype=float)
    positions = np.searchsorted(trace_evaluations, evaluation_grid, side="right") - 1
    values = np.where(positions >= 0, trace_fitness[np.clip(positions, 0, None)], np.nan)
    values[~np.isfinite(values)] = np.nan
    return values


def plot_convergence(runs, figure_directory: Path) -> None:
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEM_ORDER):
        problem_runs = [r for r in runs if r["problem"] == problem and r["experiment"] in {"main_ablation", "baselines"}]
        if not problem_runs:
            axes.set_visible(False)
            continue
        budget = problem_runs[0]["evaluation_budget"]
        evaluation_grid = np.linspace(1, budget, 200)
        for method in ordered_methods({r["algorithm_label"] for r in problem_runs}):
            curves = np.array([best_so_far_on_grid(r["best_so_far_trace"], evaluation_grid)
                               for r in problem_runs if r["algorithm_label"] == method])
            with warnings.catch_warnings():  # early grid points can be all-NaN (no valid program yet)
                warnings.simplefilter("ignore", RuntimeWarning)
                median = np.nanmedian(curves, axis=0)
                lower, upper = np.nanpercentile(curves, [25, 75], axis=0)
            style = METHOD_STYLES.get(method, dict(color="#191919", linestyle="-"))
            axes.plot(evaluation_grid, median, linewidth=2, label=method, **style)
            axes.fill_between(evaluation_grid, lower, upper, color=style["color"], alpha=0.12, linewidth=0)
        if problem in REGRESSION_PROBLEMS:
            axes.set_yscale("log")
        axes.set_xlabel("Fitness evaluations", fontsize=9, color=TEXT_COLOUR)
        axes.set_ylabel("Best-so-far fitness (median, IQR band)", fontsize=9, color=TEXT_COLOUR)
        style_axes(axes, PROBLEM_TITLES[problem])
    handles, labels = all_axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", ncol=6, frameon=False, fontsize=9)
    figure.tight_layout(rect=(0, 0, 1, 0.95))
    figure.savefig(figure_directory / "convergence.png", dpi=150)
    plt.close(figure)


def plot_final_fitness_boxplots(runs, figure_directory: Path) -> None:
    training = group_final_fitness(runs, {"main_ablation", "baselines"})
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEM_ORDER):
        if problem not in training:
            axes.set_visible(False)
            continue
        methods = ordered_methods(training[problem])
        data = [np.array(training[problem][m], dtype=float) for m in methods]
        data = [values[np.isfinite(values)] for values in data]
        boxes = axes.boxplot(data, patch_artist=True, widths=0.55, medianprops=dict(color=TEXT_COLOUR, linewidth=1.5),
                             flierprops=dict(marker="o", markersize=4, markerfacecolor="none", markeredgecolor="#9c9c9c"))
        for patch, method in zip(boxes["boxes"], methods):
            patch.set_facecolor(METHOD_STYLES.get(method, {}).get("color", "#9c9c9c"))
            patch.set_alpha(0.55)
            patch.set_edgecolor("#666666")
        axes.set_xticks(range(1, len(methods) + 1), methods, rotation=25, fontsize=8)
        if problem in REGRESSION_PROBLEMS:
            axes.set_yscale("log")
        axes.set_ylabel("Final best training fitness", fontsize=9, color=TEXT_COLOUR)
        style_axes(axes, PROBLEM_TITLES[problem])
    figure.tight_layout()
    figure.savefig(figure_directory / "final_fitness_boxplots.png", dpi=150)
    plt.close(figure)


def plot_diversity_over_generations(runs, figure_directory: Path) -> None:
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEM_ORDER):
        for method in GE_METHODS:
            histories = [r["generation_history"] for r in runs if r["experiment"] == "main_ablation"
                         and r["problem"] == problem and r["algorithm_label"] == method]
            if not histories:
                continue
            unique_fraction = np.array([[g["unique_phenotype_fraction"] for g in history] for history in histories])
            axes.plot(np.arange(unique_fraction.shape[1]), np.median(unique_fraction, axis=0), linewidth=2,
                      label=method, **METHOD_STYLES[method])
        axes.set_ylim(0, 1.02)
        axes.set_xlabel("Generation", fontsize=9, color=TEXT_COLOUR)
        axes.set_ylabel("Unique programs / population (median)", fontsize=9, color=TEXT_COLOUR)
        style_axes(axes, PROBLEM_TITLES[problem].split(" (")[0])
    handles, labels = all_axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=9)
    figure.tight_layout(rect=(0, 0, 1, 0.95))
    figure.savefig(figure_directory / "diversity_over_generations.png", dpi=150)
    plt.close(figure)


def plot_sensitivity(runs, figure_directory: Path) -> None:
    sensitivity_runs = [r for r in runs if r["experiment"] == "sensitivity"]
    problems = [p for p in PROBLEM_ORDER if any(r["problem"] == p for r in sensitivity_runs)]
    if not problems:
        return
    figure, all_axes = plt.subplots(1, len(problems), figsize=(5.5 * len(problems), 5), squeeze=False)
    for axes, problem in zip(all_axes.flat, problems):
        variants = []
        for run in sorted(sensitivity_runs, key=lambda r: r["seed"]):
            if run["problem"] == problem and run["variant"] not in variants:
                variants.append(run["variant"])
        for row, variant in enumerate(variants):
            values = np.array([r["best_training_fitness"] for r in sensitivity_runs
                               if r["problem"] == problem and r["variant"] == variant], dtype=float)
            lower, median, upper = np.percentile(values, [25, 50, 75])
            colour = "#191919" if variant == "default" else "#257de0"
            axes.plot([lower, upper], [row, row], color=colour, linewidth=2)
            axes.plot(median, row, "o", color=colour, markersize=8, markeredgecolor="white", markeredgewidth=2)
        axes.set_yticks(range(len(variants)), variants, fontsize=8)
        axes.invert_yaxis()
        axes.set_xlabel("Final best training fitness (median and IQR)", fontsize=9, color=TEXT_COLOUR)
        if problem in REGRESSION_PROBLEMS:
            axes.set_xscale("log")
        style_axes(axes, PROBLEM_TITLES[problem])
    figure.tight_layout()
    figure.savefig(figure_directory / "sensitivity.png", dpi=150)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, default=Path("reports"))
    parser.add_argument("--treat-experiment-as", nargs=2, action="append", default=[], metavar=("NAME", "AS"),
                        help="analyse runs of experiment NAME as if they were AS, e.g. smoke_test main_ablation")
    arguments = parser.parse_args()

    runs = load_runs(arguments.results, dict(arguments.treat_experiment_as))
    if not runs:
        sys.exit(f"No result files found under {arguments.results}")
    figure_directory = arguments.output / "figures"
    figure_directory.mkdir(parents=True, exist_ok=True)

    sections = ["# GE-Init results summary\n",
                "Generated by `experiments/analyse_results.py` from the JSON files in `results/`. "
                f"{len(runs)} runs loaded. Figures are in `reports/figures/`.\n",
                descriptive_section(runs), initialiser_tests_section(runs), baseline_tests_section(runs),
                generation_zero_section(runs), sensitivity_section(runs)]
    (arguments.output / "results_summary.md").write_text("\n".join(section for section in sections if section))

    plot_convergence(runs, figure_directory)
    plot_final_fitness_boxplots(runs, figure_directory)
    plot_diversity_over_generations(runs, figure_directory)
    plot_sensitivity(runs, figure_directory)
    print(f"Wrote {arguments.output / 'results_summary.md'} and figures in {figure_directory}")


if __name__ == "__main__":
    main()
