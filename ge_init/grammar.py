"""BNF grammar parsing, plus the minimum depth and recursion of every production (used by SI and PTC2)."""

import math
import re
from dataclasses import dataclass
from pathlib import Path

NONTERMINAL_PATTERN = re.compile(r"<[^<>\s]+>")


@dataclass(frozen=True)
class GrammarSymbol:
    text: str
    is_nonterminal: bool


@dataclass
class Production:
    symbols: tuple
    minimum_depth_to_finish: float = math.inf
    minimum_expansions_to_finish: float = math.inf
    is_recursive: bool = False

    @property
    def nonterminal_children(self):
        return [symbol.text for symbol in self.symbols if symbol.is_nonterminal]

    def __str__(self):
        return "".join(symbol.text for symbol in self.symbols)


class Grammar:
    def __init__(self, start_symbol, productions_by_nonterminal, source_name="<string>"):
        self.start_symbol = start_symbol
        self.productions_by_nonterminal = productions_by_nonterminal
        self.source_name = source_name
        self.minimum_depth_by_nonterminal = {}
        self.minimum_expansions_by_nonterminal = {}
        self.check_every_nonterminal_is_defined()
        self.compute_minimum_depths()
        self.compute_minimum_expansions()
        self.compute_recursive_productions()

    def productions_for(self, nonterminal):
        return self.productions_by_nonterminal[nonterminal]

    def number_of_choices(self, nonterminal):
        return len(self.productions_for(nonterminal))

    def productions_that_fit_depth(self, nonterminal, remaining_depth):
        fitting_indices = []
        for index, production in enumerate(self.productions_for(nonterminal)):
            if production.minimum_depth_to_finish <= remaining_depth:
                fitting_indices.append(index)
        return fitting_indices

    def shallowest_productions(self, nonterminal):
        shallowest_depth = self.minimum_depth_by_nonterminal[nonterminal]
        shallowest_indices = []
        for index, production in enumerate(self.productions_for(nonterminal)):
            if production.minimum_depth_to_finish == shallowest_depth:
                shallowest_indices.append(index)
        return shallowest_indices

    def codon_range_within_depth(self, maximum_depth, nonterminal=None):
        """Fewest and most codons a derivation tree no deeper than maximum_depth can use.

        Used to calibrate the initialisers as Nicolau (2017) did: RND/RVD genome length and
        PTC2's size range are set from SI's maximum depth, so every method samples the same sizes.
        """
        nonterminal = nonterminal or self.start_symbol
        codon_for_choice = 1 if self.number_of_choices(nonterminal) > 1 else 0
        fewest, most = math.inf, -math.inf
        for production in self.productions_for(nonterminal):
            if production.minimum_depth_to_finish > maximum_depth:
                continue
            low = high = codon_for_choice
            for child in production.nonterminal_children:
                child_low, child_high = self.codon_range_within_depth(maximum_depth - 1, child)
                low, high = low + child_low, high + child_high
            fewest, most = min(fewest, low), max(most, high)
        return fewest, most

    def all_productions(self):
        for nonterminal, productions in self.productions_by_nonterminal.items():
            for production in productions:
                yield nonterminal, production

    def check_every_nonterminal_is_defined(self):
        used_nonterminals = [self.start_symbol]
        for _, production in self.all_productions():
            used_nonterminals.extend(production.nonterminal_children)
        for nonterminal in used_nonterminals:
            if nonterminal not in self.productions_by_nonterminal:
                raise ValueError(f"{self.source_name}: {nonterminal} is used but never defined")

    def compute_minimum_depths(self):
        for nonterminal in self.productions_by_nonterminal:
            self.minimum_depth_by_nonterminal[nonterminal] = math.inf
        something_changed = True
        while something_changed:
            something_changed = False
            for nonterminal, production in self.all_productions():
                child_depths = [self.minimum_depth_by_nonterminal[child] for child in production.nonterminal_children]
                production.minimum_depth_to_finish = 1 + max(child_depths, default=0)
                if production.minimum_depth_to_finish < self.minimum_depth_by_nonterminal[nonterminal]:
                    self.minimum_depth_by_nonterminal[nonterminal] = production.minimum_depth_to_finish
                    something_changed = True
        never_finishing = [name for name, depth in self.minimum_depth_by_nonterminal.items() if math.isinf(depth)]
        if never_finishing:
            raise ValueError(f"{self.source_name}: these non-terminals can never finish: {never_finishing}")

    def compute_minimum_expansions(self):
        """Fewest grammar expansions needed to finish each production (used by PTC2)."""
        for nonterminal in self.productions_by_nonterminal:
            self.minimum_expansions_by_nonterminal[nonterminal] = math.inf
        something_changed = True
        while something_changed:
            something_changed = False
            for nonterminal, production in self.all_productions():
                child_expansions = [self.minimum_expansions_by_nonterminal[child]
                                    for child in production.nonterminal_children]
                production.minimum_expansions_to_finish = 1 + sum(child_expansions)
                if production.minimum_expansions_to_finish < self.minimum_expansions_by_nonterminal[nonterminal]:
                    self.minimum_expansions_by_nonterminal[nonterminal] = production.minimum_expansions_to_finish
                    something_changed = True

    def compute_recursive_productions(self):
        for nonterminal, production in self.all_productions():
            production.is_recursive = False
            for child in production.nonterminal_children:
                if child == nonterminal or nonterminal in self.nonterminals_reachable_from(child):
                    production.is_recursive = True

    def nonterminals_reachable_from(self, start):
        reachable = set()
        to_visit = [start]
        while to_visit:
            current = to_visit.pop()
            for production in self.productions_for(current):
                for child in production.nonterminal_children:
                    if child not in reachable:
                        reachable.add(child)
                        to_visit.append(child)
        return reachable


def parse_production(text):
    symbols = []
    position = 0
    for match in NONTERMINAL_PATTERN.finditer(text):
        if match.start() > position:
            symbols.append(GrammarSymbol(text[position:match.start()], is_nonterminal=False))
        symbols.append(GrammarSymbol(match.group(), is_nonterminal=True))
        position = match.end()
    if position < len(text):
        symbols.append(GrammarSymbol(text[position:], is_nonterminal=False))
    return Production(tuple(symbols))


def split_into_rules(grammar_text, source_name):
    rules = []
    for raw_line in grammar_text.splitlines():
        line = raw_line.strip()
        if line == "" or line.startswith("#"):
            continue
        if "::=" in line:
            left_side, right_side = line.split("::=", 1)
            rules.append([left_side.strip(), right_side])
        elif line.startswith("|") and rules:
            rules[-1][1] += " " + line
        else:
            raise ValueError(f"{source_name}: cannot parse line: {raw_line!r}")
    if not rules:
        raise ValueError(f"{source_name}: grammar contains no rules")
    return rules


def parse_grammar_text(grammar_text, source_name="<string>"):
    rules = split_into_rules(grammar_text, source_name)
    productions_by_nonterminal = {}
    for left_side, right_side in rules:
        if not NONTERMINAL_PATTERN.fullmatch(left_side):
            raise ValueError(f"{source_name}: rule name {left_side!r} must look like <name>")
        productions = productions_by_nonterminal.setdefault(left_side, [])
        for alternative in right_side.split("|"):
            productions.append(parse_production(alternative.strip()))
    start_symbol = rules[0][0]
    return Grammar(start_symbol, productions_by_nonterminal, source_name)


def load_grammar_file(path):
    path = Path(path)
    return parse_grammar_text(path.read_text(), source_name=path.name)
