"""Integer-flip mutation.

Each codon in the used part of the genome is, with probability ``mutation_rate``,
replaced by a new random codon. The default rate is 1 / used length, so on average one
codon that matters changes per child. Codons in the unused tail are left alone because
changing them cannot affect the program.
"""

from __future__ import annotations


def mutation_rate_for(used_codons: int, configured_rate: float | None, rate_multiplier: float = 1.0) -> float:
    """``None`` in the config means "1 / used length"; the multiplier supports the sensitivity study."""
    base_rate = configured_rate if configured_rate is not None else 1.0 / max(1, used_codons)
    return min(1.0, base_rate * rate_multiplier)


def integer_flip_mutation(genome: list[int], used_codons: int, mutation_rate: float, codon_upper_bound: int, rng) -> list[int]:
    """Return a mutated copy of ``genome``; the original list is not modified."""
    mutated_genome = list(genome)
    mutable_length = min(used_codons, len(genome))
    if mutable_length == 0:
        return mutated_genome
    positions_to_mutate = (rng.random(mutable_length) < mutation_rate).nonzero()[0]
    for position in positions_to_mutate:
        mutated_genome[position] = int(rng.integers(0, codon_upper_bound))
    return mutated_genome
