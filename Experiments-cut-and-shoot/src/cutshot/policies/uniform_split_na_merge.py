"""Ablation policy UN: uniform split + noise-aware merge.

Tricky bit: NA merge reads `_FIDELITY_CACHE` populated by NA split. With a
uniform split, the cache stays empty and merge silently falls back to uniform.
So we wrap uniform split to ALSO compute fidelities and prime the cache —
without changing the actual shot allocation.

This isolates the merge effect: does post-hoc fidelity weighting alone close
the motivating cc_sw gap, without changing dispatch?
"""

from . import noise_aware_policies as _na
from . import sw_fair_policies as _uniform


def split(backends, shots, fragment=None):
    # Uniform dispatch as usual.
    dispatch_ls, coefs = _uniform.split(backends, shots, fragment)
    # Side effect: populate the NA cache so merge can read it.
    if fragment is not None:
        try:
            _na._fidelities_for_fragment(backends, fragment)
        except Exception:
            # If fidelity estimation fails for any reason, merge will fall back to uniform.
            pass
    return dispatch_ls, coefs


# Reuse NA's fidelity-weighted merge unchanged.
merge = _na.merge
