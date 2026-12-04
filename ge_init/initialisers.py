from ge_init.derivation_tree import build_full_or_grow_tree, build_ptc2_tree, encode_tree_as_genome
from ge_init.individual import create_individual_from_genome


class Initialiser:
    def __init__(self, codon_upper_bound, maximum_tree_depth, reject_invalid=True,
                 reject_duplicate_phenotypes=True, maximum_attempts_per_individual=100):
        self.codon_upper_bound = codon_upper_bound
        self.maximum_tree_depth = maximum_tree_depth
        self.reject_invalid = reject_invalid
        self.reject_duplicate_phenotypes = reject_duplicate_phenotypes
        self.maximum_attempts_per_individual = maximum_attempts_per_individual
        self.statistics = {}

    def make_candidate(self, grammar, rng, slot):
        raise NotImplementedError

    def reset_statistics(self):
        self.statistics = {
            "candidates_generated": 0,
            "invalid_candidates_rejected": 0,
            "duplicate_candidates_rejected": 0,
            "duplicates_accepted_after_giving_up": 0,
        }

    def create_population(self, population_size, grammar, rng):
        self.reset_statistics()
        population = []
        phenotypes_in_population = set()
        attempt_limit = population_size * self.maximum_attempts_per_individual

        while len(population) < population_size:
            candidate = self.make_candidate(grammar, rng, len(population))
            self.statistics["candidates_generated"] += 1
            still_allowed_to_reject = self.statistics["candidates_generated"] <= attempt_limit
            is_duplicate = candidate.phenotype in phenotypes_in_population

            if self.reject_invalid and not candidate.is_valid and still_allowed_to_reject:
                self.statistics["invalid_candidates_rejected"] += 1
                continue
            if self.reject_duplicate_phenotypes and is_duplicate:
                if still_allowed_to_reject:
                    self.statistics["duplicate_candidates_rejected"] += 1
                    continue
                self.statistics["duplicates_accepted_after_giving_up"] += 1

            population.append(candidate)
            if candidate.phenotype is not None:
                phenotypes_in_population.add(candidate.phenotype)
        return population

    def random_codons(self, count, rng):
        return rng.integers(0, self.codon_upper_bound, size=count).tolist()

    def individual_from_tree(self, tree, grammar, rng, tail_ratio):
        encoded_genome = encode_tree_as_genome(tree, grammar, self.codon_upper_bound, rng)
        tail = self.random_codons(round(len(encoded_genome) * tail_ratio), rng)
        return create_individual_from_genome(encoded_genome + tail, grammar, self.maximum_tree_depth)


class RandomInitialiser(Initialiser):
    def __init__(self, genome_length, codon_upper_bound, maximum_tree_depth, reject_invalid=False,
                 reject_duplicate_phenotypes=False, maximum_attempts_per_individual=100):
        super().__init__(codon_upper_bound, maximum_tree_depth, reject_invalid,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.genome_length = genome_length

    def make_candidate(self, grammar, rng, slot):
        genome = self.random_codons(self.genome_length, rng)
        return create_individual_from_genome(genome, grammar, self.maximum_tree_depth)


class RandomValidDistinctInitialiser(RandomInitialiser):
    def __init__(self, genome_length, codon_upper_bound, maximum_tree_depth, maximum_attempts_per_individual=100):
        super().__init__(genome_length, codon_upper_bound, maximum_tree_depth,
                         reject_invalid=True, reject_duplicate_phenotypes=True,
                         maximum_attempts_per_individual=maximum_attempts_per_individual)


class SensibleInitialiser(Initialiser):
    def __init__(self, minimum_depth, maximum_depth, tail_ratio, codon_upper_bound, maximum_tree_depth,
                 reject_duplicate_phenotypes=True, maximum_attempts_per_individual=100):
        super().__init__(codon_upper_bound, maximum_tree_depth, True,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.ramp_depths = list(range(minimum_depth, maximum_depth + 1))
        self.tail_ratio = tail_ratio

    def make_candidate(self, grammar, rng, slot):
        ramp_position = slot % len(self.ramp_depths)
        ramp_round = slot // len(self.ramp_depths)
        grammar_minimum = grammar.minimum_depth_by_nonterminal[grammar.start_symbol]
        depth_limit = max(self.ramp_depths[ramp_position], grammar_minimum)
        use_full_method = ramp_round % 2 == 0
        tree = build_full_or_grow_tree(grammar, depth_limit, use_full_method, rng)
        return self.individual_from_tree(tree, grammar, rng, self.tail_ratio)


class PTC2Initialiser(Initialiser):
    def __init__(self, minimum_size, maximum_size, maximum_depth, tail_ratio, codon_upper_bound,
                 maximum_tree_depth, reject_duplicate_phenotypes=True, maximum_attempts_per_individual=100):
        super().__init__(codon_upper_bound, maximum_tree_depth, True,
                         reject_duplicate_phenotypes, maximum_attempts_per_individual)
        self.minimum_size = minimum_size
        self.maximum_size = maximum_size
        self.maximum_depth = maximum_depth
        self.tail_ratio = tail_ratio

    def make_candidate(self, grammar, rng, slot):
        target_size = int(rng.integers(self.minimum_size, self.maximum_size + 1))
        tree = build_ptc2_tree(grammar, target_size, self.maximum_depth, rng)
        return self.individual_from_tree(tree, grammar, rng, self.tail_ratio)


INITIALISERS_BY_NAME = {
    "rnd": RandomInitialiser,
    "rvd": RandomValidDistinctInitialiser,
    "si": SensibleInitialiser,
    "ptc2": PTC2Initialiser,
}


def create_initialiser(name, codon_upper_bound, maximum_tree_depth, **method_settings):
    if name not in INITIALISERS_BY_NAME:
        raise ValueError(f"Unknown initialiser {name!r}; choose from {sorted(INITIALISERS_BY_NAME)}")
    initialiser_class = INITIALISERS_BY_NAME[name]
    return initialiser_class(codon_upper_bound=codon_upper_bound, maximum_tree_depth=maximum_tree_depth,
                             **method_settings)
