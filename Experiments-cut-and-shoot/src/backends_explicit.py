"""Deterministic backend distribution: use the exact list from the config.

The default `backends_linear` randomly samples subsets of size 2..N from the
full backend list — that randomness breaks paired comparisons (Week 5 finding).
This module returns the configured list as a single subset, making each config
file describe exactly one pool. Use multiple configs to sweep pools.
"""


def backend_distribution(backends):
    return [list(backends)]
