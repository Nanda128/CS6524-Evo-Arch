"""The four initialisation methods compared by GE-Init, built by name from config."""

from ge_init.initialisers.base_initialiser import Initialiser, InitialisationStatistics
from ge_init.initialisers.random_initialisers import RandomInitialiser, RandomValidDistinctInitialiser
from ge_init.initialisers.tree_initialisers import PTC2Initialiser, SensibleInitialiser

INITIALISER_CLASSES_BY_NAME = {
    "rnd": RandomInitialiser,
    "rvd": RandomValidDistinctInitialiser,
    "si": SensibleInitialiser,
    "ptc2": PTC2Initialiser,
}


def create_initialiser(initialiser_name: str, codon_upper_bound: int, maximum_tree_depth: int | None,
                       **method_settings) -> Initialiser:
    """Build an initialiser; ``method_settings`` come from the config's ``initialisers`` section."""
    if initialiser_name not in INITIALISER_CLASSES_BY_NAME:
        raise ValueError(f"Unknown initialiser {initialiser_name!r}; choose from {sorted(INITIALISER_CLASSES_BY_NAME)}")
    return INITIALISER_CLASSES_BY_NAME[initialiser_name](
        codon_upper_bound=codon_upper_bound, maximum_tree_depth=maximum_tree_depth, **method_settings
    )
