"""Look up GE and the baselines by the names used in experiment configs."""

from ge_init.baselines import run_hill_climber, run_random_search
from ge_init.engine import run_grammatical_evolution

ALGORITHMS_BY_NAME = {
    "grammatical_evolution": run_grammatical_evolution,
    "random_search": run_random_search,
    "hill_climber": run_hill_climber,
}
