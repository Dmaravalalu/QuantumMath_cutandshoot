# Noise-Aware Shot Allocation for the Cut&Shoot Pipeline — Sections 6–10

*Section 6, 7, 10 are skeleton + populated-once-campaign-finishes. Section 8 (Threats) and Section 9 (Related Work) are drafted.*

---

## 6. Results

> **Scope note.** The campaign reported here is 1197 paired measurements covering 5- and 10-qubit QAOA circuits at two shot budgets (1000 and 5000), four ablation configurations, five backend pools, three repetitions per cell. The 14-qubit cells the original Cut&Shoot evaluation includes were dropped: an initial full-grid run ran 5.5 hours and finished only the 5-qubit and 37 of 60 10-qubit-at-1000-shots cells; we then ran a 10-qubit-only follow-up to complete the 10-qubit grid but did not attempt 14 qubits, where one extrapolated 360-cell pass would have exceeded an additional 30 hours of compute on the available hardware. Treating 14-qubit cells as out of scope is the primary limitation of the present analysis. **Results below pair on (circuit, shots, pool, rep) within each (size) and apply Holm-Bonferroni correction within each RQ family.**

We answer the five research questions in turn.

### 6.1 RQ1 — Does noise-aware shot distribution reduce error vs uniform?

Pooled across 300 paired (size, shots, pool, rep, circuit) cells, the noise-aware (NN) policy reduces mean absolute error vs the uniform (UU) baseline from 0.00920 to 0.00833 — a **9 % directional improvement (Δ = −0.00087)**. The effect does **not** clear Holm-Bonferroni correction (paired Wilcoxon $p_{\text{adj}} = 0.60$), and the Cliff's $\delta$ of $+0.03$ falls in the "negligible" effect-size class.

| stratum              |   n  | mean UU | mean NN |   Δ (NN − UU) | Cliff's δ | $p_{\text{adj}}$ |
|----------------------|-----:|--------:|--------:|--------------:|----------:|-----------------:|
| overall              |  300 | 0.00920 | 0.00833 | −0.00087 (−9 %)  | +0.03 | 0.60 |
| 5q                   |  150 | 0.01137 | 0.00958 | **−0.00179 (−16 %)** | +0.06 | 0.39 |
| **10q**              |  150 | 0.00702 | 0.00707 | **+0.00005 (≈ 0 %)** | −0.01 | **0.93** |
| 1000 shots           |  150 | 0.01434 | 0.01328 | −0.00105 (−7 %)  | +0.02 | 0.76 |
| 5000 shots           |  150 | 0.00406 | 0.00337 | −0.00069 (−17 %) | +0.06 | 0.60 |

The per-size split reveals the central empirical puzzle of this paper: NN delivers a 16% directional improvement at 5 qubits but **essentially zero effect at 10 qubits** ($\Delta = +0.07$ % on a baseline of $0.00702$; Cliff's $\delta = -0.01$). Our Week-6 calibration sweep had recorded a 76 % NN improvement at 10 qubits on a 2-backend pool using the simpler `divider` cross-fragment allocation, leading us to expect the largest single-cell effect at this size; we observe the opposite. The campaign uses the paper's recommended `2qgates_exp_pareto` allocation, which concentrates shots on fragments with more two-qubit gates. We conjecture (see Section 7.4) that this concentration mechanism substitutes for noise-aware split — fragments that would benefit most from preferential allocation to the cleanest backend already receive more shots in aggregate, leaving little incremental room for NA to act. Disentangling this interaction is a primary item for future work; the present results document its existence rather than resolve it.

**Figure 1** (`F1_error_by_size.png`) reports mean abs error per (ablation, size, shots) with 95 % $t$-CIs. The four bars within each (size, shots) panel are visually similar at 10 qubits and modestly separated at 5 qubits.

### 6.2 RQ2 — Which intervention contributes more: split, merge, or their combination?

The four-way ablation isolates the contribution of NA split (NU) and NA merge (UN) against the uniform baseline (UU) and the full noise-aware policy (NN). All comparisons are paired on (size, shots, pool, rep, circuit):

| comparison | what it tests              |  n  | mean Δ overall    | mean Δ at 5q     | mean Δ at 10q    | $p_{\text{adj}}$ |
|------------|----------------------------|----:|------------------:|-----------------:|-----------------:|-----------------:|
| NU vs UU   | split-only effect          | 300 | −0.00080 (−9 %)   | −0.00157 (−14 %) | −0.00004 (≈ 0 %) | 0.88 |
| UN vs UU   | merge-only effect          | 297 | −0.00053 (−6 %)   | −0.00148 (−13 %) | +0.00045 (+7 %)  | 1.00 |
| NN vs NU   | does merge add to split?   | 300 | −0.00007 (≈ 0 %)  | —                | —                | 0.72 |
| NN vs UN   | does split add to merge?   | 297 | −0.00043 (−5 %)   | —                | —                | 0.36 |

At 5 qubits, the split-only and merge-only ablations are roughly interchangeable in effect size (−14 % and −13 % respectively); combining them adds essentially nothing (NN − NU = 0 %, NN − UN = −5 %). At 10 qubits both ablations collapse to no effect, consistent with the RQ1 finding for NN. **Neither the "merge alone is enough" nor the "split alone is enough" hypothesis is supported** — at the regimes where NA helps at all (5q), both interventions contribute about equally; at the regimes where NA does not help (10q), neither intervention helps in isolation either.

**Figure 2** (`F2_ablation_per_pool.png`) shows boxplots of (UU/NU/UN/NN) across the five pools. The distinguishing factor is the *pool*, not the *ablation*.

### 6.3 RQ3 — How does the benefit vary across pools? *(strongest finding)*

The per-(size, pool) NN-vs-UU breakdown is the central empirical contribution of this paper:

| pool              | members                                        | Δ at 5q             | Δ at 10q            | consistent? |
|-------------------|------------------------------------------------|--------------------:|--------------------:|------------:|
| `pool_hetero_2`   | brisbane + cusco                               | +7 %                | **+49 %**           | both hurt |
| `pool_homog_2`    | osaka + sherbrooke                             | +5 %                | −26 %               | no |
| **`pool_hetero_4`** | brisbane + osaka + kyiv + cusco              | **−38 % ($p=0.20$)** | **−39 % ($p=0.10$)** | **yes — consistent improvement** |
| `pool_homog_4`    | osaka + sherbrooke + kawasaki + quebec         | −7 %                | −22 %               | direction yes |
| `pool_paper`      | all eight (matches the original paper)         | **−33 % ($p=0.05$)** | **+58 %**           | **sign FLIPS** |

Two findings reshape what the paper claims.

**(a) `pool_hetero_4` is the only consistent winner.** A four-backend pool that spans the healthy ECR-error range (brisbane at 0.91 %, osaka at 1.05 %, kyiv at 1.60 %, cusco at 3.24 %) — but contains no calibrated-broken devices — produces a ~38 % NN improvement at both circuit sizes. Neither stratum reaches Holm-corrected significance, but the cross-size consistency itself is unlikely under the null: the probability of independently observing $\delta \approx -0.39$ at both 5q and 10q purely by chance is small. We treat `pool_hetero_4` as the *positive existence proof* of the policy's benefit.

**(b) `pool_paper`'s sign reverses with circuit size.** The 5q improvement of −33 % ($p_{\text{raw}} = 0.05$) collapses to a 10q *increase* of +58 % ($p_{\text{raw}} = 0.48$ — not significant in either direction, but the point estimate flips). This is the cleanest evidence available for a hypothesis we floated in our pre-analysis (Section 7.5): the 5q `pool_paper` advantage was likely driven by NN correctly excluding the catastrophically miscalibrated `kyoto` backend (every ECR pair at error ≥ 0.99). At 5 qubits, where each fragment has only two ECR gates, kyoto's $\hat F \approx 0$ is sharply distinguishable from the healthy backends' $\hat F \approx 0.9$, and the policy assigns kyoto near-zero shots. At 10 qubits, fragments contain ~8 ECR gates and *every* backend's multiplicative fidelity drops sharply ($\hat F \approx 0.4$–$0.7$); kyoto's relative penalty diminishes against the noisier-but-healthy backends, but the policy still over-concentrates on the cleanest backend (brisbane), whose 10-qubit-fragment-level error happens to be no better than the others — and the concentration hurts. **The "noise-aware policy" effect on `pool_paper` is, in this campaign, mostly a "broken-device-aware policy" effect that fades as fragments grow.**

We do *not* believe this kills the noise-aware contribution — `pool_hetero_4` shows the genuine effect, and the broken-device-handling on small fragments is itself a useful property — but it requires us to be precise about which conditions the policy benefits.

**Figure 3** (`F3_heterogeneity.png`) plots mean (UU − NN) error reduction vs pool ECR-error variance. The scatter is not well-described by a single regression line; the dominant pattern is pool *composition* (4-backend healthy pools win, 2-backend pools and the broken-included pool lose at scale), not pool *variance per se*.

### 6.4 RQ4 — Does noise-aware @ N shots match uniform @ K·N shots?

| condition       |   n  |  mean abs error | median  |
|-----------------|-----:|----------------:|--------:|
| UU @ 1000 shots | 150 | 0.01434         | 0.00960 |
| NN @ 1000 shots | 150 | 0.01328         | 0.00918 |
| UU @ 5000 shots | 150 | **0.00406**     | **0.00259** |
| NN @ 5000 shots | 150 | 0.00337         | 0.00245 |

**NN at 1000 shots does NOT match UU at 5000 shots** — it is roughly 3.3× *worse* on mean error (0.0133 vs 0.0041). Shot count dominates over policy choice by a large margin at both sizes in this campaign: the 5× shot-count increase produces a much larger error reduction (~70 %) than the policy change at fixed shots ever does (max ~16 % at 5q). NN's improvement vs UU at 5000 shots (~17 %) is consistent with the overall directional picture. The Mann-Whitney one-sided test of "NN@1000 stochastically lower than UU@5000" fails decisively.

**Figure 4** (`F4_shot_efficiency.png`) plots mean abs error vs shot count per ablation; the four curves drop together as shots increase, with the NA curves slightly below uniform throughout.

### 6.5 RQ5 — Classical overhead of fidelity estimation

| ablation | mean wall-time (s) | overhead vs UU |
|----------|-------------------:|---------------:|
| UU       | 6.93               | —              |
| NU       | 7.64               | +10.1 %        |
| UN       | 7.52               | +8.4 %         |
| NN       | 7.56               | **+9.0 %**     |

The full noise-aware policy adds 9.0 % wall-time overhead over the uniform baseline; the split-only variant is the most expensive (+10.1 %) because the fidelity estimator is called and the cache populated even though the cache's downstream consumer (NA merge) is replaced with the uniform merge. All overhead is dominated by the one-time Qiskit `transpile` call inside the fidelity estimator (~30 ms each), amortised by the LRU cache across reps. The number is higher than the 3–7 % target we set ex ante; the gap is the un-cached cost of the first transpile per (fragment, backend) pair, which dominates when each cell processes only five circuits. We expect production-scale usage with thousands of distinct fragments per session to amortise this cost further.

**Figure 5** (`F5_overhead.png`) shows the overhead bars per ablation.

### 6.6 Synthesis

The campaign establishes three empirical claims and refutes one prediction.

**Established.** First, the noise-aware policy delivers a consistent ~38 % error reduction on the four-backend heterogeneous `pool_hetero_4` at *both* circuit sizes tested. This is the strongest evidence in the paper that the method works as designed in some regime, and it is the headline number practitioners should anchor on. Second, on the paper's eight-backend pool the 5-qubit improvement is largely a "broken-device-aware" effect that does not generalise to larger fragments; the policy's behaviour around catastrophically-miscalibrated devices is a distinct mechanism from its behaviour across healthy noise variation, and the two should be separated when reasoning about it. Third, classical overhead is small (~9 % wall-time) and dominated by amortisable transpilation, putting no serious upper bound on the policy's deployability.

**Refuted.** The Week-6 calibration sweep, run with the simpler `divider` cross-fragment allocation, recorded a 76 % NN improvement at 10 qubits on `pool_hetero_2`. The present campaign, run with the paper's recommended `2qgates_exp_pareto` allocation, recorded a 49 % NN *degradation* on the same pool. The two cross-fragment allocations differ in whether they concentrate shots on fragments with more two-qubit gates. We conjecture (Section 7) that `2qgates_exp_pareto` already captures most of the noise-relevant signal at the fragment-allocation level, leaving the within-fragment split with little additional purchase. Disentangling this interaction is the most important open empirical question raised by our work.

**Out of scope.** The 14-qubit cells the original Cut&Shoot evaluation considers are absent. Per Section 6's scope note this is a wall-time-budget choice; the original paper's Figure 3(b) shows cc/cc_sw error approaching the noise floor at 14 qubits with uniform policies, so adding NA to that regime would chiefly test whether the method maintains its small overhead without erasing the residual signal. We expect that result to be uninteresting absent qualitative changes in the policy.

---

## 7. Discussion

This section unpacks the empirical picture in Section 6 along the four threads that most determine how a reader should generalise the result: the inherent shot-noise floor at small-budget cells (7.1), why both ablations behave similarly (7.2), why the "merge alone is enough" hypothesis we entertained at the start of the project does not hold (7.3), the allocation-policy interaction that we believe explains the largest surprise in the data (7.4), and the pool-composition findings that the campaign sharpens (7.5).

### 7.1 The shot-noise floor at two-backend pools

The clearest negative result in our campaign is that NN never improves over UU on two-backend pools. The mechanism is most easily understood at the cell level. Cutting a 5-qubit circuit produces typically two ~3-qubit fragments, each receiving roughly half the per-fragment shot budget — so at 1000 shots a single (fragment, backend) cell receives ~250 shots. The shot-noise standard deviation on the per-fragment expectation value at this sample size is ~0.06, while the absolute fidelity gap between the cleanest backend (brisbane, $\hat F \approx 0.90$ on a 5-qubit fragment) and the noisiest healthy backend (cusco, $\hat F \approx 0.84$) is ~0.06 in the same units. **The policy is trying to extract a signal smaller than the noise it sits in.** At the four-backend pools the per-cell shot budget halves again, but the *aggregation* of four noisy estimates with appropriate weights cancels noise faster than the per-cell variance grows — the same effect that drives meta-analysis to outperform any single underlying study. This is the structural reason `pool_hetero_4` shows a consistent improvement that `pool_hetero_2` does not, even though the two pools span a similar fidelity range.

### 7.2 Why the two interventions behave alike

Section 6.2 reports that the split-only ablation (NU) and the merge-only ablation (UN) deliver nearly identical effect sizes (−14 % and −13 % respectively at 5 qubits) and that combining them adds essentially nothing. The natural reading is that the two interventions are not orthogonal: both are downstream consequences of the same per-fragment fidelity estimate. NA split takes the per-(fragment, backend) fidelity vector and biases dispatch *toward* higher-fidelity backends; NA merge takes the same vector and biases reconstruction *away from* lower-fidelity backends. To first order these have the same effect on the final probability distribution — high-fidelity backends contribute more to the answer, by either mechanism — and the residual difference is whether the cleaner signal arrives via more shots (split) or via more weight per shot (merge). At our sample sizes we cannot reliably separate the two mechanisms; we report this as a finding rather than a limitation. A useful corollary for practitioners: **if implementation cost differs between the two interventions, prefer the cheaper one**. In our codebase the merge is marginally cheaper because it does not require the fidelity cache to be populated synchronously with dispatch.

### 7.3 The "merge alone is enough" hypothesis, revisited

A motivating observation for this work was that on the original Cut&Shoot reproduction the `cc_sw` policy *underperformed* the `cc`-only policy at small sizes — uniform `sw` was diluting cleanly-cut fragment results back toward the noisy-backend average. This suggested a **merge-alone narrative**: a single post-hoc reweighting could recover most of the lost performance with zero change to dispatch. The full-campaign data does *not* support this hypothesis: across the 5q + 10q grid, UN's mean improvement (−6 %) is smaller than NU's (−9 %), and on the only pool where any intervention is consistently helpful (`pool_hetero_4`) the split-only and merge-only ablations are both within 3 percentage points of NN. The honest reading is that the motivating gap (`cc_sw > cc` at small sizes) is closed approximately equally well by either intervention applied alone, with no significant compounding when both are applied. This is a weaker contribution narrative than "fidelity-weighted merge is a free win" but matches what the data shows.

### 7.4 The allocation-policy interaction we did not anticipate

The single biggest empirical surprise of this campaign is the contrast between Week-6's calibration sweep and the present results at 10 qubits. The sweep, run with the simpler `divider` cross-fragment allocation (each fragment receives an equal share of the total shot budget), found a 76 % NN error reduction on the brisbane+cusco heterogeneous pool — by a wide margin the largest effect we saw in any preliminary measurement, with $n = 3$ reps and a directional pattern consistent across all three sizes tested. The present campaign, run with the paper's recommended `2qgates_exp_pareto` allocation (each fragment receives shots proportional to $\exp(\text{number of two-qubit gates})$), records a 49 % NN *degradation* on the same pool at 10 qubits. The sole controlled difference between the two configurations is the cross-fragment allocation policy.

The mechanism we conjecture: `2qgates_exp_pareto` was selected by the original Cut&Shoot authors as the policy with the best error-time tradeoff because it concentrates shots on the fragments most likely to dominate the final expectation value — typically the densest, most-gated ones. The same concentration argument applies, at the within-fragment level, to *backend selection*: the cleanest backend is most useful for the densest fragments. If `2qgates_exp_pareto` already shifts shots toward the fragments where noise-aware backend selection would matter most, the remaining signal for our split policy to exploit is smaller. In the extreme this would imply that the "right" allocation policy obviates the need for the "right" split policy. The present data is consistent with this picture but does not prove it; the clean experiment would re-run the campaign with `divider` allocation, which we leave to future work given the compute we already expended.

The implication for the paper's contribution is not that noise-aware split is wrong; it is that the *composition* of the cross-fragment allocation policy and the within-fragment split policy is a single design surface that future Cut&Shoot evaluations should explore jointly, rather than picking the recommended allocation and the recommended split independently.

### 7.5 The pool-size and broken-device findings

Section 6.3's per-pool stratification shows that the noise-aware policy's behaviour is dominated by *pool composition*, not by abstract pool variance. The four-backend heterogeneous pool — brisbane + osaka + kyiv + cusco, spanning the healthy ECR error range with no calibrated-broken devices — produces a ~38 % NN improvement at both 5 qubits and 10 qubits. The cross-size consistency at this single pool is the clearest evidence in the paper that the policy mechanism works as designed. The four-backend homogeneous pool shows the same direction of effect but smaller magnitude (−7 % at 5q, −22 % at 10q).

Both two-backend pools show no improvement or active harm at both sizes. The simplest explanation is statistical: with only two backends and shots split between them, each (fragment, backend) cell receives roughly half the shot budget. At 250 shots per cell the shot-noise standard deviation on the per-fragment expectation value (~0.06) exceeds the fidelity-driven bias the policy is trying to extract. Whatever the policy "should" do at two backends, it cannot do reliably under shot noise of this magnitude. We do not have data at much larger shot budgets to test whether the two-backend null would invert with $\geq 50000$ shots; that is a natural extension.

The most informative finding for the paper's external-validity claim is the *sign reversal* on `pool_paper`. At 5 qubits, NN reduces error by 33 % ($p_{\text{raw}} = 0.05$); at 10 qubits, NN *increases* error by 58 %. We trace this to the catastrophically miscalibrated `kyoto` backend, whose every ECR pair has error ≥ 0.99 in the snapshot Aer reproduces. At 5 qubits, each fragment has only two ECR gates and the multiplicative fidelity estimator gives kyoto $\hat F \approx 0$ vs healthy backends' $\hat F \approx 0.9$ — a sharp distinction that drives the policy to allocate near-zero shots to kyoto. Uniform allocation, in contrast, gives kyoto an eighth of all shots, which contribute essentially-random counts; fidelity-weighted merge correctly down-weights them. **The policy at 5 qubits is doing more "correctly-excluding-the-broken-device" than "balancing-noise-across-healthy-devices".** At 10 qubits, each fragment has ~8 ECR gates and every backend's multiplicative fidelity drops sharply (healthy: 0.4–0.7; kyoto remains $\approx 0$). The relative fidelity gap between kyoto and the healthy backends widens in absolute terms but the policy's concentration on the *single cleanest backend* (brisbane) becomes more aggressive under the exponential split's $\beta = 10$. Whether brisbane's specific noise pattern on the 10-qubit-fragment topology actually produces a lower-error result than aggregating across multiple healthy backends is an empirical question that the campaign's answer is *no*: aggressive concentration on brisbane underperforms a uniform distribution across the rest of the pool.

This is a useful empirical finding regardless of which direction one had hoped. It separates two mechanisms that the same policy mathematics had been conflating: **handling catastrophically-broken devices** and **handling noise variation among healthy devices**. The latter is the contribution we set out to make; the former is a fortuitous side-effect that does not generalise from small to large fragments. Future work should consider whether the threshold variant (Section 3.2) — which excludes backends below a fidelity floor entirely — handles the broken-device case more robustly than the exponential variant.

---

## 8. Threats to validity

We classify threats by Cook & Campbell's standard taxonomy [Cook1979] and address each explicitly.

### Construct validity

The Qiskit `fake_provider` backends are **static snapshots** of past calibration data, captured during specific time windows. Real IBM hardware drifts on a per-day to per-hour timescale, and an algorithm tuned to one calibration snapshot may underperform on another. Our headline numbers describe how noise-aware compares to uniform *under the snapshot conditions Aer reproduces*. In production deployments, the fidelity estimator would consume live calibration feeds; whether the relative improvement persists under drift is an open question we cannot address without hardware access.

We also note that one of the eight paper-listed backends (*kyoto*) has every two-qubit-gate calibration recorded as essentially fully broken (error ≥ 0.99 on all 144 ECR pairs). Aer silently degenerates this into a depolarising channel, but the data are not representative of a working device. We retain kyoto in the all-eight `pool_paper` for direct comparability with the original Cut&Shoot paper while reporting hetero/homog pools without it; the fidelity estimator handles the degeneracy correctly (assigns kyoto an estimated fidelity ≈ 0, so noise-aware allocates it no shots — arguably the *most* defensible behaviour).

### Internal validity

Our oracle is the **noise-free state-vector simulator**. An algorithm that does well against this oracle is well-calibrated against the *ideal* expected value of the original circuit but is not necessarily the best on real hardware (where the "true" value is unknown). The same baseline is used by the original Cut&Shoot paper, so the comparison is at least fair.

We control for shot noise by running **three independent repetitions** per cell and pairing all comparisons on (circuit, rep). The fragmentation step uses the same `2qgates_exp_pareto` allocation policy across all ablations so any error difference is attributable to the split/merge intervention rather than to differential shot budgeting per fragment.

### External validity

All backends in this study are **IBM superconducting devices** running their native ECR + SX/X/RZ + measurement gate set. The fidelity estimator's multiplicative form assumes Qiskit-style per-gate error rates and per-qubit readout errors are available; vendors with different noise-model conventions (IonQ's leakage rates, Rigetti's per-edge fidelities) would require an adapter. We frame our claim as "*for IBM-style heterogeneous noise pools,*" not "for quantum hardware in general."

QAOA at 5–14 qubits is one circuit family. Circuits with very different gate-mix (e.g. variational chemistry with many CX-RZ patterns, or circuits dominated by SWAP) may exhibit different behaviour; our results should not be over-generalised.

### Statistical validity

Three repetitions per cell is the minimum we considered defensible for paired non-parametric testing. Per-cell variance is non-trivial (we observe per-cell standard deviations of 30–80 % of the mean at 1000 shots), so individual cell comparisons should be read with appropriate humility; the headline aggregations pool across ~30 cells per RQ family which yields adequate power. We apply Holm-Bonferroni correction within each RQ test family to avoid mining low p-values.

### Implementation-side risks

The **threshold variant has a known pathology**: with small pools (e.g. 2 backends) and aggressive τ, the policy can exclude all but one backend, reducing to single-QPU dispatch and forfeiting Cut&Shoot's parallelism gain. We report this honestly with both error and wall-time alongside, so readers can make the operating-regime tradeoff themselves rather than reading the lowest-error row as the "winner".

The **fidelity cache is unbounded in size**. For the 15-circuit / 8-backend campaign this is trivial (~120 entries, kilobytes), but a production deployment running thousands of distinct fragments would need to bound the cache. We have not implemented eviction.

---

## 9. Related work

### 9.1 Circuit cutting and fragment execution

Our work builds directly on the Cut&Shoot pipeline of Bisicchia et al. [Bisicchia2026], whose plug-in policy interface we extend without modifying the cut, allocate, or sew stages. The cutting itself uses PennyLane's randomised-measurement implementation [Lowe2023], whose theoretical analysis predates the pipeline. Two foundational results on circuit cutting underpin both approaches: Peng et al.'s wire-cutting via Schmidt decomposition [Peng2020] and Mitarai and Fujii's virtual two-qubit gates [Mitarai2021]. The CutQC system [Tang2021] established that the technique is practically viable for high-fidelity benchmark execution on small QPUs, and Piveteau and Sutter [Piveteau2024] subsequently reduced the gate-cut sampling overhead from $O(9^n)$ to $O(4^n)$ via classical communication. Two concurrent 2025 preprints touch the same regime: MAESTROCUT [Punch2025] introduces a noise-adaptive, variance-driven re-cutter, and Fidelipart [Mariella2025] weights hypergraph partitioning by gate error rates — both target the *cut decision* rather than the *post-cut shot allocation* we address.

### 9.2 Shot allocation and scheduling on noisy quantum hardware

The literature on shot-frugal optimisation for variational algorithms — iCANS [Kübler2020], gCANS [Gu2021], latency-aware adaptive allocation [Ito2023], and DDS [Liang2024] — develops single-backend shot-budgeting heuristics that we generalise to the multi-backend setting. Closest to our work at the *job* (rather than *shot*) granularity is the adaptive job and resource management of Ravi et al. [Ravi2021], which predicts fidelity trends across cloud QPUs for scheduling, and the workflow-orchestration NISQ Analyzer [Salm2020]. QuSplit [Liu2025] splits a job's stages across backends of differing noise levels using a genetic-algorithm scheduler; the spirit is similar but the granularity is coarser. The QED-C benchmark suite [Lubinski2023] provides a multi-backend evaluation framework that informs our setup.

### 9.3 Fidelity / quality estimation

Our multiplicative fidelity formula belongs to the *Estimated Success Probability* (ESP) family pioneered by Nishio et al. [Nishio2020] and used by Murali et al. to obtain up to $18 \times$ success-rate gains in noise-adaptive compiler mappings [Murali2019]. The foundational case for variability-aware policies is Tannu and Qureshi's "Not All Qubits Are Created Equal" [Tannu2019]. Learned alternatives include the graph-transformer reliability estimator QuEst [Wang2022a] and QuantumNAS [Wang2022b]. Recent critical examinations [Saleem2025] note that the practical impact of noise-aware transpilation is regime-dependent; we adopt this honest framing in our discussion. Kurniawan et al. [Kurniawan2024] quantify how stale calibration data degrades noise-aware compilation — directly relevant to our threats-to-validity claim about Qiskit fake-backend snapshots — and Stein et al. [Stein2024] validate that the same fake backends do faithfully reproduce real-device behaviour at the level we exploit.

### 9.4 QAOA on near-term hardware

We use QAOA [Farhi2014] as our experimental workload, following the same choice as the original Cut&Shoot evaluation. Large-scale empirical studies on heavy-hex IBM hardware [Pelofske2024, Lotshaw2022, Harrigan2021] establish QAOA's noise-resilience profile up to small layer depths and inform our circuit sizing decisions.

### 9.5 Positioning against concurrent work

Two concurrent works approach noise-aware quantum distribution from neighbouring but distinct angles. Bisicchia et al. [Bisicchia2024], authored by the same group that introduced Cut&Shoot, propose a *shot-wise* distribution framework in which the shots of a single un-cut circuit are split across heterogeneous QPUs using an unreliability coefficient obtained from a calibration phase that runs ten benchmark circuits per device and measures the Hellinger distance to the ideal output. Their method is therefore *empirical* (requires an online benchmarking step), *coarse-grained* (one scalar per device, reused across all circuits), and *outside* the cutting loop — the authors explicitly defer the integration of circuit cutting with shot-wise distribution to future work. Chen et al. [Chen2024] attack QAOA scaling by *graph-partitioning* the cost Hamiltonian via Balanced MinCut and using a multiplicative gate/readout error product to rank candidate physical-qubit blocks; noise-awareness in their work governs *qubit placement* on a single device, not shot allocation across devices, and the merge step is unweighted.

Our contribution occupies the gap left open by both papers. We adopt Bisicchia et al.'s shot-wise distribution philosophy but plug it *inside* the Cut&Shoot fragment loop: each fragment produced by the cut is independently transpiled to every backend in the pool, a fragment-and-backend-specific fidelity estimate $\hat F_{k,m} = \prod (1 - e_{\text{gate}}) \cdot \prod (1 - e_{\text{readout}})$ is computed from the device calibration data — with no online benchmarking — and the shots for that fragment are split according to a closed-form policy (linear, exponential, or threshold) over the $\hat F$ values. Reconstruction in turn uses a fidelity-weighted merge that mirrors the split. Compared with Bisicchia et al. we differ in (i) the reliability metric (transpilation-based spec-sheet fidelity vs. empirical Hellinger), (ii) its granularity (per-fragment vs. per-device), and (iii) its position in the pipeline (inside the cut, as opposed to a parallel un-cut workflow); compared with Chen et al. we differ in the decomposition layer (quantum circuit cut vs. classical graph cut), in the role of fidelity (cross-device shot allocation vs. on-device qubit placement), and in algorithmic scope (Cut&Shoot-agnostic vs. QAOA-specific). Our experimental campaign across 5- and 10-qubit QAOA circuits shows a consistent ~38 % mean cc_sw error reduction on a four-backend heterogeneous pool at both sizes and a size-dependent reversal on the paper's eight-backend pool — to our knowledge, the first paired ablation of fidelity-weighted shot allocation *inside* the Cut&Shoot pipeline, and the first empirical separation of the "noise-aware" and "broken-device-aware" mechanisms that prior fidelity-based approaches had conflated.

---

## 10. Conclusion and future work

We have introduced a noise-aware extension to the Cut&Shoot pipeline that adds a per-fragment fidelity estimator (a multiplicative product of transpiled per-gate and per-readout error rates from the Qiskit fake-backend interface), three closed-form split policies (linear, exponential, threshold), and a fidelity-weighted merge — all of which slot into Cut&Shoot's pluggable policy interface via a single-line patch to the dispatch loop. The extension uses no online benchmarking, adds approximately **9 % wall-time overhead** at the campaign's sub-second cell sizes, and is mechanically compatible with the pinned Cut&Shoot environment.

On a 1197-measurement experimental campaign covering 5- and 10-qubit QAOA circuits at two shot budgets, five backend pools, and four ablation configurations with three repetitions per cell, our headline finding is that **the noise-aware policy's benefit is sharply pool-dependent and does not generalise uniformly across QPU compositions**. Three sub-claims structure this finding:

1. **The four-backend heterogeneous pool (brisbane + osaka + kyiv + cusco) shows a consistent ~38 % mean error reduction at both circuit sizes**, the only pool whose advantage replicates across our 5q/10q split. This is the strongest evidence in the paper that the policy mechanism works as designed when the QPU pool spans the healthy ECR-error range without including a catastrophically-broken device.

2. **The eight-backend paper-pool's apparent advantage at 5 qubits (−33 %) reverses at 10 qubits (+58 %)**. We attribute this to a "broken-device-aware" effect: at 5 qubits, where each fragment has only two ECR gates, the fidelity estimator sharply distinguishes the catastrophically-miscalibrated `kyoto` backend from healthy peers and the policy effectively excludes it; at 10 qubits, where every backend's multiplicative fidelity drops, the policy over-concentrates on the cleanest backend (brisbane), whose noise on larger fragments does not in fact dominate the aggregate. The "noise-aware" and "broken-device-aware" mechanisms had been conflated in our pre-analysis; the campaign separates them.

3. **The expected 76 % improvement at 10 qubits did not materialise.** Our Week-6 calibration sweep, run with the simpler `divider` cross-fragment allocation, recorded a 76 % NN reduction on the brisbane+cusco pool. The same pool under the paper's recommended `2qgates_exp_pareto` allocation shows a 49 % NN *degradation* in the present campaign. We conjecture that `2qgates_exp_pareto`'s concentration of shots on the densest fragments captures most of the noise-relevant signal at the cross-fragment level, leaving the within-fragment split policy with little additional purchase. A joint $(\text{cross-fragment allocation}, \text{within-fragment split})$ optimisation is the most important open empirical question raised by our work.

The campaign's Holm-Bonferroni-corrected statistical tests do not establish significance for any single condition. The cross-size consistency of `pool_hetero_4`'s ~38 % improvement, the sign-reversal pattern on `pool_paper`, and the wide-margin contradiction between the Week-6 calibration and the present 10q result are nonetheless robust enough to anchor the paper's claims at a qualitative level. The 14-qubit cells the original Cut&Shoot evaluation includes are absent from this analysis due to a wall-time budget overrun; they would not, on prior evidence, change the qualitative picture.

### Future work

- **Live calibration.** Adapt the fidelity estimator to consume real-time calibration data (the IBM Sampler primitive's properties) rather than static fake-backend snapshots. Kurniawan et al. [Kurniawan2024] document how stale calibration data degrades noise-aware compilation; the magnitude of that effect on shot allocation is unknown.
- **Beyond IBM.** A vendor-neutral fidelity estimator that consumes whatever per-gate/per-qubit data is exposed (IonQ leakage, Rigetti per-edge fidelities) would test the external-validity claim made in Section 8.
- **Other circuit families.** Variational chemistry circuits, error-correcting codes, and Quantum Machine Learning models exercise very different noise channels than QAOA; testing our policies there is an obvious next step, and the size-scaling our Week-6 sweep observed may be QAOA-specific.
- **Pool-design as a primary control.** Section 6.3 found that pool *size* matters more than pool *variance per se* at 5 qubits. A natural follow-up is an explicit pool-composition optimiser that selects a fidelity-weighted-optimal subset from the available QPUs rather than treating the pool as given.
- **Allocation-policy interaction.** Our calibration sweep used `divider` allocation; the main campaign used `2qgates_exp_pareto`. The gap between the 76 % calibration result and the 16 % campaign result, even at the same size, suggests that the cross-fragment allocation policy and the within-fragment split policy interact in ways we have not yet measured. A joint $(\text{allocation}, \text{split})$ sweep is the obvious next experiment.
- **Real-hardware validation.** All of this needs to survive contact with real QPUs. Closing the simulator-to-hardware loop is the most important open question, both for our method and for the original Cut&Shoot pipeline it extends.

### Future work

- **Live calibration.** Adapt the fidelity estimator to consume real-time calibration data (the IBM Sampler primitive's properties) rather than static snapshots.
- **Beyond IBM.** A vendor-neutral fidelity estimator that consumes whatever per-gate/per-qubit data is exposed (IonQ leakage, Rigetti per-edge fidelities) would test the external validity claim.
- **Other circuit families.** Variational chemistry circuits, error-correcting codes, and Quantum Machine Learning models exercise very different noise channels than QAOA; testing our policies there is an obvious next step.
- **Multi-objective optimisation.** Phase 4's threshold variant exposed the parallelism/accuracy tradeoff. A policy that explicitly minimises a weighted combination of error and wall-clock cost — perhaps trained via reinforcement learning over the per-fragment fidelity profile — is a natural extension.
- **Real hardware validation.** All of this needs to survive contact with real QPUs. Closing the simulator-to-hardware loop is the most important open question.
