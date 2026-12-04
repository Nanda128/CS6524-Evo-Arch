import numpy as np

NEAR_ZERO = 1e-6


def pdiv(numerator, denominator):
    numerator = np.asarray(numerator, dtype=float)
    denominator = np.asarray(denominator, dtype=float)
    safe = np.abs(denominator) > NEAR_ZERO
    safe_denominator = np.where(safe, denominator, 1.0)
    return np.where(safe, numerator / safe_denominator, 1.0)


def psqrt(value):
    return np.sqrt(np.abs(value))


def plog(value):
    absolute_value = np.abs(np.asarray(value, dtype=float))
    safe = absolute_value > NEAR_ZERO
    safe_argument = np.where(safe, absolute_value, 1.0)
    return np.where(safe, np.log(safe_argument), 0.0)


def square(value):
    return np.square(value)


PROTECTED_FUNCTIONS = {"pdiv": pdiv, "psqrt": psqrt, "plog": plog, "square": square}
