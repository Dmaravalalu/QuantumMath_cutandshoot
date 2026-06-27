"""Figure templates F1–F5 for the paper. Reads results_<mode>.json directly.

F1. Error reduction NN vs UU, grouped by (size, shots), 95% CIs.
F2. Ablation comparison (UU/NU/UN/NN) — boxplots per pool.
F3. NN improvement vs pool ECR-error variance (RQ3 scatter+regression).
F4. Shot-efficiency: error vs shots, separate lines per ablation.
F5. Fidelity-computation overhead as % of total time per ablation.
"""

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats as sstats

ROOT = Path("/Users/apple/Desktop/quantum")
OUT_DIR = ROOT / "phase3_data" / "figures"

ABLATIONS = ["UU", "NU", "UN", "NN"]
ABL_LABELS = {
    "UU": "Uniform (paper baseline)",
    "NU": "NA split + Uniform merge",
    "UN": "Uniform split + NA merge",
    "NN": "Noise-aware (proposed)",
}
ABL_COLOR = {"UU": "#888888", "NU": "#1f77b4", "UN": "#ff7f0e", "NN": "#2ca02c"}


def ci95(values):
    if len(values) < 2:
        return (statistics.mean(values), 0) if values else (0, 0)
    m  = statistics.mean(values)
    se = statistics.stdev(values) / (len(values) ** 0.5)
    t  = sstats.t.ppf(0.975, df=len(values) - 1)
    return m, t * se


# ---------------------------------------------------------------------------
# F1: Error reduction NN vs UU, by (size, shots), bars + CIs
# ---------------------------------------------------------------------------

def f1_error_reduction(rows, out_path):
    by_size_shots = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by_size_shots[(r["size"], r["shots"])][r["ablation"]].append(r["abs_error"])

    sizes  = sorted({k[0] for k in by_size_shots})
    shots  = sorted({k[1] for k in by_size_shots})

    fig, axes = plt.subplots(1, len(shots), figsize=(5 * len(shots), 4.5), sharey=True)
    if len(shots) == 1:
        axes = [axes]

    for ax, sh in zip(axes, shots):
        xs = np.arange(len(sizes))
        bar_w = 0.18
        for i, abl in enumerate(ABLATIONS):
            means, cis = [], []
            for size in sizes:
                vals = by_size_shots[(size, sh)].get(abl, [])
                m, c = ci95(vals)
                means.append(m); cis.append(c)
            ax.bar(xs + (i - 1.5) * bar_w, means, bar_w, yerr=cis,
                   color=ABL_COLOR[abl], label=ABL_LABELS[abl], capsize=3,
                   edgecolor="black", linewidth=0.4)
        ax.set_xticks(xs)
        ax.set_xticklabels([f"{s} qubits" for s in sizes])
        ax.set_ylabel("Mean abs error vs oracle (95% CI)")
        ax.set_title(f"{sh} shots/circuit")
        ax.grid(True, alpha=0.3, axis="y")
        ax.legend(fontsize=8)
    fig.suptitle("F1 — Error by execution approach × circuit size")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


# ---------------------------------------------------------------------------
# F2: Ablation boxplots per pool
# ---------------------------------------------------------------------------

def f2_ablation_per_pool(rows, out_path):
    pools = sorted({r["pool"] for r in rows})
    fig, axes = plt.subplots(1, len(pools), figsize=(3.2 * len(pools), 4.5), sharey=True)
    if len(pools) == 1:
        axes = [axes]
    for ax, pool in zip(axes, pools):
        data = []
        for abl in ABLATIONS:
            vals = [r["abs_error"] for r in rows if r["pool"] == pool and r["ablation"] == abl]
            data.append(vals if vals else [0])
        bp = ax.boxplot(data, tick_labels=ABLATIONS, showmeans=True, patch_artist=True)
        for patch, abl in zip(bp["boxes"], ABLATIONS):
            patch.set_facecolor(ABL_COLOR[abl])
            patch.set_alpha(0.6)
        ax.set_title(pool.replace("pool_", ""))
        ax.grid(True, alpha=0.3, axis="y")
        ax.set_ylabel("Abs error")
    fig.suptitle("F2 — Ablation per pool (UU/NU/UN/NN)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


# ---------------------------------------------------------------------------
# F3: NN improvement vs pool variance (heterogeneity)
# ---------------------------------------------------------------------------

def f3_heterogeneity(rows, out_path):
    # Per-pool NN-vs-UU paired improvement
    by_pool = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        key = (r["size"], r["shots"], r["pool"], r["rep"], r["circuit"])
        by_pool[r["pool"]][key][r["ablation"]] = r["abs_error"]

    # Per-pool ECR variance from noise_data
    noise_data = Path("/Users/apple/Desktop/quantum/noise_data")
    pool_variances = {}
    if noise_data.exists():
        for r in rows:
            pool = r["pool"]
            if pool in pool_variances:
                continue
            # Pool members
            try:
                from phase3_pools import POOLS
                members = [b[1].replace("aer.fake_", "") for b in POOLS.get(pool, [])]
                ecr_errors = []
                for m in members:
                    try:
                        d = json.load(open(noise_data / f"{m}.json"))
                        # Healthy ECR mean
                        for _gate, pairs in d["two_qubit_gate_errors"].items():
                            healthy = [e for e in pairs.values() if e < 0.99]
                            if healthy:
                                ecr_errors.append(statistics.mean(healthy))
                            break
                    except FileNotFoundError:
                        pass
                if len(ecr_errors) > 1:
                    pool_variances[pool] = statistics.variance(ecr_errors)
                else:
                    pool_variances[pool] = 0.0
            except ImportError:
                pool_variances[pool] = 0.0

    pools = sorted(by_pool.keys())
    xs, ys, labels = [], [], []
    for pool in pools:
        cells = by_pool[pool]
        deltas = []
        for key, cell in cells.items():
            if "UU" in cell and "NN" in cell:
                deltas.append(cell["UU"] - cell["NN"])  # positive = NN better
        if deltas and pool in pool_variances:
            xs.append(pool_variances[pool])
            ys.append(statistics.mean(deltas))
            labels.append(pool.replace("pool_", ""))

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(xs, ys, s=80, c="C2", edgecolor="black", linewidth=0.6)
    for x, y, lab in zip(xs, ys, labels):
        ax.annotate(lab, (x, y), textcoords="offset points", xytext=(8, 4), fontsize=9)
    if len(xs) >= 2:
        slope, intercept, r_val, p_val, _ = sstats.linregress(xs, ys)
        x_line = np.linspace(min(xs), max(xs), 50)
        ax.plot(x_line, slope * x_line + intercept, "--", color="grey",
                label=f"R² = {r_val**2:.3f},  p = {p_val:.3f}")
        ax.legend()
    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_xlabel("Pool ECR-error variance")
    ax.set_ylabel("Mean error reduction (UU − NN)")
    ax.set_title("F3 — Noise-aware benefit vs pool heterogeneity")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


# ---------------------------------------------------------------------------
# F4: Shot-efficiency curve
# ---------------------------------------------------------------------------

def f4_shot_efficiency(rows, out_path):
    shots_in_data = sorted({r["shots"] for r in rows})
    if len(shots_in_data) < 2:
        print("Skipping F4 — need ≥2 shot counts in the data.")
        return
    fig, ax = plt.subplots(figsize=(7, 5))
    for abl in ABLATIONS:
        means, cis = [], []
        for sh in shots_in_data:
            vals = [r["abs_error"] for r in rows if r["ablation"] == abl and r["shots"] == sh]
            m, c = ci95(vals)
            means.append(m); cis.append(c)
        ax.errorbar(shots_in_data, means, yerr=cis, marker="o", capsize=4,
                    color=ABL_COLOR[abl], label=ABL_LABELS[abl])
    ax.set_xscale("log")
    ax.set_xticks(shots_in_data)
    ax.set_xticklabels(shots_in_data)
    ax.set_xlabel("Shots per circuit")
    ax.set_ylabel("Mean abs error (95% CI)")
    ax.set_title("F4 — Shot efficiency: error vs shot count")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


# ---------------------------------------------------------------------------
# F5: Fidelity-computation overhead
# ---------------------------------------------------------------------------

def f5_overhead(rows, out_path):
    by_abl = defaultdict(list)
    for r in rows:
        by_abl[r["ablation"]].append(r["time"])
    means = {a: statistics.mean(v) for a, v in by_abl.items() if v}
    if "UU" not in means:
        print("Skipping F5 — no UU baseline.")
        return
    base = means["UU"]
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ablations_present = [a for a in ABLATIONS if a in means]
    overheads = [(means[a] - base) / base * 100 for a in ablations_present]
    ax.bar(ablations_present, overheads,
           color=[ABL_COLOR[a] for a in ablations_present], edgecolor="black", linewidth=0.4)
    for a, oh in zip(ablations_present, overheads):
        ax.text(a, oh + 0.3, f"{oh:+.1f}%", ha="center", fontsize=9)
    ax.set_ylabel("Wall-time overhead vs UU baseline (%)")
    ax.set_title("F5 — Classical overhead of noise-aware policies")
    ax.axhline(0, color="black", linewidth=0.5)
    ax.grid(True, alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"Wrote {out_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="full")
    args = parser.parse_args()

    sys.path.insert(0, str(ROOT))  # so phase3_pools imports
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    results_file = ROOT / "phase3_data" / f"results_{args.mode}.json"
    if not results_file.exists():
        sys.exit(f"No results at {results_file}. Has the campaign finished?")
    rows = json.load(open(results_file))
    print(f"Loaded {len(rows)} measurements.")

    f1_error_reduction(rows, OUT_DIR / "F1_error_by_size.png")
    f2_ablation_per_pool(rows, OUT_DIR / "F2_ablation_per_pool.png")
    f3_heterogeneity(rows, OUT_DIR / "F3_heterogeneity.png")
    f4_shot_efficiency(rows, OUT_DIR / "F4_shot_efficiency.png")
    f5_overhead(rows, OUT_DIR / "F5_overhead.png")


if __name__ == "__main__":
    main()
