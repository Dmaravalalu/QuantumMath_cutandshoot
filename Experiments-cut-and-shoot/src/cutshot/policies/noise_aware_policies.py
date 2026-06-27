"""Noise-aware shotwise split and merge policies.

Implements the same interface as `sw_fair_policies` (`split(...)` / `merge(...)`)
but weights backends by an estimated per-fragment fidelity instead of uniformly.

Three split variants are exported:

  - split_linear(backends, shots, fragment)   shots_k ∝ F_k
  - split_exp(backends, shots, fragment)      shots_k ∝ exp(β · F_k), β = 3
  - split_threshold(backends, shots, fragment) zero shots if F_k < τ; rest linear

A single merge is exported:

  - merge(counts)  weight_k = F_k / Σ F_j, looked up from the cache the
                   matching split already populated. Falls back to uniform if
                   the cache is missing.

To match the existing module loading convention used by cutshot/main.py, this
file also exports two module-level aliases `split` and `merge` that pair the
exponential split with the fidelity-weighted merge (the default operational
combination).
"""

import math
import os
import statistics
import sys
from collections import defaultdict

# Pull in the fidelity estimator that lives at the project root.
# Vendored-copy decision (per project memory) means the policy lives inside
# cutshot/policies/, but fidelity.py stays at the root as a single source of
# truth for both analysis scripts and the policy.
sys.path.insert(0, "/Users/apple/Desktop/quantum")
from fidelity import estimated_fidelity  # noqa: E402

# Exponential temperature. Default 10.0 — chosen by the Week-6 β sweep (3 reps
# per cell on the brisbane+cusco heterogeneous pool: β=10 reduced mean cc_sw
# error by 64% vs uniform, beating β∈{1,3,5,20}). Override per-run via
# CUTSHOT_BETA env var if you need to vary it.
BETA = float(os.environ.get("CUTSHOT_BETA", "10.0"))
# Threshold variant: below this F̂, a backend gets zero shots (then linear on the rest).
THRESHOLD = float(os.environ.get("CUTSHOT_TAU", "0.30"))
UNIFORM_FLOOR = 1e-6  # any backend's weight floor under uniform fallback

# Module-level cache populated at split time, read at merge time:
#   _FIDELITY_CACHE[fragment_id][(provider, backend_name)] = F̂
_FIDELITY_CACHE: dict = defaultdict(dict)


# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------

def _backend_short_name(qiskit_backend):
    """`'aer.fake_brisbane' -> 'brisbane'` to match fidelity.BACKEND_CLASSES keys."""
    return qiskit_backend.replace("aer.fake_", "").replace("aer.fake", "")


def _fidelities_for_fragment(backends, fragment):
    """Return dict {(provider, backend): F̂} for the fragment on each backend.

    `fragment` is the qukit VirtualCircuit whose .circuit holds the QASM.
    Caches the result keyed by the fragment's circuit_name (a QASM hash).
    """
    frag_id = fragment.metadata["circuit_name"]
    fids = {}
    for provider, backend in backends:
        short = _backend_short_name(backend)
        try:
            f = estimated_fidelity(fragment.circuit, short, variant="multiplicative")
        except Exception:
            # If the backend name is unknown or transpile fails, treat as broken.
            f = 0.0
        fids[(provider, backend)] = f
    _FIDELITY_CACHE[frag_id] = fids
    return fids


def _normalise_to_shots(weights, total_shots, ordered_backends):
    """Convert {(p,b): float weight} → list[(p, b, int shots)] summing to total_shots.

    Handles the rounding correction by adjusting the first few backends.
    `ordered_backends` is the original [(provider, backend)] list so we can
    nudge in a deterministic, framework-compatible order.
    """
    total_w = sum(weights.values())
    if total_w <= 0:
        # All zero or negative — uniform fallback so something still runs.
        n = len(ordered_backends)
        per = total_shots // n
        rem = total_shots - per * n
        out = []
        for i, (p, b) in enumerate(ordered_backends):
            extra = 1 if i < rem else 0
            out.append((p, b, per + extra))
        return out

    # Normalise to shot counts (float), then truncate.
    raw = {k: weights[k] / total_w * total_shots for k in weights}
    shots = {k: int(raw[k]) for k in raw}
    diff = total_shots - sum(shots.values())

    # Nudge by ±1 over the original backend ordering until we balance.
    if diff != 0:
        step = 1 if diff > 0 else -1
        for i in range(abs(diff)):
            p, b = ordered_backends[i % len(ordered_backends)]
            shots[(p, b)] += step

    out = []
    for p, b in ordered_backends:
        out.append((p, b, shots[(p, b)]))
    return out


def _coefficients_from_shots(dispatch_ls, total_shots):
    """`split` is expected to return coefficients in {provider: {backend: weight}} form."""
    coefs = defaultdict(dict)
    for p, b, s in dispatch_ls:
        coefs[p][b] = s / total_shots if total_shots else 0.0
    return dict(coefs)


# ---------------------------------------------------------------------------
# Split variants
# ---------------------------------------------------------------------------

def split_linear(backends, shots, fragment=None):
    if fragment is None:
        return _uniform_split(backends, shots)
    fids = _fidelities_for_fragment(backends, fragment)
    weights = {k: max(v, 0.0) for k, v in fids.items()}
    dispatch_ls = _normalise_to_shots(weights, shots, backends)
    return dispatch_ls, _coefficients_from_shots(dispatch_ls, shots)


def split_exp(backends, shots, fragment=None, beta=None):
    if fragment is None:
        return _uniform_split(backends, shots)
    beta = BETA if beta is None else beta
    fids = _fidelities_for_fragment(backends, fragment)
    # Subtract max(F) for numerical stability — equivalent to softmax.
    fmax = max(fids.values()) if fids else 0.0
    weights = {k: math.exp(beta * (v - fmax)) for k, v in fids.items()}
    dispatch_ls = _normalise_to_shots(weights, shots, backends)
    return dispatch_ls, _coefficients_from_shots(dispatch_ls, shots)


def split_threshold(backends, shots, fragment=None, tau=None):
    if fragment is None:
        return _uniform_split(backends, shots)
    tau = THRESHOLD if tau is None else tau
    fids = _fidelities_for_fragment(backends, fragment)
    weights = {k: max(v, 0.0) if v >= tau else 0.0 for k, v in fids.items()}
    if sum(weights.values()) <= 0:
        # Everyone is below threshold — fall back to linear on the originals.
        weights = {k: max(v, UNIFORM_FLOOR) for k, v in fids.items()}
    dispatch_ls = _normalise_to_shots(weights, shots, backends)
    return dispatch_ls, _coefficients_from_shots(dispatch_ls, shots)


def _uniform_split(backends, shots):
    """Same as sw_fair_policies.split — used when fragment is unavailable."""
    weights = {(p, b): 1.0 for p, b in backends}
    dispatch_ls = _normalise_to_shots(weights, shots, backends)
    return dispatch_ls, _coefficients_from_shots(dispatch_ls, shots)


# ---------------------------------------------------------------------------
# Merge — fidelity-weighted
# ---------------------------------------------------------------------------

def merge(counts):
    """Weight each backend's distribution by its cached per-fragment fidelity.

    Same probs shape as `sw_fair_policies.merge`. The returned `coefficients`
    are reported as a per-backend mean across fragments (the framework only
    uses them for stats display, not for downstream math).
    """
    probs = {}
    # Per-fragment weighted aggregation
    fragment_weights = defaultdict(lambda: defaultdict(float))   # frag_id -> {(p,b): weight}
    for provider, by_backend in counts.items():
        for backend, entries in by_backend.items():
            for frag_id, observable, fragment_counts in entries:
                key = (frag_id, observable)
                cached = _FIDELITY_CACHE.get(frag_id, {})
                w = cached.get((provider, backend))
                if w is None:
                    # No cache for this (fragment, backend) — uniform fallback.
                    w = 1.0
                fragment_weights[frag_id][(provider, backend)] = w
                # Skip backends with zero weight unless ALL are zero (handled below).
                if w <= 0:
                    continue
                if key not in probs:
                    probs[key] = {}
                for state, count in fragment_counts.items():
                    probs[key].setdefault(state, 0.0)
                    probs[key][state] += count * w

    # If every weight for some fragment was zero, fall back to uniform sum.
    for provider, by_backend in counts.items():
        for backend, entries in by_backend.items():
            for frag_id, observable, fragment_counts in entries:
                key = (frag_id, observable)
                if key in probs:
                    continue
                # Uniform fallback for this fragment.
                if key not in probs:
                    probs[key] = {}
                for state, count in fragment_counts.items():
                    probs[key].setdefault(state, 0.0)
                    probs[key][state] += count

    # Normalise each fragment's distribution.
    for key in probs:
        total = sum(probs[key].values())
        if total > 0:
            for s in probs[key]:
                probs[key][s] /= total

    # Coefficients for the stats dict — mean per backend across fragments.
    backend_means: dict = defaultdict(list)
    for frag_id, weights in fragment_weights.items():
        denom = sum(weights.values()) or 1.0
        for (p, b), w in weights.items():
            backend_means[(p, b)].append(w / denom)
    coefficients: dict = defaultdict(dict)
    for (p, b), vals in backend_means.items():
        coefficients[p][b] = statistics.mean(vals) if vals else 0.0
    return probs, dict(coefficients)


# ---------------------------------------------------------------------------
# Defaults — exponential split + weighted merge is the operational pairing.
# ---------------------------------------------------------------------------

split = split_exp
