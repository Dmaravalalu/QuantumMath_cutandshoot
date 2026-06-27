"""Aggregate a controlled-subset experiment and report summary stats + a plot.

Usage:
    python analyze_subset.py [exp_id]

Reads all JSON files under experiments_results/<exp_id>/{vanilla,cc,sw,cc_sw}/,
flattens the per-combination error/time shape, prints summary stats, and writes
a comparison figure next to the experiment directory. Defaults to the Week-1
subset for back-compat.
"""

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS_BASE = Path(
    "/Users/apple/Desktop/quantum/Experiments-cut-and-shoot/experiments_results"
)


def flatten(value):
    if isinstance(value, (int, float)):
        yield float(value)
        return
    if isinstance(value, dict):
        for v in value.values():
            yield from flatten(v)


def extract_metrics(record):
    errs = list(flatten(record["error"]))
    total_time = record["times"]["time_total"]
    return errs, total_time


def load_combination(exp_root: Path, comb: str):
    folder = exp_root / comb
    rows = []
    if not folder.exists():
        return rows
    for path in sorted(folder.glob("*.json")):
        with open(path) as f:
            rec = json.load(f)
        errs, t = extract_metrics(rec)
        circ = rec["params"]["circuit_name"]
        backends = rec["params"]["backends"]
        n_qubits = int(rec["params"].get("n_qubits", 0))
        for err in errs:
            rows.append(
                {
                    "combination": comb,
                    "circuit": circ,
                    "n_backends": len(backends),
                    "n_qubits": n_qubits,
                    "abs_error": abs(err),
                    "time_total": t,
                }
            )
    return rows


def summarize(rows):
    by_comb = defaultdict(list)
    for r in rows:
        by_comb[r["combination"]].append(r)

    print(
        f"{'Combination':<10} {'N':>4} {'mean_err':>10} {'med_err':>10} "
        f"{'std_err':>10} {'mean_time':>10} {'med_time':>10}"
    )
    print("-" * 76)
    for comb in ["vanilla", "cc", "sw", "cc_sw"]:
        items = by_comb.get(comb, [])
        if not items:
            continue
        errs = [r["abs_error"] for r in items]
        times = [r["time_total"] for r in items]
        print(
            f"{comb:<10} {len(items):>4} {statistics.mean(errs):>10.4f} "
            f"{statistics.median(errs):>10.4f} "
            f"{(statistics.stdev(errs) if len(errs)>1 else 0):>10.4f} "
            f"{statistics.mean(times):>10.3f} {statistics.median(times):>10.3f}"
        )
    return by_comb


def plot(by_comb, out_path, qubit_label):
    combs = [c for c in ["vanilla", "cc", "sw", "cc_sw"] if c in by_comb]
    err_data = [[r["abs_error"] for r in by_comb[c]] for c in combs]
    time_data = [[r["time_total"] for r in by_comb[c]] for c in combs]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))

    axes[0].boxplot(err_data, tick_labels=combs, showmeans=True)
    axes[0].set_ylabel("Absolute error vs oracle")
    axes[0].set_title(f"Error by execution approach ({qubit_label}, 1000 shots)")
    axes[0].grid(True, alpha=0.3)

    axes[1].boxplot(time_data, tick_labels=combs, showmeans=True)
    axes[1].set_ylabel("Total time (s)")
    axes[1].set_title("Time by execution approach")
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"\nWrote figure to {out_path}")


def trend_checks(by_comb):
    print("\n--- Trend checks vs paper Figures 3–6 ---")

    def mean_err(c):
        items = by_comb.get(c, [])
        return statistics.mean(r["abs_error"] for r in items) if items else None

    def mean_time(c):
        items = by_comb.get(c, [])
        return statistics.mean(r["time_total"] for r in items) if items else None

    v_err, c_err, s_err, cs_err = (mean_err(c) for c in ["vanilla", "cc", "sw", "cc_sw"])
    v_t, c_t, _, cs_t = (mean_time(c) for c in ["vanilla", "cc", "sw", "cc_sw"])

    checks = [
        ("sw error within 2× vanilla error",
         s_err is not None and v_err is not None and s_err <= 2 * v_err),
        ("vanilla time <= cc time",
         v_t is not None and c_t is not None and v_t <= c_t),
        ("vanilla time <= cc_sw time",
         v_t is not None and cs_t is not None and v_t <= cs_t),
        ("cc reduces error vs vanilla (cc < vanilla)",
         v_err is not None and c_err is not None and c_err < v_err),
        ("cc_sw between cc and sw on error (the motivating gap)",
         all(x is not None for x in [c_err, cs_err, s_err]) and c_err <= cs_err <= s_err),
    ]

    for desc, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {desc}")


def main():
    exp_id = sys.argv[1] if len(sys.argv) > 1 else "week1_5q_subset"
    exp_root = RESULTS_BASE / exp_id
    if not exp_root.exists():
        sys.exit(f"No results dir at {exp_root}")

    rows = []
    for comb in ["vanilla", "cc", "sw", "cc_sw"]:
        rows.extend(load_combination(exp_root, comb))

    if not rows:
        sys.exit(f"No result files found in {exp_root}")

    qubit_counts = sorted({r["n_qubits"] for r in rows if r["n_qubits"]})
    qubit_label = (
        f"{qubit_counts[0]}-qubit" if len(qubit_counts) == 1
        else f"{','.join(str(q) for q in qubit_counts)}-qubit"
    )

    print(f"Loaded {len(rows)} measurements from {exp_root}")
    print(f"Qubit sizes present: {qubit_counts}\n")
    by_comb = summarize(rows)
    plot(
        by_comb,
        exp_root.parent.parent / f"{exp_id}_comparison.png",
        qubit_label,
    )
    trend_checks(by_comb)


if __name__ == "__main__":
    main()
