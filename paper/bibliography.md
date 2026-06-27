# Bibliography

## Bucket 1 — Circuit cutting / fragment execution

- **Bisicchia, Bocci, Garcia-Alonso, Murillo & Brogi (2026).** *Cut&Shoot: Distributed Execution of Quantum Circuit Fragments.* IEEE TQE. https://ieeexplore.ieee.org/document/11477850/  
  — The paper this work directly extends.

- **Bisicchia, Garcia-Alonso, Murillo & Brogi (2023).** *Distributing Quantum Computations, by Shots.* ICSOC 2023, LNCS 14419, Springer. https://doi.org/10.1007/978-3-031-48421-6_25  
  — The original ICSOC predecessor; methodological root of Cut&Shoot.

- **🔥 Bisicchia, Clemente, Garcia-Alonso, Murillo, D'Elia & Brogi (2024).** *Distributing Quantum Computations, Shot-wise.* arXiv:2411.16530 / Future Internet 17(11):507, 2025. https://arxiv.org/abs/2411.16530  
  — Extended journal version. **CRITICAL — introduces "reliability-proportional split strategies and a calibration step" by the same authors. Read carefully to determine differentiation.**

- **Mitarai & Fujii (2021).** *Constructing a virtual two-qubit gate by sampling single-qubit operations.* NJP 23, 023021. https://iopscience.iop.org/article/10.1088/1367-2630/abd7bc  
  — Foundational gate-cutting decomposition.

- **Peng, Harrow, Ozols & Wu (2020).** *Simulating Large Quantum Circuits on a Small Quantum Computer.* PRL 125, 150504. https://doi.org/10.1103/PhysRevLett.125.150504  
  — Wire-cutting via Schmidt decomposition. The other pillar of circuit-cutting.

- **Tang, Tomesh, Suchara, Larson & Martonosi (2021).** *CutQC: Using Small Quantum Computers for Large Quantum Circuit Evaluations.* ASPLOS 2021. https://doi.org/10.1145/3445814.3446758  
  — Systems-paper benchmark for cutting; motivates noise-aware fragment-to-backend assignment.

- **Piveteau & Sutter (2024).** *Circuit Knitting With Classical Communication.* IEEE Trans. Inf. Theory 70(4). https://doi.org/10.1109/TIT.2023.3310797  
  — Cuts gate-cutting overhead from O(9ⁿ) to O(4ⁿ) using classical comms.

- **Lowe, Medvidović, Hayes, O'Riordan, Bromley, Arrazola & Killoran (2023).** *Fast quantum circuit cutting with randomized measurements.* Quantum 7, 934. https://quantum-journal.org/papers/q-2023-03-02-934/  
  — The method underlying PennyLane's cutting transform (which Cut&Shoot uses).

- **🔥 Punch & Guha (2025).** *MAESTROCUT: Dynamic, Noise-Adaptive, and Secure Quantum Circuit Cutting on Near-Term Hardware.* arXiv:2509.00811.  
  — Concurrent 2025 work with overlapping motivation. **Must contrast.**

- **Mariella et al. (2025).** *Fidelipart: A fidelity-driven approach to quantum circuit partitioning via weighted hypergraphs.* Phys. Scr. https://iopscience.iop.org/article/10.1088/1402-4896/ae22a2  
  — Hypergraph partitioning weighted by gate error rates. Complementary to our shot-level weighting (theirs weights the *cut*, ours weights *shots/merge*).

## Bucket 2 — Shot allocation / scheduling

- **Kübler, Arrasmith, Cincio & Coles (2020).** *iCANS: An Adaptive Optimizer for Measurement-Frugal Variational Algorithms.* Quantum 4, 263. https://quantum-journal.org/papers/q-2020-05-11-263/

- **Gu, Lowe, Dub, Coles & Arrasmith (2021).** *gCANS: Adaptive shot allocation for fast convergence in variational quantum algorithms.* arXiv:2108.10434.

- **Ito (2023).** *Latency-aware adaptive shot allocation.* arXiv:2302.04422.

- **Liang et al. (2024).** *DDS: Distribution-adaptive dynamic shot optimization for VQAs.* Phys. Rev. Research.

- **Ravi, Smith, Murali & Chong (2021).** *Adaptive job and resource management for the growing quantum cloud.* IEEE QCE 2021. arXiv:2203.13260.  
  — Closest fidelity-aware-backend-selection baseline at job (not shot) granularity.

- **Salm, Barzen, Breitenbücher, Leymann, Weder & Wild (2020).** *The NISQ Analyzer.* SummerSOC 2020.  
  — Workflow-orchestration predecessor.

- **Liu et al. (2025).** *QuSplit: Job splitting on noisy quantum computers.* arXiv:2501.12492.  
  — Conceptually parallel: splits a job's stages across backends of differing noise levels.

- **Lubinski et al. (2023).** *Application-Oriented Performance Benchmarks for Quantum Computing.* IEEE TQE / QED-C. arXiv:2110.03137.  
  — Multi-backend evaluation framework; useful as a comparison harness.

- **IBM Quantum (2024).** *Qiskit Runtime: Sampler V2 / least-busy QPU selection.* https://quantum.cloud.ibm.com/docs/en/guides/v2-primitives.  
  — Documentation footnote: production-system baseline our prototype is built on.

## Bucket 3 — Fidelity estimation

- **Tannu & Qureshi (2019).** *Not All Qubits Are Created Equal: A Case for Variability-Aware Policies for NISQ-Era Quantum Computers.* **ASPLOS** 2019. https://doi.org/10.1145/3297858.3304007  
  — Foundational rationale for per-backend (and per-fragment) weighting.

- **Murali, Baker, Javadi-Abhari, Chong & Martonosi (2019).** *Noise-Adaptive Compiler Mappings for Noisy Intermediate-Scale Quantum Computers.* ASPLOS 2019.  
  — Up to 18× success rate gains. Canonical "noise-aware compilation" reference; ESP cost function originates here.

- **Nishio, Pan, Satoh, Amano & Van Meter (2020).** *Extracting Success from IBM's 20-Qubit Machines Using Error-Aware Compilation.* ACM JETC 16(3). https://doi.org/10.1145/3386162  
  — Introduces/popularises the ESP metric — **basis of our per-fragment fidelity estimate**.

- **Kurniawan, Rodriguez-Soriano, Cuomo, Almudever & Herrero (2024).** *On the Use of Calibration Data in Error-Aware Compilation Techniques for NISQ Devices.* IEEE QCE 2024. https://ieeexplore.ieee.org/document/10821340  
  — Quantifies how stale calibration data degrades noise-aware compilation. **Relevant to our threats-to-validity claim about fake-backend snapshots.**

- **Wang, Liu, Cheng, Liang, Gu, Li, Ding, Jiang, Shi, Qian, Pan, Chong & Han (2022).** *QuEst: Graph Transformer for Quantum Circuit Reliability Estimation.* ICCAD 2022.  
  — Learned fidelity predictor; 200× faster than noisy simulation.

- **Wang, Ding, Gu, Lin, Pan, Chong & Han (2022).** *QuantumNAS: Noise-Adaptive Search for Robust Quantum Circuits.* HPCA 2022.

- **Saki et al. (2024).** *Q-fid: Quantum Circuit Fidelity Improvement with LSTM Networks.* arXiv:2303.17523.

- **Saleem et al. (2025).** *Revisiting Noise-Adaptive Transpilation in Quantum Computing.* arXiv:2507.01195.  
  — Critical examination of how much noise-aware transpilation actually helps. **Useful hedge in discussion.**

## Bucket 4 — QAOA on near-term hardware

- **Farhi, Goldstone & Gutmann (2014).** *A Quantum Approximate Optimization Algorithm.* arXiv:1411.4028.  
  — Original QAOA paper.

- **Harrigan et al. (Google AI Quantum, 2021).** *Quantum approximate optimization of non-planar graph problems on a planar superconducting processor.* Nature Physics 17, 332-336.  
  — Canonical "QAOA at hardware scale" experimental reference.

- **Pelofske, Bärtschi & Eidenbenz (2024).** *Scaling Whole-Chip QAOA for Higher-Order Ising Spin Glass Models on Heavy-Hex Graphs.* npj Quantum Information 10.  
  — 127-qubit whole-chip QAOA on IBM heavy-hex; noise resilience to p≈2-3.

- **Pelofske, Bärtschi & Eidenbenz (2023).** *Quantum Annealing vs. QAOA: 127 Qubit Higher-Order Ising Problems.* ISC HPC 2023.

- **Lotshaw, Humble, Herrman, Ostrowski & Siopsis (2022).** *Scaling of QAOA on superconducting qubit hardware.* Quantum 6, 870.  
  — IBM hardware QAOA scaling.

- **Vidal-Campos et al. (2023).** *QAOA Performance in Noisy Devices.* arXiv:2307.10149.

- **🔥 Chen et al. (2024).** *Noise-Aware Distributed Quantum Approximate Optimization Algorithm on Near-term Quantum Hardware.* IEEE QCE 2024, vol. 2, pp. 144-149. https://ieeexplore.ieee.org/document/10821083  
  — **THE MOST DIRECTLY COMPETING CONCURRENT PAPER. Must compare and contrast carefully.**

## Bucket 5 — Adjacent useful citations

- **Stein et al. (2024).** *A methodology to select and adjust quantum noise models through emulators.* EPJ Quantum Technology.  
  — Validates Qiskit fake-backend / Aer noise models against real IBM devices. **Direct justification for our use of fake-backend models.**

- **Quetschlich, Burgholzer & Wille (2023).** *MQT Predictor / Bench.* arXiv:2310.06889.  
  — ML-driven QPU + compilation-pass selection.

- **Giurgica-Tiron, Hindy, LaRose, Mari & Zeng (2020).** *Digital zero noise extrapolation for quantum error mitigation.* IEEE QCE 2020 / arXiv:2005.10921.  
  — ZNE — useful in discussion if our merge policy is positioned alongside error mitigation.

- **Bravyi, Sheldon, Kandala, McKay & Gambetta (2021).** *Mitigating measurement errors in multiqubit experiments.* PRA 103, 042605.  
  — Readout-error mitigation reference; relevant to what "per-fragment fidelity" does and does not capture.

---

## ⚠️ Differentiation concerns to address before submission

1. **Bisicchia et al. 2024** (arXiv:2411.16530) — Same authors as Cut&Shoot, "reliability-proportional split strategies and a calibration step." **Read this immediately to determine differentiation.**
2. **Chen et al. 2024** (QCE) — Noise-aware distributed QAOA. **Read carefully and contrast: their distribution might be across-circuit, ours is across-fragments.**
3. **MAESTROCUT** (Punch & Guha 2025) — Topology-aware shot allocator with variance-driven re-cutting. Concurrent overlapping motivation.

## Verification flags

- Tannu & Qureshi was ASPLOS 2019, not HPCA (corrected from my earlier prompt).
- Q-fid authorship, Pelofske 2023 venue, large-scale IBM QAOA 2024 arXiv ID, Stein 2024 first author — double-check before citing.
- MAESTROCUT and Fidelipart are recent preprints; confirm peer-review status.
