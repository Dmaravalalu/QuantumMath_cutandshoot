"""Harvest completed Phase-3 cells directly from experiments_results/phase3/*.

The runner only writes results_full.json at the very end. If the campaign is
stopped mid-flight, this script walks the per-cell directories and builds the
equivalent JSON so analyze_phase3.py and phase3_figures.py have something to
read.
"""

import json
import re
import statistics
import sys
from pathlib import Path

RESULTS = Path(
    "/Users/apple/Desktop/quantum/Experiments-cut-and-shoot/experiments_results/phase3"
)
OUT     = Path("/Users/apple/Desktop/quantum/phase3_data/results_partial.json")

# exp_id pattern: q{size}_s{shots}_{ablation}_{pool}_r{rep}
EXP_ID_RE = re.compile(r"^q(?P<size>\d+)_s(?P<shots>\d+)_(?P<abl>UU|NU|UN|NN)_(?P<pool>pool_[a-z0-9_]+)_r(?P<rep>\d+)$")

ABL_TO_POLICY = {
    "UU": "cutshot.policies.sw_fair_policies",
    "NU": "cutshot.policies.na_split_uniform_merge",
    "UN": "cutshot.policies.uniform_split_na_merge",
    "NN": "cutshot.policies.noise_aware_policies",
}


def flatten(x):
    if isinstance(x, (int, float)):
        yield abs(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            yield from flatten(v)


def main():
    cell_dirs = sorted(p for p in RESULTS.iterdir() if p.is_dir())
    rows = []
    skipped_no_data = 0
    skipped_bad_id  = 0
    for cell_dir in cell_dirs:
        match = EXP_ID_RE.match(cell_dir.name)
        if not match:
            skipped_bad_id += 1
            continue
        meta = match.groupdict()
        cc_sw = cell_dir / "cc_sw"
        if not cc_sw.exists():
            skipped_no_data += 1
            continue
        files = sorted(cc_sw.glob("*.json"))
        if not files:
            skipped_no_data += 1
            continue
        for f in files:
            try:
                rec = json.load(open(f))
            except (json.JSONDecodeError, OSError):
                continue
            errs = list(flatten(rec.get("error", {})))
            if not errs:
                continue
            circ = rec["params"].get("circuit_name", "?")
            t = float(rec["times"].get("time_total", 0.0))
            rows.append({
                "exp_id": cell_dir.name,
                "size": int(meta["size"]),
                "shots": int(meta["shots"]),
                "ablation": meta["abl"],
                "policy": ABL_TO_POLICY[meta["abl"]],
                "pool": meta["pool"],
                "rep": int(meta["rep"]),
                "circuit": circ,
                "abs_error": statistics.mean(errs),
                "time": t,
            })
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=2))
    print(f"Harvested {len(rows)} measurements from {len(cell_dirs)} cell dirs.")
    print(f"  Skipped (no cc_sw data yet): {skipped_no_data}")
    print(f"  Skipped (unrecognised dir name): {skipped_bad_id}")
    print(f"Wrote {OUT}")

    # Quick coverage snapshot
    from collections import Counter
    by_strat = Counter((r["size"], r["shots"]) for r in rows)
    print("\nMeasurements by (size, shots):")
    for k, v in sorted(by_strat.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
