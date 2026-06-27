"""15-circuit × 8-backend fidelity heatmap, both variants side-by-side.

Pulls the 15 QAOA circuit QASMs from existing experiment result files (vanilla
runs at 5/10/14 qubits — we already have those from Weeks 1–2). Computes
multiplicative and EPC fidelity for every (circuit, backend) pair. Renders one
heatmap per variant plus a scatter showing multiplicative-vs-EPC agreement, and
reports per-circuit Spearman rank correlation between variants.
"""

import json
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, "/Users/apple/Desktop/quantum")
from fidelity import BACKEND_CLASSES, estimated_fidelity  # noqa: E402

RESULTS_BASE = Path(
    "/Users/apple/Desktop/quantum/Experiments-cut-and-shoot/experiments_results"
)
OUT_DIR = Path("/Users/apple/Desktop/quantum/fidelity_data")

BACKENDS = ["brisbane", "osaka", "sherbrooke", "kawasaki", "quebec", "kyiv", "cusco", "kyoto"]


def load_circuits():
    """Return [(circuit_name, n_qubits, qasm)] for the 15 paper circuits.

    Pulls one vanilla result per circuit (any backend — all have the same QASM).
    """
    circuits = []
    seen_names = set()
    for exp_id in ["week1_5q_subset", "week2_10q", "week2_14q"]:
        vanilla_dir = RESULTS_BASE / exp_id / "vanilla"
        for path in sorted(vanilla_dir.glob("*.json")):
            with open(path) as f:
                rec = json.load(f)
            name = rec["params"]["circuit_name"]
            if name in seen_names:
                continue
            seen_names.add(name)
            circuits.append(
                (name, int(rec["params"]["n_qubits"]), rec["params"]["circuits"])
            )
    return sorted(circuits, key=lambda x: (x[1], x[0]))


def spearman(xs, ys):
    """Spearman rank correlation by hand (no scipy needed)."""
    def rank(vs):
        order = sorted(range(len(vs)), key=lambda i: vs[i])
        r = [0] * len(vs)
        for rank_idx, orig_idx in enumerate(order):
            r[orig_idx] = rank_idx
        return r
    rx, ry = rank(xs), rank(ys)
    n = len(xs)
    d_sq = sum((rx[i] - ry[i]) ** 2 for i in range(n))
    return 1 - (6 * d_sq) / (n * (n * n - 1))


def main():
    OUT_DIR.mkdir(exist_ok=True)
    circuits = load_circuits()
    print(f"Loaded {len(circuits)} circuits: "
          f"{sum(1 for c in circuits if c[1]==5)}×5q, "
          f"{sum(1 for c in circuits if c[1]==10)}×10q, "
          f"{sum(1 for c in circuits if c[1]==14)}×14q")

    # Compute fidelity matrices
    mult = np.zeros((len(circuits), len(BACKENDS)))
    epc = np.zeros((len(circuits), len(BACKENDS)))
    print(f"\n{'circuit':<22} {'qubits':>7}  " + "  ".join(f"{b[:5]:>7}" for b in BACKENDS))
    for i, (name, nq, qasm) in enumerate(circuits):
        row_mult, row_epc = [], []
        for j, backend in enumerate(BACKENDS):
            m = estimated_fidelity(qasm, backend, "multiplicative")
            e = estimated_fidelity(qasm, backend, "epc")
            mult[i, j] = m
            epc[i, j] = e
            row_mult.append(m)
            row_epc.append(e)
        # Print short summary row (mult only) for visual check
        print(f"{name:<22} {nq:>7}  " + "  ".join(f"{v:>7.4f}" for v in row_mult))

    # Save raw matrices
    matrix_json = {
        "backends": BACKENDS,
        "circuits": [{"name": n, "n_qubits": q} for n, q, _ in circuits],
        "multiplicative": mult.tolist(),
        "epc": epc.tolist(),
    }
    with open(OUT_DIR / "fidelity_matrix.json", "w") as f:
        json.dump(matrix_json, f, indent=2)

    # Variant agreement: per-circuit Spearman, all-pairs correlation
    rhos = []
    for i, (name, nq, _) in enumerate(circuits):
        rho = spearman(list(mult[i]), list(epc[i]))
        rhos.append(rho)
    print(f"\nPer-circuit Spearman ρ (mult vs epc): "
          f"min={min(rhos):.4f}, median={statistics.median(rhos):.4f}, mean={statistics.mean(rhos):.4f}")

    # Best-backend agreement
    best_mult = [BACKENDS[int(np.argmax(mult[i]))] for i in range(len(circuits))]
    best_epc  = [BACKENDS[int(np.argmax(epc[i]))]  for i in range(len(circuits))]
    agree = sum(1 for a, b in zip(best_mult, best_epc) if a == b)
    print(f"Best-backend agreement (mult vs epc): {agree}/{len(circuits)} circuits")
    if agree < len(circuits):
        print("  Disagreements:")
        for i, (n, _, _) in enumerate(circuits):
            if best_mult[i] != best_epc[i]:
                print(f"    {n}: mult→{best_mult[i]} ({mult[i, BACKENDS.index(best_mult[i])]:.4f}), "
                      f"epc→{best_epc[i]} ({epc[i, BACKENDS.index(best_epc[i])]:.4f})")

    render_heatmaps(circuits, mult, epc, OUT_DIR / "fidelity_heatmap.png")
    render_scatter(mult, epc, OUT_DIR / "mult_vs_epc.png")

    print(f"\nWrote {OUT_DIR}/fidelity_heatmap.png and mult_vs_epc.png")


def render_heatmaps(circuits, mult, epc, out_path):
    labels = [f"{n} (q{q})" for n, q, _ in circuits]
    fig, axes = plt.subplots(1, 2, figsize=(15, 8), sharey=True)

    for ax, mat, title in [(axes[0], mult, "Multiplicative"), (axes[1], epc, "EPC")]:
        # Mask zeros (broken) for color scale, but show them
        im = ax.imshow(mat, aspect="auto", cmap="viridis", vmin=0, vmax=1)
        ax.set_xticks(np.arange(len(BACKENDS)))
        ax.set_xticklabels(BACKENDS, rotation=30, ha="right")
        ax.set_yticks(np.arange(len(circuits)))
        ax.set_yticklabels(labels, fontsize=8)
        ax.set_title(f"{title} fidelity F̂")
        # Annotate
        for i in range(len(circuits)):
            for j in range(len(BACKENDS)):
                v = mat[i, j]
                color = "white" if v < 0.5 else "black"
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", color=color, fontsize=7)
        fig.colorbar(im, ax=ax, fraction=0.04)

    fig.suptitle("Per-(circuit, backend) estimated fidelity — 15 QAOA × 8 backends")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)


def render_scatter(mult, epc, out_path):
    fig, ax = plt.subplots(figsize=(6, 6))
    xs = mult.flatten()
    ys = epc.flatten()
    ax.scatter(xs, ys, alpha=0.6, s=22, edgecolor="black", linewidth=0.4)
    ax.plot([0, 1], [0, 1], "r--", linewidth=0.8, label="y = x")
    ax.set_xlabel("Multiplicative fidelity")
    ax.set_ylabel("EPC fidelity")
    ax.set_title("Variant agreement (1 point per (circuit, backend))")
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)


if __name__ == "__main__":
    main()
