"""Render two cross-backend comparison figures from the noise_data/ dumps.

1. Bar chart: mean error per error-type per backend, sorted by 2q error.
   Used to pick high-heterogeneity (mixed) vs low-heterogeneity (similar) pools.
2. Per-qubit readout-error heatmap (rows=qubits, cols=backends).
   Visual check for systematic differences across the chip line.
"""

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

NOISE_DIR = Path("/Users/apple/Desktop/quantum/noise_data")
BACKENDS = ["brisbane", "osaka", "sherbrooke", "kawasaki", "quebec", "kyiv", "cusco", "kyoto"]
BROKEN_THRESHOLD = 0.99


def load_backend(name):
    return json.load(open(NOISE_DIR / f"{name}.json"))


def healthy_mean_2q(data):
    for _gate, pairs in data["two_qubit_gate_errors"].items():
        healthy = [e for e in pairs.values() if e < BROKEN_THRESHOLD]
        return statistics.mean(healthy) if healthy else float("nan")
    return float("nan")


def mean_readout(data):
    errs = [
        q.get("readout_error")
        for q in data["qubits"].values()
        if q.get("readout_error") is not None
    ]
    return statistics.mean(errs) if errs else float("nan")


def mean_t1(data):
    return statistics.mean(q["T1"] for q in data["qubits"].values() if q["T1"] is not None)


def fig_bar_comparison(all_data, out_path):
    """Bar chart: backends sorted by mean 2q error, bars for {2q, readout, 1/T1 * scale}."""
    rows = []
    for name in BACKENDS:
        d = all_data[name]
        rows.append({
            "name": name,
            "2q": healthy_mean_2q(d),
            "readout": mean_readout(d),
            "T1_us": mean_t1(d) * 1e6,
        })
    # Kyoto's 2q is nan — push to end
    rows.sort(key=lambda r: (np.isnan(r["2q"]), r["2q"]))

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), sharey=False)
    names = [r["name"] for r in rows]
    xs = np.arange(len(names))

    # 2q error
    twoq = [r["2q"] for r in rows]
    colors = ["#1f77b4" if not np.isnan(v) else "#888" for v in twoq]
    bars = axes[0].bar(xs, [v if not np.isnan(v) else 0 for v in twoq], color=colors,
                       edgecolor="black", linewidth=0.5)
    for i, b in enumerate(bars):
        if np.isnan(twoq[i]):
            axes[0].text(b.get_x() + b.get_width()/2, 0.001, "ALL\nBROKEN",
                         ha="center", va="bottom", fontsize=8, color="red")
    axes[0].set_xticks(xs)
    axes[0].set_xticklabels(names, rotation=30, ha="right")
    axes[0].set_ylabel("Mean ECR error (healthy pairs)")
    axes[0].set_title("Two-qubit gate error per backend")
    axes[0].grid(True, alpha=0.3, axis="y")

    # Readout error
    axes[1].bar(xs, [r["readout"] for r in rows], color="#ff7f0e",
                edgecolor="black", linewidth=0.5)
    axes[1].set_xticks(xs)
    axes[1].set_xticklabels(names, rotation=30, ha="right")
    axes[1].set_ylabel("Mean readout error")
    axes[1].set_title("Readout error per backend")
    axes[1].grid(True, alpha=0.3, axis="y")

    # T1 (higher is better)
    axes[2].bar(xs, [r["T1_us"] for r in rows], color="#2ca02c",
                edgecolor="black", linewidth=0.5)
    axes[2].set_xticks(xs)
    axes[2].set_xticklabels(names, rotation=30, ha="right")
    axes[2].set_ylabel("Mean T1 (μs)")
    axes[2].set_title("Coherence (T1) per backend")
    axes[2].grid(True, alpha=0.3, axis="y")

    fig.suptitle("8 fake-backend noise characteristics (sorted by 2q error)", y=1.02)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    print(f"Wrote {out_path}")
    return rows


def fig_qubit_heatmap(all_data, out_path):
    """Readout-error heatmap: rows = qubit index 0..126, cols = backends."""
    n_qubits = 127
    mat = np.zeros((n_qubits, len(BACKENDS)))
    for j, name in enumerate(BACKENDS):
        d = all_data[name]
        for q in range(n_qubits):
            q_data = d["qubits"].get(str(q), {})
            mat[q, j] = q_data.get("readout_error", 0)

    fig, ax = plt.subplots(figsize=(8, 11))
    im = ax.imshow(mat, aspect="auto", cmap="hot_r", interpolation="nearest")
    ax.set_xticks(np.arange(len(BACKENDS)))
    ax.set_xticklabels(BACKENDS, rotation=30, ha="right")
    ax.set_ylabel("Qubit index")
    ax.set_title("Per-qubit readout error across backends")
    fig.colorbar(im, ax=ax, label="Readout error")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


def main():
    all_data = {name: load_backend(name) for name in BACKENDS}
    sorted_rows = fig_bar_comparison(all_data, NOISE_DIR / "backends_comparison.png")
    fig_qubit_heatmap(all_data, NOISE_DIR / "readout_heatmap.png")

    print("\n--- Backend ordering by 2q error (best → worst) ---")
    for r in sorted_rows:
        twoq_str = f"{r['2q']:.5f}" if not np.isnan(r["2q"]) else "BROKEN"
        print(f"  {r['name']:<12} 2q={twoq_str:<10} readout={r['readout']:.4f}  T1={r['T1_us']:.0f}μs")

    print("\n--- Suggested pools ---")
    # Strip kyoto for homogeneous pools (degenerate)
    healthy = [r for r in sorted_rows if not np.isnan(r["2q"])]
    # Homogeneous-2: the two most-similar adjacent backends
    diffs = [(healthy[i+1]["2q"] - healthy[i]["2q"], healthy[i]["name"], healthy[i+1]["name"])
             for i in range(len(healthy)-1)]
    diffs.sort()
    print(f"  pool_homog_2 (most similar pair): {diffs[0][1]}, {diffs[0][2]} "
          f"(Δ2q={diffs[0][0]:.5f})")
    # Heterogeneous-2: best + worst healthy
    print(f"  pool_hetero_2 (best + worst healthy): {healthy[0]['name']}, {healthy[-1]['name']} "
          f"(ratio={healthy[-1]['2q']/healthy[0]['2q']:.2f}×)")
    # Hetero with kyoto: best + kyoto (worst possible)
    print(f"  pool_extreme_2 (best + kyoto):    {healthy[0]['name']}, kyoto "
          f"(kyoto fully broken)")
    # All 8 = paper pool
    print(f"  pool_paper (all 8):               {', '.join(BACKENDS)}")


if __name__ == "__main__":
    main()
