"""Per-(fragment, backend) fidelity estimator.

Given a circuit fragment in OpenQASM and the name of a Qiskit fake backend,
returns an estimated fidelity ∈ [0, 1]. Two variants:

- multiplicative (default): F = Π_gates (1 - e_gate) × Π_measured_qubits (1 - e_readout)
- epc:                       F = clamp(1 - (Σ_gates e_gate + Σ_measured_qubits e_readout), 0, 1)

The fragment is first transpiled to the backend's native gate set and topology
with optimization_level=1 and a fixed seed (for reproducibility). The estimator
then walks the transpiled circuit and looks up per-(gate, qubit-tuple) errors
from `backend.target`.

Multiplicative is the literature-standard form for accumulated noise. EPC-style
is a less aggressive sanity check that should produce the same backend *ranking*
even though absolute values disagree.
"""

import math
from functools import lru_cache

from qiskit import QuantumCircuit, transpile
from qiskit_ibm_runtime.fake_provider import (
    FakeBrisbane,
    FakeCusco,
    FakeKawasaki,
    FakeKyiv,
    FakeKyoto,
    FakeOsaka,
    FakeQuebec,
    FakeSherbrooke,
)

BACKEND_CLASSES = {
    "brisbane":   FakeBrisbane,
    "kyoto":      FakeKyoto,
    "osaka":      FakeOsaka,
    "sherbrooke": FakeSherbrooke,
    "cusco":      FakeCusco,
    "kawasaki":   FakeKawasaki,
    "kyiv":       FakeKyiv,
    "quebec":     FakeQuebec,
}

TRANSPILE_SEED = 42  # fixed for reproducibility


@lru_cache(maxsize=8)
def _backend(name):
    if name not in BACKEND_CLASSES:
        raise ValueError(f"Unknown backend {name!r}; known: {sorted(BACKEND_CLASSES)}")
    return BACKEND_CLASSES[name]()


def _lookup_gate_error(target, op_name, qubits):
    """Return (gate_error, found_flag). `qubits` is a tuple of physical qubit indices."""
    if op_name not in target.operation_names:
        return 0.0, False
    inst_props = target[op_name]
    props = inst_props.get(qubits)
    if props is None or props.error is None:
        return 0.0, False
    return float(props.error), True


def _lookup_readout_error(target, qubit):
    if "measure" not in target.operation_names:
        return 0.0
    props = target["measure"].get((qubit,))
    return float(props.error) if props and props.error is not None else 0.0


def estimated_fidelity(fragment_qasm, backend_name, variant="multiplicative"):
    """Estimate fidelity of running `fragment_qasm` on `backend_name`.

    Returns float in [0, 1]. variant ∈ {'multiplicative', 'epc'}.
    """
    if variant not in {"multiplicative", "epc"}:
        raise ValueError(f"variant must be 'multiplicative' or 'epc', not {variant!r}")
    backend = _backend(backend_name)
    target = backend.target

    qc = QuantumCircuit.from_qasm_str(fragment_qasm)
    transpiled = transpile(
        qc,
        backend=backend,
        optimization_level=1,
        seed_transpiler=TRANSPILE_SEED,
    )

    log_f = 0.0   # for multiplicative: sum of log(1 - e)
    sum_e = 0.0   # for EPC

    gate_count = 0
    measured = set()

    qubit_index = {qubit: idx for idx, qubit in enumerate(transpiled.qubits)}

    for instr in transpiled.data:
        op_name = instr.operation.name
        if op_name in {"barrier", "delay"}:
            continue
        phys_qubits = tuple(qubit_index[q] for q in instr.qubits)
        if op_name == "measure":
            q = phys_qubits[0]
            if q in measured:
                continue
            measured.add(q)
            err = _lookup_readout_error(target, q)
            log_f += math.log(max(1.0 - err, 1e-12))
            sum_e += err
            continue
        err, found = _lookup_gate_error(target, op_name, phys_qubits)
        if not found:
            # Unknown gate (e.g. virtual rz with ideal 0 error) — skip silently.
            continue
        gate_count += 1
        log_f += math.log(max(1.0 - err, 1e-12))
        sum_e += err

    if variant == "multiplicative":
        return math.exp(log_f)
    else:
        return max(0.0, min(1.0, 1.0 - sum_e))


def fidelity_breakdown(fragment_qasm, backend_name):
    """Diagnostic helper: return (multiplicative, epc, n_gates, n_readout, top_3_costly_ops).

    Used by the heatmap script to also report op counts so we can sanity-check.
    """
    backend = _backend(backend_name)
    target = backend.target
    qc = QuantumCircuit.from_qasm_str(fragment_qasm)
    transpiled = transpile(qc, backend=backend, optimization_level=1, seed_transpiler=TRANSPILE_SEED)

    qubit_index = {qubit: idx for idx, qubit in enumerate(transpiled.qubits)}
    op_total_err = {}
    n_gates = 0
    n_readout = 0
    log_f = 0.0
    sum_e = 0.0
    measured = set()

    for instr in transpiled.data:
        op_name = instr.operation.name
        if op_name in {"barrier", "delay"}:
            continue
        phys_qubits = tuple(qubit_index[q] for q in instr.qubits)
        if op_name == "measure":
            q = phys_qubits[0]
            if q in measured: continue
            measured.add(q)
            err = _lookup_readout_error(target, q)
            n_readout += 1
            log_f += math.log(max(1.0 - err, 1e-12))
            sum_e += err
            op_total_err[op_name] = op_total_err.get(op_name, 0.0) + err
            continue
        err, found = _lookup_gate_error(target, op_name, phys_qubits)
        if not found:
            continue
        n_gates += 1
        log_f += math.log(max(1.0 - err, 1e-12))
        sum_e += err
        op_total_err[op_name] = op_total_err.get(op_name, 0.0) + err

    mult = math.exp(log_f)
    epc = max(0.0, min(1.0, 1.0 - sum_e))
    top_ops = sorted(op_total_err.items(), key=lambda kv: -kv[1])[:3]
    return mult, epc, n_gates, n_readout, top_ops


if __name__ == "__main__":
    # Sanity check: 5q QAOA from week2_5q_subset on brisbane.
    sample_qasm = """OPENQASM 2.0;
include "qelib1.inc";
qreg q[5];
creg c[5];
h q[0];
h q[1];
h q[2];
h q[3];
h q[4];
cx q[0],q[4];
rz(0.2) q[4];
cx q[0],q[4];
cx q[1],q[4];
rz(0.2) q[4];
cx q[1],q[4];
cx q[2],q[3];
rz(0.2) q[3];
cx q[2],q[3];
cx q[2],q[4];
rz(0.2) q[4];
cx q[2],q[4];
rx(0.4) q[0];
rx(0.4) q[1];
rx(0.4) q[2];
rx(0.4) q[3];
rx(0.4) q[4];
measure q[0] -> c[0];
measure q[1] -> c[1];
measure q[2] -> c[2];
measure q[3] -> c[3];
measure q[4] -> c[4];
"""
    print("=== Sanity check: 5q QAOA across all 8 backends ===")
    print(f"{'backend':<12} {'mult':>8} {'epc':>8} {'n_gates':>8} {'n_meas':>7}  top-3 cumulative-error ops")
    for name in BACKEND_CLASSES:
        try:
            mult, epc, ng, nr, top = fidelity_breakdown(sample_qasm, name)
            top_str = ", ".join(f"{op}={e:.3f}" for op, e in top)
            print(f"{name:<12} {mult:>8.4f} {epc:>8.4f} {ng:>8} {nr:>7}  {top_str}")
        except Exception as e:
            print(f"{name:<12} ERROR: {e}")
