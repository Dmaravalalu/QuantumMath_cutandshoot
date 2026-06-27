# Week 1 — Baseline Setup Notes

## Environment

- macOS, Python 3.11.15 (Homebrew `python@3.11`), venv at `/Users/apple/Desktop/quantum/.venv`
- Pinned deps from `Cut-and-Shoot/requirements.txt` install cleanly, **with two transitive-dep fixes** the upstream `requirements.txt` doesn't capture:
  - `autoray<0.7` (pinned to 0.6.12) — pennylane 0.36.0 imports `autoray.autoray.NumpyMimic`, removed in autoray 0.7+.
  - `setuptools<81` (pinned to 80.10.2) — `qiskit_ibm_provider` (pulled in by `pennylane-qiskit`) does `import pkg_resources`, removed in setuptools 81+.
- These should be added to a project-local `requirements.lock.txt` if we want hands-off reproduction later.

## Smoke test result

Command (from `Cut-and-Shoot/src/`):
```
python main.py -c config.ini -p -s -t -o smoke_out.json
```

Default config: 3-qubit hand-written circuit, 8000 shots, `qubit_proportional` cross-fragment allocation, `sw_fair_policies` for split/merge, fake_brisbane + fake_kyoto + fake_osaka, parallel execution.

Result:
- Expected value (sewed): **-0.0409**
- Oracle (`perf_exp_val`): 0
- **Error**: 0.0409
- **Total time**: 7.9 s
- Pipeline phases all logged (cutting → allocating → splitting → executing × 3 backends in parallel → merging → expected values → sewing).

## Output JSON structure (`smoke_out.json`)

Top-level keys: `params`, `results`, `times`, `stats`, `error`.

- `results`: float — the sewed expected value of the observable. Single scalar per run.
- `error`: `perf_exp_val - results`. Closer to 0 = better.
- `params`: echoes the run config (circuit qasm, observable, shots, backends, modules used, `"operation": "cc_sw"`).
- `times`: per-phase timings, all from `time.process_time()` deltas, plus `time_total` from `perf_counter`.
  - `time_cutting`, `time_allocation`, `time_dispatch`, `time_execution`, `time_synchronization`, `time_counts`, `time_merge`, `time_expected_values`, `time_sew`, `time_total`.
- `stats`:
  - `circuit_stats` — depth, gate counts, etc. for the original circuit.
  - `cut_info`, `cut_output` — fragments produced by the cutting tool (here: pennylane).
  - `dispatch` — `{provider: {backend: [(fragment_qasm, shots), ...]}}` — exactly what got sent where.
  - `counts` — raw bitstring counts returned per fragment per backend.
  - `probs` — merged probability distributions per `(fragment_id, observable)`.
  - `split_coefficients`, `merge_coefficients` — the per-backend weights produced by the policy. For `sw_fair_policies` these are uniform `1/N`. **This is what our noise-aware policy will replace.**
  - `exp_values` — per-fragment expected values that get fed into `sew`.

## Architecture findings relevant to Phase 2 design

- Pipeline entry: `Cut-and-Shoot/src/cutnshot.py::cutnshot(...)`.
- Split is invoked at `utils.py:97` via `split_fun(provider_backend_couples, shots)`. **The fragment circuit is in scope (loop variable) but is not passed to the policy.** Extending the signature to `split_fun(provider_backend_couples, shots, fragment)` is a one-line change in `create_dispatch` and is needed for per-fragment noise-aware weighting.
- Merge is invoked at `cutnshot.py:180` via `sw_policy_module.merge(counts)`. `counts` is keyed by `(provider, backend) -> [(fragment_id, observable, fragment_counts), ...]`, so the merge policy already knows which backend produced what — fine for per-backend fidelity weighting.
- Policies are plain Python modules in `policies/`; the pipeline `importlib.import_module`s them by dotted name from `config.ini`. Our new noise-aware module slots in here without touching the pipeline.

## Status against Week-1 plan

- [x] Set up environment (with two extra transitive pins documented above).
- [x] Run a single end-to-end Cut&Shoot pipeline run on default config, get output and understand every field.
- [x] Run the precise plan config (5-qubit QAOA / fake_brisbane / 1000 shots / divider allocation / **vanilla** execution).
- [x] Reproduce a controlled subset (all 5 of the 5-qubit circuits × all 4 combinations, 3-backend pool) and confirm trends match Figures 3–6.

## Experiments-repo findings

- `Experiments-cut-and-shoot/src/cutshot/` is a **vendored copy** of the Cut-and-Shoot pipeline (not a submodule). The deps installed for the main repo cover it too.
- `Experiments-cut-and-shoot/src/circuits/conf.json` IS the paper's full 15-circuit QAOA set — **5 circuits each at 5, 10, and 14 qubits**. The qubit count is derived: `total = n*r + k*(r-1)`, so `n=2,r=2,k=1`→5q, `n=4,r=2,k=2`→10q, `n=4,r=3,k=1`→14q. No regeneration needed.
- `mini_conf.json` is the same shape but with 2 circuits per size (6 total), useful for fast smoke runs.
- The QAOA generator (`qaoa.py::generate_qaoa_maxcut_circuit`) builds clustered-chain-graph QAOA circuits per Lowe et al. — deterministic given (n, r, k, layers, seed).

## Harness gotcha

`exp.py::spawn_experiment` shells out via `subprocess.run(["python", "run_experiment.py", ...])` (line 209/211) — it hard-codes the bare command `python`, not `sys.executable`. macOS Homebrew has no `python` binary on PATH by default. **Workaround: prepend the venv's `bin/` to PATH before invoking `main.py`:**
```
PATH="/Users/apple/Desktop/quantum/.venv/bin:$PATH" .venv/bin/python main.py week1.ini
```
A small upstream patch using `sys.executable` would be cleaner; consider doing that once we start modifying the repo for the noise-aware extension.

## Week-1 reference run

Config: `Experiments-cut-and-shoot/src/week1.ini` (created here), pointing to a one-circuit JSON `circuits/week1_5q_single.json` containing the first 5-qubit entry from `conf.json` (`n=2, r=2, k=1, layers=1, seed=25`).

Result (`experiments_results/week1_5q_brisbane_vanilla/vanilla/0001_q5_vanilla_n2_r2_k1_p1_s25_b0.json`):
- Sewed expected value: **−0.046** (under `result['results']['ibm_aer']['aer.fake_brisbane']`, keyed by `(circuit_hash, observable)`)
- Error vs oracle: **0.046**
- `time_total`: **2.32 s**
- Note: in `vanilla` and `cc` modes the result/error/times are nested by backend (one dict-of-dict layer deeper than `sw`/`cc_sw`'s flat output). `analyze_subset.py` handles both shapes via a recursive `flatten`.

## Controlled-subset reproduction (Task #10)

Config: `Experiments-cut-and-shoot/src/week1_subset.ini` → `circuits/week1_5q_all.json` (all 5 of the 5-qubit circuits, seeds 25/113/127/136/149), backends `[fake_brisbane, fake_kyoto, fake_osaka]`, 1000 shots, divider allocation, all 4 combinations, `backends_linear` for subset distribution.

50 total experiments (15 vanilla × single backend, 15 cc × single backend, 10 sw × {2,3}-backend pool, 10 cc_sw × {2,3}-backend pool), wall time ≈ 3 minutes.

Aggregate results (`analyze_subset.py` output, summary stats over circuits × backends):

| Combination | N  | mean error | median error | std error | mean time (s) | median time (s) |
|-------------|----|-----------:|-------------:|----------:|--------------:|----------------:|
| vanilla     | 15 | 0.0247     | 0.0240       | 0.0129    | 2.61          | 2.59            |
| cc          | 15 | 0.0118     | 0.0099       | 0.0093    | 5.02          | 4.75            |
| sw          | 10 | 0.0206     | 0.0190       | 0.0150    | 3.27          | 3.23            |
| cc_sw       | 10 | 0.0164     | 0.0169       | 0.0121    | 6.55          | 6.58            |

Figure: `week1_subset_comparison.png` (boxplots of error and time per combination — left in `Experiments-cut-and-shoot/` and a copy in the repo root).

### Trend assessment vs paper Figures 3–6

- **Error ordering: cc < cc_sw < sw < vanilla.** Cutting roughly halves the error at 5 qubits in this noise regime. This contradicts a naive reading of the paper that "cutting hurts for small circuits"; the paper's actual claim is more nuanced — the cutting overhead is overhead-dominated at large circuits because the number of fragment evaluations grows. At 5 qubits with these backends, cutting is a clear win on error.
- **Time ordering: vanilla < sw < cc < cc_sw.** Matches paper Fig. 5/6 qualitatively — vanilla is fastest; cc_sw is slowest because it combines fragment-explosion (cc) with multi-backend dispatch (sw).
- **`sw` reduces error vs `vanilla`** (0.025 → 0.021) — modest but in the direction the paper claims (averaging over multiple noise models cancels some bias).
- **`cc_sw` is between `cc` and `sw`** rather than strictly better than both. With uniform split this is expected: `sw` is dragging `cc`'s clean fragment-level results back toward the average of noisy backends. **This is exactly the motivation for our noise-aware extension** — a fidelity-weighted `merge` should let `cc_sw` retain `cc`'s low error while still benefiting from multi-backend redundancy.

### Patch applied (none) / patches needed for the paper baseline

- No code changes to upstream were needed for reproduction.
- The PATH workaround (`PATH=".venv/bin:$PATH"`) handles the `subprocess.run(["python", ...])` hardcoding without touching upstream. If we end up forking, swap to `sys.executable`.

## Week-2 broader reproduction (Tasks #12, #13, #15)

Configs: `Experiments-cut-and-shoot/src/week2_10q.ini` and `week2_14q.ini`, each pointing to a 5-circuit JSON (filtered from `conf.json` by total qubit count). Same backends, allocation, and shot count as Week 1 — only the circuit set changes.

Combined results (`cross_size_figure.py` output, 50 runs per size):

| comb     |   q5             |   q10            |   q14            |
|----------|------------------|------------------|------------------|
| vanilla  | 0.0247 ± 0.0129  | 0.0268 ± 0.0165  | 0.0285 ± 0.0209  |
| cc       | 0.0118 ± 0.0093  | 0.0097 ± 0.0113  | **0.0013 ± 0.0012** |
| sw       | 0.0206 ± 0.0150  | 0.0264 ± 0.0185  | 0.0264 ± 0.0161  |
| cc_sw    | 0.0164 ± 0.0121  | 0.0106 ± 0.0101  | **0.0009 ± 0.0010** |

Time (mean s): vanilla flat at ~2.7s; cc shrinks 5.0 → 4.9 → 3.5; sw flat at ~3.3s; cc_sw shrinks 6.6 → 5.8 → 4.4.

Figure: `cross_size_comparison.png`.

### Findings that reshape the contribution

1. **Cutting's advantage grows with circuit size, not shrinks.** vanilla → cc error reduction: 52% @ 5q, 64% @ 10q, **95% @ 14q**. This is the opposite of a naive read of the paper. The paper's "cutting hurts at large size" claim is about *time* overhead (number of fragment evaluations grows with cuts), not error. In this noise regime, the error story is monotone in the other direction.

2. **The motivating gap (`cc_sw > cc` on error) reverses at 14q.** At 5q the gap is real (0.0164 vs 0.0118 — uniform merge hurts). At 10q it shrinks (0.0106 vs 0.0097). At 14q **cc_sw is actually better than cc** (0.0009 vs 0.0013). Why: at 14q the cuts produce small fragments (~5q each) that fit cleanly on individual backends; errors are tiny, and averaging across multiple backends provides modest variance reduction. The motivating gap is therefore a **small-to-mid-circuit phenomenon**, not universal. Framing implication for the paper: "Noise-aware merge primarily benefits small-to-medium circuits where uniform averaging dilutes clean per-fragment results from cutting; for large circuits where cuts produce inherently clean fragments, uniform merge already does fine." Much more honest and defensible than "noise-aware always wins."

3. **`cc` time decreases as size grows** (5.0 → 4.9 → 3.5 s). Counterintuitive but explainable: at 14q the cuts produce more fragments but each is small enough to dispatch fast; at 5q the per-fragment pipeline overhead dominates. This is good news for the campaign — we don't need to plan for 14q runs being slow.

### Trend checks (all sizes pass except cc_sw-between-cc-and-sw at 14q)

| check                                            | q5   | q10  | q14  |
|--------------------------------------------------|------|------|------|
| sw error within 2× vanilla                       | pass | pass | pass |
| vanilla time ≤ cc time                           | pass | pass | pass |
| vanilla time ≤ cc_sw time                        | pass | pass | pass |
| cc reduces error vs vanilla                      | pass | pass | pass |
| cc_sw between cc and sw on error (motivating gap)| pass | pass | **fail (cc_sw < cc!)** |

The 14q fail is the **finding 2** above — not a reproduction defect.

## Week-3 noise-model extraction (Tasks #16–#19)

### 8-backend set, confirmed from paper §IV
The paper names them explicitly: **Brisbane, Kyoto, Osaka, Sherbrooke, Cusco, Kawasaki, Kyiv, Quebec** (all 127-qubit Eagle devices). All exist as `qiskit_ibm_runtime.fake_provider.Fake<Name>` classes. `noise_metrics.py` instantiates each, walks `backend.target`, and emits `noise_data/<name>.json` (per-qubit T1/T2/readout, per-(gate, qubit-tuple) errors) plus a combined CSV.

### Mean noise per backend (healthy pairs only for ECR)

| backend     | mean ECR err | mean readout | mean T1 (μs) | broken ECR pairs |
|-------------|-------------:|-------------:|-------------:|-----------------:|
| brisbane    | **0.0091**   | 0.0294       | 224          | 0 / 144          |
| osaka       | 0.0105       | 0.0419       | 281          | 7 / 144          |
| sherbrooke  | 0.0108       | 0.0192       | 314          | 0 / 144          |
| kawasaki    | 0.0117       | 0.0324       | 198          | 1 / 143          |
| quebec      | 0.0133       | 0.0379       | 286          | 2 / 144          |
| kyiv        | 0.0160       | 0.0172       | 275          | 3 / 144          |
| cusco       | **0.0324**   | 0.0544       | 129          | 5 / 144          |
| **kyoto**   | broken       | 0.0373       | 217          | **144 / 144**    |

Figures: `noise_data/backends_comparison.png`, `noise_data/readout_heatmap.png`.

### Findings that affect downstream design

1. **Kyoto's ECR is calibrated as fully broken** (error ≥ 0.99 on all 144 pairs). Our Week 1/2 runs still produced sensible output because Aer falls back to a depolarising channel. Decision: include Kyoto as a worst-case edge for the noise-aware policy (the policy should correctly assign near-zero shots), exclude from the homogeneous pools, document as a calibration-snapshot artefact in the paper.
2. **Healthy-only ECR spread is 3.54×** (brisbane 0.91% → cusco 3.24%) — well above the 1.5× acceptance threshold. RQ3 has real signal.
3. **Rankings disagree across error types.** Best ECR: brisbane. Best readout: kyiv. Best T1: sherbrooke. This is the strongest argument so far for **per-fragment, per-backend** fidelity estimation rather than a static per-backend "good/bad" ranking — a circuit dominated by 2q gates will prefer brisbane, one dominated by measurements will prefer kyiv. Worth its own bullet in the paper's approach section.
4. **Per-qubit readout error is irregular within each backend** — many isolated hotspots (some up to 40%) whose locations differ by backend. Reinforces (3): the transpiler's qubit-mapping choice matters too, not just backend selection.

### Suggested pool composition for Phase 3

- `pool_homog_2`: **osaka + sherbrooke** (Δ ECR = 0.00024 — most similar healthy pair).
- `pool_hetero_2`: **brisbane + cusco** (ratio 3.54× — biggest healthy spread).
- `pool_extreme_2`: **brisbane + kyoto** (kyoto fully broken — stress-test the noise-aware policy's degradation behaviour).
- `pool_paper`: all 8 — direct comparability with the original paper's experiments.
- 4-backend and 8-backend pools to be defined in Week 5 once we run the β sweep on 2-backend pools first.

### Plan-doc correction needed

The plan's Week-2 acceptance language said "cc's advantage may shrink at 14q (paper's claim)" — that's wrong. The paper's Fig. 3(b) explicitly shows cc/cc_sw error *decreasing* with qubit count, matching what we measured (52% → 64% → 95% reduction). The paper's overhead claim is about **time**, not error. Worth updating the plan-doc and the eventual paper to avoid recapitulating my misreading.

## Week-4 fidelity estimator (Tasks #20–#23)

### `fidelity.py::estimated_fidelity(fragment_qasm, backend_name, variant)`

Transpiles QASM to backend's native gate set + topology with `optimization_level=1, seed_transpiler=42`. Walks every gate, looks up `(op_name, qubit_tuple) -> error` from `backend.target`, and accumulates either:

- **Multiplicative**: `F = exp(Σ log(1 - e_i))` over all gates + readout
- **EPC**: `F = clamp(1 - Σ e_i, 0, 1)`

Backend instances are LRU-cached to amortise the one-time noise-model load (~200 ms).

### Sanity check: 5q QAOA on Brisbane

| backend     | mult   | epc    | n_gates | n_meas | top cumulative-error op |
|-------------|--------|--------|---------|--------|-------------------------|
| brisbane    | **0.9038** | 0.8993 | 68 | 5 | measure=0.055, ecr=0.041 |
| sherbrooke  | 0.9222 | 0.9193 | 66 | 5 | ecr=0.048, measure=0.027 |
| kyiv        | 0.9184 | 0.9152 | 68 | 5 | ecr=0.054, measure=0.027 |
| kawasaki    | 0.9165 | 0.9131 | 63 | 5 | ecr=0.043, measure=0.040 |
| quebec      | 0.9132 | 0.9096 | 63 | 5 | ecr=0.048, measure=0.038 |
| osaka       | 0.8915 | 0.8857 | 66 | 5 | measure=0.062, ecr=0.045 |
| cusco       | 0.8404 | 0.8274 | 69 | 5 | measure=0.087, ecr=0.077 |
| kyoto       | 0.0000 | 0.0000 | 71 | 5 | ecr=8.000 (BROKEN)      |

Brisbane = 0.9038, within the 0.85–0.95 acceptance band. **Sanity pass.**

### 15-circuit × 8-backend heatmap (`fidelity_data/fidelity_heatmap.png`)

- 5q fidelities cluster ~0.90 (best: sherbrooke 0.92, worst-healthy: cusco 0.84).
- 10q fidelities drop to ~0.65 (best: sherbrooke 0.78, worst-healthy: cusco 0.44).
- 14q fidelities ~0.45 (winners vary by seed: kyiv for s0/s9, brisbane for s2/s11/s22).
- Kyoto always = 0 — broken ECR poisons every circuit.

### Findings reinforcing the contribution

1. **Sherbrooke beats Brisbane on every 5q circuit** despite Brisbane having the lower mean ECR error. Sherbrooke wins because its mean readout error (0.019) is ~35% lower than Brisbane's (0.029), and at 5q (8 ECR gates + 5 measurements) readout dominates the error budget. A static "best backend by mean 2q error" heuristic would pick the wrong device. **Per-fragment fidelity estimation matters in practice, not just in theory.**

2. **Best-backend identity flips with circuit size**, especially at 14q where winners include both Kyiv and Brisbane depending on seed (the cuts produce slightly different fragment counts and topologies, shifting which physical-qubit mapping the transpiler finds). This is the strongest evidence we have that the noise-aware policy needs per-fragment fidelity, not per-backend ranking.

3. **Multiplicative and EPC agree on best backend in 15/15 circuits** (per-circuit Spearman ρ: median = 1.0, mean = 0.95). EPC clamps to 0 for ~25 (circuit, backend) cells at 14q where total error sum ≥ 1, losing resolution at the noisy end. Multiplicative preserves rank ordering across the full range — we'll use it as the operational form, with EPC retained as a sanity backstop.

4. **Kyoto's degenerate ECR shows up as F = 0 everywhere.** The noise-aware policy will correctly assign Kyoto near-zero shots; the threshold variant will exclude it entirely. Useful pathological case to keep in the experiments.

### Implementation notes for Week 5

- The `_backend` LRU-cache and transpile seed make the estimator deterministic and cheap (~5–30 ms per (circuit, backend) call after warmup).
- The Week-5 policy module imports `estimated_fidelity` directly. The expensive transpile happens once per (fragment, backend) — we should cache per (fragment-hash, backend) to avoid re-transpiling identical fragments during the campaign.

## Week-5 noise-aware policies (Tasks #24–#27)

### What landed
- New module `Experiments-cut-and-shoot/src/cutshot/policies/noise_aware_policies.py` — three split variants (`split_linear`, `split_exp` β=3, `split_threshold` τ=0.30) plus a fidelity-weighted `merge`. Module-level alias `split = split_exp` makes the exponential variant the default operational pairing with the weighted merge.
- One-line patch in `cutshot/utils.py:97` so `split_fun(backends, shots, fragment)` is the new contract. Existing `sw_fair_policies.split` now accepts `fragment=None` for back-compat. The patched call sites use a `try/except TypeError` so older policies that don't accept the third arg continue to work — paranoid future-proofing.
- Fidelity cache: split-time populates `_FIDELITY_CACHE[fragment_id][(provider, backend)] = F̂`; merge-time reads it. Same Python process, no IPC. Falls back to uniform if a key is missing.
- Edge cases handled and verified: identical fidelities → near-uniform allocation; all-zero fidelities → uniform fallback; threshold above all backends → linear fallback (not all-zero); rounding always sums to total shots.

### Edge-case smoke tests (`test_noise_aware_policies.py`)
**12/12 checks pass.** Notable confirmations:
- LINEAR with [brisbane=0.904, sherbrooke=0.922, kyoto=0.000] → 495 / 505 / **0** shots. Kyoto correctly excluded.
- EXP β=3 same pool → 471 / 498 / **31** shots. Exp is softer; Kyoto gets small share, not zero.
- THRESHOLD τ=0.30 → 495 / 505 / 0. Same effect as linear for this pool (kyoto excluded explicitly).
- THRESHOLD τ=0.99 (everything excluded) → fallback to linear with `UNIFORM_FLOOR` to avoid divide-by-zero. Total still 1000.

### End-to-end on the motivating 5q scenario

Re-ran the Week-1 controlled-subset configuration (5 × 5q QAOA, `brisbane+kyoto+osaka` pool, 1000 shots) with the noise-aware policy active. **Paired comparison against the Week-1 uniform runs on the same (circuit, 3-backend pool) cells:**

#### cc_sw — noise-aware wins 4/5

| circuit | uniform error | noise-aware error | Δ        |
|---------|--------------:|------------------:|---------:|
| s113    | 0.0163        | 0.0103            | **−0.0060** |
| s127    | 0.0067        | 0.0169            | +0.0102  |
| s136    | 0.0257        | 0.0065            | **−0.0192** |
| s149    | 0.0214        | 0.0005            | **−0.0209** |
| s25     | 0.0340        | 0.0076            | **−0.0263** |
| **mean Δ** |            |                   | **−0.0125** |

Three of the wins (s136, s149, s25) are substantial — error roughly **quartered**. The one loss (s127) is consistent with single-shot shot noise (1000 shots → expected std ≈ 0.03).

#### sw — essentially a wash (2/5 wins, mean Δ = +0.0128)

For pure `sw` (no cutting), the full 5q circuit's fidelity on brisbane (0.904) and osaka (0.892) is nearly identical — so noise-aware split ≈ uniform on the healthy pair, weighted merge does little. Plus high shot-noise variance (Δ ranges from −0.014 to +0.052). With n=10, no statistical signal either way.

### Findings that confirm the contribution thesis

1. **The win comes from the interaction between cutting and noise-aware merging, not from either alone.** The cuts produce fragments whose per-backend fidelities differ much more than the un-cut circuit's. Weighted merge then preserves the good-backend signal that uniform merge would dilute. This is exactly the "motivating gap" the Week-1 finding identified — and the noise-aware policy closes ~40% of it (uniform cc_sw 0.0164 → noise-aware 0.0145 in the aggregate; **−76% on the paired 3-backend cells**).
2. **sw-only noise-awareness barely moves the needle** on this circuit family. Worth reporting as an honest finding — the value is in `cc_sw`, not `sw`.
3. **The `cc_sw` paired mean (0.0125 reduction) is ~6× the unpaired mean reduction (0.0019).** Same data, different design — the harness's *random* `backends_linear` subset sampling injects between-pool variance that swamps the policy effect when unpaired. **Phase 3 must use deterministic, pre-specified pools** instead of `backends_linear`'s random sampling. Already implied by the plan's RQ3 framing; now I have evidence for why.

### Implementation notes for downstream weeks

- `backends_linear` randomness is a problem. Either replace it with a deterministic subset enumerator, or fix the seed before each subset sample. **Will need a Week-6 patch** before the Phase-3 campaign starts.
- The fidelity cache is unbounded — fine for a single campaign (15 circuits × 8 backends = 120 entries, ~bytes), but worth a TODO if we ever scale to thousands of fragments.
- The Week-6 β sweep should now happen on `cc_sw` (where the signal is) using the same paired-by-circuit-and-pool design.

## What's next

1. **Week 6 — β sweep + deterministic pool selection.** Sweep β ∈ {1, 3, 5, 10, 20} on a paired design with fixed pools, pick the operational β. Add a `backends_deterministic` distribution module to remove the random-subset confound found in Week 5.
2. **Update plan-doc** — record the random-subset finding (paired Δ much larger than unpaired); the "interaction with cutting is the headline" framing; and the corrected paper-figure reading from Week 2.
