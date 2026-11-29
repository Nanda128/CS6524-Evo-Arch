"""All parameters of one run, with the defaults from slide 8 (after Nicolau, 2017, Table 2)."""

from __future__ import annotations

from dataclasses import dataclass, field, fields

from ge_init.operators.replacement import elite_count_from_fraction


@dataclass
class RunSettings:
    # Evolutionary loop (slide 8)
    population_size: int = 500
    generations: int = 50
    tournament_fraction: float = 0.01        # tournament size = 1% of population
    crossover_probability: float = 0.5
    mutation_rate: float | None = None       # None means 1 / used length, per codon
    mutation_rate_multiplier: float = 1.0    # only changed in the sensitivity study
    elitism_fraction: float = 0.01
    # Representation
    codon_upper_bound: int = 65_536          # codons are integers in [0, 65536)
    maximum_tree_depth: int | None = 30      # deeper derivations are invalid (bloat control)
    # Initialisation: the method name and every method's own settings
    initialiser: str = "rvd"
    initialiser_settings: dict = field(default_factory=dict)
    # Problem-specific settings, e.g. {"step_limit": 400} for the Santa Fe ant
    problem_settings: dict = field(default_factory=dict)
    # Baseline-specific settings
    hill_climber_restart_after_stagnant_evaluations: int = 2_000

    @property
    def elite_count(self) -> int:
        return elite_count_from_fraction(self.population_size, self.elitism_fraction)

    @property
    def evaluation_budget(self) -> int:
        """Generation 0 plus every later generation's offspring (elites are not re-evaluated)."""
        return self.population_size + self.generations * (self.population_size - self.elite_count)

    def settings_for_chosen_initialiser(self) -> dict:
        return dict(self.initialiser_settings.get(self.initialiser, {}))

    @classmethod
    def from_dictionary(cls, values: dict) -> "RunSettings":
        known_names = {settings_field.name for settings_field in fields(cls)}
        unknown_names = set(values) - known_names
        if unknown_names:
            raise ValueError(f"Unknown run settings: {sorted(unknown_names)}")
        return cls(**values)
