# Pooled requests turn complementarity into freed nodes

> Historical investigation. See the [active paper algorithm plan](../design/paper-algorithm-plan.md) for the adopted study.

The publishable paper should make one claim. **Per-workload CPU requests can be computed so that unmodified kube-scheduler and Karpenter (or Cluster Autoscaler) packing captures the risk-pooling savings that provider-side overcommit systems get by controlling placement.** The paper should prove this in a simple model, measure it on public traces, and realize it on a real cluster through in-place resize. The design has six parts. The core is a request-side version of Cohen et al.'s chance-constrained bin-packing constraint: each workload gets a "pooled" request μ + z·σ²/θ, where θ is a pooling level. Above it sits a per-workload segmentation dynamic program that turns those bounds into a churn-limited weekly schedule, with Lagrangian block prices when node supply is not elastic. A node-level scenario check and a conformal offset act as the assumption-free backstop. The forecasting layer is deliberately cheap, a weekly analogue plus a quantile GBM, wrapped in two-level adaptive conformal calibration with resets gated by CPU-per-request drift. Actuation shrinks requests in place and lets Karpenter consolidation evict and repack, while a mutating admission webhook stops recreated pods from reverting to template-sized requests. The theory reviewers will value is three short results: a placement-robust safety lemma, a closed-form √m savings law, and an exact decomposition under elastic supply. **All three are the author's own derivations. They appear in no source read for this report, they need a proof check and a prior-art search, and I found and correct one error in the draft derivation below.** The minimal workshop paper is the opportunity study, the pooled rule, one trace-driven node-hour result and a small in-place-resize-plus-consolidation measurement, sized for HotCloudPerf's 3–5 page format around late January 2027. The full conference paper adds the conformal and drift layers, a second trace, an exact-solver optimality gap, a real Karpenter cluster and the full baseline set, aimed at Middleware or SoCC in mid-2027.

## The paper's single idea is request-side risk pooling

Every rigorous precedent fixes item sizes and decides placement. Cohen et al. (all Google authors) rewrite a per-machine chance constraint as the deterministic constraint Σμ_j + D(α)·sqrt(Σb_j) ≤ V, which is **monotone submodular and "captures the risk pooling effect"**. They then show that any lazy online packer is within 8/3 of optimal, First-Fit within 9/4, and that the guarantees "do not depend on the factor D(α)" ([arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)). Verma et al. cluster applications by correlated peaks ([USENIX ATC 2009](https://www.usenix.org/legacy/events/usenix09/tech/full_papers/verma/verma.pdf)). Google's overcommit work predicts machine-level peaks and gained **10–16% usable CPU on about 12,000 machines** ([EuroSys 2021](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)). Coach stacks six 4-hour P95 predictions as vector dimensions in Azure's allocator to host **up to about 26% more VMs**, with no ILP and no formal guarantee ([arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)). In a tenant's Kubernetes cluster none of these levers exists. Node autoscalers provision and consolidate on declared requests, and Karpenter removes a node only when a scheduling simulation finds that its pods fit elsewhere ([Karpenter docs](https://karpenter.sh/docs/concepts/disruption/)). Industry tools already sell per-workload time-varying requests. CAST AI forecasts up to 3 days ahead with a fixed 15% buffer ([CAST AI docs](https://docs.cast.ai/docs/workload-autoscaling-configuration)), and Kubex applies peak and off-peak plans but "never touches the nodes themselves" ([Kubex blog](https://kubex.ai/blog/kubernetes-resource-optimization-platforms/)). The open slot is therefore narrow and clean. **Choose additive per-pod requests whose sums reproduce, or safely bound, the submodular node constraint, so that the tenant gets pooling without owning the scheduler.**

The contribution sentence should read approximately as follows. *"We show that per-workload rightsizing leaves risk-pooling savings unharvested because node autoscalers pack on additive requests. We derive pooled requests that remain safe under any sufficiently diversified placement, plan them as churn-limited weekly schedules, and apply them by in-place resize under unmodified Karpenter consolidation, recovering X% of node-hours beyond independent per-workload forecasting at an equal node-overflow rate."* That sentence answers Levin and Redell's first test, "Can you state the new idea concisely?" ([SOSP advice](https://uist.acm.org/uist2002/files/SOSPadvice.txt)). It also makes conformal calibration and drift detection supporting machinery rather than co-equal claims, which defuses the "bag of tricks" objection.

## Formulation: a chance-constrained request schedule with churn

### Notation and problem

Let workloads be i = 1..n and blocks b = 1..B over a week. B = 168/L for block length L hours, so L = 6 gives B = 28. A node has allocatable CPU V and costs c per node-hour. The forecasting layer supplies, per workload and block, a centre μ_ib (the median of the block-level target, the block's p95 of 5-minute usage) and a calibrated spread σ̂_ib. The decision is the request r_ib. The node count N_b(r_·b) is not a decision. It is whatever the scheduler and autoscaler produce from the item sizes r_·b, which is FFD in the analysis and a KWOK or Karpenter simulation in the evaluation. Let J ⊆ {1..n} denote the set of pods on one node in one block, and let ε be the node-overflow budget.

$$
\begin{aligned}
\textbf{(P)}\quad \min_{r}\;& c\,L \sum_{b=1}^{B} N_b(r_{\cdot b}) \;+\; \gamma \sum_{i}\sum_{b} \mathbf{1}[r_{ib}\neq r_{i,b-1}] \;+\; \eta\, E(r)\\
\text{s.t.}\;& \Pr\Big(\textstyle\sum_{i\in J} U_{ib} > V\Big) \le \varepsilon \quad \forall b,\ \forall J \text{ the scheduler can form with } \textstyle\sum_{i\in J} r_{ib}\le V \quad\text{(node overflow)}\\
& \Pr(U_{ib} > r_{ib}) \le \bar\varepsilon_i \ \text{ or } r_{ib} \ge q_{i,b}(1-\bar\varepsilon_i) \ \text{for bursty } i \quad\text{(per-workload floor)}\\
& \textstyle\sum_b \mathbf{1}[r_{ib}\neq r_{i,b-1}] \le K_i \quad \forall i \quad\text{(churn budget; cyclic, } b=0 \equiv B)\\
& \mu_{ib} \le r_{ib} \le V - o \quad\text{(usage floor; infeasible-resize guard, } o = \text{DaemonSet and system overhead)}
\end{aligned}
$$

Here E(r) counts consolidation evictions, the disruption term the earlier novelty work said the paper must model. Under a deterministic-equivalent model the overflow row becomes the SMBP constraint with full covariance, μ_J + z·sqrt(1ᵀΣ_J1) ≤ V, which Cohen et al. show is exact for Gaussians. It becomes distribution-free if z is replaced by the Cantelli constant κ(ε) = sqrt((1−ε)/ε) ([arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)). The paper should present the Gaussian form for intuition and the Cantelli and empirical-scenario forms as the robustness modes.

### Why the SLO must be stated at node level

CPU above the request is not a failure in Kubernetes. A pod borrows idle node CPU up to its limit, and resizing requests while limits are unset changes only cpu.weight and the scheduling footprint, not the throttling quota ([KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md); [resize docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)). The harm happens when the node runs out, so the primary constraint is node overflow. **Per-pod exceedance P(U_i > r_i) will be higher under pooled requests than under independent rightsizing, by construction.** The paper must say so up front and report both metrics, or a reviewer will read the per-pod number as a regression. The overflow metric should reuse Bashir et al.'s violation rate and severity so it is comparable with prior work. The real cluster must then show that it tracks p99 latency, which is how EuroSys 2021 defended its proxy (a correlation of 0.42 raw and 0.95 bucketed against p99 scheduling latency) ([EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)).

## Three derived results give reviewers the theory, but none is verified

> **Status label for this whole section: AUTHOR'S OWN UNVERIFIED DERIVATIONS.** Lemma 1 and Propositions 2–3 were derived during this research from Cohen et al.'s SMBP constraint. No source read states them in request-side form. Before any of them appears in a manuscript, each needs (a) an independent proof check and (b) a prior-art search. The specific threats are Chen et al.'s "effective VM sizing" ([IM 2011](https://www.csie.ntu.edu.tw/~yysu/ipoem_im11.pdf)), Euler or risk-contribution allocation in finance (Tasche), and effective-bandwidth admission control (Kelly; Kleinberg, Rabani and Tardos, [STOC 1997](https://dl.acm.org/doi/pdf/10.1145/258533.258661)). Any of these could contain an equivalent decomposition. The extensions marked "new in this report" were written for this report and are less checked still.

### Lemma 1: pooled requests are safe under any diversified placement

Fix a block and assume independent residuals. Pick a pooling level θ > 0 and set

$$ r_i(\theta) = \mu_i + z\,\frac{\sigma_i^2}{\theta}. $$

Call a node set J **θ-diversified** if σ_J := sqrt(Σ_{i∈J} σ_i²) ≥ θ. If J passes the scheduler's additive fit check Σ_{i∈J} r_i ≤ V and is θ-diversified, then

$$ \mu_J + z\,\sigma_J \;\le\; \mu_J + z\,\frac{\sigma_J^2}{\theta} \;=\; \sum_{i\in J} r_i \;\le\; V, $$

because σ_J ≤ σ_J²/θ exactly when σ_J ≥ θ. So the Gaussian chance constraint holds, and with z → κ(ε) the Cantelli bound holds too. The algebra is two lines, and I have rechecked it. The single knob θ interpolates between regimes. With θ ≤ min_i σ_i, every non-empty node is diversified, so the rule is safe for every placement, and its buffer z·σ_i²/θ ≥ zσ_i is at least as conservative as independent rightsizing. As θ grows the buffers shrink toward full pooling. This mirrors Cohen et al.'s p-family Σμ + D(Σb)^p, which runs from p = 1 (no pooling) to p = 0.5 (full Gaussian pooling) ([arXiv 1705.09335](https://arxiv.org/pdf/1705.09335)), but it does so on the request side.

**Correction to the draft derivation.** The research notes proposed protecting non-diversified nodes with a per-item floor r_i ≥ μ_i + z·σ_i·min(1, σ_i/θ). That floor equals μ_i + z·σ_i²/θ whenever σ_i ≤ θ, so it adds nothing in exactly the case it was meant to cover. On a node with σ_J < θ, the pooled buffer zσ_J²/θ falls short of zσ_J by the factor σ_J/θ. The node is then protected only at an effective z' = z·σ_J/θ. The honest treatment has three parts. Choose θ_b as a low quantile, for example the 5th–10th percentile, of the realized σ_J over full node-blocks in the replay. Report the **diversification-ratio distribution σ_J/θ** and the implied z' per node-block. Rely on the node-level scenario check described below as the assumption-free backstop. Real nodes hold tens of pods, so the ratio is usually above 1, but that is an empirical claim to measure, not to assume.

**Correlation, new in this report.** The notes state that the covariance case goes through with Euler contributions (Σ_k ρ_ik σ_iσ_k)/θ. That is true only if the sum runs over the *realized* co-located set J, which the planner does not know before placement. The placement-independent property therefore holds only for independent residuals. Two mechanisms rescue the most important correlated case, replicas of one Deployment behind a load balancer. First, enforce at most k_g replicas of group g per node with topologySpreadConstraints or anti-affinity. Second, give each replica the buffer z·k_g·σ_g²/θ. With n_g ≤ k_g fully correlated replicas on a node, the group's variance is (n_gσ_g)² ≤ n_g·k_g·σ_g², which is exactly what their summed buffers supply. Lemma 1 then holds with independence assumed only *across* groups. Block-conditioning on the forecast should remove most diurnal co-movement between groups. Whether it does is the first pilot measurement in the build order, because the notes found **no published estimate of residual correlation among co-located containers** in Google 2019 or Alibaba v2018.

**Bursty items.** Any effective-size algorithm has an **Ω(α^{-1/2}) approximation ratio for Bernoulli-like items** (Goel and Indyk, as summarized by Li and Yuan, [STOC 2013](https://dl.acm.org/doi/10.1145/2488608.2488731); [arXiv 2308.13512](https://arxiv.org/abs/2308.13512)). The planner should therefore flag on-off workloads, by high coefficient of variation or bimodality, and give them unpooled per-item quantiles. This rule has a theoretical justification and should be stated as such.

### Proposition 2: savings follow a √m law

Ignore integrality. Total requested CPU is Σμ + z·Σσ_i²/θ under pooling, against Σμ + z·Σσ_i under independent per-workload quantiles. With m statistically similar pods per node and θ = √m·σ, the buffer ratio is **1/√m**, the classical risk-pooling law delivered through requests. The prediction is falsifiable. Joint planning beats independent rightsizing by about (1 − 1/√m)·z·Σσ_i/V nodes, so the gain is large when forecast residuals are wide relative to the mean and vanishes when forecasts are accurate. **Plotting predicted against measured gain, per cell and per block, is the single most valuable theory-meets-data figure in the paper.** It turns "independent rightsizing leaves X% on the table" from an empirical surprise into a predicted quantity.

### Proposition 3: elastic supply decomposes the problem exactly

If the autoscaler can set N_b freely each block and integrality is relaxed (N_b ≈ Σ_i r_ib/V), the node-hour term becomes (cL/V)·Σ_i Σ_b r_ib. Given θ_b, problem (P) then splits into n independent problems. Each workload's problem is a minimum-cost piecewise-constant upper envelope of its lower bounds ℓ_ib with at most K_i segments. A dynamic program solves it exactly in O(K_i·B²), and in O(K_i·B³) if the cyclic wrap-around is handled by trying every rotation, which is still trivial at B = 28. The insight is that **cross-workload coupling enters only through θ (pooling), integrality, and non-elastic supply**. When supply is not elastic, because of minimum node counts, reserved capacity or consolidation lag, a Lagrangian price λ_b on each block's capacity row re-couples the workloads. Each subproblem stays a weighted DP, and a subgradient step updates λ. The paper must say plainly that **this is not a new bin-packing primitive**. Once requests are fixed, the packing guarantee is inherited from FFD and SMBP (8/3 for lazy packers, 9/4 for First-Fit). If pods may not move between blocks, the packing becomes d-dimensional vector bin packing with d = B. Its worst-case bounds are only of order d (Chekuri and Khanna give (1+ε)d + O(ln 1/ε)) ([SICOMP PDF](https://chekuri.cs.illinois.edu/papers/vector-sicomp.pdf)), which argues for few, long blocks.

## The algorithm is a DP per workload, a price per block, and a scenario backstop

The complete planner is short enough to state in full. The offline part runs weekly or daily, and the online part runs every block.

```text
PLAN(history H, deploy events D, budgets ε, K_i, γ):
  # 1. Uncertainty layer (Section 5)
  for each workload i, block b:
      μ_ib        ← median forecast (weekly analogue; qGBM secondary)
      q_ib        ← calibrated quantile at level 1 − α_{i,h(b)}      # per-workload ACI state
      σ̂_ib        ← (q_ib − μ_ib) / z_eff                            # conformal-calibrated spread
      bursty_i    ← CV_i > c* or bimodal(i)
  # 2. Pooled lower bounds (Lemma 1)
  for each block b:
      θ_b ← low quantile of realized σ_J over full node-blocks (last replay), or 1-D search on N_b
      for each i:
          ℓ_ib ← q_i,b(1 − ε̄_i)                          if bursty_i
                 μ_ib + z_eff · k_g(i) · σ̂_ib² / θ_b       otherwise     # k_g = max replicas/node
          ℓ_ib ← clip(max(ℓ_ib, μ_ib, usage_floor_i), upper = V − o)
  # 3. Schedule each workload, couple via block prices (Prop. 3)
  λ ← 0
  repeat T times:
      for each i:  r_i· ← SEGMENT_DP(ℓ_i·, w_b = cL/V + λ_b, K_i, γ)
      for each b:  N_b ← PACK(r_·b)                       # FFD, or KWOK/Karpenter simulator
      if supply non-elastic:  λ_b ← max(0, λ_b + step·(Σ_i r_ib − Cap_b))
  # 4. Assumption-free backstop (scenario / CPP check)
  for each b, each node n in PACK(r_·b):
      draw M scenarios: μ_·b + residual vectors resampled jointly by day-block bootstrap
      if overflow frequency on n > ε_eff:  raise ℓ for top Euler contributors on n; goto 3
  return r

SEGMENT_DP(ℓ_1..B, w_1..B, K, γ):                          # min-cost upper envelope, ≤ K segments
  M[s,e] ← max_{s≤b≤e} ℓ_b ;  W[s,e] ← Σ_{b=s..e} w_b       # O(B²) tables
  F[0][0] ← 0 ; F[0][e>0] ← ∞
  F[k][e] ← min_{1≤s≤e} F[k−1][s−1] + W[s,e]·M[s,e] + γ
  return argmin_{k≤K} F[k][B]   (cyclic: repeat for each rotation, or anchor a boundary at the trough)

ONLINE(each block b):
  observe block p95 usage u_ib and node usage
  per-workload ACI:  α_i,h ← α_i,h + γ_aci·(ε̄_i − 1[u_ib > r_ib])   # delayed by horizon h
  node-level ACI:    z_eff ← adjust so realized node-overflow rate tracks ε
  on deploy event for i:  test CPU-per-request (pre 24–72 h vs post 2–6 h)
      if shifted: α_i ← stratum-pooled value; rescale H_i by efficiency ratio; widen one burn-in block
```

The costs are O(n·B) for the bounds, O(Σ_i K_i·B²) for the DPs, and O(B·n log n) for FFD per price iteration. That is linear in n, and the notes estimate seconds at n = 10⁴ and B = 168. **This runtime is an inference with no benchmark behind it, so it must be measured and reported as an overhead figure.** Optimality has to be demonstrated, not asserted. A monolithic ILP is out of reach at 2,000 workloads, 28 blocks and about 150 candidate nodes, which already means roughly 300k assignment binaries before request levels are linearized. Validate against CP-SAT or an ILP on small instances of 100–200 pods and 28 blocks, and report the gap. At scale, report the gap to the ⌈Σr/V⌉ lower bound. Use a Dell'Amico-style branch-and-price model only if the fixed-placement variant needs an exact reference ([arXiv 1902.04925](https://arxiv.org/abs/1902.04925)). Block length is a complexity knob, so a sweep over L ∈ {1, 2, 4, 6} h belongs in the sensitivity section.

## The uncertainty layer is cheap on purpose and calibrated at two levels

**Forecasting is the substrate, not the claim, and the evidence supports keeping it simple.** The only end-to-end consolidation benchmark on Google Borg 2019, Azure and Huawei traces, CloudCons (KDD 2026), finds Chronos-2 and TimesFM 2.5 best on MASE and CRPS. It also finds that they "fail to improve resource consolidation", and that the quantile level matters more than the model ([arXiv 2606.13513](https://arxiv.org/html/2606.13513)). An ICLR 2025 workshop paper found several foundation models beaten by linear baselines on cloud data ([arXiv 2502.12944](https://arxiv.org/abs/2502.12944)). That conflicts with CloudCons, which tested newer models, and the paper should acknowledge the conflict. Microsoft's Seagull deployed a previous-day persistent forecast "for all servers" ([Seagull, PVLDB 2021](https://www.vldb.org/pvldb/vol14/p154-poppe.pdf)). BACC found ARIMA and Chronos equally well calibrated once wrapped in ACI, with compliance gaps of 0.44 and 0.42 pp ([arXiv 2606.20575](https://arxiv.org/abs/2606.20575)). The primary forecaster should therefore be the author's weekly analogue, predicting each block's p95 of 5-minute usage and scaled by forecast traffic where available. Add a global quantile LightGBM at τ ∈ {0.5, 0.8, 0.9, 0.95, 0.99} as the secondary. Include zero-shot Chronos-Bolt or Chronos-2 as the baseline reviewers will request, reporting **decision-level node-hours at matched overflow**, not only MASE. Chronos-Bolt is CPU-feasible: at about 1.4 s per series it costs roughly 23 CPU-minutes per 1,000 containers per daily run, which is an estimate to report as overhead ([AWS blog](https://aws.amazon.com/blogs/machine-learning/fast-and-accurate-zero-shot-forecasting-with-chronos-bolt-and-autogluon/); [arXiv 2604.22328](https://arxiv.org/pdf/2604.22328)).

**Per-workload calibration** uses a one-sided normalized score s = (y − q̂)/scale_i. A Mondrian-pooled warm start by (workload class × horizon bucket) handles short histories, and a per-workload online ACI offset runs on top. Pooling is valid under across-series exchangeability within a stratum, as in Global-CP and Stankeviciute et al. ([arXiv 2601.18509](https://arxiv.org/pdf/2601.18509); [arXiv 2410.13115](https://arxiv.org/pdf/2410.13115)). ACI adds a long-run per-series miss-rate guarantee without exchangeability ([Gibbs and Candès, arXiv 2106.00170](https://arxiv.org/abs/2106.00170)). Keep a separate α per horizon bucket, for example day 1 and days 2–7, updated when its delayed feedback matures, and cite AcMCP for that delayed-feedback structure ([arXiv 2410.13115](https://arxiv.org/abs/2410.13115)). ACI intervals can oscillate ([arXiv 2312.00448](https://arxiv.org/pdf/2312.00448)), and oscillation becomes resize churn, so clip or tune the step size and report resizes per day. The calibrated quantile feeds the planner through σ̂_ib = (q_ib − μ_ib)/z. That is the concrete link that makes ACI part of the planner rather than a bolted-on wrapper.

**Node-level calibration** is the cluster-facing guarantee. Treat "summed usage on the planned node exceeds allocatable in block b" as a scalar event. Generate M ≈ 200–1,000 joint scenarios by adding residual vectors, resampled together across all workloads from the same historical day-blocks, to the medians. This is an empirical copula that preserves cross-workload correlation without fitting one. Run online ACI on the realized overflow indicator to adjust z_eff. This is conformal predictive programming applied to the planner's chance constraint ([CPP, arXiv 2402.07407](https://arxiv.org/abs/2402.07407)). It must be computed on the *planned* packing's sum of per-workload realized usage, not on historical node identity. **No source was found that conformally calibrates a sum of co-located container demands**, which makes this a plausible minor methodological novelty that remains unconfirmed. Each level's long-run guarantee holds on its own indicator, but **the interaction of nested workload-level and node-level ACI has no established theory**. Present it empirically, not as a theorem.

**The drift gate** contributes gating, not a new detector. Humas already detects upgrade drift in CPU-per-request and retrains ([arXiv 2406.15769](https://arxiv.org/abs/2406.15769)). The defensible slice is resetting a *vertical* recommender's conformal state at **externally known** change points. Deploys have rollout timestamps, which is the best case for an explicit reset, and the reset fires only when efficiency shifts, not when traffic volume shifts. At each rollout, run a one-sided Mann–Whitney or permutation test of CPU-per-request over a 24–72 h pre-window against a 2–6 h post-window, and add CUSUM for non-deploy drift. On detection, reset α_i to the stratum-pooled value, CPTC-style ([arXiv 2509.02844](https://arxiv.org/abs/2509.02844)). Rescale the history by the efficiency ratio, which preserves the seasonal shape, and widen the margin for one burn-in block. SAOCP is the "adapt without a detector" baseline a reviewer will name ([arXiv 2302.07869](https://arxiv.org/abs/2302.07869)). **Censoring** is smaller than it looks. Usage caps at the limit, not the request, so the miss indicator "usage > request" stays observable whenever limit > request. Treat samples at or above 0.95 × limit as right-censored, use a censored quantile loss for training, count ambiguous capped samples as misses (conservative, as with conformalized survival analysis, [arXiv 2103.09763](https://arxiv.org/abs/2103.09763v2)), and report the censored fraction.

## Nodes are freed by consolidation, so actuation needs five components

### The causal chain answers "resize never moves pods"

In-place resize is GA since v1.35. A resize is a write to the pod's resize subresource. The kubelet admits it asynchronously by summing other pods' allocated requests against allocatable, and it marks the resize Deferred (retried later) or Infeasible (**never re-evaluated**). It never moves the pod ([KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md); [K8s blog](https://kubernetes.io/blog/2025/12/19/kubernetes-v1-35-in-place-pod-resize-ga/)). Node freeing therefore follows a six-step chain, which the paper should draw as its architecture figure. The planner shrinks CPU requests in place. The kubelet updates allocated and actual values. The scheduler's and consolidator's view of the node drops. Karpenter's scheduling simulation, or CA's below-50%-of-allocatable check, finds that the node's pods fit elsewhere. The pods are evicted through the Eviction API, respecting PDBs, and recreated elsewhere. The empty node is terminated ([Karpenter docs](https://karpenter.sh/docs/concepts/disruption/); [CA FAQ](https://raw.githubusercontent.com/kubernetes/autoscaler/master/cluster-autoscaler/FAQ.md)). **Freeing a node does move pods, by eviction and not by resize, and every such eviction is a disruption the paper must count.** The scheduler accounts each pod at max(desired, allocated, actual) requests ([resize docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)). A shrink therefore frees room only once the kubelet actuates it, and an unactuated resize-up reserves "phantom" room that blocks new placements.

### Three supply regimes bracket the savings

The design implies three regimes, and the evaluation should report all three. Under **elastic repacking**, each block is repacked from scratch. This is the Proposition 3 bound and the most optimistic. Under **fixed placement**, pods never move, and node savings come only from nodes that empty out entirely, a d = B vector-packing problem. The **realistic** regime is Karpenter-simulated consolidation with its timers, budgets and PDBs. Reporting elastic ≥ realistic ≥ fixed shows reviewers exactly how much of the theoretical gain the real actuation path keeps. The realistic regime also exposes the daily cost. Night consolidation evicts pods, and the morning ramp needs capacity on the nodes where pods now sit, so "evictions per node-hour saved" is a headline metric.

### Architecture components

| Component | Role | Key design rule (source) |
|---|---|---|
| Forecaster and calibrator (offline, daily) | μ, σ̂ per workload and block; per-workload and node-level ACI state | Cheap primary forecaster, decision-level evaluation ([CloudCons](https://arxiv.org/html/2606.13513)) |
| Planner (offline, daily or weekly) | Pooled bounds, segmentation DP, block prices, scenario backstop | Per-node headroom invariant: for every node n and future block, Σ_{i on n} r_i(t) ≤ allocatable (inference from [KEP-1287](https://github.com/kubernetes/enhancements/blob/master/keps/sig-node/1287-in-place-update-pod-resources/README.md)) |
| Actuator controller (every block) | Patches `pods/resize` for CPU only with `NotRequired`; decreases first, then increases; rate-limited per node | Confirm via `observedGeneration`, a cleared `PodResizeInProgress` and matching `status.resources` ([resize docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)) |
| Mutating admission webhook | Rewrites requests of new or recreated pods to the current block's plan | Without it, consolidation-evicted pods return at template size and the savings vanish (VPA-admission pattern; inference) |
| Headroom manager | Low-priority placeholder (pause) pods per NodePool, raised ahead of the morning ramp by at least the node provisioning lead time | CA overprovisioning pattern; priority below workloads and relative to the `-10` expendable cutoff ([CA FAQ](https://raw.githubusercontent.com/kubernetes/autoscaler/master/cluster-autoscaler/FAQ.md)) |
| Consolidator (existing, unmodified) | Karpenter `WhenEmptyOrUnderutilized` with cron-scheduled disruption budgets allowing consolidation only in the trough; or CA plus descheduler `HighNodeUtilization` with `MostAllocated` scoring | ([Karpenter](https://karpenter.sh/docs/concepts/disruption/); [descheduler](https://raw.githubusercontent.com/kubernetes-sigs/descheduler/master/README.md)) |
| Safety guards | Deferred watchdog (preempt the on-node placeholder, else evict and recreate at the new size, mirroring VPA's 5-minute fallback); Infeasible guard; usage floor; throttling and PSI revert; kill switch restoring template requests | ([VPA features](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/features.md)) |

### Resize safety, ordering and headroom

**Scope the paper to CPU.** Memory decreases are best-effort and can OOM on cgroup v2. QoS class is frozen at creation, Guaranteed pods must move requests and limits together, and pods under the static CPU manager cannot be resized at all ([resize docs](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/)). Manage only Burstable pods whose CPU `resizePolicy` is `NotRequired`, preferably with no CPU limit, and keep memory at an unpooled per-item quantile. Measured CPU resize latency is tens of milliseconds idle to about 4 s under stress ([arXiv 2311.09526](https://arxiv.org/html/2311.09526)) and about 5 s on k3s v1.35 ([arXiv 2603.22691](https://arxiv.org/html/2603.22691)), which is negligible at block granularity. Still, verify actuation rather than assuming it. **The dangerous failure is a stuck resize-up.** A Deferred resize never appears as an unschedulable pod, and CA and Karpenter react only to pending pods, so no node will be added for it. This conclusion is inferred from the KEP non-goals, not stated by any source. Before v1.37 such a resize "could become permanently blocked". The v1.37 alpha scheduler preemption (KEP-5836) searches for victims only on the same node and explicitly does not coordinate with autoscalers ([KEP-5836](https://www.kubernetes.dev/resources/keps/5836/)). Hence the **capacity-first, resize-second** rule. At T minus lead time, raise placeholders so the autoscaler provisions nodes. Then issue resize-ups, largest first or fullest node first. Resolve any Deferred resize by deleting the co-located placeholder, or by evicting and recreating the pod at its new size.

### HPA and VPA interaction

HPA's CPU utilization target divides usage by request ([HPA docs](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)). Shrinking requests at night raises measured utilization and can trigger scale-out that undoes the savings, and raising them in the morning can trigger scale-in during the ramp. This positive-feedback conflict is an inference that should be demonstrated in the real-cluster run. The paper should exclude HPA-on-CPU workloads, or require HPA targets in AverageValue millicores, which are request-independent, and leave joint replica-and-request planning as future work. VPA's own guidance is not to run VPA and HPA on the same resource metric ([VPA known limitations](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/known-limitations.md)). VPA must be set to `Off` for managed workloads, because two writers on `resize` will fight. VPA's InPlaceOrRecreate falls back to eviction when a resize is Infeasible, Deferred for more than 5 minutes or in progress for more than 1 hour ([VPA features](https://raw.githubusercontent.com/kubernetes/autoscaler/master/vertical-pod-autoscaler/docs/features.md)), and it is also a baseline. **One unknown blocks the simulator's fidelity: Karpenter's docs do not say whether its consolidation simulation uses spec requests, allocatedResources or the max() rule for pods with pending resizes.** Settle it by reading the code or running an experiment before trusting any consolidation numbers.

## The evaluation reproduces the overcommit-paper template on public traces plus a real cluster

### Opportunity study (paper section 2)

The motivation follows the pattern Coach and EuroSys 2021 used: quantify the waste, show the exploitable structure, and show that a naive version captures part of the gain while a better version captures more ([arXiv 2501.11179](https://arxiv.org/html/2501.11179v2); [EuroSys 2021 PDF](https://noman-bashir.github.io/assets/pdf/EuroSys-2021-Overcommit.pdf)). On Google ClusterData2019, filtered to long-lived production collections, the study computes a **node-hours ladder** by replaying FFD packing. The rungs are: trace requests, a static per-workload p95, independent time-varying per-workload quantiles, pooled time-varying requests, and a clairvoyant joint plan. Google 2019 is the only month-long per-instance trace with `resource_request`, `machine_id`, machine capacity and Autopilot `vertical_scaling` labels ([proto](https://github.com/google/cluster-data/blob/master/clusterdata_trace_format_v3.proto)). The gap between the third and fourth rungs is the headline X. The study then measures **block-conditioned residual correlation** among co-located instances, the quantity that determines whether Lemma 1's independence assumption holds and how big X can be. Repeat on Alibaba v2018, about 8 days and 4,000 machines, which gives cpu_request in real cores, where 100 = 1 core ([schema](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)). Show CPU-per-call drift examples from Alibaba microservices v2022 ([README](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-microservices-v2022)). Report Google results in machine-equivalents, because capacity is in normalized units. Reference magnitudes for "a persuasive opportunity" are Google overcommit's 10–16% and Coach's 26%, which are comparison points, not thresholds. If X is small, the paper becomes an honest negative result about how much complementarity exists in Kubernetes-shaped workloads, and that is still publishable at a workshop.

### Datasets, baselines and metrics

Google 2019 has one month, so use rolling weekly holdouts: 21-day lookback and 7-day test. Alibaba v2018 supports only short lookbacks, so it serves as a cross-check, not the primary. Before computing slack, verify empirically what `cpu_util_percent` is relative to, because the schema does not say ([public dataset notes](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-v2018/schema.txt)).

| Family | Baselines (minimum set in bold) |
|---|---|
| Static and per-workload | **Trace requests**; **p95/p99 window percentile**; **upstream VPA recommender**; Autopilot-style decayed percentile; **CAST-AI-like forecast + 15% buffer**; Kubex-like peak/off-peak plan; **author's independent weekly forecaster (the key ablation)** |
| Packing-aware | **Cohen et al. SMBP/N-sigma packing**; Google-style N-sigma and max-predictor; PCP-style peak clustering (Verma); **Coach-like 6×4 h window packing**; **clairvoyant joint oracle** |
| Margin | Fixed quantile; split conformal or CQR (RSR-like); plain ACI (BACC-like); DtACI or SAOCP; AcMCP (optional) |
| Joint risk | **Sum of marginal quantiles** (no pooling); Gaussian SMBP; Gaussian copula; **joint residual bootstrap (proposed)** |
| Drift | No reset; reset on raw-usage change; Humas-style retrain; **efficiency-gated reset (proposed)** |

The primary metric is **billed node-hours at matched node-overflow rate**, plotted as Pareto curves of node-hours against overflow. Secondary metrics are overflow severity, the per-pod exceedance CDF, savings relative to the oracle, request churn in resizes per day, consolidation evictions per node-hour saved, Deferred and Infeasible counts and durations, coverage per workload and per horizon, rolling coverage in the 0–48 h after deploys, and planner and forecaster CPU cost per 1,000 containers. Report CDFs across workloads, not means, as the EuroSys paper did.

### Ablations and sensitivity, in priority order

The ablations, in descending priority, are: pooled/joint against sum-of-marginals at matched overflow (the main claim); θ swept from per-item to full pooling, with the measured diversification-ratio distribution; node-level ACI on and off, showing realized overflow tracking ε over time; per-workload ACI against fixed quantiles against split conformal, measured by coverage CDF, width and churn; drift-reset variants, including false resets under synthetic traffic surges; a forecaster swap (weekly analogue, GBM, Chronos), where a small decision-level difference *is* the robustness claim; Mondrian pooling for histories under 7 days; and censoring treatment. Sensitivity sweeps cover block length L, the churn budget K, ε, the trace cell, cluster size, node size (which changes m, so the √m law predicts the direction), and assumed resize latency. These are Levin and Redell's "perturbations of these assumptions."

### Real-cluster experiment

Kind or k3s cannot show node-hour savings because they have no real node provisioning. The real layer is a managed EKS or GKE cluster on v1.35 or later, ideally v1.37 to test resize preemption, with Karpenter and 3–10 nodes. It runs Online Boutique or DeathStarBench under a diurnal load replayed from trace shapes, with at least 3–5 repetitions and confidence intervals, following SPEC reproducibility principles ([SPEC RG 2019](https://research.spec.org/fileadmin/user_upload/documents/rg_cloud/endorsed_publications/SPEC_RG_2019_Methodological_Principles_for_Reproducible_Performance_Evaluation_in_Cloud_Computing.pdf)). Each run compares template requests, VPA InPlaceOrRecreate, independent time-varying requests and the pooled planner. It measures node-hours, p99 latency, throttling and PSI, resize latency, Deferred and Infeasible events, consolidation evictions and HPA interference. Its two scientific jobs are to show that **the node-overflow metric correlates with p99** (the proxy-validation figure) and to show **how much of the simulated saving survives Karpenter's real consolidation path**. A KWOK layer between trace replay and the real cluster checks that the replayer packs pods as kube-scheduler and Karpenter would, at scale and without containers ([arXiv 2608.06987](https://arxiv.org/pdf/2608.06987)).

### Figures and experiments

| # | Figure or table | Data | Version |
|---|---|---|---|
| F1 | Request–usage slack CDF across workloads | Google 2019 (+ Alibaba v2018) | Workshop + full |
| F2 | Node-hours ladder: static → per-workload → independent time-varying → pooled → oracle | Google 2019, per cell | Workshop + full |
| F3 | Block-conditioned residual correlation of co-located workloads; day-over-day pattern stability | Google 2019 | Workshop + full |
| F4 | Architecture and causal chain (resize → consolidation → eviction → admission rewrite) | — | Workshop (simplified) + full |
| F5 | Predicted (1 − 1/√m) gain against measured gain, by cell and node size | Google 2019, Alibaba v2018 | Workshop + full |
| F6 | Pareto curves of node-hours vs node-overflow for all baselines | Both traces | Full (3–4 baselines in workshop) |
| F7 | Diversification-ratio σ_J/θ distribution and effective z' | Replay | Full |
| F8 | Elastic vs Karpenter-realistic vs fixed-placement node-hours; evictions per node-hour saved | KWOK + replay | Full |
| F9 | Optimality gap vs CP-SAT/ILP (small) and vs ⌈Σr/V⌉ (large); planner runtime vs n and B | Synthetic subsets | Full |
| F10 | Rolling coverage and node overflow over time with ACI on/off; around deploys | Replay, Alibaba v2022 | Full |
| F11 | Drift gate: false resets under synthetic surges, raw usage vs efficiency | Alibaba v2022 | Full |
| F12 | Forecaster swap at decision level (node-hours at matched overflow) + CPU cost | Google 2019 | Full |
| F13 | Real cluster: node count over a diurnal day, p99 and throttling per policy | EKS/GKE | Workshop (feasibility) + full |
| F14 | Node-overflow metric vs p99 latency correlation (proxy validation) | EKS/GKE | Full |
| T1 | Resize latency, Deferred/Infeasible counts, VPA fallback evictions, HPA interference | EKS/GKE | Workshop + full |

## The workshop paper is the opportunity plus one mechanism; the full paper is the whole loop

| Element | Workshop (HotCloudPerf, 3+1 or 5+1 pages) | Full conference (Middleware / SoCC, ~12 pages) |
|---|---|---|
| Claim | "Independent rightsizing leaves X% of node-hours unharvested; pooled requests recover them through unmodified autoscalers" | Same, plus safety under calibrated uncertainty and real actuation |
| Theory | Lemma 1 and the √m law stated as observations, with the proof check done | Lemma 1 (with diversification analysis), Props. 2–3, inherited packing bounds |
| Algorithm | Pooled bounds + FFD per block (no DP, or DP with fixed K) | Full planner: DP, block prices, scenario backstop |
| Uncertainty | Fixed-quantile σ from the weekly analogue | Two-level ACI, joint bootstrap, drift gate, censoring |
| Data | Google 2019, one or two cells | Google 2019 (all cells), Alibaba v2018, Alibaba v2022 |
| Baselines | Static, p95, independent forecaster, oracle | Full table above |
| Real system | Small cluster: in-place resize + Karpenter consolidation feasibility (T1, one F13 run) | EKS/GKE with webhook, headroom manager, repetitions, proxy validation |
| Figures | F1, F2, F3, F5, F13/T1 | F1–F14, T1 |

The workshop paper's section order is introduction, opportunity (F1–F3), pooled requests (one page with Lemma 1 and F5), the in-place-resize-and-consolidation measurement (T1), and open questions. HotCloudPerf full papers are 5 pages plus 1 and short papers 3 plus 1, and its 2026 deadline was late January ([HotCloudPerf](https://hotcloudperf.spec.org); [ICPE 2026 workshops](https://icpe2026.spec.org/workshops/)). ICPE 2027's Emerging Research track closes February 1, 2027, but the conference is fully in person in Gothenburg ([ICPE 2027 dates](https://icpe2027.spec.org/important-dates/)), so travel funding decides whether either is worth it. The full paper follows Coach's section skeleton ([arXiv 2501.11179](https://arxiv.org/html/2501.11179v2)). Its sections are: §1 introduction with the one-sentence idea and headline numbers; §2 background and opportunity (F1–F3); §3 problem formulation with (P), the node-level SLO, the oracle and the three supply regimes; §4 pooled request planning with Lemma 1, Props. 2–3 and the algorithm; §5 calibrated uncertainty with two-level ACI, the scenario backstop and the drift gate; §6 actuation and production considerations covering the causal chain, webhook, headroom, HPA/VPA and failure modes; §7 implementation, with lines of code, Kubernetes version and the open simulator; §8 evaluation covering trace-driven results, KWOK, real cluster, ablations, sensitivity and overheads; §9 discussion and limitations (memory, multi-resource, trace fidelity, no production deployment); §10 related work; and a conclusion with the artifact link. Middleware's 2026 summer deadline was June 5 and SoCC's about July 14 ([Middleware 2026 CFP](https://middleware-conf.github.io/2026/calls/call-for-research-papers); [PaperPilot](https://www.getpaperpilot.com/deadlines/socc-2026.html)). The 2027 dates are not yet posted.

## Reviewers will raise ten objections, and each has a prepared answer

| Objection | Rebuttal and the evidence that carries it |
|---|---|
| "This is Cohen et al. / Coach / effective sizing on Kubernetes." | Concede the lineage explicitly. The contribution is the *request-side* reformulation that needs no placement control, plus the conditions (θ-diversification, replica caps) under which additive requests are safe. Back it with F5 and F7. **Risk: if Chen et al. IM 2011 already contains Lemma 1, demote it to an application and lean on the system and measurements.** |
| "Per-pod shortfall got worse." | It does, by design. The SLO is node contention, CPU above request is borrowable, and F14 shows that node overflow, not per-pod exceedance, predicts p99. |
| "In-place resize never moves pods; how are nodes freed?" | The six-step causal chain (F4), the three-regime comparison (F8), measured evictions per node-hour saved, and the admission webhook that preserves savings across recreation. |
| "Independence is false; replicas are correlated." | Block-conditioning plus measured residual correlation (F3), replica caps with k_g-scaled buffers, and the assumption-free scenario backstop with node-level ACI (F10). |
| "Simulation only." | KWOK fidelity check plus an EKS/GKE Karpenter cluster with repetitions (F13, F14, T1). |
| "Weak baselines / just use a better forecaster." | The baseline table includes VPA, CAST-AI-like, Kubex-like, SMBP, Coach-like and the oracle. The forecaster swap (F12) mirrors CloudCons' finding that accuracy does not transfer to consolidation. |
| "Too many contributions: a bag of tricks." | One claim, with ACI and drift as named supporting mechanisms. Ablations show each component's marginal value, and the drift gate can be demoted to future work if its gain is small. |
| "Stuck resize-ups will cause outages at the morning ramp." | Capacity-first, resize-second ordering, placeholder headroom, the Deferred watchdog, and a measured Deferred duration distribution (T1). |
| "HPA will fight it." | Scope excludes HPA-on-CPU, or uses AverageValue targets. Show the interference in one controlled run. |
| "The guarantees are only long-run / asymptotic." | State exactly what holds: Lemma 1 is per-block and deterministic given the model; ACI is long-run per indicator; the nested interaction is empirical. Do not overclaim. |

## Build in the order that de-risks the claim first

| Priority | Task | Done when | Target date |
|---|---|---|---|
| 0 | **Proof check and prior-art sweep** for Lemma 1, Props. 2–3 and the replica extension: Chen et al. IM 2011, Breitgand and Epstein, Tasche (Euler allocation), effective bandwidth, and "cited by" passes on Cohen, Coach, Verma, SHOWAR and Autopilot | Written proofs reviewed by someone else; a list of the closest prior statements | Dec 15, 2026 |
| 1 | Get Google 2019 BigQuery access; download Alibaba v2018; build the FFD replayer on one cell | Node-hours for trace requests and p95 reproduce plausibly | Dec 2026 |
| 2 | **Pilot: block-conditioned residual correlation and the node-hours ladder (F2, F3)** | X measured; go or no-go on the pooling story | Early Jan 2027 |
| 3 | Pooled bounds and θ sweep; √m prediction against measurement (F5, F7) | Workshop core results | Mid Jan 2027 |
| 4 | Small-cluster in-place resize + Karpenter feasibility; resolve which request field Karpenter simulates (T1) | Measured resize latency, Deferred and Infeasible events, eviction path | Late Jan 2027 → **workshop submission** if travel is fundable |
| 5 | Segmentation DP, block prices, scenario backstop; CP-SAT gap on small instances (F9) | Full planner and optimality evidence | Feb 2027 |
| 6 | Forecaster set + per-workload and node-level ACI; Alibaba v2018 cross-check (F6, F10, F12) | Pareto curves for the full baseline table | Mar 2027 |
| 7 | KWOK fidelity; three-regime comparison (F8) | Realistic vs elastic vs fixed bracket | Mar–Apr 2027 |
| 8 | Controller, admission webhook, headroom manager; EKS/GKE runs with repetitions (F13, F14) | Proxy validation and real savings | Apr 2027 |
| 9 | Drift gate on Alibaba v2022 (F11), censoring; demote it if the gain is small | Ablation complete | Apr–May 2027 |
| 10 | arXiv v1 + Zenodo artifact; write the full paper | Submission to Middleware summer or SoCC 2027 | May–Jul 2027 |

The order puts the two existential risks first. One is that the lemma is already published. The other is that block-conditioned correlation is high enough that X is negligible. If priority 0 finds the lemma in prior work, the paper survives as a systems-and-measurement contribution, because no source studies in-place resize together with Karpenter consolidation. If priority 2 finds X near zero, the workshop paper becomes a negative result, and the full paper should pivot to the actuation study.

## Conclusion

The design's center of gravity shifted during this synthesis. The joint planner needs no heavyweight optimizer. Its value is one inequality that lets additive requests carry submodular risk pooling, and the rest of the system exists to make that inequality true in practice. Conformal calibration supplies an honest σ, the scenario backstop catches correlation, and the webhook and headroom manager keep consolidation from undoing the savings. This makes the paper both more defensible and more fragile than a typical rightsizing paper. It is defensible because the √m law predicts its own headline number. It is fragile because the whole contribution rests on a lemma whose prior-art status is unknown and whose draft protection for non-diversified nodes was wrong.

The practical implication is to treat the next three weeks as falsification, not construction. A two-line proof, a citation sweep and one BigQuery correlation query decide whether the paper leads with theory, with measurement, or with a negative result. All three outcomes are publishable, but each needs a different first figure.
