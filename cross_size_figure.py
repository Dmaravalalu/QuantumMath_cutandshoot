"""Cross-size comparison: load 5q/10q/14q subset results and produce one figure.

Mean abs-error grouped by (qubit size, combination). Tests the paper's claim
that cutting's advantage shrinks as circuit size grows.
"""

import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/Users/apple/Desktop/quantum")
from analyze_subset import RESULTS_BASE, load_combination  # noqa: E402

EXPERIMENTS = [
    ("week1_5q_subset", 5),
    ("week2_10q", 10),
    ("week2_14q", 14),
]

COMBINATIONS = ["vanilla", "cc", "sw", "cc_sw"]
COLORS = {"vanilla": "#888", "cc": "#1f77b4", "sw": "#ff7f0e", "cc_sw": "#2ca02c"}


def load_means():
    table = {}
    for exp_id, qubits in EXPERIMENTS:
        exp_root = RESULTS_BASE / exp_id
        if not exp_root.exists():
            print(f"[skip] {exp_id} — no results dir", file=sys.stderr)
            continue
        per_comb = {}
        for comb in COMBINATIONS:
            rows = load_combination(exp_root, comb)
            if not rows:
                continue
            errs = [r["abs_error"] for r in rows]
            times = [r["time_total"] for r in rows]
            per_comb[comb] = {
                "mean_err": statistics.mean(errs),
                "stdev_err": statistics.stdev(errs) if len(errs) > 1 else 0.0,
                "mean_time": statistics.mean(times),
                "n": len(errs),
            }
        if per_comb:
            table[qubits] = per_comb
    return table


def make_plot(table, out_path):
    sizes = sorted(table.keys())
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    bar_w = 0.2
    xs = list(range(len(sizes)))

    for i, comb in enumerate(COMBINATIONS):
        means = [table[q].get(comb, {}).get("mean_err", 0) for q in sizes]
        stds = [table[q].get(comb, {}).get("stdev_err", 0) for q in sizes]
        offsets = [x + (i - 1.5) * bar_w for x in xs]
        axes[0].bar(
            offsets, means, bar_w, yerr=stds, label=comb,
            color=COLORS[comb], capsize=3, edgecolor="black", linewidth=0.5,
        )
        times = [table[q].get(comb, {}).get("mean_time", 0) for q in sizes]
        axes[1].bar(
            offsets, times, bar_w, label=comb,
            color=COLORS[comb], edgecolor="black", linewidth=0.5,
        )

    for ax in axes:
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{q} qubits" for q in sizes])
        ax.grid(True, alpha=0.3, axis="y")
        ax.legend(loc="upper left")

    axes[0].set_ylabel("Mean abs error vs oracle (± stdev)")
    axes[0].set_title("Error by execution approach × circuit size (1000 shots)")
    axes[1].set_ylabel("Mean total time (s)")
    axes[1].set_title("Time by execution approach × circuit size")

    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


def print_table(table):
    sizes = sorted(table.keys())
    print(f"{'comb':<10} " + " ".join(f"{'q'+str(q):>14}" for q in sizes))
    print("-" * (10 + 15 * len(sizes)))
    for comb in COMBINATIONS:
        row = [comb]
        for q in sizes:
            cell = table[q].get(comb)
            if cell is None:
                row.append("       —      ")
            else:
                row.append(f"{cell['mean_err']:>6.4f}±{cell['stdev_err']:>5.4f}")
        print(f"{row[0]:<10} " + " ".join(f"{c:>14}" for c in row[1:]))
    print("\n(mean abs error ± stdev)\n")

    print(f"{'comb':<10} " + " ".join(f"{'q'+str(q)+' time':>14}" for q in sizes))
    print("-" * (10 + 15 * len(sizes)))
    for comb in COMBINATIONS:
        row = [comb]
        for q in sizes:
            cell = table[q].get(comb)
            row.append(f"{cell['mean_time']:>10.2f} s" if cell else "       —      ")
        print(f"{row[0]:<10} " + " ".join(f"{c:>14}" for c in row[1:]))


def main():
    table = load_means()
    if not table:
        sys.exit("No experiments loaded.")
    print_table(table)
    out = Path("/Users/apple/Desktop/quantum/cross_size_comparison.png")
    make_plot(table, out)

    # Paper-claim check: does cc's advantage over vanilla shrink as size grows?
    print("\n--- Paper-claim probe: cc's advantage over vanilla vs size ---")
    for q in sorted(table.keys()):
        v = table[q].get("vanilla")
        c = table[q].get("cc")
        if not (v and c):
            continue
        delta = v["mean_err"] - c["mean_err"]
        rel = delta / v["mean_err"] if v["mean_err"] else 0
        print(f"  {q}q: vanilla {v['mean_err']:.4f}, cc {c['mean_err']:.4f}, "
              f"Δ={delta:+.4f} ({rel:+.1%} of vanilla)")


if __name__ == "__main__":
    main()
