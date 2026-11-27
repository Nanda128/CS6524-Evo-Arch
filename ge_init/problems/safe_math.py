"""Protected arithmetic for symbolic regression (closure, Koza 1992).

Every function returns a finite number for any finite input, so programs never
crash on a division by zero or the log of a negative number. Overflow can still
produce infinities (for example ``square`` of a huge value); the regression
problems turn any non-finite prediction into the worst fitness.
"""

import numpy as np

# Below this magnitude a denominator or log argument is treated as zero.
NEAR_ZERO_THRESHOLD = 1e-6


def pdiv(numerator, denominator):
    """Protected division: returns 1 where the denominator is (almost) zero."""
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    denominator_is_safe = np.abs(denominator) > NEAR_ZERO_THRESHOLD
    safe_denominator = np.where(denominator_is_safe, denominator, 1.0)
    return np.where(denominator_is_safe, numerator / safe_denominator, 1.0)


def psqrt(value):
    """Protected square root: the square root of the absolute value."""
    return np.sqrt(np.abs(value))


def plog(value):
    """Protected natural log: log of the absolute value, and 0 near zero."""
    value = np.asarray(value, dtype=float)
    absolute_value = np.abs(value)
    argument_is_safe = absolute_value > NEAR_ZERO_THRESHOLD
    return np.where(argument_is_safe, np.log(np.where(argument_is_safe, absolute_value, 1.0)), 0.0)


def square(value):
    return np.square(value)


PROTECTED_FUNCTIONS = {"pdiv": pdiv, "psqrt": psqrt, "plog": plog, "square": square}
