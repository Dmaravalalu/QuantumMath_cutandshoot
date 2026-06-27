"""Smoke tests for noise_aware_policies.py — exercise edge cases without running
the full Cut&Shoot pipeline. Uses a stub fragment so we don't need the experiments
harness up to test the policy math.
"""

import sys
import hashlib

# Add the policy module's home to path
sys.path.insert(0, "/Users/apple/Desktop/quantum/Experiments-cut-and-shoot/src/cutshot/policies")
import noise_aware_policies as nap  # noqa: E402


class StubFragment:
    """Minimal duck-type of qukit.VirtualCircuit — has .circuit (QASM) and .metadata."""

    def __init__(self, qasm):
        self.circuit = qasm
        self.metadata = {"circuit_name": hashlib.md5(qasm.encode()).hexdigest()}


SAMPLE_5Q_QASM = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[5];
creg c[5];
h q[0]; h q[1]; h q[2]; h q[3]; h q[4];
cx q[0],q[4]; rz(0.2) q[4]; cx q[0],q[4];
cx q[1],q[4]; rz(0.2) q[4]; cx q[1],q[4];
cx q[2],q[3]; rz(0.2) q[3]; cx q[2],q[3];
cx q[2],q[4]; rz(0.2) q[4]; cx q[2],q[4];
rx(0.4) q[0]; rx(0.4) q[1]; rx(0.4) q[2]; rx(0.4) q[3]; rx(0.4) q[4];
measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];
measure q[4] -> c[4];
"""

CHECKS = []


def check(desc, cond, detail=""):
    CHECKS.append((desc, cond, detail))
    flag = "PASS" if cond else "FAIL"
    print(f"  [{flag}] {desc}" + (f"   ({detail})" if detail else ""))


def show_dispatch(label, dispatch, fids):
    print(f"\n=== {label} ===")
    print(f"  fidelities: " + ", ".join(f"{b.replace('aer.fake_','')}={fids[(p,b)]:.3f}" for p, b in fids))
    total = sum(s for _, _, s in dispatch)
    for p, b, s in dispatch:
        f = fids[(p, b)]
        pct = s / total * 100 if total else 0
        print(f"  {b.replace('aer.fake_',''):<12} F̂={f:.3f}  shots={s:>4}  ({pct:.1f}%)")
    print(f"  total shots: {total}")
    return total


def main():
    frag = StubFragment(SAMPLE_5Q_QASM)
    backends_3 = [
        ("ibm_aer", "aer.fake_brisbane"),    # cleanest healthy
        ("ibm_aer", "aer.fake_sherbrooke"),  # near-best
        ("ibm_aer", "aer.fake_kyoto"),       # BROKEN
    ]
    backends_homogeneous = [
        ("ibm_aer", "aer.fake_brisbane"),
        ("ibm_aer", "aer.fake_sherbrooke"),
    ]

    # ---- Linear with one broken backend ----
    dispatch, coefs = nap.split_linear(backends_3, 1000, frag)
    fids = nap._FIDELITY_CACHE[frag.metadata["circuit_name"]]
    total = show_dispatch("LINEAR — brisbane + sherbrooke + kyoto, 1000 shots", dispatch, fids)
    kyoto_shots = [s for p, b, s in dispatch if "kyoto" in b][0]
    brisbane_shots = [s for p, b, s in dispatch if "brisbane" in b][0]
    check("LINEAR: kyoto gets 0 shots (broken ECR)", kyoto_shots == 0)
    check("LINEAR: total shots = 1000", total == 1000, f"got {total}")
    check("LINEAR: brisbane gets > 400 shots (cleanest healthy)", brisbane_shots > 400, f"got {brisbane_shots}")

    # ---- Exponential ----
    dispatch, _ = nap.split_exp(backends_3, 1000, frag)
    total = show_dispatch("EXP β=3 — same pool, 1000 shots", dispatch, fids)
    kyoto_shots_exp = [s for p, b, s in dispatch if "kyoto" in b][0]
    brisbane_shots_exp = [s for p, b, s in dispatch if "brisbane" in b][0]
    sherbrooke_shots_exp = [s for p, b, s in dispatch if "sherbrooke" in b][0]
    check("EXP: total shots = 1000", total == 1000, f"got {total}")
    check("EXP: kyoto gets some but small share (broken but not zero with exp)",
          0 < kyoto_shots_exp < 50,
          f"got {kyoto_shots_exp}")
    check("EXP: sherbrooke + brisbane share the rest (>950)",
          brisbane_shots_exp + sherbrooke_shots_exp > 950)

    # ---- Threshold τ=0.3 ----
    dispatch, _ = nap.split_threshold(backends_3, 1000, frag)
    total = show_dispatch("THRESHOLD τ=0.3 — same pool, 1000 shots", dispatch, fids)
    kyoto_shots_t = [s for p, b, s in dispatch if "kyoto" in b][0]
    check("THRESHOLD: total = 1000", total == 1000)
    check("THRESHOLD: kyoto excluded (F=0 < τ)", kyoto_shots_t == 0)

    # ---- Homogeneous backends (identical fidelities → uniform) ----
    dispatch, _ = nap.split_linear(backends_homogeneous, 1000, frag)
    fids2 = nap._FIDELITY_CACHE[frag.metadata["circuit_name"]]
    show_dispatch("LINEAR — brisbane + sherbrooke (similar F), 1000 shots", dispatch, fids2)
    shots = sorted(s for _, _, s in dispatch)
    # Fidelities aren't identical (0.90 vs 0.92) but close; linear should give
    # a sensible split (within ~5% of uniform).
    check("HOMOGENEOUS: both backends get ≥ 400 shots (close to uniform 500)",
          all(s >= 400 for s in shots),
          f"shots = {shots}")
    check("HOMOGENEOUS: total = 1000", sum(shots) == 1000)

    # ---- Threshold collapse: τ above every backend's F → uniform fallback ----
    dispatch, _ = nap.split_threshold(backends_3, 1000, frag, tau=0.99)
    total = sum(s for _, _, s in dispatch)
    show_dispatch("THRESHOLD τ=0.99 — everything excluded, fallback to linear", dispatch, fids)
    check("THRESHOLD FALLBACK: still allocates all 1000 shots (no zero-output)",
          total == 1000)

    # ---- fragment=None back-compat path ----
    dispatch, _ = nap.split_linear(backends_3, 1000, None)
    total = sum(s for _, _, s in dispatch)
    even = [s for _, _, s in dispatch]
    check("BACK-COMPAT fragment=None → uniform fallback (all equal-ish)",
          max(even) - min(even) <= 1 and total == 1000,
          f"shots = {even}, total = {total}")

    # Summary
    n_pass = sum(1 for _, ok, _ in CHECKS if ok)
    n_total = len(CHECKS)
    print(f"\n{'='*60}")
    print(f"  {n_pass}/{n_total} checks passed")
    if n_pass != n_total:
        print("  FAILED:")
        for d, ok, det in CHECKS:
            if not ok:
                print(f"    - {d} ({det})")
        sys.exit(1)


if __name__ == "__main__":
    main()
