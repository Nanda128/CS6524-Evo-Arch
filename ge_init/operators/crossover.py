"""Effective one-point crossover.

A plain one-point crossover often cuts inside a genome's unused tail, which swaps
codons the mapper never reads and so changes nothing. *Effective* crossover picks each
parent's cut point inside the part of the genome that was actually used, so the swap
always affects the programs (as in Nicolau, 2017). The two cut points are chosen
independently, so genome lengths can change.
"""

from __future__ import annotations


def choose_cut_point_in_used_region(genome_length: int, used_codons: int, rng) -> int:
    """A cut position in [1, used_codons]; codons before it stay, codons from it are swapped."""
    upper_limit = max(1, min(used_codons, genome_length))
    return int(rng.integers(1, upper_limit + 1))


def effective_one_point_crossover(
    first_parent_genome: list[int],
    first_parent_used_codons: int,
    second_parent_genome: list[int],
    second_parent_used_codons: int,
    rng,
) -> tuple[list[int], list[int]]:
    """Return two new child genomes; the parents' genomes are not modified."""
    first_cut = choose_cut_point_in_used_region(len(first_parent_genome), first_parent_used_codons, rng)
    second_cut = choose_cut_point_in_used_region(len(second_parent_genome), second_parent_used_codons, rng)
    first_child = first_parent_genome[:first_cut] + second_parent_genome[second_cut:]
    second_child = second_parent_genome[:second_cut] + first_parent_genome[first_cut:]
    return first_child, second_child
