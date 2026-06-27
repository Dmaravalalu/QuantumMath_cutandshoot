"""Week-6 β sweep + deterministic-pool comparison.

For each (circuit-size, pool), runs the cut-and-shoot harness with:
  - uniform baseline (sw_fair_policies), 1 run
  - noise-aware policy at β ∈ {1, 3, 5, 10, 20}, 1 run each

Total: 3 sizes × 2 pools × (1 + 5) = 36 cc_sw runs. ~3 minutes wall-clock.
Generates configs on the fly, invokes main.py via subprocess with CUTSHOT_BETA
set, then aggregates the resulting JSONs.

Output: sweep_data/beta_sweep_results.json, sweep_data/beta_sweep_chart.png,
       and a "recommend β=X" line so the operational value can be frozen.
"""

import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT       = Path("/Users/apple/Desktop/quantum")
SRC        = ROOT / "Experiments-cut-and-shoot/src"
RESULTS    = ROOT / "Experiments-cut-and-shoot/experiments_results"
PYTHON_BIN = str(ROOT / ".venv/bin/python")
OUT_DIR    = ROOT / "sweep_data"

SIZES = [5, 10, 14]
BETAS = [1, 3, 5, 10, 20]
N_REPS = 3   # repetitions per (size, pool, policy[, β]) cell
POOLS = {
    # 3.54× spread on healthy ECR error — the strongest case for noise-aware
    "hetero": [["ibm_aer", "aer.fake_brisbane"], ["ibm_aer", "aer.fake_cusco"]],
    # Δ ~0.0017 in 2q error — should make NA ≈ uniform; worst case for the method
    "homog":  [["ibm_aer", "aer.fake_brisbane"], ["ibm_aer", "aer.fake_sherbrooke"]],
}

CONFIG_TPL = """[SETTINGS]
git_push = False
stop_on_error = False
retry_on_error = True
resume = False
experiment_id = {exp_id}
circuits = "circuits/week6_single_{size}q.json"
shots = 1000
combinations = ["cc_sw"]
parallel = True

[BACKENDS]
backends = {backends_json}

[MODULES]
backend_distribution = "backends_explicit"
shotwise_policies = ["{policy}"]
cut_strategy = "cutshot.pennylane_tool"
shots_allocation = ["cutshot.policies.divider"]
"""


def write_config(size, pool_name, policy, exp_id):
    backends_json = json.dumps(POOLS[pool_name])
    config_text = CONFIG_TPL.format(
        exp_id=exp_id, size=size, backends_json=backends_json, policy=policy,
    )
    config_path = SRC / f"{exp_id}.ini"
    config_path.write_text(config_text)
    return config_path


def run(config_path, beta=None):
    env = os.environ.copy()
    env["PATH"] = f"{ROOT}/.venv/bin:" + env.get("PATH", "")
    if beta is not None:
        env["CUTSHOT_BETA"] = str(beta)
    cmd = [PYTHON_BIN, "main.py", config_path.name]
    log = subprocess.run(
        cmd, cwd=SRC, env=env, capture_output=True, text=True
    )
    if log.returncode != 0:
        print(f"  ERROR running {config_path.name}: {log.stderr[-300:]}")
    return log.returncode == 0


def flatten(x):
    if isinstance(x, (int, float)):
        yield abs(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            yield from flatten(v)


def load_error_and_time(exp_id):
    """Single cc_sw run per exp_id; return (mean_abs_err, time_total) or None."""
    cc_sw_dir = RESULTS / exp_id / "cc_sw"
    if not cc_sw_dir.exists():
        return None
    files = sorted(cc_sw_dir.glob("*.json"))
    if not files:
        return None
    rec = json.load(open(files[0]))
    errs = list(flatten(rec["error"]))
    return (statistics.mean(errs), float(rec["times"]["time_total"]))


def main():
    OUT_DIR.mkdir(exist_ok=True)
    # Restrict sweep to the hetero pool with 3 reps per cell — the plan's
    # acceptance rule is "β with best mean error on high-heterogeneity pool"
    # and we need ≥3 reps for the means to clear shot noise.
    sweep_pools = ["hetero"]
    rows = []
    total = len(SIZES) * len(sweep_pools) * (1 + len(BETAS)) * N_REPS
    i = 0
    for size in SIZES:
        for pool_name in sweep_pools:
            # --- uniform baseline, N_REPS times
            for rep in range(N_REPS):
                i += 1
                exp_id = f"week6_uniform_{size}q_{pool_name}_r{rep}"
                cfg = write_config(size, pool_name, "cutshot.policies.sw_fair_policies", exp_id)
                print(f"[{i}/{total}] uniform    {size}q/{pool_name} r{rep} ...", end=" ", flush=True)
                run(cfg)
                r = load_error_and_time(exp_id)
                if r is None:
                    print("NO OUTPUT")
                    continue
                err, t = r
                print(f"err={err:.4f}  t={t:.1f}s")
                rows.append({"size": size, "pool": pool_name, "policy": "uniform",
                             "beta": None, "rep": rep, "abs_error": err, "time": t})

            # --- noise-aware sweep
            for beta in BETAS:
                for rep in range(N_REPS):
                    i += 1
                    exp_id = f"week6_na_b{beta}_{size}q_{pool_name}_r{rep}"
                    cfg = write_config(size, pool_name,
                                       "cutshot.policies.noise_aware_policies", exp_id)
                    print(f"[{i}/{total}] NA β={beta:<3}  {size}q/{pool_name} r{rep} ...", end=" ", flush=True)
                    run(cfg, beta=beta)
                    r = load_error_and_time(exp_id)
                    if r is None:
                        print("NO OUTPUT")
                        continue
                    err, t = r
                    print(f"err={err:.4f}  t={t:.1f}s")
                    rows.append({"size": size, "pool": pool_name, "policy": "noise_aware",
                                 "beta": beta, "rep": rep, "abs_error": err, "time": t})

    with open(OUT_DIR / "beta_sweep_results.json", "w") as f:
        json.dump(rows, f, indent=2)
    plot(rows, OUT_DIR / "beta_sweep_chart.png")
    pick_beta(rows)


def plot(rows, out_path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), sharey=False)
    pool_name = "hetero"
    for ax, size in zip(axes, SIZES):
        uni = [r["abs_error"] for r in rows
               if r["size"] == size and r["pool"] == pool_name and r["policy"] == "uniform"]
        na_by_beta = {b: [] for b in BETAS}
        for r in rows:
            if r["size"] == size and r["pool"] == pool_name and r["policy"] == "noise_aware":
                na_by_beta[r["beta"]].append(r["abs_error"])

        # Plot uniform as a horizontal band
        if uni:
            uni_mean = statistics.mean(uni)
            uni_std = statistics.stdev(uni) if len(uni) > 1 else 0
            ax.axhline(uni_mean, linestyle="--", color="black", linewidth=1.2,
                       label=f"uniform mean = {uni_mean:.4f}")
            ax.fill_between([0.5, 30], uni_mean - uni_std, uni_mean + uni_std,
                            color="black", alpha=0.1)

        xs = list(BETAS)
        means = [statistics.mean(na_by_beta[b]) if na_by_beta[b] else 0 for b in xs]
        stds  = [statistics.stdev(na_by_beta[b]) if len(na_by_beta[b]) > 1 else 0 for b in xs]
        ax.errorbar(xs, means, yerr=stds, fmt="-o", color="C0", capsize=4, linewidth=1.5,
                    label="NA (mean ± std over 3 reps)")
        ax.set_xscale("log")
        ax.set_xticks(xs)
        ax.set_xticklabels(xs)
        ax.set_xlim(0.5, 30)
        ax.set_xlabel("β")
        ax.set_ylabel("Absolute error")
        ax.set_title(f"{size}-qubit, hetero pool")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle("β sweep — cc_sw on hetero pool (brisbane + cusco); 3 reps per cell")
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    print(f"\nWrote {out_path}")


def pick_beta(rows):
    """Pick β minimising mean error across sizes on the hetero pool (per plan)."""
    print("\n--- β-sweep summary (hetero pool, n=3 reps per cell, mean across sizes) ---")
    by_beta = {b: [] for b in BETAS}
    for r in rows:
        if r["pool"] == "hetero" and r["policy"] == "noise_aware":
            by_beta[r["beta"]].append(r["abs_error"])
    means = {b: statistics.mean(vs) for b, vs in by_beta.items() if vs}
    stds  = {b: (statistics.stdev(vs) if len(vs) > 1 else 0.0) for b, vs in by_beta.items() if vs}
    for b in sorted(means):
        print(f"  β={b:<3}  mean error = {means[b]:.4f}   (std {stds[b]:.4f}, n={len(by_beta[b])})")
    best = min(means, key=means.get)
    print(f"\nRecommended operational β: {best} (mean error {means[best]:.4f})")

    print("\n--- vs uniform baseline (hetero pool) ---")
    uni = [r["abs_error"] for r in rows if r["pool"] == "hetero" and r["policy"] == "uniform"]
    if uni:
        uni_mean = statistics.mean(uni)
        uni_std  = statistics.stdev(uni) if len(uni) > 1 else 0.0
        delta = means[best] - uni_mean
        rel = (delta / uni_mean * 100) if uni_mean else 0
        print(f"  uniform mean: {uni_mean:.4f}  (std {uni_std:.4f}, n={len(uni)})")
        print(f"  best NA mean: {means[best]:.4f}")
        print(f"  Δ = {delta:+.4f}  ({rel:+.1f}% of uniform)")

    # Per-size table
    print("\n--- Per-size breakdown (mean ± std on hetero pool) ---")
    print(f"{'size':>5}  {'uniform':>20}  " + "  ".join(f"{'β='+str(b):>18}" for b in BETAS))
    for size in SIZES:
        row = [f"{size:>5}q"]
        uni_cell = [r["abs_error"] for r in rows
                    if r["pool"] == "hetero" and r["policy"] == "uniform" and r["size"] == size]
        if uni_cell:
            row.append(f"{statistics.mean(uni_cell):.4f}±{statistics.stdev(uni_cell) if len(uni_cell)>1 else 0:.4f}")
        else:
            row.append("—")
        for b in BETAS:
            cell = [r["abs_error"] for r in rows
                    if r["pool"] == "hetero" and r["policy"] == "noise_aware"
                    and r["size"] == size and r["beta"] == b]
            if cell:
                row.append(f"{statistics.mean(cell):.4f}±{statistics.stdev(cell) if len(cell)>1 else 0:.4f}")
            else:
                row.append("—")
        print(f"{row[0]:>6}  {row[1]:>20}  " + "  ".join(f"{c:>18}" for c in row[2:]))


if __name__ == "__main__":
    main()
