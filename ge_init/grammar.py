"""BNF grammar loading and analysis for Grammatical Evolution.

A grammar file contains one rule per line in the form::

    <non-terminal> ::= alternative one | alternative two | ...

Lines starting with ``#`` are comments, and a line starting with ``|`` continues
the previous rule. Anything that is not written as ``<name>`` is terminal text and
is copied into the program exactly as written (including spaces).

Besides parsing, this module pre-computes two facts about every production that the
tree-based initialisers (SI and PTC2) need:

* the minimum derivation-tree depth required to finish that production, so an
  initialiser never starts a branch it cannot close within a depth limit;
* whether the production is recursive, i.e. whether it can lead back to the
  non-terminal it belongs to, so that "full" trees and PTC2 can keep growing.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

NONTERMINAL_PATTERN = re.compile(r"<[^<>\s]+>")


@dataclass(frozen=True)
class GrammarSymbol:
    """One symbol on the right-hand side of a production."""

    text: str
    is_nonterminal: bool


@dataclass
class Production:
    """One alternative of a rule, plus facts pre-computed by ``Grammar``."""

    symbols: tuple[GrammarSymbol, ...]
    minimum_depth_to_finish: float = math.inf
    is_recursive: bool = False

    @property
    def nonterminal_children(self) -> list[str]:
        return [symbol.text for symbol in self.symbols if symbol.is_nonterminal]

    def __str__(self) -> str:
        return "".join(symbol.text for symbol in self.symbols)


@dataclass
class Grammar:
    """A context-free grammar in BNF, ready for genotype-to-phenotype mapping."""

    start_symbol: str
    productions_by_nonterminal: dict[str, list[Production]]
    minimum_depth_by_nonterminal: dict[str, float] = field(default_factory=dict)
    source_name: str = "<string>"

    def __post_init__(self) -> None:
        self._check_every_nonterminal_is_defined()
        self._compute_minimum_depths()
        self._compute_recursive_productions()

    # ------------------------------------------------------------------ queries
    def productions_for(self, nonterminal: str) -> list[Production]:
        return self.productions_by_nonterminal[nonterminal]

    def number_of_choices(self, nonterminal: str) -> int:
        return len(self.productions_by_nonterminal[nonterminal])

    def productions_that_fit_depth(self, nonterminal: str, remaining_depth: int) -> list[int]:
        """Indices of productions that can be finished within ``remaining_depth`` levels.

        ``remaining_depth`` counts the node being expanded itself, so a production made
        only of terminals needs a remaining depth of at least 1.
        """
        return [
            production_index
            for production_index, production in enumerate(self.productions_for(nonterminal))
            if production.minimum_depth_to_finish <= remaining_depth
        ]

    def shallowest_productions(self, nonterminal: str) -> list[int]:
        """Indices of the productions that finish the derivation as quickly as possible."""
        shallowest_depth = self.minimum_depth_by_nonterminal[nonterminal]
        return [
            production_index
            for production_index, production in enumerate(self.productions_for(nonterminal))
            if production.minimum_depth_to_finish == shallowest_depth
        ]

    # ------------------------------------------------------- grammar analysis
    def _check_every_nonterminal_is_defined(self) -> None:
        if self.start_symbol not in self.productions_by_nonterminal:
            raise ValueError(f"{self.source_name}: start symbol {self.start_symbol} has no rule")
        for nonterminal, productions in self.productions_by_nonterminal.items():
            for production in productions:
                for child in production.nonterminal_children:
                    if child not in self.productions_by_nonterminal:
                        raise ValueError(
                            f"{self.source_name}: {child} is used in {nonterminal} but never defined"
                        )

    def _compute_minimum_depths(self) -> None:
        """Fixed-point iteration: a node's depth is 1 + the deepest child it must contain."""
        self.minimum_depth_by_nonterminal = {nt: math.inf for nt in self.productions_by_nonterminal}
        something_changed = True
        while something_changed:
            something_changed = False
            for nonterminal, productions in self.productions_by_nonterminal.items():
                for production in productions:
                    deepest_child = max(
                        (self.minimum_depth_by_nonterminal[c] for c in production.nonterminal_children),
                        default=0,
                    )
                    production.minimum_depth_to_finish = 1 + deepest_child
                    if production.minimum_depth_to_finish < self.minimum_depth_by_nonterminal[nonterminal]:
                        self.minimum_depth_by_nonterminal[nonterminal] = production.minimum_depth_to_finish
                        something_changed = True
        never_terminating = [nt for nt, depth in self.minimum_depth_by_nonterminal.items() if math.isinf(depth)]
        if never_terminating:
            raise ValueError(f"{self.source_name}: these non-terminals can never finish: {never_terminating}")

    def _compute_recursive_productions(self) -> None:
        """A production is recursive if one of its non-terminals can derive its own left-hand side."""
        reachable_from = {nt: self._nonterminals_reachable_from(nt) for nt in self.productions_by_nonterminal}
        for nonterminal, productions in self.productions_by_nonterminal.items():
            for production in productions:
                production.is_recursive = any(
                    child == nonterminal or nonterminal in reachable_from[child]
                    for child in production.nonterminal_children
                )

    def _nonterminals_reachable_from(self, starting_nonterminal: str) -> set[str]:
        reachable: set[str] = set()
        still_to_visit = [starting_nonterminal]
        while still_to_visit:
            current = still_to_visit.pop()
            for production in self.productions_by_nonterminal[current]:
                for child in production.nonterminal_children:
                    if child not in reachable:
                        reachable.add(child)
                        still_to_visit.append(child)
        return reachable


# ---------------------------------------------------------------------- parsing
def parse_production_text(alternative_text: str) -> Production:
    """Split one alternative into non-terminal and terminal symbols, keeping spacing."""
    symbols: list[GrammarSymbol] = []
    position = 0
    for match in NONTERMINAL_PATTERN.finditer(alternative_text):
        if match.start() > position:
            symbols.append(GrammarSymbol(alternative_text[position:match.start()], is_nonterminal=False))
        symbols.append(GrammarSymbol(match.group(), is_nonterminal=True))
        position = match.end()
    if position < len(alternative_text):
        symbols.append(GrammarSymbol(alternative_text[position:], is_nonterminal=False))
    return Production(symbols=tuple(symbols))


def parse_grammar_text(grammar_text: str, source_name: str = "<string>") -> Grammar:
    """Parse BNF text. The first rule's left-hand side is the start symbol."""
    rule_texts: list[tuple[str, str]] = []
    for raw_line in grammar_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "::=" in line:
            left_hand_side, right_hand_side = line.split("::=", 1)
            rule_texts.append((left_hand_side.strip(), right_hand_side))
        elif line.startswith("|") and rule_texts:
            previous_left, previous_right = rule_texts[-1]
            rule_texts[-1] = (previous_left, previous_right + " " + line)
        else:
            raise ValueError(f"{source_name}: cannot parse line: {raw_line!r}")

    productions_by_nonterminal: dict[str, list[Production]] = {}
    for left_hand_side, right_hand_side in rule_texts:
        if not NONTERMINAL_PATTERN.fullmatch(left_hand_side):
            raise ValueError(f"{source_name}: rule name {left_hand_side!r} must look like <name>")
        alternatives = [alternative.strip() for alternative in right_hand_side.split("|")]
        productions_by_nonterminal.setdefault(left_hand_side, []).extend(
            parse_production_text(alternative) for alternative in alternatives
        )
    if not rule_texts:
        raise ValueError(f"{source_name}: grammar contains no rules")
    return Grammar(
        start_symbol=rule_texts[0][0],
        productions_by_nonterminal=productions_by_nonterminal,
        source_name=source_name,
    )


def load_grammar_file(grammar_path: str | Path) -> Grammar:
    grammar_path = Path(grammar_path)
    return parse_grammar_text(grammar_path.read_text(), source_name=grammar_path.name)
