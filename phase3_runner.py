"""Phase-3 campaign runner — full factorial sweep over the cells the plan calls for.

Each cell = (circuit, shots, ablation, pool, rep). For each cell we generate a
config.ini, invoke main.py, and record the resulting cc_sw error + time.

Modes:
  --pilot       12 runs (one 5q circuit × 1 shot count × 4 ablations × hetero_2 × 3 reps) — sanity check
  --drop-glass  ~540 runs (15 circuits × 1 shot × 4 ablations × 3 pools × 3 reps) — preserves RQ1/RQ2/RQ5
  --full        1800 runs (15 circuits × 2 shots × 4 ablations × 5 pools × 3 reps) — full factorial

The runner is idempotent at the (cell) level: each cell gets a unique exp_id,
so reruns regenerate the same files without colliding. Results land under
`experiments_results/phase3/<exp_id>/`.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

ROOT       = Path("/Users/apple/Desktop/quantum")
SRC        = ROOT / "Experiments-cut-and-shoot/src"
RESULTS    = ROOT / "Experiments-cut-and-shoot/experiments_results"
PYTHON_BIN = str(ROOT / ".venv/bin/python")
OUT_DIR    = ROOT / "phase3_data"
CONFIG_DIR = SRC / "_phase3_configs"

sys.path.insert(0, str(ROOT))
from phase3_pools import POOLS, ABLATIONS  # noqa: E402

SIZES = [5, 10, 14]
SHOT_COUNTS_FULL = [1000, 5000]
SHOT_COUNTS_DROP = [1000]

CONFIG_TPL = """[SETTINGS]
git_push = False
stop_on_error = False
retry_on_error = True
resume = False
experiment_id = phase3/{exp_id}
circuits = "circuits/{circuit_file}"
shots = {shots}
combinations = ["cc_sw"]
parallel = True

[BACKENDS]
backends = {backends_json}

[MODULES]
backend_distribution = "backends_explicit"
shotwise_policies = ["{policy}"]
cut_strategy = "cutshot.pennylane_tool"
shots_allocation = ["cutshot.policies.2qgates_exp_pareto"]
"""


def _circuit_file_for_size(size):
    """Return the multi-circuit JSON for this size, used by all reps."""
    return {5: "week1_5q_all.json", 10: "week2_10q.json", 14: "week2_14q.json"}[size]


def write_config(exp_id, size, shots, pool_name, policy):
    backends_json = json.dumps(POOLS[pool_name])
    cfg_text = CONFIG_TPL.format(
        exp_id=exp_id, circuit_file=_circuit_file_for_size(size), shots=shots,
        backends_json=backends_json, policy=policy,
    )
    CONFIG_DIR.mkdir(exist_ok=True)
    cfg_path = CONFIG_DIR / f"{exp_id}.ini"
    cfg_path.write_text(cfg_text)
    return cfg_path


def run_cell(exp_id, cfg_path):
    env = os.environ.copy()
    env["PATH"] = f"{ROOT}/.venv/bin:" + env.get("PATH", "")
    cmd = [PYTHON_BIN, "main.py", str(cfg_path.relative_to(SRC))]
    log = subprocess.run(cmd, cwd=SRC, env=env, capture_output=True, text=True)
    if log.returncode != 0:
        return False, log.stderr[-300:]
    return True, ""


def flatten(x):
    if isinstance(x, (int, float)):
        yield abs(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            yield from flatten(v)


def harvest_cell(exp_id):
    """Read all cc_sw outputs for an exp_id. Returns list of (circuit_name, err, time)."""
    cc_sw_dir = RESULTS / "phase3" / exp_id / "cc_sw"
    if not cc_sw_dir.exists():
        return []
    rows = []
    for f in sorted(cc_sw_dir.glob("*.json")):
        rec = json.load(open(f))
        circ = rec["params"]["circuit_name"]
        errs = list(flatten(rec["error"]))
        if not errs:
            continue
        rows.append((circ, statistics.mean(errs), float(rec["times"]["time_total"])))
    return rows


def build_cells(mode):
    if mode == "pilot":
        sizes  = [5]
        shots  = [1000]
        pools  = ["pool_hetero_2"]
    elif mode == "drop-glass":
        sizes  = SIZES
        shots  = SHOT_COUNTS_DROP
        pools  = ["pool_hetero_2", "pool_hetero_4", "pool_paper"]
    elif mode == "q10":
        # 10q only — restart focused on the regime where Week-6 β sweep showed -76% NN improvement.
        sizes  = [10]
        shots  = SHOT_COUNTS_FULL
        pools  = list(POOLS.keys())
    elif mode == "full":
        sizes  = SIZES
        shots  = SHOT_COUNTS_FULL
        pools  = list(POOLS.keys())
    else:
        raise ValueError(f"unknown mode {mode}")
    cells = []
    for size in sizes:
        for sh in shots:
            for short, policy, _desc in ABLATIONS:
                for pool in pools:
                    for rep in range(3):
                        exp_id = f"q{size}_s{sh}_{short}_{pool}_r{rep}"
                        cells.append({
                            "exp_id": exp_id, "size": size, "shots": sh,
                            "ablation": short, "policy": policy, "pool": pool, "rep": rep,
                        })
    return cells


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["pilot", "drop-glass", "q10", "full"], required=True)
    parser.add_argument("--print-only", action="store_true",
                        help="Print scope and exit without running")
    parser.add_argument("--skip-existing", action="store_true",
                        help="Skip cells whose cc_sw/ already has result files (resume support)")
    args = parser.parse_args()

    cells = build_cells(args.mode)
    n_circuits_per_size = 1 if args.mode == "pilot" else 5
    expected_runs = len(cells) * n_circuits_per_size
    expected_min  = expected_runs * 5 / 60  # ~5s per run
    print(f"=== Phase-3 runner — mode={args.mode} ===")
    print(f"  cells (config invocations):  {len(cells)}")
    print(f"  cc_sw runs (circuits × cells): ~{expected_runs}")
    print(f"  estimated wall time: ~{expected_min:.0f} min")

    if args.print_only:
        return

    OUT_DIR.mkdir(exist_ok=True)
    log_path = OUT_DIR / f"runner_log_{args.mode}.txt"
    results_path = OUT_DIR / f"results_{args.mode}.json"
    all_rows = []
    failures = []
    n_skipped = 0
    with open(log_path, "w") as logf:
        for i, cell in enumerate(cells, 1):
            # Skip cells already completed (resume support)
            if args.skip_existing:
                existing = harvest_cell(cell["exp_id"])
                if existing:
                    n_skipped += 1
                    print(f"[{i:>4}/{len(cells)}] {cell['exp_id']} ... SKIP ({len(existing)} rows already)")
                    for circ, err, t in existing:
                        all_rows.append({**cell, "circuit": circ, "abs_error": err, "time": t})
                    continue
            cfg = write_config(cell["exp_id"], cell["size"], cell["shots"],
                               cell["pool"], cell["policy"])
            print(f"[{i:>4}/{len(cells)}] {cell['exp_id']} ...", end=" ", flush=True)
            ok, errmsg = run_cell(cell["exp_id"], cfg)
            if not ok:
                print("FAIL")
                logf.write(f"FAIL {cell['exp_id']}: {errmsg}\n")
                failures.append(cell["exp_id"])
                continue
            rows = harvest_cell(cell["exp_id"])
            if not rows:
                print("NO OUTPUT")
                continue
            for circ, err, t in rows:
                all_rows.append({**cell, "circuit": circ, "abs_error": err, "time": t})
            print(f"{len(rows)} rows, mean err={statistics.mean(r[1] for r in rows):.4f}")
    if n_skipped:
        print(f"\n[{n_skipped} cells skipped via --skip-existing]")
    with open(results_path, "w") as f:
        json.dump(all_rows, f, indent=2)
    print(f"\nCollected {len(all_rows)} measurements → {results_path}")
    if failures:
        print(f"Failures: {len(failures)} cells. See {log_path}")


if __name__ == "__main__":
    main()
