"""Phase-3 analysis pipeline — RQ1–RQ5 + paired Wilcoxon + Holm-Bonferroni.

Reads phase3_data/results_full.json (or any mode's results file). Produces a
structured stats report grouped by RQ, plus the data backing F1–F5 figures.

Paired by (size, shots, pool, rep, circuit) across ablations. Reports paired
Wilcoxon signed-rank p-value and Cliff's delta effect size. Holm-Bonferroni
correction is applied within each RQ's test family.
"""

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from scipy import stats as sstats

ROOT = Path("/Users/apple/Desktop/quantum")
OUT_DIR = ROOT / "phase3_data"

ABLATIONS = ["UU", "NU", "UN", "NN"]


# ---------------------------------------------------------------------------
# Stats helpers
# ---------------------------------------------------------------------------

def cliffs_delta(a, b):
    """Cliff's delta effect size: P(X>Y) − P(Y>X). Range [-1, 1]."""
    if not a or not b:
        return 0.0, "negligible"
    n_gt = sum(x > y for x in a for y in b)
    n_lt = sum(x < y for x in a for y in b)
    d = (n_gt - n_lt) / (len(a) * len(b))
    abs_d = abs(d)
    if abs_d < 0.147:
        cls = "negligible"
    elif abs_d < 0.33:
        cls = "small"
    elif abs_d < 0.474:
        cls = "medium"
    else:
        cls = "large"
    return d, cls


def paired_wilcoxon(xs, ys):
    """Return (p_value, n) for two-sided paired Wilcoxon. Returns (1.0, n) on degenerate input."""
    paired = [(x, y) for x, y in zip(xs, ys) if x != y]
    if len(paired) < 2:
        return 1.0, len(paired)
    a, b = zip(*paired)
    try:
        res = sstats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided")
        return float(res.pvalue), len(paired)
    except Exception:
        return 1.0, len(paired)


def holm_bonferroni(pvals):
    """Return Holm-Bonferroni-corrected p-values in input order."""
    if not pvals:
        return []
    n = len(pvals)
    order = sorted(range(n), key=lambda i: pvals[i])
    out = [0.0] * n
    running_max = 0.0
    for rank, i in enumerate(order):
        adj = pvals[i] * (n - rank)
        running_max = max(running_max, adj)
        out[i] = min(1.0, running_max)
    return out


def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "ns"


# ---------------------------------------------------------------------------
# Loading + pairing
# ---------------------------------------------------------------------------

def load_rows(path):
    rows = json.load(open(path))
    print(f"Loaded {len(rows)} measurements from {path}")
    return rows


def group_for_pairing(rows):
    """index[(size, shots, pool, rep, circuit)][ablation] = abs_error.
    Same key across ablations forms a paired observation."""
    idx = defaultdict(dict)
    for r in rows:
        key = (r["size"], r["shots"], r["pool"], r["rep"], r["circuit"])
        idx[key][r["ablation"]] = r["abs_error"]
    return idx


def paired_arrays(idx, a, b, key_filter=None):
    """Pull paired (x_a, x_b) arrays across all keys (optionally filtered)."""
    xs, ys = [], []
    for key, cells in idx.items():
        if key_filter and not key_filter(key):
            continue
        if a in cells and b in cells:
            xs.append(cells[a])
            ys.append(cells[b])
    return xs, ys


# ---------------------------------------------------------------------------
# RQ analyses
# ---------------------------------------------------------------------------

def report_comparison(idx, name, a, b, strata=None):
    """One comparison family (e.g., NN vs UU) with optional stratification."""
    print(f"\n  --- {name}: {b} → {a} ---")
    rows = []
    # Overall
    xs, ys = paired_arrays(idx, a, b)
    p, n = paired_wilcoxon(ys, xs)  # H1: a < b on error → a is better
    d, cls = cliffs_delta(ys, xs)
    rows.append({"stratum": "overall", "n_pairs": n, "mean_a": statistics.mean(xs) if xs else 0,
                 "mean_b": statistics.mean(ys) if ys else 0, "p": p, "cliffs_d": d, "effect": cls})

    if strata is not None:
        for label, filt in strata.items():
            xs, ys = paired_arrays(idx, a, b, filt)
            p, n = paired_wilcoxon(ys, xs)
            d, cls = cliffs_delta(ys, xs)
            rows.append({"stratum": label, "n_pairs": n,
                         "mean_a": statistics.mean(xs) if xs else 0,
                         "mean_b": statistics.mean(ys) if ys else 0,
                         "p": p, "cliffs_d": d, "effect": cls})

    # Holm correction across the family
    corrected = holm_bonferroni([r["p"] for r in rows])
    for r, p_adj in zip(rows, corrected):
        r["p_adj"] = p_adj

    # Print
    print(f"  {'stratum':<20} {'n':>4} {'mean('+b+')':>13} {'mean('+a+')':>13} "
          f"{'Δ':>10} {'cliffs_d':>10} {'p':>10} {'p_adj':>10} {'sig':>4}")
    for r in rows:
        delta = r["mean_a"] - r["mean_b"]
        print(f"  {r['stratum']:<20} {r['n_pairs']:>4} {r['mean_b']:>13.5f} {r['mean_a']:>13.5f} "
              f"{delta:>+10.5f} {r['cliffs_d']:>+10.3f} {r['p']:>10.4f} "
              f"{r['p_adj']:>10.4f} {stars(r['p_adj']):>4}")
    return rows


def stratifiers(rows):
    sizes  = sorted({r["size"]  for r in rows})
    shots  = sorted({r["shots"] for r in rows})
    pools  = sorted({r["pool"]  for r in rows})
    return {
        "by_size": {f"size={s}":     (lambda k, s=s: k[0] == s)         for s in sizes},
        "by_shots": {f"shots={s}":   (lambda k, s=s: k[1] == s)         for s in shots},
        "by_pool":  {f"pool={p}":    (lambda k, p=p: k[2] == p)         for p in pools},
    }


def rq1_main(idx, rows):
    print("\n" + "=" * 80)
    print("RQ1: Does noise-aware reduce error vs uniform? (NN vs UU)")
    print("=" * 80)
    strata = {**stratifiers(rows)["by_size"], **stratifiers(rows)["by_shots"]}
    return report_comparison(idx, "RQ1 NN vs UU", "NN", "UU", strata=strata)


def rq2_ablation(idx, rows):
    print("\n" + "=" * 80)
    print("RQ2: Of NA split and NA merge, which contributes more?")
    print("=" * 80)
    strata = stratifiers(rows)["by_size"]
    a = report_comparison(idx, "RQ2a NU vs UU (split-only effect)", "NU", "UU", strata=strata)
    b = report_comparison(idx, "RQ2b UN vs UU (merge-only effect)", "UN", "UU", strata=strata)
    c = report_comparison(idx, "RQ2c NN vs NU (does merge add to split?)", "NN", "NU")
    d = report_comparison(idx, "RQ2d NN vs UN (does split add to merge?)", "NN", "UN")
    return {"NU_vs_UU": a, "UN_vs_UU": b, "NN_vs_NU": c, "NN_vs_UN": d}


def rq3_heterogeneity(idx, rows):
    print("\n" + "=" * 80)
    print("RQ3: Does benefit grow with pool heterogeneity?")
    print("=" * 80)
    # Per-pool NN-vs-UU paired Δ, then correlate with pool noise variance.
    strata = stratifiers(rows)["by_pool"]
    by_pool = report_comparison(idx, "RQ3 NN vs UU per pool", "NN", "UU", strata=strata)
    # Caller plots Δ vs pool variance; we just produce the rows here.
    return by_pool


def rq4_shot_efficiency(idx, rows):
    print("\n" + "=" * 80)
    print("RQ4: Does noise-aware @ N shots match uniform @ K·N?")
    print("=" * 80)
    # Compare NN at 1000 vs UU at 5000.
    nn_1000 = []
    uu_5000 = []
    nn_5000 = []
    uu_1000 = []
    for r in rows:
        if r["ablation"] == "NN" and r["shots"] == 1000:
            nn_1000.append(r["abs_error"])
        elif r["ablation"] == "UU" and r["shots"] == 5000:
            uu_5000.append(r["abs_error"])
        elif r["ablation"] == "NN" and r["shots"] == 5000:
            nn_5000.append(r["abs_error"])
        elif r["ablation"] == "UU" and r["shots"] == 1000:
            uu_1000.append(r["abs_error"])
    if not (nn_1000 and uu_5000):
        print("  (insufficient data — campaign may not include both shot counts)")
        return None
    def summary(label, vals):
        return f"{label} mean={statistics.mean(vals):.5f} median={statistics.median(vals):.5f} n={len(vals)}"
    print(f"  {summary('UU @ 1000', uu_1000)}")
    print(f"  {summary('NN @ 1000', nn_1000)}")
    print(f"  {summary('UU @ 5000', uu_5000)}")
    print(f"  {summary('NN @ 5000', nn_5000)}")
    # Is NN@1000 statistically not-worse than UU@5000?
    res = sstats.mannwhitneyu(nn_1000, uu_5000, alternative="greater")
    print(f"  Test: NN@1000 not worse than UU@5000 (Mann-Whitney one-sided p, "
          f"H1 NN@1000 < UU@5000 in error): p = {1-float(res.pvalue):.4f}")
    return {"nn_1000": nn_1000, "uu_5000": uu_5000, "nn_5000": nn_5000, "uu_1000": uu_1000}


def rq5_overhead(rows):
    print("\n" + "=" * 80)
    print("RQ5: What is the classical overhead of fidelity estimation?")
    print("=" * 80)
    by_abl_time = defaultdict(list)
    for r in rows:
        by_abl_time[r["ablation"]].append(r["time"])
    if not by_abl_time:
        return None
    print(f"  {'ablation':<8} {'mean_time':>12} {'median':>12} {'n':>5}")
    means = {}
    for a in ABLATIONS:
        vals = by_abl_time.get(a, [])
        if not vals: continue
        m = statistics.mean(vals)
        means[a] = m
        print(f"  {a:<8} {m:>12.3f} {statistics.median(vals):>12.3f} {len(vals):>5}")
    if "UU" in means and "NN" in means:
        overhead = means["NN"] - means["UU"]
        pct = overhead / means["UU"] * 100 if means["UU"] else 0
        print(f"\n  Overhead (NN − UU): {overhead:+.3f} s   ({pct:+.1f}% of UU)")
    return means


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="full",
                        help="phase3 mode label (default 'full' — reads results_full.json)")
    args = parser.parse_args()

    results_file = OUT_DIR / f"results_{args.mode}.json"
    if not results_file.exists():
        sys.exit(f"No results file at {results_file}. Has the campaign finished?")
    rows = load_rows(results_file)
    idx  = group_for_pairing(rows)

    out = {}
    out["rq1"] = rq1_main(idx, rows)
    out["rq2"] = rq2_ablation(idx, rows)
    out["rq3"] = rq3_heterogeneity(idx, rows)
    out["rq4"] = rq4_shot_efficiency(idx, rows)
    out["rq5"] = rq5_overhead(rows)

    # Persist
    with open(OUT_DIR / f"analysis_{args.mode}.json", "w") as f:
        # cliff's d arrays aren't json-serializable; the per-row dicts already are.
        json.dump(out, f, indent=2, default=str)
    print(f"\nWrote stats report to {OUT_DIR / f'analysis_{args.mode}.json'}")


if __name__ == "__main__":
    main()
