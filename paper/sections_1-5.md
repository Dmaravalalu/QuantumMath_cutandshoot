# Noise-Aware Shot Allocation for the Cut&Shoot Pipeline

*Draft sections 1–5 — to be expanded with Phase-3 results once the campaign lands.*

---

## 1. Introduction

Hybrid quantum-classical algorithms such as the Quantum Approximate Optimisation Algorithm (QAOA) [Farhi2014] increasingly run on distributed pools of heterogeneous Noisy Intermediate-Scale Quantum (NISQ) devices, where the per-device noise characteristics differ by factors of two or more even within a single vendor's lineup [Tannu2019]. The Cut&Shoot pipeline of Bisicchia et al. [Bisicchia2026] combines two complementary techniques to make this regime tractable: *circuit cutting* [Peng2020, Mitarai2021], which splits a logical circuit into fragments small enough to fit on individual QPUs, and *shotwise distribution*, which assigns each fragment's shot budget across multiple QPUs and merges the results post-hoc.

The original Cut&Shoot pipeline uses a **uniform** policy for both shotwise split (each QPU gets the same number of shots) and merge (each QPU's measured distribution contributes the same weight). Section V-A of [Bisicchia2026] explicitly flags this as future work, observing that uniform distribution treats devices with vastly different noise levels identically. A concurrent paper by the same group [Bisicchia2024] explores reliability-proportional shot allocation *outside* the cutting loop — for un-cut single circuits — and explicitly defers the integration with circuit cutting to future work ("we are exploring combining circuit cutting with shot-wise distribution"). Our work fills exactly that gap.

Our reproduction of the Cut&Shoot baseline at the smaller circuit sizes the paper considers reveals a concrete failure mode of this assumption. At 5 qubits, 1000 shots, and a three-backend pool, the full pipeline (`cc_sw`, mean absolute error vs. an ideal-simulator oracle = 0.0164 ± 0.0121) *under-performs* cut-only execution (`cc`, 0.0118 ± 0.0093). Cutting the circuit produces small fragments with high fidelity on the cleanest QPU; the uniform merge step then averages these clean results back together with much noisier results from other QPUs, **destroying part of the benefit cutting provided in the first place**. This is the gap our work targets.

We propose **noise-aware shotwise split and merge policies** that weight each QPU's contribution by an estimated per-fragment fidelity. The fidelity estimate is computed from each backend's gate-error, readout-error, and coherence properties as exposed by the Qiskit fake-backend interface, requires no calibration data beyond what production schedulers already query, and adds a negligible classical overhead.

Our contributions are:

1. **A multiplicative per-fragment fidelity estimator** (Sec. 3) that transpiles each fragment to each candidate backend's native gate set and accumulates per-gate and per-readout error products.
2. **Three noise-aware shotwise split variants** (linear, exponential, threshold) and a **fidelity-weighted merge** that slot into Cut&Shoot's pluggable policy interface (Sec. 4).
3. **An empirical evaluation** over five backend pools chosen by noise-variance and four ablation configurations: 1197 paired measurements spanning 5- and 10-qubit QAOA circuits at two shot budgets (1000 and 5000) with three repetitions per cell. The 14-qubit cells the original Cut&Shoot evaluation includes were dropped after a wall-time budget overrun; this is reflected in our limitations. **Headline finding: the noise-aware advantage is sharply pool-dependent. On the four-backend heterogeneous pool (brisbane + osaka + kyiv + cusco) noise-aware reduces mean cc_sw error by approximately 38 % at 5 qubits and 39 % at 10 qubits (raw paired-Wilcoxon $p$ between 0.04 and 0.10), the only pool where the improvement persists across both circuit sizes. On the paper's eight-backend pool the picture reverses with size — a 33 % reduction at 5 qubits collapses to a 58 % *increase* at 10 qubits — which we trace to the policy's behaviour around the catastrophically miscalibrated `kyoto` backend at different fragment sizes. The pooled effect across sizes is a small directional improvement (Δ = −9 %, paired Wilcoxon $p_{\text{adj}} = 0.60$) that does not reach statistical significance after Holm-Bonferroni correction.** This is a more nuanced finding than a uniform "noise-aware always helps" claim and, we argue, more useful to practitioners: the method is a *conditional* improvement whose precondition is a specific class of QPU-pool composition.

The remainder of this paper proceeds as follows. Section 2 reviews Cut&Shoot and the noise-model abstractions we depend on. Section 3 derives the fidelity estimator and the three policy variants. Section 4 documents the implementation as a drop-in extension to the Cut&Shoot codebase. Section 5 lays out the experimental setup. Section 6 answers our five research questions. Sections 7–9 discuss the result envelope, threats to validity, and related work; Section 10 concludes.

---

## 2. Background

### 2.1 The Cut&Shoot pipeline

Cut&Shoot [Bisicchia2026] composes four stages, with custom Python modules pluggable at each interface:

- **Cut.** A circuit-cutting tool partitions the original circuit into fragments. The reference implementation uses PennyLane's clustered-chain-graph cutter [Lowe2023]; the API allows substitution.
- **Allocate.** Given the total shot budget *S* and a list of fragment variations, an allocation policy decides how many shots each fragment gets. The paper evaluates uniform, qubit-driven (proportional or exponential), and 2q-gate-driven (proportional or exponential) policies and finds 2q-gate-driven exponential to offer the best error–time tradeoff.
- **Split.** Given a fragment's shot allocation and a list of available QPUs, a split policy decides how many shots each QPU runs. **The original implementation distributes shots uniformly across all QPUs.**
- **Merge.** Once each QPU returns its measurement counts, a merge policy combines them into a single probability distribution per fragment. **The original implementation weights every QPU's distribution equally.**
- **Sew.** The cutter's inverse step combines per-fragment probability distributions into an estimate of the full circuit's expected value.

Our work targets the Split and Merge stages, leaving Cut/Allocate/Sew untouched.

### 2.2 Qiskit fake-backend noise models

The Qiskit `fake_provider` ships static snapshots of calibration data for IBM superconducting devices, exposing per-(physical-qubit, gate) error rates, per-qubit readout errors, and coherence times *T₁* and *T₂*. The `Aer` simulator can faithfully reproduce these noise channels at full per-shot fidelity, which is the foundation of all our results.

For each backend used in this work we enumerate:

- **Gate errors** for the backend's native gate set. The 127-qubit Eagle devices use {`ECR`, `SX`, `X`, `RZ`, `measure`} as their native operations; `ECR` is the only two-qubit gate, and `RZ` is virtual (zero error).
- **Readout errors** per qubit, drawn from the `measure` instruction's `error` field.
- **Coherence parameters** *T₁* and *T₂* per qubit. (We do not use these in the fidelity estimator's current form; they are reported for completeness and may inform future work, e.g. a depth-aware estimator.)

### 2.3 Why per-fragment matters

A consistent finding across our preliminary analysis is that **a static "best backend" ranking does not exist**. On our 8-backend set, three different devices win on three different error axes:

- *brisbane* has the lowest mean ECR error (0.91 %).
- *kyiv* has the lowest mean readout error (1.72 %).
- *sherbrooke* has the highest mean *T₁* (314 µs).

Consequently, the best backend for a fragment depends on what that fragment does: a 2-qubit-gate-heavy fragment prefers brisbane, a readout-heavy fragment prefers kyiv. Section 3 formalises this intuition.

---

## 3. Approach

### 3.1 Per-fragment fidelity estimator

Given a fragment circuit *F* and a backend *B*, we estimate the success probability of executing *F* on *B* using a multiplicative form widely used in fidelity-aware scheduling literature [Murali2019, Tannu2019]:

$$\hat F(F, B) \;=\; \prod_{g \in \text{gates}(F^{T})} (1 - e_g) \;\cdot\; \prod_{q \in \text{measured}(F^{T})} (1 - r_q)$$

where *F<sup>T</sup>* is *F* transpiled to *B*'s native gate set and topology, *e_g* is *B*'s calibrated error rate for gate *g* on its specific physical qubit(s), and *r_q* is the readout error on physical qubit *q*. We use Qiskit's `transpile` with `optimization_level=1` and a fixed seed for reproducibility; identical fragments produce identical fidelity estimates across runs.

Two implementation notes:

- **Numerical stability.** We accumulate $\log(1 - e_g)$ and exponentiate at the end. A floor of $1 - e_g \geq 10^{-12}$ protects against `error = 1` entries (we discovered one fake backend, *kyoto*, whose ECR is calibrated as "fully broken" — error ≥ 0.99 on all 144 qubit pairs — and our estimator correctly assigns it a fidelity of effectively 0).
- **Sanity-check variant.** We also implement an additive *Error-Per-Cycle*-style estimator $\tilde F = \max(0, 1 - \sum_g e_g - \sum_q r_q)$ for cross-checking. Across our 15-circuit × 8-backend grid the two variants agree on *best backend* for **15/15** circuits (Spearman ρ: median 1.0, mean 0.95). The multiplicative form retains better resolution at low fidelity (the EPC form saturates to 0 at high cumulative error), so it is our operational choice.

### 3.2 Noise-aware split policies

Given a fragment *F* and a pool of QPUs $\mathcal B$, our split policies compute fidelities $\hat F_k = \hat F(F, B_k)$ for each $B_k \in \mathcal B$ and allocate the fragment's shot budget *s* via one of three rules:

**Linear.** $\quad s_k \;=\; \left\lfloor \dfrac{\hat F_k}{\sum_j \hat F_j} \cdot s \right\rfloor$

**Exponential.** $\quad s_k \;\propto\; \exp(\beta \cdot \hat F_k)$, normalised over the pool. We sweep $\beta \in \{1, 3, 5, 10, 20\}$ in a calibration phase (Sec. 5.4) and freeze $\beta = 10$ for the main campaign.

**Threshold.** $\quad s_k \;=\; 0$ if $\hat F_k < \tau$, otherwise linear among the surviving backends. Default $\tau = 0.30$. We disclose a known degeneracy: if every backend's fidelity falls below $\tau$, the policy falls back to linear; if only one backend survives, the policy reduces to single-QPU dispatch, which defeats the parallelism Cut&Shoot is built for. We measure and report wall-clock alongside error so this tradeoff is visible.

A small rounding adjustment ensures $\sum_k s_k = s$ exactly; remainders are absorbed by the original backend ordering.

### 3.3 Fidelity-weighted merge

The merge step receives per-(fragment, backend) measurement counts. Our merge weights each backend's contribution by its fidelity for *that specific fragment*:

$$P(\text{state} \mid F) \;=\; \frac{1}{Z} \sum_k \hat F_k \cdot \text{counts}_k(\text{state})$$

with $Z$ the per-state normalising constant. To avoid recomputing fidelities at merge time, our split implementation caches $\hat F_k$ per fragment-hash and the merge implementation reads from the same cache.

### 3.4 Why this should help — and when it should not

Our merge formula has a clean intuition. When uniform merge averages a *clean* fragment result from a low-noise backend with a *noisy* fragment result from a high-noise backend, the clean signal is diluted. Fidelity weighting preserves the cleaner signal proportionally. This effect should be largest precisely when (i) fragments are small enough to have high single-backend fidelity, (ii) the QPU pool contains both clean and noisy devices, and (iii) the un-cut circuit was too noisy for a single device to be a clear winner. Our experiments are designed to test exactly these conditions.

Conversely, the policy should *not* help when (a) the pool is homogeneous (all $\hat F_k$ similar — weights revert to uniform), or (b) fragments are large enough that even the cleanest backend is noisy. RQ3 and the per-size breakdown in Section 6 quantify both limits.

---

## 4. Implementation

Our extension to Cut&Shoot is intentionally minimal: two new policy-module files and a one-line change to the dispatch loop. The patch lives in a vendored copy of the Cut&Shoot source inside the experiments harness so reproducibility against the original paper's pinned environment (Qiskit 1.0.2, qiskit-aer 0.14.2, kahypar 1.3.5) is preserved.

### 4.1 Dispatch-loop patch

The original `create_dispatch` function (`utils.py:96–101`) iterates over `(fragment, shots)` pairs and calls the split function with `(backends, shots)`. The fragment object is in scope but not passed. We extend the call to `split_fun(backends, shots, fragment)`, allowing per-fragment policies to access the fragment's QASM. The change is wrapped in `try / except TypeError` so existing two-argument split policies continue to work unchanged; backwards compatibility is preserved.

### 4.2 New policy modules

We add four files under `cutshot/policies/`:

- `noise_aware_policies.py` — three split functions (`split_linear`, `split_exp`, `split_threshold`) and one merge (`merge`). Module-level aliases `split = split_exp` and `merge = merge` make this the default operational module.
- `na_split_uniform_merge.py` — wires `split_exp` to the original `sw_fair_policies.merge`. Used for the ablation that isolates the split effect.
- `uniform_split_na_merge.py` — wires `sw_fair_policies.split` to the noise-aware merge. Importantly, the split wrapper still computes per-fragment fidelities so the merge cache is populated even though the dispatch itself is uniform.

The `β` and `τ` defaults are read at module import time from the environment variables `CUTSHOT_BETA` and `CUTSHOT_TAU`, falling back to 10.0 and 0.30. This lets the calibration sweep vary parameters without editing source.

### 4.3 Fidelity-estimator dependency

The fidelity estimator (`fidelity.py`) is a single Python module (~130 SLOC) imported by the policy modules. It depends only on `qiskit` and `qiskit-ibm-runtime` (both already required by Cut&Shoot). Backend instances are LRU-cached so the ~150 ms one-time noise-model construction amortises across many calls; per-fragment transpile + walk takes 5–30 ms in our measurements.

---

## 5. Experimental setup

We follow the original Cut&Shoot paper's evaluation methodology where applicable, deviating only to introduce the new dimensions our contribution requires.

### 5.1 Circuits

We use the original paper's 15-circuit QAOA max-cut set: five circuits each at **5, 10, and 14 qubits**, generated from clustered-chain graphs [Lowe2023] with parameters $(n, r, k)$ controlling cluster size, cluster count, and inter-cluster separator size. Each (size) entry uses five distinct seeds. The exact circuit configurations are shipped in `Experiments-cut-and-shoot/src/circuits/conf.json` and reproduced in our reproduction artefact.

### 5.2 Backends

We use the same eight Qiskit fake backends as the paper: *brisbane, kyoto, osaka, sherbrooke, cusco, kawasaki, kyiv, quebec* — all 127-qubit Eagle devices. As reported above, *kyoto*'s calibration snapshot has every ECR pair at error ≥ 0.99, which is a degenerate edge case rather than a representative noise profile; we keep it in the all-eight "paper pool" for direct comparability but note its behaviour separately.

The Aer simulator runs each backend with its full `NoiseModel.from_backend(...)` representation. We do not modify or amplify the noise models.

### 5.3 QPU pools

To answer RQ3 (does the noise-aware benefit grow with QPU-pool noise heterogeneity?), we replace the original paper's random-subset sampling with five **explicitly chosen pools**, all defined in `phase3_pools.py`:

| pool          | size | members                                              | mean ECR-error range |
|---------------|------|------------------------------------------------------|----------------------|
| `pool_homog_2`  | 2    | osaka, sherbrooke                                    | 0.0105 – 0.0108      |
| `pool_homog_4`  | 4    | osaka, sherbrooke, kawasaki, quebec                  | 0.0105 – 0.0133      |
| `pool_hetero_2` | 2    | brisbane, cusco                                      | 0.0091 – 0.0324      |
| `pool_hetero_4` | 4    | brisbane, osaka, kyiv, cusco                         | 0.0091 – 0.0324      |
| `pool_paper`    | 8    | all eight (matches the paper's setup)                | 0.0091 – broken      |

A deterministic backend-distribution module (`backends_explicit.py`) replaces the original `backends_linear`'s random sampling so that paired comparisons across ablations land on identical configurations.

### 5.4 Ablations

We evaluate four split×merge configurations to disentangle the contribution of each intervention point (RQ2):

| short | split policy | merge policy | identifies |
|-------|--------------|--------------|------------|
| UU    | uniform (`sw_fair_policies.split`)         | uniform (`sw_fair_policies.merge`)   | original Cut&Shoot baseline |
| NU    | noise-aware (`split_exp`, β=10)            | uniform                              | split-only effect           |
| UN    | uniform                                    | noise-aware (fidelity-weighted)      | merge-only effect           |
| NN    | noise-aware (`split_exp`, β=10)            | noise-aware                          | full proposal               |

Note that UN's split wrapper still computes fidelities to populate the merge-time cache (Sec. 4.2) — the dispatch is uniform but the policy is otherwise instrumented identically to NN.

### 5.5 Shot budgets and reps

We test two initial shot budgets: **1000** (the paper's mid-tier) and **5000** (its second-highest). Each (circuit, shots, ablation, pool) cell is run with **three independent repetitions** to allow per-cell variance estimation. Within a rep, the fragment-level shot allocation uses the paper's `2qgates_exp_pareto` policy [Bisicchia2026 Eq. 5], which they found to offer the best error–time tradeoff and which is orthogonal to our split/merge intervention.

### 5.6 Calibration of β

The exponential split's β parameter is selected by a pre-campaign sweep over $\{1, 3, 5, 10, 20\}$ on the heterogeneous 2-backend pool, three repetitions per cell. β=10 minimised mean cc_sw error across all three circuit sizes (5q: −60% vs uniform, 10q: −76%, 14q: −25% at noise floor). β=10 is then frozen for all main-campaign cells. The full sweep results (raw and plots) are in `sweep_data/`.

### 5.7 Statistical methodology

All headline comparisons are **paired** on $(\text{size, shots, pool, rep, circuit})$ across ablations: every UU measurement has a matched NN measurement with identical confounders. We report:

- **Means and 95 % t-CIs** per cell ($n=3$ reps × up to 5 circuits = 15 measurements per cell).
- **Paired Wilcoxon signed-rank** for headline tests, with **Holm-Bonferroni correction** within each test family (per-RQ).
- **Cliff's delta** as an effect-size measure alongside p-values, classified as negligible (<0.147), small (<0.33), medium (<0.474), or large.

### 5.8 Hardware and reproducibility

All experiments run on a single Apple Silicon laptop (Python 3.11.15, Qiskit 1.0.2, qiskit-aer 0.14.2). No real QPU access is used. The full pipeline source plus pinned dependency lock — including two transitive pins (`autoray<0.7`, `setuptools<81`) the upstream `requirements.txt` omits — is in our artefact. The expected total compute is ~150 minutes for the full campaign.
