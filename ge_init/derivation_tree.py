from dataclasses import dataclass, field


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
    root = DerivationNode(grammar.start_symbol, depth=1)
    open_nodes = [root]
    nodes_expanded = 0
    while open_nodes and nodes_expanded + len(open_nodes) < target_size:
        node = take_random_open_node(open_nodes, rng)
        remaining_depth = maximum_depth - node.depth + 1
        fitting = grammar.productions_that_fit_depth(node.nonterminal, remaining_depth)
        recursive_fitting = recursive_only(grammar, node.nonterminal, fitting)
        if recursive_fitting:
            candidates = recursive_fitting
        elif fitting:
            candidates = fitting
        else:
            candidates = grammar.shallowest_productions(node.nonterminal)
        open_nodes.extend(expand_with_random_choice(node, candidates, grammar, rng))
        nodes_expanded += 1

    while open_nodes:
        node = open_nodes.pop()
        candidates = grammar.shallowest_productions(node.nonterminal)
        open_nodes.extend(expand_with_random_choice(node, candidates, grammar, rng))
    return root
