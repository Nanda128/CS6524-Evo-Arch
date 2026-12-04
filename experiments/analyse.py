"""Turn the JSON run records into the statistics tables (reports/results_summary.md) and figures (reports/figures/)."""

import argparse
import json
import math
import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ge_init.stats import (
    compare_against_reference,
    descriptive_statistics,
    holm_adjusted_p_values,
    kruskal_wallis_p_value,
)
from ge_init.problems import create_problem

PROBLEMS = ["keijzer6", "vladislavleva4", "santa_fe_ant", "multiplexer11"]
TITLES = {
    "keijzer6": "Keijzer-6 (training RMSE)",
    "vladislavleva4": "Vladislavleva-4 (training RMSE)",
    "santa_fe_ant": "Santa Fe ant (food left of 89)",
    "multiplexer11": "11-multiplexer (cases wrong of 2,048)",
}
REGRESSION_PROBLEMS = {"keijzer6", "vladislavleva4"}
GE_METHODS = ["GE-RND", "GE-RVD", "GE-SI", "GE-PTC2"]
BASELINE_METHODS = ["RandomSearch", "HillClimber"]
MAIN_EXPERIMENTS = ["main_ablation", "baselines"]
COLOURS = {"GE-RND": "#257de0", "GE-RVD": "#f47230", "GE-SI": "#00b894", "GE-PTC2": "#f2a600",
           "RandomSearch": "#666666", "HillClimber": "#666666"}
LINE_STYLES = {"RandomSearch": "--", "HillClimber": ":"}


def load_runs(results_directory, experiment_renames):
    records = []
    for path in sorted(Path(results_directory).rglob("seed_*.json")):
        records.append(json.loads(path.read_text(encoding="utf-8")))
    if not records:
        return pd.DataFrame()
    runs = pd.DataFrame(records).rename(columns={"algorithm_label": "method"})
    runs["experiment"] = runs["experiment"].replace(experiment_renames)
    runs["best_training_fitness"] = runs["best_training_fitness"].fillna(math.inf)
    return runs.sort_values("seed", kind="stable")


def default_runs(runs, experiments):
    return runs[runs["experiment"].isin(experiments) & (runs["variant"] == "default")]


def in_display_order(methods):
    known_order = GE_METHODS + BASELINE_METHODS
    ordered = [method for method in known_order if method in set(methods)]
    others = sorted(set(methods) - set(known_order))
    return ordered + others


def problems_in(runs):
    return [problem for problem in PROBLEMS if problem in set(runs["problem"])]


def fitness_by_method(problem_runs, methods):
    values = {}
    for method in methods:
        method_fitness = problem_runs.loc[problem_runs["method"] == method, "best_training_fitness"]
        if len(method_fitness) > 0:
            values[method] = method_fitness.tolist()
    return values


def format_number(value: float | int | np.floating | np.integer | None, digits: int = 4) -> str:
    if value is None:
        return "–"
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if math.isnan(number):
            return "–"
        if math.isinf(number):
            return "∞"
        if abs(number) >= 1e4 or 0 < abs(number) < 1e-3:
            return f"{number:.2e}"
        return f"{number:.{digits}g}"
    return f"{int(value):.{digits}g}"


def format_p(p_value: float) -> str:
    return "<0.001" if p_value < 0.001 else f"{p_value:.3f}"


def format_range(low, high):
    return f"{format_number(low)}–{format_number(high)}"


def format_effect(comparison):
    return f"{comparison['effect_size']} ({comparison['direction']})"


def markdown_table(rows, header):
    table = pd.DataFrame(rows, columns=header).astype(str)
    return table.to_markdown(index=False, disable_numparse=True) + "\n"


def descriptive_row(method, method_runs, is_regression):
    summary = descriptive_statistics(method_runs["best_training_fitness"].tolist())
    successful_runs = method_runs[method_runs["success"]]
    row = [
        method, summary["runs"],
        format_number(summary["best"]), format_number(summary["worst"]),
        format_number(summary["mean"]), format_number(summary["median"]),
        format_number(summary["standard_deviation"]),
        format_range(summary["first_quartile"], summary["third_quartile"]),
        f"{len(successful_runs)}/{len(method_runs)}",
        format_number(successful_runs["evaluations_to_target"].median()) if len(successful_runs) else "–",
    ]
    if is_regression:
        test_fitness = method_runs["best_test_fitness"].dropna()
        row.append(format_number(test_fitness.median()) if len(test_fitness) else "–")
    return row


def descriptive_section(runs):
    main = default_runs(runs, MAIN_EXPERIMENTS)
    text = ["## 1. Final best training fitness (lower is better; Runs = seeded runs per method)\n"]
    for problem in problems_in(main):
        problem_runs = main[main["problem"] == problem]
        is_regression = problem in REGRESSION_PROBLEMS
        rows = []
        for method in in_display_order(problem_runs["method"].unique()):
            rows.append(descriptive_row(method, problem_runs[problem_runs["method"] == method], is_regression))
        header = ["Method", "Runs", "Best", "Worst", "Mean", "Median", "Std", "IQR", "Successes",
                  "Median evals to target"]
        if is_regression:
            header.append("Median test RMSE")
        threshold = problem_runs["success_threshold"].iloc[0]
        text.append(f"### {TITLES[problem]}\n\nSuccess = best training fitness ≤ {threshold}.\n")
        text.append(markdown_table(rows, header))
    return "\n".join(text)


def initialiser_tests_section(runs):
    ablation = default_runs(runs, ["main_ablation"])
    rows = []
    for problem in problems_in(ablation):
        groups = fitness_by_method(ablation[ablation["problem"] == problem], GE_METHODS)
        kruskal_p = kruskal_wallis_p_value(*groups.values())
        for comparison in compare_against_reference(groups, "GE-RND"):
            rows.append([problem, format_p(kruskal_p), comparison["method"], format_p(comparison["p_value"]),
                         format_p(comparison["holm_adjusted_p_value"]),
                         "yes" if comparison["significant"] else "no",
                         f"{comparison['a12_method_better']:.2f}", format_effect(comparison)])
    header = ["Problem", "Kruskal–Wallis p", "Method vs GE-RND", "p", "Holm p", "Significant (α=0.05)",
              "A12", "Effect"]
    return ("## 2. Do the initialisers differ? (RQ1)\n\n"
            "Kruskal–Wallis across the four initialisers, then each initialiser against GE-RND with a two-sided "
            "Mann–Whitney U (Wilcoxon rank-sum) test, Holm-corrected within each problem. A12 is the probability "
            "that a run of the method beats a run of GE-RND (0.5 = no difference).\n\n"
            + markdown_table(rows, header))


def baseline_tests_section(runs):
    main = default_runs(runs, MAIN_EXPERIMENTS)
    rows = []
    for problem in problems_in(main):
        problem_runs = main[main["problem"] == problem]
        comparisons = []
        for baseline in BASELINE_METHODS:
            groups = fitness_by_method(problem_runs, GE_METHODS + [baseline])
            if baseline in groups:
                comparisons.extend(compare_against_reference(groups, baseline))
        holm_p_values = holm_adjusted_p_values([comparison["p_value"] for comparison in comparisons])
        for comparison, holm_p in zip(comparisons, holm_p_values):
            rows.append([problem, comparison["method"], comparison["reference"], format_p(holm_p),
                         "yes" if holm_p < 0.05 else "no", f"{comparison['a12_method_better']:.2f}",
                         format_effect(comparison)])
    header = ["Problem", "GE method", "Baseline", "Holm p", "Significant", "A12 (GE better)", "Effect"]
    return ("## 3. Does GE beat the baselines? (RQ4)\n\n"
            "Each GE variant against random search and against the hill climber (same budget, same seeds), "
            "Mann–Whitney U with Holm correction over the 8 comparisons per problem.\n\n"
            + markdown_table(rows, header))


def generation_zero_table(runs):
    ablation = runs[(runs["experiment"] == "main_ablation") & runs["generation_zero_diagnostics"].notna()]
    diagnostics = pd.json_normalize(ablation["generation_zero_diagnostics"].tolist())
    diagnostics["problem"] = ablation["problem"].to_numpy()
    diagnostics["method"] = ablation["method"].to_numpy()
    diagnostics["best_fitness"] = diagnostics["best_fitness"].fillna(math.inf)
    diagnostics["resampled"] = (diagnostics["initialisation.invalid_candidates_rejected"]
                                + diagnostics["initialisation.duplicate_candidates_rejected"])
    diagnostics["duplicates_kept"] = diagnostics["initialisation.duplicates_accepted_after_giving_up"]
    grouped = diagnostics.groupby(["problem", "method"])
    means = grouped[["invalid_fraction", "unique_phenotype_fraction", "tree_nodes_mean", "tree_nodes_std",
                     "tree_depth_mean", "genome_length_mean", "best_fitness", "resampled", "duplicates_kept"]].mean()
    means["median_best_fitness"] = grouped["best_fitness"].median()
    return means


def generation_zero_section(runs):
    means = generation_zero_table(runs)
    rows = []
    for problem in PROBLEMS:
        for method in GE_METHODS:
            if (problem, method) not in means.index:
                continue
            row = means.loc[(problem, method)]
            rows.append([problem, method, f"{row['invalid_fraction']:.1%}", f"{row['unique_phenotype_fraction']:.1%}",
                         format_number(row["tree_nodes_mean"], 3), format_number(row["tree_nodes_std"], 3),
                         format_number(row["tree_depth_mean"], 3), format_number(row["genome_length_mean"], 3),
                         format_number(row["best_fitness"]), format_number(row["median_best_fitness"]),
                         format_number(row["resampled"], 3), format_number(row["duplicates_kept"], 3)])
    header = ["Problem", "Method", "Invalid", "Unique", "Nodes (mean)", "Nodes (sd)", "Depth (mean)",
              "Genome length", "Mean best gen-0", "Median best gen-0", "Resampled", "Duplicates kept"]
    return ("## 4. Generation-0 diagnostics (RQ2), mean over all runs\n\n"
            "Invalid and unique fractions are of the whole population; size and depth are of valid individuals. "
            "'Mean best gen-0' is the measure Nicolau (2017, Table 5) reports. 'Resampled' is the mean number of "
            "candidates rejected per run (invalid + duplicate); 'Duplicates kept' counts duplicates accepted after "
            "the attempt limit.\n\n"
            + markdown_table(rows, header))


def sensitivity_values(runs, problem):
    problem_runs = runs[(runs["experiment"] == "sensitivity") & (runs["problem"] == problem)]
    values = {}
    for variant in problem_runs["variant"].unique():
        values[variant] = problem_runs.loc[problem_runs["variant"] == variant, "best_training_fitness"].tolist()
    return values


def sensitivity_section(runs):
    sensitivity = runs[runs["experiment"] == "sensitivity"]
    if sensitivity.empty:
        return ""
    rows = []
    for problem in problems_in(sensitivity):
        values = sensitivity_values(runs, problem)
        comparisons = {comparison["method"]: comparison
                       for comparison in compare_against_reference(values, "default")}
        for variant, variant_values in values.items():
            summary = descriptive_statistics(variant_values)
            row = [problem, variant, format_number(summary["median"]),
                   format_range(summary["first_quartile"], summary["third_quartile"])]
            if variant in comparisons:
                comparison = comparisons[variant]
                row += [format_p(comparison["holm_adjusted_p_value"]), f"{comparison['a12_method_better']:.2f}",
                        format_effect(comparison)]
            else:
                row += ["–", "–", "reference"]
            rows.append(row)
    header = ["Problem", "Variant", "Median", "IQR", "Holm p vs default", "A12", "Effect"]
    return ("## 5. Parameter sensitivity (RQ5), GE-RVD, one parameter changed at a time\n\n"
            "Each variant against the default setting: Mann–Whitney U, Holm-corrected within each problem. "
            "A12 is the probability that a run of the variant beats a run with the defaults.\n\n"
            + markdown_table(rows, header))


def style_axes(axes, title, x_label, y_label):
    axes.set_title(title, fontsize=10, loc="left")
    axes.set_xlabel(x_label, fontsize=9)
    axes.set_ylabel(y_label, fontsize=9)
    axes.grid(True, color="#e5e5e5", linewidth=0.6)
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    axes.tick_params(labelsize=8)


def save_figure(figure, path, legend_columns=0):
    if legend_columns > 0:
        handles, labels = figure.axes[0].get_legend_handles_labels()
        figure.legend(handles, labels, loc="upper center", ncol=legend_columns, frameon=False, fontsize=9)
        figure.tight_layout(rect=(0, 0, 1, 0.95))
    else:
        figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def best_so_far_on_grid(trace, grid):
    trace_evaluations = np.array([evaluations for evaluations, _ in trace])
    trace_fitness = np.array([math.inf if fitness is None else fitness for _, fitness in trace], dtype=float)
    positions = np.searchsorted(trace_evaluations, grid, side="right") - 1
    values = np.where(positions >= 0, trace_fitness[np.clip(positions, 0, None)], np.nan)
    values[~np.isfinite(values)] = np.nan
    return values


def median_and_quartiles(curves):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        median = np.nanmedian(curves, axis=0)
        lower, upper = np.nanpercentile(curves, [25, 75], axis=0)
    return median, lower, upper


def plot_convergence(runs, folder):
    main = runs[runs["experiment"].isin(MAIN_EXPERIMENTS)]
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEMS):
        problem_runs = main[main["problem"] == problem]
        if problem_runs.empty:
            axes.set_visible(False)
            continue
        grid = np.linspace(1, problem_runs["evaluation_budget"].iloc[0], 200)
        for method in in_display_order(problem_runs["method"].unique()):
            traces = problem_runs.loc[problem_runs["method"] == method, "best_so_far_trace"]
            curves = np.array([best_so_far_on_grid(trace, grid) for trace in traces])
            median, lower, upper = median_and_quartiles(curves)
            colour = COLOURS.get(method, "#191919")
            axes.plot(grid, median, linewidth=2, label=method, color=colour, linestyle=LINE_STYLES.get(method, "-"))
            axes.fill_between(grid, lower, upper, color=colour, alpha=0.12, linewidth=0)
        if problem in REGRESSION_PROBLEMS:
            axes.set_yscale("log")
        style_axes(axes, TITLES[problem], "Fitness evaluations", "Best-so-far fitness (median, IQR band)")
    save_figure(figure, folder / "convergence.png", legend_columns=6)


def plot_final_fitness_boxplots(runs, folder):
    main = default_runs(runs, MAIN_EXPERIMENTS)
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEMS):
        problem_runs = main[main["problem"] == problem]
        if problem_runs.empty:
            axes.set_visible(False)
            continue
        methods = in_display_order(problem_runs["method"].unique())
        finite_values = []
        for method in methods:
            fitness = problem_runs.loc[problem_runs["method"] == method, "best_training_fitness"]
            finite_values.append(fitness[np.isfinite(fitness)].to_numpy())
        boxes = axes.boxplot(finite_values, patch_artist=True, widths=0.55,
                             medianprops={"color": "#191919", "linewidth": 1.5})
        for box, method in zip(boxes["boxes"], methods):
            box.set(facecolor=COLOURS.get(method, "#9c9c9c"), alpha=0.55, edgecolor="#666666")
        axes.set_xticks(range(1, len(methods) + 1), methods, rotation=25, fontsize=8)
        if problem in REGRESSION_PROBLEMS:
            axes.set_yscale("log")
        style_axes(axes, TITLES[problem], "", "Final best training fitness")
    save_figure(figure, folder / "final_fitness_boxplots.png")


def plot_diversity_over_generations(runs, folder):
    ablation = runs[runs["experiment"] == "main_ablation"]
    figure, all_axes = plt.subplots(2, 2, figsize=(11, 8))
    for axes, problem in zip(all_axes.flat, PROBLEMS):
        for method in GE_METHODS:
            histories = ablation.loc[(ablation["problem"] == problem) & (ablation["method"] == method),
            "generation_history"]
            if histories.empty:
                continue
            unique_fraction = np.array([[generation["unique_phenotype_fraction"] for generation in history]
                                        for history in histories])
            axes.plot(np.median(unique_fraction, axis=0), linewidth=2, label=method, color=COLOURS[method])
        axes.set_ylim(0, 1.02)
        style_axes(axes, TITLES[problem].split(" (")[0], "Generation", "Unique programs / population (median)")
    save_figure(figure, folder / "diversity_over_generations.png", legend_columns=4)


def plot_sensitivity(runs, folder):
    problems = problems_in(runs[runs["experiment"] == "sensitivity"])
    if not problems:
        return
    figure, all_axes = plt.subplots(1, len(problems), figsize=(5.5 * len(problems), 5), squeeze=False)
    for axes, problem in zip(all_axes.flat, problems):
        values = sensitivity_values(runs, problem)
        for row, (variant, variant_values) in enumerate(values.items()):
            lower, median, upper = np.percentile(np.array(variant_values, dtype=float), [25, 50, 75])
            colour = "#191919" if variant == "default" else "#257de0"
            axes.plot([lower, upper], [row, row], color=colour, linewidth=2)
            axes.plot(median, row, "o", color=colour, markersize=8, markeredgecolor="white", markeredgewidth=2)
        axes.set_yticks(range(len(values)), list(values), fontsize=8)
        axes.invert_yaxis()
        if problem in REGRESSION_PROBLEMS:
            axes.set_xscale("log")
        style_axes(axes, TITLES[problem], "Final best training fitness (median and IQR)", "")
    save_figure(figure, folder / "sensitivity.png")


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


def run_outcomes_section(runs):
    ablation = default_runs(runs, ["main_ablation"])
    has_history = ablation["generation_history"].apply(lambda history: isinstance(history, list) and len(history) > 0)
    ablation = ablation[has_history]  # GE runs only: the baselines record no generations
    if ablation.empty:
        return ""
    rows, notes = [], []
    for problem in problems_in(ablation):
        problem_runs = ablation[ablation["problem"] == problem]
        constant_rmse = constant_predictor_rmse(problem) if problem in REGRESSION_PROBLEMS else None
        for method in in_display_order(problem_runs["method"].unique()):
            method_runs = problem_runs[problem_runs["method"] == method]
            still_improving = sum(improved_in_last_generations(h) for h in method_runs["generation_history"])
            sizes = method_runs["best_derivation_tree_nodes"].dropna()
            stuck = "–"
            if constant_rmse is not None:
                stuck_count = int((method_runs["best_training_fitness"] >= constant_rmse - 1e-4).sum())
                stuck = f"{stuck_count}/{len(method_runs)}"
            rows.append([problem, method, f"{still_improving}/{len(method_runs)}",
                         f"{int(method_runs['success'].sum())}/{len(method_runs)}",
                         format_number(sizes.median(), 3) if len(sizes) else "–", stuck])
        if constant_rmse is not None:
            note = f"* {problem}: constant predictor RMSE {constant_rmse:.4f}."
            repeated = problem_runs["best_phenotype"].value_counts()
            repeated = repeated[repeated > 1].head(3)  # programs that several runs ended on
            if len(repeated):
                note += " Best programs found by several runs: " + "; ".join(
                    f"`{program}` ({count} runs)" for program, count in repeated.items()) + "."
            notes.append(note)
    header = ["Problem", "Method", "Improved in last 10 generations", "Solved",
              "Best program size (median nodes)", "Stuck at constant predictor"]
    return ("## 6. Convergence and run outcomes, main ablation\n\n"
            "'Improved in last 10 generations' counts runs whose best fitness still got better between generation "
            "40 and 50: runs that had not yet converged. 'Stuck at constant predictor' counts regression runs whose "
            "best program does no better than always predicting the training mean.\n\n"
            + markdown_table(rows, header) + "\n" + "\n".join(notes) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Build the results tables and figures from results/*.json.")
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--output", type=Path, default=Path("reports"))
    parser.add_argument("--treat-experiment-as", nargs=2, action="append", default=[], metavar=("NAME", "AS"),
                        help="analyse runs of experiment NAME as if they were AS, e.g. smoke_test main_ablation")
    args = parser.parse_args()

    runs = load_runs(args.results, dict(args.treat_experiment_as))
    if runs.empty:
        sys.exit(f"No result files found under {args.results}")
    figure_folder = args.output / "figures"
    figure_folder.mkdir(parents=True, exist_ok=True)

    sections = [
        "# GE-Init results summary\n",
        f"Generated by `experiments/analyse.py` from the JSON files in `results/`. "
        f"{len(runs)} runs loaded. Figures are in `reports/figures/`.\n",
        descriptive_section(runs),
        initialiser_tests_section(runs),
        baseline_tests_section(runs),
        generation_zero_section(runs),
        sensitivity_section(runs),
        run_outcomes_section(runs),
    ]
    summary_text = "\n".join(section for section in sections if section)
    (args.output / "results_summary.md").write_text(summary_text, encoding="utf-8")

    plot_convergence(runs, figure_folder)
    plot_final_fitness_boxplots(runs, figure_folder)
    plot_diversity_over_generations(runs, figure_folder)
    plot_sensitivity(runs, figure_folder)
    print(f"Wrote {args.output / 'results_summary.md'} and figures in {figure_folder}")


if __name__ == "__main__":
    main()
