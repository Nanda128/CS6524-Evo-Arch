"""How evolution starts: RND, RVD, SI and PTC2.

The first half builds derivation trees (full/grow for SI, PTC2) and encodes a tree as a genome
that maps back to exactly that tree. The second half is the four initialisers.
"""

from dataclasses import dataclass, field

from ge_init.mapping import create_individual_from_genome

# ---------------------------------------------------------------- derivation trees

@dataclass
class DerivationNode:
    nonterminal: str
    depth: int
    chosen_production_index: int | None = None
    children: list = field(default_factory=list)

    def expand(self, grammar, production_index):
        self.chosen_production_index = production_index
        production = grammar.productions_for(self.nonterminal)[production_index]
        self.children = []
        new_open_nodes = []
        for symbol in production.symbols:
            if symbol.is_nonterminal:
                child = DerivationNode(symbol.text, self.depth + 1)
                self.children.append(child)
                new_open_nodes.append(child)
            else:
                self.children.append(symbol.text)
        return new_open_nodes


def child_nodes(node):
    return [child for child in node.children if isinstance(child, DerivationNode)]


def random_codon_for_choice(choice_index, number_of_choices, codon_upper_bound, rng):
    largest_multiplier = (codon_upper_bound - 1 - choice_index) // number_of_choices
    return choice_index + number_of_choices * int(rng.integers(0, largest_multiplier + 1))


def encode_tree_as_genome(root, grammar, codon_upper_bound, rng):
    genome = []
    nodes_to_visit = [root]
    while nodes_to_visit:
        node = nodes_to_visit.pop()
        number_of_choices = grammar.number_of_choices(node.nonterminal)
        if number_of_choices > 1:
            codon = random_codon_for_choice(node.chosen_production_index, number_of_choices, codon_upper_bound, rng)
            genome.append(codon)
        nodes_to_visit.extend(reversed(child_nodes(node)))
    return genome


def tree_to_phenotype(root):
    program_parts = []
    items_to_visit = [root]
    while items_to_visit:
        item = items_to_visit.pop()
        if isinstance(item, str):
            program_parts.append(item)
        else:
            items_to_visit.extend(reversed(item.children))
    return "".join(program_parts)


def recursive_only(grammar, nonterminal, production_indices):
    productions = grammar.productions_for(nonterminal)
    return [index for index in production_indices if productions[index].is_recursive]


def expand_with_random_choice(node, candidate_indices, grammar, rng):
    chosen_index = int(rng.choice(candidate_indices))
    return node.expand(grammar, chosen_index)


def build_full_or_grow_tree(grammar, maximum_depth, use_full_method, rng):
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes = [root]
    while open_nodes:
        node = open_nodes.pop()
        remaining_depth = maximum_depth - node.depth + 1
        candidates = grammar.productions_that_fit_depth(node.nonterminal, remaining_depth)
        if not candidates:
            candidates = grammar.shallowest_productions(node.nonterminal)
        if use_full_method:
            recursive_candidates = recursive_only(grammar, node.nonterminal, candidates)
            if recursive_candidates:
                candidates = recursive_candidates
        open_nodes.extend(expand_with_random_choice(node, candidates, grammar, rng))
    return root


def take_random_open_node(open_nodes, rng):
    position = int(rng.integers(len(open_nodes)))
    open_nodes[position], open_nodes[-1] = open_nodes[-1], open_nodes[position]
    return open_nodes.pop()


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


# ---------------------------------------------------------------- initialisers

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
