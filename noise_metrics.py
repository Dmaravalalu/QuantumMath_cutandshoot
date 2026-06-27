"""Extract per-qubit and per-gate noise metrics from the 8 paper-spec fake backends.

For each backend, writes a structured JSON dump to noise_data/<backend>.json containing:
    - per-qubit:      readout_error, T1, T2, frequency
    - per-1q-gate:    {gate_name -> {qubit_idx -> error_rate}}
    - per-2q-gate:    {gate_name -> {(q0,q1) -> error_rate}}
    - summary stats:  mean/median/min/max of each error type

Also writes noise_data/summary.csv with one row per backend: mean readout error,
mean 1q gate error, mean 2q gate error, mean T1, mean T2. This is what the
heatmap script and the Week-4 fidelity estimator consume.
"""

import csv
import json
import statistics
from pathlib import Path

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

BACKENDS = {
    "brisbane":  FakeBrisbane,
    "kyoto":     FakeKyoto,
    "osaka":     FakeOsaka,
    "sherbrooke": FakeSherbrooke,
    "cusco":     FakeCusco,
    "kawasaki":  FakeKawasaki,
    "kyiv":      FakeKyiv,
    "quebec":    FakeQuebec,
}

OUT_DIR = Path("/Users/apple/Desktop/quantum/noise_data")


def stats(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "mean": statistics.mean(vals),
        "median": statistics.median(vals),
        "min": min(vals),
        "max": max(vals),
        "stdev": statistics.stdev(vals) if len(vals) > 1 else 0.0,
    }


def extract(backend):
    tgt = backend.target
    n_qubits = backend.num_qubits

    # Per-qubit T1/T2/frequency
    qubit_data = {}
    for q in range(n_qubits):
        qp = tgt.qubit_properties[q]
        qubit_data[q] = {
            "T1": qp.t1,
            "T2": qp.t2,
            "frequency": qp.frequency,
        }

    # Per-gate error data. We collect:
    #   - readout error from 'measure'
    #   - 1q gate errors from sx/x/rz/id (rz is often ideal — error 0)
    #   - 2q gate errors from ecr/cx (whichever is native)
    one_q_gates = {}
    two_q_gates = {}
    readout = {}

    for op_name in tgt.operation_names:
        inst_props = tgt[op_name]
        if not inst_props:
            continue
        for qubits, props in inst_props.items():
            if qubits is None or props is None:
                continue
            err = props.error
            if err is None:
                continue
            if op_name == "measure":
                readout[qubits[0]] = err
            elif len(qubits) == 1:
                one_q_gates.setdefault(op_name, {})[qubits[0]] = err
            elif len(qubits) == 2:
                two_q_gates.setdefault(op_name, {})[f"{qubits[0]},{qubits[1]}"] = err

    # Add readout into qubit_data
    for q, err in readout.items():
        qubit_data[q]["readout_error"] = err

    # Summary stats per category
    summary = {
        "n_qubits": n_qubits,
        "T1":              stats([qubit_data[q]["T1"] for q in range(n_qubits)]),
        "T2":              stats([qubit_data[q]["T2"] for q in range(n_qubits)]),
        "readout_error":   stats(list(readout.values())),
    }
    for gate, qubit_errs in one_q_gates.items():
        summary[f"1q_{gate}_error"] = stats(list(qubit_errs.values()))
    for gate, pair_errs in two_q_gates.items():
        summary[f"2q_{gate}_error"] = stats(list(pair_errs.values()))

    return {
        "n_qubits": n_qubits,
        "qubits": qubit_data,
        "one_qubit_gate_errors": one_q_gates,
        "two_qubit_gate_errors": two_q_gates,
        "summary": summary,
    }


def main():
    OUT_DIR.mkdir(exist_ok=True)
    rows = []
    for name, cls in BACKENDS.items():
        print(f"Extracting {name}...", end=" ", flush=True)
        backend = cls()
        data = extract(backend)
        with open(OUT_DIR / f"{name}.json", "w") as f:
            json.dump(data, f, indent=2)
        s = data["summary"]
        # Pick the dominant 2-qubit gate (ecr or cx)
        two_q_keys = [k for k in s if k.startswith("2q_")]
        primary_2q = two_q_keys[0] if two_q_keys else None
        one_q_keys = [k for k in s if k.startswith("1q_") and s[k].get("mean", 0) > 0]
        # Mean across all non-zero 1q gates
        one_q_means = [s[k]["mean"] for k in one_q_keys if "mean" in s[k]]
        one_q_combined = statistics.mean(one_q_means) if one_q_means else 0.0
        row = {
            "backend":          name,
            "n_qubits":         data["n_qubits"],
            "mean_readout_err": s["readout_error"].get("mean", 0),
            "mean_1q_err":      one_q_combined,
            "mean_2q_err":      s[primary_2q]["mean"] if primary_2q else 0,
            "primary_2q_gate":  primary_2q.removeprefix("2q_").removesuffix("_error") if primary_2q else "",
            "mean_T1":          s["T1"].get("mean", 0),
            "mean_T2":          s["T2"].get("mean", 0),
        }
        rows.append(row)
        print(f"2q={row['mean_2q_err']:.5f}, readout={row['mean_readout_err']:.5f}, T1={row['mean_T1']*1e6:.1f}μs")

    # CSV summary
    csv_path = OUT_DIR / "summary.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nWrote per-backend JSONs to {OUT_DIR}/")
    print(f"Wrote summary CSV to {csv_path}")

    # Heterogeneity check
    two_q_errs = [r["mean_2q_err"] for r in rows]
    ratio = max(two_q_errs) / min(two_q_errs) if min(two_q_errs) > 0 else float("inf")
    print(f"\n--- Heterogeneity check (acceptance: ≥1.5× ratio) ---")
    print(f"Mean 2q error range: [{min(two_q_errs):.5f}, {max(two_q_errs):.5f}]")
    print(f"Max/min ratio: {ratio:.2f}×")
    if ratio >= 1.5:
        print(f"  [PASS] Spread is sufficient for RQ3.")
    else:
        print(f"  [FAIL] Spread too narrow — RQ3 may have no signal.")


if __name__ == "__main__":
    main()
