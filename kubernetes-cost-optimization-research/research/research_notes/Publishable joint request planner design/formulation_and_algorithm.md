# Formulation and algorithm for a cluster-aware, time-varying CPU request planner

Scope: the optimization model and solution algorithm for choosing a request r[i,b] for each workload i and time block b (1–6 h blocks over a week). The goal is the fewest billed node-hours, subject to a shortfall (chance) constraint, a churn or resize budget, and node-capacity packing. Context comes from the earlier novelty report (`research/reports/Kubernetes rightsizing paper novelty.md`). Sources were fetched on 2026-11-24. Items marked "(preprint)" have no confirmed peer-reviewed venue in what I read. Items marked "Inference" are my own derivations or judgments, not claims from a source.

## Q1. How prior work states the problem, which algorithms it uses, and what it guarantees

### Takeaway
All the prior papers fix item sizes and decide **placement** (provider side). The rigorous ones (Cohen et al.; Yan et al.) reduce a per-machine chance constraint to a deterministic **"mean + D(α)·sqrt(aggregate spread)"** capacity constraint, which is a monotone submodular function of the assignment. Simple Any-Fit heuristics then get constant-factor guarantees: 8/3 for any lazy algorithm, 9/4 for First-Fit, and a 2-approximation for offline local search. The systems papers (Verma PCP, Google, Coach) use percentile or N-sigma sizing with heuristic packing and prove nothing. The theorem-backed results (Wang et al.; Hong, Xie and Wang) are either (1+ε) online results under Gaussian assumptions or asymptotic O(√r) optimality gaps in a stochastic-process model.

### Cited Findings

**Cohen, Keller, Mirrokni and Zadimoghaddam, "Overcommitment in Cloud Services: Bin Packing with Chance Constraints" (arXiv 1705.09335, cs.DS, 2017; all authors Google)**, read from the full-text PDF:
- Base model (BPCC): binary x_ij (job j to machine i) and y_i (machine i purchased). Minimize Σ y_i subject to a per-machine chance constraint that the summed random usage Σ_j A_j x_ij stays within V·y_i with probability at least α. — [arXiv 1705.09335](https://arxiv.org/abs/1705.09335)
- Submodular reformulation (SMBP): `min Σ_i y_i  s.t.  Σ_j μ_j x_ij + D(α)·sqrt(Σ_j b_j x_ij) ≤ V y_i  ∀i`. The paper notes that this is monotone submodular in x and "captures the risk pooling effect." — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- Three instantiations of (b_j, D(α)):
  - **Independent Gaussian:** b_j = σ_j², D(α) = Φ⁻¹(α). The reformulation is *exact*. It extends approximately to non-Gaussian items via the CLT when machines hold many jobs, and exactly to radial distributions (citing Calafiore & El Ghaoui 2006).
  - **Hoeffding with bounded support [A̲_j, Ā_j]:** b_j = (Ā_j − A̲_j)², D(α) = sqrt(−0.5 ln(1−α)). This gives a *conservative* (feasible) solution only. The authors say it is "very conservative" but still yields good practical solutions.
  - **Distributionally robust over a known mean and diagonal covariance:** exact, with D₁(α) = sqrt(α/(1−α)) (a Cantelli/Chebyshev-type constant). It is converted to a second-order cone constraint as in Calafiore & El Ghaoui. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- Hardness: for bin packing with *general* monotone submodular capacity constraints, no algorithm can guarantee better than √N/ln N of optimal (Theorem 1, via Goemans et al. 2009 and Svitkina–Fleischer 2011). The special SMBP structure is what makes the problem tractable. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- Guarantees:
  - Any "lazy" online algorithm, including First-Fit and Best-Fit, is within **8/3** of optimal (Theorem 2). This falls to **2** when machines hold many jobs, and is asymptotically **4/3** in that regime (Corollary 1).
  - First-Fit is **9/4**-competitive for any arrival order (Theorem 4).
  - An offline **Local-Search** achieves 2·OPT + O(1) in at most N³ operations (Theorem 6).
  - The guarantees "do not depend on the factor D(α)."
  - The classical bin-packing PTAS does not carry over, because items have a 2-D (μ_j, b_j) requirement with no total order.
  - A practical variant buckets jobs by the ratio b_j/μ_j, so that "δ-similar" jobs are co-located.
  — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- Generalized constraint: `Σ μ_j x_ij + D(α)(Σ b_j x_ij)^p ≤ V y_i` for 0.5 ≤ p ≤ 1. This is still monotone submodular. p = 1 means no pooling, and p = 0.5 means full Gaussian pooling. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- Results: a 1.5–17% cost reduction depending on risk tolerance. With 72-core machines, savings are about 8–14% at 1% risk. The authors note that correlated VMs from one customer "are spread across different hosts to avoid strong correlation," which shows the independence assumption is propped up by placement policy. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)

**Yan et al., "Solving the Batch Stochastic Bin Packing Problem in Cloud: A Chance-constrained Optimization Approach" (arXiv 2207.11122; listed as SIGKDD 2022 Research Track; Microsoft authors)**:
- Containers of homogeneous services are scheduled in daily batches onto machines that may *already be non-empty*. The authors argue that "minimize machines used" is ill-defined for non-empty machines. They therefore define **Used Capacity at Confidence (UCaC)**, the used resource at a given probability, and approximate it as Gaussian, which they say is supported by traces. — [arXiv 2207.11122](https://arxiv.org/abs/2207.11122)
- Algorithms: an exact solver via an equivalent **cutting-stock** (column-style) variant, plus two heuristics, UCaC best fit and a bi-level heuristic. The abstract gives no approximation ratio. — [arXiv 2207.11122](https://arxiv.org/abs/2207.11122)

**Hong, Xie and Wang, "Near-Optimal Stochastic Bin-Packing in Large Service Systems with Time-Varying Item Sizes" (arXiv 2209.04123; DOI 10.1145/3626779, an ACM journal or proceedings version)**:
- Jobs arrive, have sizes that change over time as a Markov chain, and depart. The objective is the expected number of active servers in steady state, with a capacity-overrun risk. Their **Join-Requesting-Server** policy reduces design to a single-server problem and achieves an additive gap of **O(√r)** against an optimum of **Θ(r)**, where r scales the arrival rate. For constant job sizes this improves on the previous o(r). — [arXiv 2209.04123](https://arxiv.org/abs/2209.04123)

**Verma, Dasgupta, Nayak, De and Kothari, "Server Workload Analysis for Power Minimization using Consolidation" (USENIX ATC 2009, IBM India Research Lab)**, read from the full-text PDF:
- Each application's CPU distribution is replaced by an **envelope**. Given a tail probability P_B (for example 10%), the off-peak size **C_B** is the value exceeded with probability at most P_B, and **C_max** is the peak. **PCP** (Peak Clustering based Placement) clusters applications by the correlation of their *peak ranges*. Each server reserves C_B for every application, plus a shared buffer sized by the peak buffers (C_max − C_B) of the clusters it hosts. A sibling method, **CBP**, adds co-location constraints when Pearson correlation exceeds a cutoff (0.5 in their baseline). — [USENIX ATC 2009](https://www.usenix.org/legacy/events/usenix09/tech/full_papers/verma/verma.pdf)
- PCP uses about 20–40% less power than CBP, with significantly fewer violations. The paper offers heuristics only and no approximation guarantee. — [USENIX ATC 2009](https://www.usenix.org/legacy/events/usenix09/tech/full_papers/verma/verma.pdf)

**Bashir et al., "Take it to the Limit: Peak Prediction-driven Resource Overcommitment in Datacenters" (EuroSys 2021, Google)**, read from the full-text PDF:
- The **peak oracle** is PO(J, τ) = max over t in the future horizon of U(J, t), where U(J, t) = Σ_i U_i(t) is the machine's total usage. A greedy scheduler that uses the oracle is shown to be the most efficient safe policy. — [EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Predictors:
  - **borg-default**: a fixed fraction φ of the summed limits.
  - **RC-like** (after Resource Central): the *sum of per-task percentiles*, Σ_i perc_k(U_i), which gives no risk pooling.
  - **N-sigma**: a CLT/Gaussian estimate on the machine-level aggregate (mean + n·σ). Its configuration is n = 5 with 2 h warm-up and 10 h history.
  - **max predictor**: the maximum of N-sigma and RC-like. — [EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- Metrics: savings, (L(t) − P(J,t))/L(t). Violation rate, the fraction of intervals where P < PO. Violation severity, max(0, PO − P)/PO. A 24 h oracle horizon is within 5% of a 72 h oracle for more than 95% of tasks. Usable CPU capacity rose **10–16%** in deployment on about 12,000 machines. — [EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf); [Google Research](https://research.google/pubs/take-it-to-the-limit-peak-prediction-driven-resource-overcommitment-in-datacenters/)
- A later poster reports that this max predictor ("TITTL") has a 568% average prediction error and exceeds the limit 94% of the time, so it rarely overcommits. — reported in [EuroMLSys 2024 poster](https://thaleia-dimitradoudali.github.io/docs/2024_EuroMLSys_Poster_Georgia.pdf) (I did not verify this in the poster itself)

**Reidys et al., "Coach" (ASPLOS 2025, Microsoft/Azure; DOI 10.1145/3669940.3707226)**, read from the arXiv HTML:
- The day is split into **six 4-hour windows** by default. A random forest predicts **P95** utilization per resource per window, in 5% buckets. The guaranteed portion is the maximum prediction across windows. The oversubscribed portion per window is max(0, window prediction − guaranteed).
- Placement treats each window as a vector dimension, plus one dimension for the maximum, and extends Azure's rule-based multi-resource bin-packing allocator. There is no ILP and no formal guarantee. The design target is that oversubscribed resources are used "at most 5% of the time."
- The result is "up to ~26% more VMs," with CPU contention up by 1% and memory violations under 1%. — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)

**Earlier stochastic-bin-packing VM results**:
- Wang, Meng and Zhang (INFOCOM 2011) model consolidation as stochastic bin packing with Gaussian demand. Their online algorithm uses at most (1+ε)·OPT servers (as the abstract states it) and about 30% fewer servers than the benchmarks. — [IEEE Xplore 5935254](https://ieeexplore.ieee.org/document/5935254)
- Chen et al., "Effective VM Sizing in Virtualized Data Centers" (IM 2011), map each VM's stochastic load to a fixed **effective size** and claim O(1)-approximation for Poisson or normal loads. — [PDF](https://www.csie.ntu.edu.tw/~yysu/ipoem_im11.pdf)
- Breitgand & Epstein (IBM, INFOCOM 2012) extend this to risk-aware bandwidth oversubscription. — [IBM report](https://dominoweb.draco.res.ibm.com/reports/h-0312.pdf)

### Inferences
- Every result above is a **placement** problem with sizes fixed. In our setting the *size* (the request) is the decision, and placement is delegated to kube-scheduler and Karpenter. The closest formal hook is the SMBP constraint. Our planner's job is to choose additive per-item requests whose sum reproduces, or bounds, the submodular left-hand side (see Q5).
- Coach's guaranteed-plus-per-window structure is the nearest *temporal* template. It is also exactly "time-varying sizes as vector dimensions," and it is heuristic.

### Gaps
- I could not confirm the final peer-reviewed venue of Cohen et al. 1705.09335. I believe it appeared in *Operations Research* (2019), but did not verify this.
- I did not read the Yan et al. KDD paper beyond its abstract, so the exact cutting-stock model and instance sizes are unknown.
- I did not read Chen & Shen (INFOCOM 2014) in this pass. Its formulation should be taken from the earlier novelty report.

## Q2. Temporal and vector bin packing with time-varying sizes: hardness, approximations and tractable scale

### Takeaway
Treating each time block as a capacity dimension turns the per-node constraint into **d-dimensional vector bin packing** (d = blocks per week, 28 for 6 h blocks and 168 for 1 h blocks). Vector bin packing admits only approximations of about O(d) or O(ln d), so with this many dimensions worst-case guarantees are weak. Practical heuristics (First-Fit and norm-based Best-Fit) perform well on real traces. Exact methods for *temporal* bin packing rely on branch-and-price. A full joint ILP over thousands of workloads × 168 h × nodes is not tractable. Per-block or column-generation decompositions are.

### Cited Findings
- **Temporal bin packing** (each item occupies capacity during its own time window; minimize bins so capacity holds at every instant): Dell'Amico, Furini and Iori give polynomial-size and exponential-size formulations, lower and upper bounds, and a **branch-and-price** algorithm. — [Computers & OR 114 (2020), DOI 10.1016/j.cor.2019.104825](https://dblp.org/rec/journals/cor/DellAmicoFI20.html); [arXiv 1902.04925](https://arxiv.org/abs/1902.04925)
- **Vector bin packing** approximation: Chekuri & Khanna give a (1+ε)·d + O(ln(1/ε)) approximation. — [SICOMP PDF](https://chekuri.cs.illinois.edu/papers/vector-sicomp.pdf). A variant with varying bin sizes achieves (ln 2d + 1 + ε). — [arXiv 1011.5064](https://arxiv.org/pdf/1011.5064)
- **MinUsageTime dynamic vector bin packing** (minimize total bin-usage time, with items carrying d-dimensional sizes and active intervals) — Lee & Tang, NTU, [arXiv 2602.14704](https://arxiv.org/html/2602.14704) (preprint, Feb 2026). The bounds below are as cited in their survey:
  - Any-Fit cannot beat (μ+1)d, where μ is the max/min duration ratio.
  - No deterministic algorithm beats μ in one dimension.
  - First Fit achieves (μ+2)d+1.
  - Best Fit is unbounded.
  - Hybrid achieves O(√log μ), which is optimal in the clairvoyant setting.
  - On 4.55 M Azure 2020 requests with d = 4–5, **First Fit had the lowest mean ratio among non-clairvoyant algorithms**.
- Hong, Xie and Wang's time-varying-size model gives an asymptotic O(√r) gap (Q1). This is a stochastic-process result, not an offline approximation ratio. — [arXiv 2209.04123](https://arxiv.org/abs/2209.04123)
- Coach handles time-varying sizes by stacking per-window predictions as extra vector dimensions in a heuristic allocator. — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)

### Inferences (scale; my own estimates, not benchmarked)
- **Monolithic ILP size.** Take 2,000 workloads, 28 blocks of 6 h, and about 150 candidate nodes. Assignment variables x[i,n] alone number about 300k binaries. With block-dependent requests the knapsack rows number 150 × 28 = 4,200, each touching up to 2,000 variables. If requests are also decision variables chosen from K discrete levels, z[i,b,k] adds about 56k × K binaries and the products with x must be linearized, which gives millions of variables. This is not something to promise as "solved to optimality" with HiGHS or OR-Tools. Gurobi might find feasible solutions, but proving optimality at this size is unlikely because of bin-packing symmetry.
- **Tractable decompositions:**
  - (a) If nodes are elastic per block (the autoscaler adds and removes nodes each block), the problem separates by block into 28 *independent* 1-D bin-packing problems of about 2,000 items each. FFD or Best-Fit-Decreasing solve these in milliseconds, and the gap to the ⌈Σ r/V⌉ lower bound is typically one or two bins.
  - (b) For validation on *small* instances (≤ 100–200 pods, ≤ 28 blocks), a compact ILP or a CP-SAT model in OR-Tools is reasonable. Use it to report the heuristic's optimality gap, which is what reviewers want.
  - (c) If placement must stay fixed across blocks (pods do not move, as with in-place resize), the problem *is* temporal or vector bin packing with d = 28. A column-generation (Dell'Amico-style) master over node patterns, with a heuristic pricing problem, is the principled exact-ish route.
- **Block length acts as a complexity knob.** Fewer, longer blocks reduce d, which tightens the O(d) vector-packing bounds and cuts solver size. The cost is coarser tracking of the diurnal cycle. A sensitivity plot over block length (1, 2, 4, 6 h) is cheap and informative.

### Gaps
- I found no published benchmark of Gurobi, HiGHS or OR-Tools CP-SAT on bin packing at thousands of items × 168 periods. The scale statements above are engineering estimates and must be measured.
- I did not obtain the instance sizes or solve times from Dell'Amico et al.
- Classical 1-D FFD worst-case bounds (for example 11/9·OPT + 6/9, attributed to Dósa 2007) are from memory and were not re-verified in this session.

## Q3. Modelling the joint shortfall constraint across correlated workloads on one node

### Takeaway
Production systems use **Gaussian / N-sigma on the aggregate** (Google N-sigma, Microsoft UCaC), **sums of per-item percentiles** with no pooling (Resource Central, RC-like), or **per-window high percentiles** (Coach P95). The OR literature offers a ladder of options:
- an exact Gaussian SOC constraint;
- a distribution-free Cantelli constant, sqrt(α/(1−α));
- Hoeffding with bounded support;
- scenario or sample-average approximation (SAA) with sample-size theory;
- Poisson approximation for Bernoulli-like bursty items.

Effective-size approaches are provably good for Poisson or normal items but **provably bad (Ω(α^{-1/2})) for Bernoulli items**. That matters for spiky CPU.

### Cited Findings
- **Gaussian / SOC (exact under independence or known covariance):** μ_J + Φ⁻¹(α)·σ_J ≤ V. **Distributionally robust over mean and covariance:** the constant becomes sqrt(α/(1−α)). **Hoeffding:** sqrt(−0.5 ln(1−α)) with range² as the spread. — [Cohen et al. arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- **Google** uses N-sigma on machine aggregate usage, a Gaussian/CLT assumption that the authors themselves say "may not apply" because tasks of a job are correlated. They take the max with the sum of per-task percentiles as a hedge. — [Bashir et al. EuroSys 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)
- **Microsoft (Azure first-party containers)** approximates Used Capacity at Confidence as Gaussian and calls this trace-supported. — [Yan et al. arXiv 2207.11122](https://arxiv.org/abs/2207.11122). **Microsoft Resource Central** (as characterized by Bashir et al.) predicts the machine peak as the sum of per-VM percentiles. — [EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf). **Coach** uses per-window P95 random-forest predictions summed in the allocator. — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)
- **Effective size and its limits:** Kleinberg, Rabani and Tardos (STOC 1997) introduced effective-bandwidth-based stochastic bin packing. For Bernoulli items they gave an O(1/ε) approximation when bin size or overflow probability is relaxed, and noted that no direct use of effective bandwidth suffices. Goel & Indyk gave a PTAS for Poisson and exponential items and a QPTAS for Bernoulli items. For Poisson or normal items an effective-size O(1)-approximation exists, but **any effective-size algorithm has an Ω(α^{-1/2}) ratio for Bernoulli items**. Li & Yuan's Poisson approximation gives a 3-approximation with only bin size relaxed. These summaries come from secondary sources. — [Kleinberg et al. (ACM DL)](https://dl.acm.org/doi/pdf/10.1145/258533.258661); [Li & Yuan, STOC 2013](https://dl.acm.org/doi/10.1145/2488608.2488731); [arXiv 2308.13512 (Euro-Par 2023, RPAP for Bernoulli items)](https://arxiv.org/abs/2308.13512)
- **Effective VM sizing** (a fixed effective size per VM, O(1)-approximation for Poisson or normal loads). — [Chen et al. IM 2011](https://www.csie.ntu.edu.tw/~yysu/ipoem_im11.pdf)
- **Scenario approach / SAA:** for convex problems, Campi & Garatti bound the probability that the scenario solution violates the chance constraint by a binomial tail B(n−1; ε, N), and the bound is tight. De Loera et al. extend the sampling results to mixed-integer variables. Luedtke & Ahmed give sample-size bounds for non-convex (Lipschitz) problems, but only for a perturbed problem. Scenario approximation "lacks strong guarantees on solution quality." — [arXiv 1812.07066](https://arxiv.org/pdf/1812.07066); [De Loera et al., arXiv 1504.00076](https://arxiv.org/abs/1504.00076v2)
- **Correlation in practice:** Verma et al. found significant positive correlation among applications in one suite and showed that peaks, not whole-series correlation, are what matter for co-location (PCP vs CBP). — [USENIX ATC 2009](https://www.usenix.org/legacy/events/usenix09/tech/full_papers/verma/verma.pdf). Cohen et al. rely on placement heuristics that *spread* correlated VMs to justify independence. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)

### Inferences (recommended modelling choice)
- **Primary model:** a block-conditional Gaussian with covariance. For block b, let μ[i,b] and σ[i,b] be the forecaster's conditional mean and the residual spread (or a conformal-calibrated quantile). Conditioning on the block removes most of the *diurnal* co-movement, which is the correlation that breaks Gaussian pooling. The remaining residual correlation ρ is estimated per pair of services, or per workload class to keep the matrix small. The node constraint is μ_J + z_α·sqrt(1ᵀΣ_J1) ≤ V. This is the SMBP constraint with full covariance, as in Cohen et al.'s exact Gaussian case.
- **Robustness modes, reported as an ablation:**
  - (i) a Cantelli constant sqrt(α/(1−α)), the distribution-free bound under mean and covariance (from Cohen et al.);
  - (ii) empirical **scenario checking**: replay the actual residual vectors of the training weeks on each planned node set and count violations. This is the scenario or SAA flavour and needs no distributional assumption;
  - (iii) no pooling (a per-workload quantile, RC-like) as the conservative baseline.
- **Bursty or on-off workloads** are Bernoulli-like, which is exactly where effective sizes fail. Flag them, for example by a high coefficient of variation or bimodality, and give them per-item quantile requests instead of pooled ones. This rule has a theoretical justification in the Ω(α^{-1/2}) lower bound above.
- **Copulas:** I found no production system using copulas for this purpose. They add estimation burden without an obvious payoff over scenario replay. Mention them, but do not build on them.

### Gaps
- **No Alibaba source** describing the chance-constraint model used in production was found in this session. Search further, for example in Alibaba overcommit papers or Fuxi descriptions, before claiming "Alibaba uses X."
- The Kleinberg–Rabani–Tardos and Goel–Indyk results above are taken from secondary summaries (Li & Yuan; arXiv 2308.13512), not from the original papers.

## Q4. Making the request the decision variable when kube-scheduler and Karpenter do placement

### Takeaway
The most defensible design is **placement-agnostic requests with a placement-robust safety guarantee, evaluated under a faithful simulation of the real scheduler and autoscaler**. Do not co-optimize node affinity. The planner should not need to control placement for its requests to be safe. Node savings then come from unmodified Karpenter or Cluster Autoscaler consolidation acting on lower summed requests, and are measured, not assumed.

### Cited Findings
- Node autoscalers provision and consolidate on **declared requests, not usage**. Karpenter deletes a node only when its pods fit in free capacity elsewhere, and it never resizes pods. — novelty report, citing [Kubernetes docs](https://kubernetes.io/docs/concepts/cluster-administration/node-autoscaling/) and [Karpenter docs](https://karpenter.sh/docs/concepts/disruption/)
- In-place pod resize is GA in v1.35. VPA's InPlaceOrRecreate mode falls back to eviction when a resize is infeasible, and in-place updates are only "best-effort disruptionless." — [Kubernetes blog](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-Pod-resize-ga/); [kubernetes/autoscaler#7722](https://github.com/kubernetes/autoscaler/issues/7722)
- Placement-side precedent: Cohen et al. depend on spreading correlated VMs, and PCP explicitly clusters by peaks. Both *control* placement. — [arXiv 1705.09335](https://arxiv.org/pdf/1705.09335); [USENIX ATC 2009](https://www.usenix.org/legacy/events/usenix09/tech/full_papers/verma/verma.pdf)
- KWOK reproduces scheduler and autoscaler logic without running containers, so it can serve as the validation layer. — novelty report, citing [arXiv 2608.06987](https://arxiv.org/pdf/2608.06987)

### Inferences (the three options compared)
1. **Assume a placement model (simulate kube-scheduler and Karpenter):**
   - *Pro:* it is honest about the actual mechanism, and every result is checkable in KWOK.
   - *Con:* the planner's safety then depends on a placement it does not control. The default scoring (LeastAllocated or spread) behaves differently from MostAllocated, which bin-packs.
   - *Use:* as the **evaluation model** and to compute node-hours, not as a safety assumption.
2. **Co-optimize placement hints (affinity or anti-affinity):**
   - *Pro:* it could recover provider-side gains such as PCP and Coach.
   - *Con:* it fights the scheduler and Karpenter, creates unschedulable pods and fragmentation, and makes the contribution a scheduler, which is a crowded area. Reviewers would ask why not write a scheduler plugin.
   - *Use:* at most as an optional extension that uses *soft* anti-affinity for highly correlated pairs only.
3. **Compute requests, then rely on consolidation (recommended):** make requests safe *under any placement satisfying a mild condition*, and let consolidation harvest the savings. This is defensible only with a guarantee that holds without placement control. Q5's pooling lemma provides one.
- **Node-freeing path:** in-place shrink lowers summed requests on existing nodes, but freeing a node still needs Karpenter consolidation to evict or reschedule. The planner's objective should therefore include a churn or eviction term, and the evaluation must report consolidation evictions, as the novelty report already demands.

### Gaps
- I did not fetch kube-scheduler NodeResourcesFit scoring-strategy docs (LeastAllocated, MostAllocated, RequestedToCapacityRatio) in this session. Cite them directly when writing.

## Q5. Simplest algorithm with a clean theoretical insight

### Takeaway
I recommend **"pooled request allocation"**: per-workload requests that are the *Euler (marginal-risk) decomposition* of the node-level Gaussian/SMBP constraint, with a **pooling-level parameter S** that makes them safe under *any* placement whose nodes reach a minimum diversification. Pair it with a **per-workload churn-budgeted segmentation DP**, coupled across workloads by **block prices from a Lagrangian / fluid relaxation**. This gives three provable statements: a placement-robust safety lemma, a closed-form savings ratio versus independent rightsizing, and an exact decomposition under elastic node supply. The derivations below are mine. They follow from Cohen et al.'s SMBP constraint, but **no source states them in this request-side form**, so they need checking and a literature sweep for prior art. Euler or risk-contribution allocation is a standard idea in finance (Tasche), which I did not cite here.

### Cited Findings (building blocks)
- SMBP node constraint, Σμ + D(α)·sqrt(Σ b), which is exact under Gaussian assumptions and distributionally robust with D = sqrt(α/(1−α)). Lazy, First-Fit or Best-Fit packing is within 8/3, or 9/4 for First-Fit. — [Cohen et al. arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)
- The p-family Σμ + D(Σb)^p for p from 0.5 (pooling) to 1 (no pooling) remains submodular. — [Cohen et al.](https://arxiv.org/pdf/1705.09335)
- Coach's guaranteed-plus-per-window structure, with blocks of about 4 h, is the empirical temporal template. — [arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)
- Bashir et al.'s violation-rate and severity metrics should be reused for comparability. — [EuroSys 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)

### Inferences: proposed formulation

**Data.** Workloads i = 1..n and blocks b = 1..B (B = 168/L for block length L). The forecaster with conformal calibration gives μ[i,b], σ[i,b], and a residual correlation ρ. Node capacity is V (allocatable CPU), and the price is c per node-hour.

**Decisions.** Requests r[i,b] ≥ 0. Implicitly, node count N_b, produced by the scheduler and autoscaler.

**Problem (P).**
```
min   c·L·Σ_b N_b(r_·b)  +  γ·Σ_i Σ_b 1[r_{i,b} ≠ r_{i,b-1}]
s.t.  (safety)  for every node set J that the scheduler can form in block b:
                Σ_{i∈J} μ_ib + z_α·sqrt(Σ_{i,k∈J} ρ_ik σ_ib σ_kb) ≤ V   whenever Σ_{i∈J} r_ib ≤ V
      (churn)   Σ_b 1[r_{i,b} ≠ r_{i,b-1}] ≤ K_i  ∀i
      (floor)   r_ib ≥ μ_ib  (and memory: r_ib ≥ per-item quantile, no pooling)
```
N_b(r) is the bin count that FFD (or the simulated scheduler and Karpenter) produces from item sizes r_·b.

**Lemma 1 (placement-robust pooled requests).** Fix a block, drop b, and assume independence for clarity. Set
`r_i(S) = μ_i + z_α·σ_i²/S` for a pooling level S > 0. Suppose a node set J satisfies the scheduler's additive check Σ_{i∈J} r_i ≤ V and is *S-diversified*, meaning sqrt(Σ_{i∈J} σ_i²) ≥ S. Then μ_J + z_α·σ_J ≤ μ_J + z_α·σ_J²/S = Σ r_i ≤ V. So the Gaussian chance constraint holds, and so does the distribution-free one with z replaced by sqrt(α/(1−α)).
- *Proof sketch:* σ_J ≤ σ_J²/S if and only if σ_J ≥ S.
- With covariance, use `r_i = μ_i + z·(Σσ)_i·…/S`, where (Σσ)_i = Σ_k ρ_ik σ_i σ_k. The sum is then z·σ_J²/S again, so the lemma still holds. These are the Euler contributions of the standard deviation.
- *Endpoints:* **S → per-item σ_i recovers independent per-workload rightsizing** (r_i = μ_i + zσ_i, safe for every placement, including a node holding one pod). S = σ_J for the realised node gives the exact SMBP. S is thus a single knob that interpolates between no pooling and full pooling, mirroring Cohen et al.'s p-family but on the *request* side.
- *Residual risk:* a node that is *not* S-diversified, for example one holding a single big pod, is unprotected. The fix is a per-item cap `r_i ≥ μ_i + z·σ_i·min(1, σ_i/S)`, or enforcing diversification by node size. Real nodes hold tens of pods, so the condition is checkable post hoc in the simulator. Report the fraction of node-blocks that violate S-diversification.

**Proposition 2 (savings versus independent rightsizing; fluid regime).** Ignoring integrality, the total requested CPU is Σμ + z·Σσ_i²/S, against Σμ + z·Σσ_i for independent rightsizing. The buffer ratio is (Σσ_i²/S)/(Σσ_i). For m statistically similar pods per node (σ_i ≈ σ, S = √m·σ), it equals **1/√m**: the classic risk-pooling √m law, now achieved through requests. This gives a falsifiable prediction: **joint planning's gain over independent rightsizing grows like (1 − 1/√m)·z·Σσ / V nodes**. It is large when residual spread σ dominates the mean, and vanishes when forecasts are accurate. It is easy to plot on Google 2019 and Alibaba 2018.

**Proposition 3 (exact decomposition under elastic nodes).** If the autoscaler can set N_b independently per block and integrality is ignored (N_b ≈ Σ_i r_ib / V), the objective is separable across workloads given S. Problem (P) then splits into n independent problems:
`min_{r_i·} Σ_b (cL/V)·r_ib + γ·switches`, with r_ib ≥ μ_ib + zσ_ib²/S_b and at most K_i switches.
Each is an **optimal piecewise-constant upper envelope with ≤ K_i segments**, solved exactly by dynamic programming in O(K_i·B²) per workload. That is trivial for B = 168. The cost of a segment [s, e] is (e−s+1)·max_{b∈[s,e]} lowerbound_ib.
- *Insight:* under elastic supply, **cross-workload coupling enters only through S_b (pooling) and integrality**. If supply is *not* elastic (minimum nodes, reserved capacity, consolidation lag), the objective becomes a max or step function over blocks, and Lagrangian prices λ_b on the per-block capacity rows re-couple the workloads. The subgradient update λ_b ← λ_b + η·(Σ_i r_ib − capacity_b) keeps each subproblem a weighted DP. This is the "simplest algorithm with a clean result": a DP per workload plus a price vector over blocks.
- Optionally, choose S_b per block by a 1-D search, re-running FFD or the KWOK simulator to read N_b.

**Algorithm summary (what goes in the paper):**
1. The forecaster gives conformal-calibrated μ[i,b] and σ[i,b].
2. For each block, compute pooled lower bounds ℓ[i,b] = μ + z·σ²/S_b, or the Euler contribution with covariance. Bursty or Bernoulli-like workloads and memory get unpooled quantiles.
3. For each workload, run the segmentation DP with budget K_i and block prices λ_b. Iterate λ by subgradient if supply is non-elastic.
4. Pack each block with FFD, or the scheduler simulator, to get N_b. Report node-hours.
5. Validate the gap against a CP-SAT/ILP (or column generation) optimum on small instances, and against the ⌈Σ r/V⌉ lower bound at scale.

Complexity: O(n·B·log) to compute the bounds, O(Σ_i K_i·B²) for the DPs, and O(B·n log n) for FFD per iteration. That is linear in n and seconds at n = 10⁴ and B = 168. This is an inference and still needs measurement.

**Reviewer-facing positioning.**
- Lemma 1 and Proposition 2 are a *request-side analogue* of Cohen et al.'s SMBP risk pooling. Cohen et al. pool by choosing placement. We pool by choosing additive requests that remain safe under any sufficiently diversified placement.
- Proposition 3 explains *when* joint planning beats independent planning: pooling, integrality and non-elastic supply. That turns the headline claim, that independent rightsizing leaves X% on the table, into a predicted quantity rather than an empirical surprise.
- Be explicit that this is not a new bin-packing primitive. The approximation story inherits from FFD and SMBP (8/3 or 9/4) once requests are fixed. For the fixed-placement (in-place resize, no reschedule) variant, the packing is d-dimensional vector bin packing with only O(d)-type worst-case bounds (Chekuri–Khanna), which motivates using short horizons and few blocks.

### Gaps
- Lemma 1 and Propositions 2–3 are **my derivations, not published results**. They need a proof check and a prior-art search, for example "Euler allocation" or "risk contribution" with "bin packing" or "overcommit", and "effective size allocation" in the network-calculus or effective-bandwidth literature, which may contain an equivalent decomposition.
- **CPU semantics:** CPU usage above the request is not a failure in Kubernetes; usage can borrow idle node CPU up to the limit. The "shortfall" that matters is node-level contention. Lemma 1 protects exactly that. Per-pod request shortfall P(U_i > r_i) will be *higher* under pooled requests than under independent rightsizing by construction. The paper must define its SLO at node level, or report both, or reviewers will object. I did not find a source quantifying the latency impact of usage above request with a fixed limit; the real-cluster experiment must measure it.
- No published runtime benchmark backs the "seconds at 10⁴ workloads" estimate.
