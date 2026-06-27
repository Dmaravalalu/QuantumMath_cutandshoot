"""Phase-3 QPU pool definitions, chosen by Week-3 healthy ECR error ranking.

Backend ordering by mean ECR error (Week-3 noise_metrics.py output):
  brisbane     0.0091  ← cleanest
  osaka        0.0105
  sherbrooke   0.0108
  kawasaki     0.0117
  quebec       0.0133
  kyiv         0.0160
  cusco        0.0324  ← noisiest healthy
  kyoto        BROKEN  (all ECR pairs at error ≥ 0.99)

Pool design rationale (RQ3 — does benefit grow with heterogeneity?):
  - HOMOG pools minimise mean-2q-error variance → noise-aware ≈ uniform expected
  - HETERO pools maximise variance → strongest case for noise-aware
  - PAPER pool = all 8 (includes broken kyoto) → direct comparability with the original Cut&Shoot paper
"""

# Provider is "ibm_aer" for all (Qiskit Aer simulator using fake backend noise).
def _b(*names):
    return [["ibm_aer", f"aer.fake_{n}"] for n in names]


POOLS = {
    # --- HOMOG: backends with closely-similar mean ECR error ---
    "pool_homog_2": _b("osaka", "sherbrooke"),
    "pool_homog_4": _b("osaka", "sherbrooke", "kawasaki", "quebec"),

    # --- HETERO: spread mean ECR error as wide as possible ---
    "pool_hetero_2": _b("brisbane", "cusco"),
    "pool_hetero_4": _b("brisbane", "osaka", "kyiv", "cusco"),

    # --- PAPER: the exact 8 backends from Sec. IV (includes broken kyoto) ---
    "pool_paper":   _b("brisbane", "kyoto", "osaka", "sherbrooke",
                       "cusco", "kawasaki", "kyiv", "quebec"),
}

ABLATIONS = [
    # (short_id, policy_module, description)
    ("UU", "cutshot.policies.sw_fair_policies",      "uniform split + uniform merge (baseline)"),
    ("NU", "cutshot.policies.na_split_uniform_merge", "NA split + uniform merge (RQ2: split-only)"),
    ("UN", "cutshot.policies.uniform_split_na_merge", "uniform split + NA merge (RQ2: merge-only)"),
    ("NN", "cutshot.policies.noise_aware_policies",   "NA split + NA merge (full proposal)"),
]


if __name__ == "__main__":
    print("Phase-3 pools:")
    for name, backends in POOLS.items():
        names = [b[1].replace("aer.fake_", "") for b in backends]
        print(f"  {name:<16} ({len(names)} backends): {', '.join(names)}")
    print(f"\nAblations ({len(ABLATIONS)}):")
    for short, module, desc in ABLATIONS:
        print(f"  {short}: {desc}")
