# Differentiation from Concurrent Work

This note positions our noise-aware extension of Cut&Shoot against two concurrent works
surfaced during the final literature pass: Bisicchia et al. (2024/2025) "Distributing
Quantum Computations, Shot-wise" (arXiv:2411.16530; Future Internet 17(11):507, 2025),
and Chen et al. (2024) "Noise-Aware Distributed QAOA on Near-term Quantum Hardware"
(IEEE QCE 2024, arXiv:2407.17325).

---

## 1. Bisicchia et al. 2024 — "Distributing Quantum Computations, Shot-wise"

### What they did (summary, ~200 words)

Bisicchia and co-authors (the same group behind Cut&Shoot) propose a *shot-wise*
distribution framework in which the shots of a **single, monolithic circuit** are
split across multiple heterogeneous QPUs according to a customisable policy, and the
returned count distributions are then merged into a single estimator of the ideal
distribution. They explicitly distinguish this from circuit cutting: "our strategy is
agnostic to whether the shots to be distributed originate from a whole circuit or
fragments", but the paper itself runs un-cut circuits. The framework's key
machinery is an empirical *calibration phase* (C.1–C.3) that executes ten random
benchmark circuits on every QPU, compares the obtained distributions to the ideal
ones via the **Hellinger distance**, and uses the result to assign each QPU an
*unreliability coefficient* `u_m`. Three split policies (Uniform, Hellinger-weighted,
MISE-weighted) and three matching merge policies are defined; the
Hellinger- and MISE-weighted variants minimise either a squared Hellinger distance
or the Mean Integrated Square Error across QPU distributions. Experiments cover
5- and 8-qubit circuits dispatched across four IBM machines (kyoto, brisbane, osaka,
sherbrooke) and three IonQ simulators over a 1.5-month window. The headline finding
is that shot-wise distribution is **robust** against per-device variability — it
typically tracks the *average* baseline rather than beating the *best* baseline.

### Exact differences from our work

- **Reliability source.** Theirs is an *empirical* unreliability coefficient
  obtained by running ten benchmark circuits at calibration time and computing
  averaged squared Hellinger distance to the ideal. Ours is an *a priori*
  fidelity estimate `F̂ = Π(1 − e_gate) · Π(1 − e_readout)` read off the
  backend's calibration spec sheet after transpilation, with no benchmark
  execution required.
- **Per-fragment vs. per-circuit.** Their unreliability coefficient `u_m` is a
  single scalar per QPU, used identically for every circuit dispatched.
  Ours is `F̂_{k,m}` — a *per-fragment, per-backend* score recomputed after
  transpiling each Cut&Shoot fragment to each backend's native gate set, so the
  split weights change as the cut produces fragments of differing depth, width
  and two-qubit-gate count.
- **Circuit-cutting integration.** They run un-cut circuits and explicitly defer
  the combination with circuit cutting to future work ("we are exploring combining
  circuit cutting with shot-wise distribution"). Our paper is exactly that
  combination: NA split and NA merge are applied *inside* the Cut&Shoot loop,
  one fragment at a time.
- **Policy form.** Their weighted policies minimise distribution-level metrics
  (Hellinger / MISE) and require an "exact or best-expected" reference
  distribution. Ours are closed-form transforms of `F̂` (linear,
  exponential β=10, threshold τ=0.30) and require no reference distribution.
- **Headline framing.** Their result is "robustness, not best-case improvement"
  (shot-wise tracks the *average* baseline). Ours is a *gap-closure* result:
  NA cc_sw recovers ~76 % of the gap between uniform cc_sw and cc-alone on the
  5-qubit heterogeneous brisbane+kyoto+osaka pool — i.e. we beat the
  noise-blind variant of their own framework on the Cut&Shoot setting.

---

## 2. Chen et al. 2024 — "Noise-Aware Distributed QAOA on Near-term Quantum Hardware"

### What they did (summary, ~150 words)

Chen et al. attack QAOA scaling on NISQ devices by *graph-partitioning* the
optimisation problem rather than cutting the quantum circuit. Algorithm 1
applies **Balanced MinCut** to the problem graph G, producing sub-problems that
are independently encoded as smaller QAOA circuits and dispatched to QPUs whose
qubit topology and error budget can accommodate them. "Noise awareness" enters
at two stages: (i) *qubit selection* via threshold filtering, where qubits with
single-readout error and two-qubit gate error below a threshold η are admitted
("e_i < η and e_ij < η"), and (ii) a per-block fidelity score
**Fidelity = Π e_i · Π e_ij** that ranks candidate qubit blocks for placement.
Sub-problem solutions are merged ("Merge Partial Solutions from QAOA", Alg. 1
line 18) but the merge step itself is *not* reliability-weighted. Experiments use
IBM Lagos, Cairo, Perth, Auckland and 16-qubit Guadalupe, on MaxCut and LABS,
with 6-qubit and 15-qubit problem instances. Performance is reported via the
HamilToniQ H-Score, not approximation ratio or speed-up factors.

### Exact differences from our work

- **Decomposition target.** They decompose the *classical problem graph*
  (Balanced MinCut on G). We use Cut&Shoot's *circuit cutting* with
  quasiprobability reconstruction — the cut is at the quantum gate level, not the
  problem level.
- **Where noise-awareness acts.** Their fidelity score selects *which physical
  qubits* on a single QPU host a sub-problem (placement / layout). Our
  fidelity score decides *how many shots* of a fragment each QPU in a
  heterogeneous pool receives (allocation).
- **Generality.** Their pipeline is QAOA-specific — it relies on the
  problem-graph structure and on QAOA's parameter-symmetry tricks
  ("symmetrical sampling"). Our pipeline is circuit-agnostic: any Cut&Shoot
  fragment, regardless of the source algorithm, gets the same NA split / NA
  merge treatment.
- **Merge step.** They merge partial QAOA solutions but do not re-weight by
  reliability. We re-weight every backend's measured fragment distribution by
  `F̂_k / Σ F̂_j` before reconstruction.
- **Backend pool.** They mix real IBM 7- and 16-qubit machines for placement
  studies; we use the 127-qubit IBM Eagle generation (brisbane, kyoto, osaka)
  to stress *cross-device variability of equivalent-class machines* — the exact
  scenario where their problem-graph view does not differentiate the backends.

---

## 3. Positioning subsection (for Section 9.5 of the paper)

Two concurrent works approach noise-aware quantum distribution from
neighbouring but distinct angles. Bisicchia et al. (2024; Future Internet 2025),
authored by the same group that introduced Cut&Shoot, propose a *shot-wise*
distribution framework in which the shots of a single un-cut circuit are split
across heterogeneous QPUs using an unreliability coefficient obtained from a
calibration phase that runs ten benchmark circuits per device and measures the
Hellinger distance to the ideal output. Their method is therefore *empirical*
(requires an online benchmarking step), *coarse-grained* (one scalar per
device, reused across all circuits), and *outside* the cutting loop — the
authors explicitly defer the integration of circuit cutting with shot-wise
distribution to future work. Chen et al. (2024, IEEE QCE) attack the QAOA
scaling problem by *graph-partitioning* the cost Hamiltonian via Balanced
MinCut and using a multiplicative gate/readout error product to rank candidate
physical-qubit blocks; noise-awareness in their work governs *qubit placement*
on a single device, not shot allocation across devices, and the merge step is
unweighted.

Our contribution occupies the gap left open by both papers. We adopt
Bisicchia et al.'s shot-wise distribution philosophy but plug it *inside* the
Cut&Shoot fragment loop: each fragment produced by the cut is independently
transpiled to every backend in the pool, a fragment-and-backend-specific
fidelity estimate `F̂_{k,m} = Π(1 − e_gate) · Π(1 − e_readout)` is computed
from the device calibration data — with no online benchmarking — and the
shots for that fragment are split according to a closed-form policy
(linear, exponential, or threshold) over the F̂ values. Reconstruction in
turn uses a fidelity-weighted merge that mirrors the split. Compared with
Bisicchia et al. we differ in (i) the reliability metric (transpilation-based
spec-sheet fidelity vs. empirical Hellinger), (ii) its granularity (per-fragment
vs. per-device), and (iii) its position in the pipeline (inside the cut, as
opposed to a parallel un-cut workflow); compared with Chen et al. we differ
in the decomposition layer (quantum circuit cut vs. classical graph cut), in the
role of fidelity (cross-device shot allocation vs. on-device qubit placement),
and in algorithmic scope (Cut&Shoot-agnostic vs. QAOA-specific). The empirical
gap-closure of approximately 76 % observed on the
brisbane + kyoto + osaka pool is, to our knowledge, the first quantitative
evidence that fidelity-weighted shot allocation is materially beneficial *once
circuit cutting is in the loop*.

---

### Sources

- arXiv:2411.16530 — Bisicchia et al., "Distributing Quantum Computations, Shot-wise" (HTML version on arXiv read in full; PDF and MDPI Future Internet HTML were not accessible — PDF returned raw binary, MDPI returned HTTP 403).
- arXiv:2407.17325 — Chen et al., "Noise-Aware Distributed QAOA on Near-term Quantum Hardware" (HTML version on arXiv read in full).

### Access caveats

- The MDPI Future Internet (17(11):507, 2025) version of Bisicchia et al. was
  not retrievable (HTTP 403). All claims about that paper are sourced from
  the arXiv HTML, which the same authors describe as the preprint version of
  the journal article; the methodology is expected to match but minor wording
  differences in the journal version cannot be ruled out.
- Numerical results in Chen et al. are reported in the paper only via the
  HamilToniQ H-Score and qualitative comparisons; no approximation ratio or
  raw speed-up factor was extractable, so the comparison in Section 9.5 stays
  qualitative on their side.
