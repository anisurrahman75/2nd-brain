# LLM Agents for Kubernetes Cost Optimization (FinOps Agent Angle)

Research date: 2026-11-24. All arXiv items are preprints unless a venue is stated. Several 2026 abstracts were read only on the arXiv abstract page; full-paper details (baselines, LLM names, API cost) were not verified where noted.

## Prior work 2023–2026: what LLM-agent cloud-ops work exists, what tasks it covers, and does any benchmark include cost/rightsizing with ground truth?

### Takeaway
LLM-agent work for cloud ops is crowded for incident tasks: detection, localization, RCA, and mitigation (AIOpsLab, OpenRCA, SREGym, Cloud-OpsBench, InfraBench). Cost optimization barely appears. The only benchmark with FinOps tasks that have a computed optimum is ITBench. Its public set has two FinOps scenarios, both HPA misconfigurations, and in the preprint agents solved 0% of them. No public benchmark of Kubernetes rightsizing or consolidation tasks for LLM agents with verifiable ground truth was found.

### Cited Findings
**Incident-centric agent benchmarks (no cost tasks)**
- AIOpsLab (Microsoft; MLSys 2025) builds problems around four task types: Detection, Localization, Root Cause Analysis, and Mitigation. The original preprint had 48 problems. A later MLSys 2025 poster says it supports 100. One 2026 paper used 86 (32 Detection / 28 Localization / 13 RCA / 13 Mitigation). — [AIOpsLab preprint arXiv:2501.06706](https://arxiv.org/html/2501.06706v1); [MLSys 2025 slides](https://mlsys.org/media/mlsys-2025/Slides/3285.pdf); [Microsoft Research blog](https://www.microsoft.com/en-us/research/blog/aiopslab-building-ai-agents-for-autonomous-clouds/); [AOI, arXiv:2603.03378](https://arxiv.org/pdf/2603.03378)
- OpenRCA (Microsoft et al., ICLR 2025) has 335 failures from three enterprise systems and more than 68 GB of logs, metrics and traces. The agent must identify the time, component and reason of the root cause. The best leaderboard entry, an RCA-Agent on Claude 3.5 Sonnet, scores 11.34%. — [OpenRCA site](https://microsoft.github.io/OpenRCA); [ICLR 2025 paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/d29b8d53678015079e1d245c023e49d2-Paper-Conference.pdf)
- SREGym (UIUC; arXiv:2605.07161, May 2026) is a live benchmark of 90 SRE problems with injected faults and noise. An LLM judge scores diagnosis against a checklist; mitigation is checked by state-based oracles. A demo was accepted at ACM CAIS 2026, and a NeurIPS 2026 poster page lists it. — [arXiv:2605.07161](https://arxiv.org/abs/2605.07161); [NeurIPS 2026 poster](https://neurips.cc/virtual/2026/poster/139695); [CAIS 2026 demo](https://www.caisconf.org/program/2026/demos/sregym/)
- Cloud-OpsBench (arXiv:2603.00468) is a reproducible benchmark for agentic RCA. Its metrics include diagnostic efficiency and token cost; it does not cover cost optimization. — [arXiv:2603.00468](https://arxiv.org/pdf/2603.00468)
- InfraBench (Wisconsin, Arpaci-Dusseau group; arXiv:2608.11234, v4 Oct 2026) has 12 seed tasks across container, VM and bare-metal backends, run on 18 agent-model configurations. Pass rates drop from 91.5% for functional repair to 80.9% for durability and 38.9% for cleanup. It also checks action traces for "unsafe shortcuts." Expansion to 40–60 tasks is planned. No cost or rightsizing tasks are mentioned. — [arXiv:2608.11234](https://arxiv.org/abs/2608.11234)

**The one benchmark with FinOps tasks**
- ITBench (IBM + UIUC; ICML 2025 oral; PMLR v267) covers three domains: SRE, CISO and FinOps. FinOps scenarios are derived from FinOps Foundation domains and capabilities. — [arXiv:2502.05352](https://arxiv.org/abs/2502.05352); [PMLR](https://proceedings.mlr.press/v267/jha25a.html); [ICML oral](https://icml.cc/virtual/2025/oral/47199); [GitHub](https://github.com/itbench-hub/ITBench)
- The preprint has only two FinOps scenarios:
  - CostAlertMisconfiguration (Easy, K8s/HPA): "alert threshold is too low causing false alerts".
  - AutoscalerMisconfiguration (Hard, K8s/HPA): "Horizontal pod autoscaler thresholds are misconfigured creating excess pods".

  There are two tasks, "Identify inefficiency" (pass@1) and "Mitigate inefficiency" (pass@1, hourly infra cost, efficiency). Mitigation is scored by proximity to optimal CPU and memory cost and to optimal CPU and memory efficiency, where 1 is optimal. — [ITBench HTML, Sec. 4.3, Tables 2/3/6](https://arxiv.org/html/2502.05352)
- ITBench preprint results:
  - Diagnosis pass@1: GPT-4o 33%, Llama-3.3-70B 16.6%, both 8B models 0%.
  - Mitigation pass@1: 0% for all models.
  - Proximity to optimal: about 0.46–0.49 for CPU and memory cost; 0.51–0.63 for CPU efficiency.
  - The paper says none attained optimal cost. — [ITBench HTML](https://arxiv.org/html/2502.05352)
- The ICML 2025 version reports different numbers: 11.4% SRE, 25.2% CISO, and 25.8% FinOps (excluding anomaly detection), with F1 = 0.35 on FinOps anomaly detection. The scenario count is reported as 94 in the preprint and 102 in the ICML version. — [PMLR](https://proceedings.mlr.press/v267/jha25a.html); [ICML oral page](https://icml.cc/virtual/2025/oral/47199). The search summary also says only one FinOps scenario is open-sourced in the repo; I did not verify this.

**LLM-in-the-loop resource management (closest to rightsizing or autoscaling)**
- ORACL (Bai, Islam, Xu, Buyya; arXiv:2602.05292, Feb 2026; the arXiv page links DOI 10.1109/TSC.2026.3707982, suggesting IEEE TSC) turns pod, replica, CPU, memory, latency, SLO and fault telemetry into natural-language state. An LLM then reasons with chain of thought to recommend allocations within policy constraints. It reports +15% root-cause accuracy, up to 24x faster training, and +6% QoS. The abstract does not name baselines. — [arXiv:2602.05292](https://arxiv.org/abs/2602.05292)
- SAIR (arXiv:2601.22397, Jan 2026) is a Kubernetes operator in which an LLM acts as an in-context RL autoscaler for multi-stage ML pipelines. Each action is validated against per-step caps on replica, CPU, memory and GPU-rate changes. It reports up to 50% better P99 latency and up to 97% lower effective cost, the latter under GPU rate-control assumptions. The abstract does not name the LLM or the LLM-call cost. — [arXiv:2601.22397](https://arxiv.org/abs/2601.22397)
- ARBITER (Habibi & Leon-Garcia, Toronto; arXiv:2607.19182, Jul 2026):
  - Design: a guarded agentic control plane with an OpenTelemetry causal resource graph and a finite set of typed actions, so planning and execution are separate. Safety comes from schema checks, policy gates, resource and disruption budgets, approval steps and bounded execution.
  - Testbed: a 4-node cluster running DeathStarBench Social Network and Online Boutique.
  - Baseline and results: HPA. ARBITER chose rollback_canary in 10/10 bad-image runs. On a downstream critical-path fault, an approval-gated Sonnet harness targeted the right service in every replicate.
  - Artifacts are released at github.com/pooyan/arbiter.
  - Focus: SLO remediation, not cost.

  — [arXiv:2607.19182](https://arxiv.org/abs/2607.19182)
- CLOUDADV (arXiv:2606.31470, Jun 2026):
  - Task: LLM-generated VM instance-size recommendations, built from historical utilization, Chronos-2 forecasts, pricing and sizing heuristics.
  - Data: a case study of only seven production VMs.
  - Results: simulated monthly cost fell from about $1,503 to $708 (−52.9%), with at most 1.5% exceedance on downgraded VMs.
  - What is missing: the abstract does not compare against a heuristic-only recommender.

  — [arXiv:2606.31470](https://arxiv.org/abs/2606.31470)
- HELIOS (arXiv:2609.09164, Jul 2026) uses an LLM to evolve small Python orchestration policies offline, keeping the LLM "off the critical path" because per-decision inference is too slow and costly.
  - Guardrails: capacity feasibility, SLO-class placement and churn budgets.
  - Setup: a trace-driven simulator (PlanetLab, Bitbrains, Azure traces) with baselines including calibrated heuristics, an oracle MILP and DQN.
  - Results: 9–19% lower penalized cost than calibrated heuristics. Under a 10x spot-hazard stress test, premium-tier downtime is 97–98% without guardrails versus 0.17% with them. Simulation only.

  — [arXiv:2609.09164](https://arxiv.org/abs/2609.09164)
- ARRC (arXiv:2507.12032) is an explainable, workflow-integrated recommender with a RightSizing agent that uses forecasting to detect persistent underutilization. I did not verify the comparison details. — [arXiv:2507.12032](https://arxiv.org/html/2507.12032v1)
- "Agentic Orchestration of HPC Applications in Cloud" (arXiv:2607.02925) has an optimization agent that reads logs and a manifest and returns an updated manifest plus a RETRY or STOP decision. It targets a chosen metric, not specifically cost. — [arXiv:2607.02925](https://arxiv.org/pdf/2607.02925)
- AgentCgroup (arXiv:2602.09345) argues that VPA is too slow for bursty agent workloads and can mis-size them. It is about sizing agent containers, not about LLMs doing the sizing. — [arXiv:2602.09345](https://arxiv.org/html/2602.09345v2)

**Tools and frameworks (no cost evaluation)**
- KubeIntellect (arXiv:2509.02449, Sep 2025) is an LLM supervisor with domain agents (logs, metrics, RBAC) and a code-generator agent. It reports a 93% tool-synthesis success rate and 100% reliability on 200 natural-language queries. Cost and rightsizing are not addressed. — [arXiv:2509.02449](https://arxiv.org/abs/2509.02449)
- K8sGPT (CNCF Sandbox, Apache 2.0) runs rule-based analyzers (Pods, Services, Nodes, custom). `--explain` sends findings to an LLM backend such as OpenAI, Bedrock, Claude or Ollama. It is focused on troubleshooting, not cost. — [CNCF blog](https://www.cncf.io/blog/2024/06/07/generative-ai-for-kubernetes-meet-k8sgpt-open-source-project); [AWS blog](https://aws.amazon.com/blogs/machine-learning/use-k8sgpt-and-amazon-bedrock-for-simplified-kubernetes-cluster-maintenance)

**Survey evidence of the gap**
- A PeerJ CS systematic review of FinOps and ML cost-optimization research reports that no standardized benchmark exists for cloud cost optimization comparable to ML-domain benchmarks. It counts 17 LLM-related articles and mentions a "FinOps Agent (Vo et al.)". This comes from the search snippet; the page returned 403, so I could not verify it in full. — [PeerJ CS](https://peerj.com/articles/cs-3964/)

### Inferences
- Cost optimization is the weakest-covered domain among agent ops benchmarks. ITBench's FinOps track is small (two scenarios, both HPA-threshold problems) and contains no rightsizing (requests/limits), bin-packing or consolidation tasks.
- Most LLM-for-resource-management papers in 2026 compare against HPA or weak baselines, or give no baselines in the abstract (ORACL, SAIR, CLOUDADV). Only HELIOS compares against a MILP oracle and calibrated heuristics, and it uses the LLM offline rather than as a per-decision agent. A rigorous LLM-vs-VPA/percentile/ILP comparison on public traces therefore looks open.
- A trend toward guardrailed, typed-action interfaces (ARBITER, SAIR's per-step caps, HELIOS's churn budgets) suggests reviewers now expect safety layers as standard. A cost agent without them would look naive.

### Gaps
- I could not open the full ORACL, SAIR, CLOUDADV or ARRC papers, so their baselines, LLM identities and LLM API costs are unverified.
- I could not confirm the current open-source FinOps scenario count in the ITBench repo, or whether its Kaggle release (Dec 2025) added FinOps scenarios.
- "Learning Virtual Machine Scheduling in Cloud Computing through Language Agents" (arXiv:2505.10117) surfaced in search but was not read.
- The Vo et al. FinOps Agent citation details are unverified.

## Gap candidates: which of (a) a cost-task benchmark, (b) LLM vs. classical recommenders, (c) agent safety, (d) explanation are open?

### Takeaway
The gaps are ranked by openness as follows:
- (a) An LLM-agent cost-optimization benchmark with computable ground truth from trace replay is the most open and most defensible.
- (b) A head-to-head comparison against VPA, percentile and ILP is open and fits naturally inside (a).
- (c) Safety is partially covered for SRE and general agents, but not for cost actions, which carry a special risk: an agent that downsizes too far causes OOMs or throttling.
- (d) Explanation alone is the weakest contribution, because k8sgpt, ORACL and CLOUDADV already claim interpretability.

### Cited Findings
- (a) ITBench's FinOps mitigation is already scored by proximity to an optimal CPU and memory cost. This precedent shows that a computed optimum is an accepted way to score agents. Its scale (two scenarios) is the weakness. — [ITBench HTML](https://arxiv.org/html/2502.05352)
- (a) No published benchmark compares LLM-generated Kubernetes resource configurations against measured usage. Practitioner material reports large overprovisioning. One article cites Cast AI's 2026 report: CPU overprovisioning of 69% (up from 40%) and memory overprovisioning of 79%. This is vendor data, not peer-reviewed. — [Hexabase blog](https://kubo.hexabase.io/blog/en/ai-generated-kubernetes-manifest-resource-overprovisioning)
- (b) HELIOS shows that an LLM-derived policy can beat calibrated heuristics by 9–19% in simulation. It also matches an oracle-informed MILP on premium SLO at 40% lower cost. So reviewers will expect MILP and oracle baselines. — [arXiv:2609.09164](https://arxiv.org/abs/2609.09164)
- (c) Several general agent-safety benchmarks exist:
  - OpenAgentSafety reports unsafe actions in about 49–73% of safety-vulnerable tasks.
  - ClawSafety includes DevOps and infrastructure cases such as deleting production files.
  - InfraBench checks action traces for unsafe shortcuts.

  None of these targets cost-driven resource changes. — [OpenAgentSafety arXiv:2507.06134](https://arxiv.org/html/2507.06134v2); [ClawSafety arXiv:2604.01438](https://arxiv.org/pdf/2604.01438); [InfraBench](https://arxiv.org/abs/2608.11234)
- (c) An incident study of agentic coding assistants notes agents autonomously provisioning expensive cloud resources. Cost-unsafe behaviour is a documented failure mode. — [arXiv:2605.30777](https://arxiv.org/pdf/2605.30777)
- (c) Guardrails measurably matter. HELIOS's unguarded policies reach 97–98% premium-tier downtime under a spot-hazard stress test, versus 0.17% with guardrails. — [arXiv:2609.09164](https://arxiv.org/abs/2609.09164)
- (d) ORACL frames its chain of thought as "interpretable" reasoning. K8sGPT's core feature is plain-language explanation. — [ORACL](https://arxiv.org/abs/2602.05292); [CNCF blog](https://www.cncf.io/blog/2024/06/07/generative-ai-for-kubernetes-meet-k8sgpt-open-source-project)

### Inferences
- The strongest framing combines (a), (b) and (c): a trace-replay benchmark of Kubernetes cost tasks with computable optima, where LLM agents are scored against classical recommenders on both savings and safety. Safety here means OOM, throttling and SLO violation under replay. This uses the author's existing forecasting and backtesting work as the ground-truth engine. Explanation (d) can be a secondary metric, for example an operator-rated or rubric-judged rationale, but not the headline.
- In rightsizing, the optimum under a safety constraint is computable offline from a held-out future trace (an oracle "hindsight-optimal" request). Bin-packing and consolidation optima are computable with ILP for small instances. This gives verifiable ground truth without a live cluster.

### Gaps
- No source quantifies how operators judge LLM-generated explanations for cost recommendations. No user study was found.

## How are such agent papers evaluated, and where are they published? Deadlines?

### Takeaway
Agent-ops benchmarks go to ML venues: ICLR for OpenRCA, ICML for ITBench, MLSys for AIOpsLab, and the NeurIPS 2026 Datasets/Evaluations track for SREGym. LLM-for-resource-management systems papers mostly appear as arXiv preprints or in journals such as IEEE TSC (ORACL, via a DOI on its arXiv page). Common evaluation methods are:
- injected faults in microservice testbeds (DeathStarBench, Online Boutique)
- state-based or oracle verification
- pass@k
- multi-model comparison
- trace-driven simulation for cost

The 2026 deadlines for NeurIPS and SoCC have passed. 2027 dates were not found.

### Cited Findings
- OpenRCA was published at ICLR 2025 (accepted Jan 23, 2025). — [OpenRCA](https://microsoft.github.io/OpenRCA)
- ITBench was an ICML 2025 oral (PMLR v267). — [ICML](https://icml.cc/virtual/2025/oral/47199)
- AIOpsLab appeared at MLSys 2025. — [MLSys slides](https://mlsys.org/media/mlsys-2025/Slides/3285.pdf)
- SREGym has a NeurIPS 2026 poster and a CAIS 2026 demo. — [NeurIPS poster](https://neurips.cc/virtual/2026/poster/139695); [CAIS](https://www.caisconf.org/program/2026/demos/sregym/)
- Evaluation patterns:
  - SREGym: an LLM judge with checklists (κ≈0.90 human vs. LLM, per a secondary summary) plus state-based mitigation oracles. — [arXiv:2605.07161](https://arxiv.org/abs/2605.07161)
  - ITBench: pass@1 plus proximity to optimum. — [ITBench](https://arxiv.org/html/2502.05352)
  - InfraBench: 18 configurations × 12 tasks × 3 attempts. — [InfraBench](https://arxiv.org/abs/2608.11234)
  - ARBITER: 4-node cluster with DeathStarBench, offline multi-model replay and KWOK scale tests. — [ARBITER](https://arxiv.org/abs/2607.19182)
  - HELIOS: trace-driven simulator with released prompts, responses and logs. — [HELIOS](https://arxiv.org/abs/2609.09164)
- The NeurIPS 2026 Datasets & Benchmarks track was renamed "Evaluations & Datasets". Abstracts were due May 4, 2026 and full papers May 6, 2026 (AoE). Code and data had to be final at submission. Notification was Sept 24, 2026. — [NeurIPS 2026 E&D CfP](https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets); [NeurIPS blog](https://blog.neurips.cc/2026/03/23/introducing-the-evaluations-datasets-track-at-neurips-2026/)
- SoCC 2026 (Singapore, Nov 18–20, 2026): according to aggregators, abstracts were due around July 7 and papers around July 14, 2026. The aggregators disagree and are not official. — [PaperPilot](https://www.getpaperpilot.com/deadlines/socc-2026.html); [MyHuiban](https://www.myhuiban.com/conference/35?lang=en-us)

### Inferences
- For a benchmark paper, the natural target is NeurIPS 2027 E&D. If it follows the 2026 pattern, the deadline will be around May 2027; this is unconfirmed. An earlier option is an ICLR/ICML 2027 workshop on agents or ML for systems. SoCC 2027 (likely around July 2027, unconfirmed) suits a systems-framed version with a live-cluster component.
- A same-year arXiv preprint is important for priority, because the field moves monthly. ARBITER, HELIOS and CLOUDADV all appeared within June–September 2026.

### Gaps
- No verified 2027 deadlines for NeurIPS, ICLR/ICML workshops, SoCC, ICSE SEIP or FSE Industry. The AIOps workshop 2026/2027 status was not found.

## Verdict: novelty, feasibility, risks, and recommended paper design

### Takeaway
An agent paper of the form "LLM agent that rightsizes my cluster" is not publishable as a novelty claim. ORACL, SAIR, CLOUDADV, ARBITER and HELIOS already occupy that space. A benchmark/evaluation paper is publishable for an independent researcher in 2026–2027 if it meets three conditions:
- It uses deterministic trace replay with computable ground truth.
- It compares agents head to head with classical recommenders (VPA-style percentile, forecasting, ILP).
- It scores safety alongside cost.

This reuses the author's forecasting and backtest infrastructure and keeps API cost bounded.

### Cited Findings
- The benchmark-scale gap is real. ITBench has only two FinOps scenarios, with 0% mitigation pass@1 in the preprint. — [ITBench](https://arxiv.org/html/2502.05352)
- The PeerJ review says there is no standardized cloud cost-optimization benchmark (snippet only). — [PeerJ](https://peerj.com/articles/cs-3964/)
- Reviewer skepticism about per-decision LLM control is documented in the literature. HELIOS argues that per-decision LLM inference is too costly and slow for control loops, and keeps the LLM offline. — [HELIOS](https://arxiv.org/abs/2609.09164)
- Fast-moving field: at least five directly adjacent preprints appeared from January to October 2026 (SAIR, ORACL, CLOUDADV, ARBITER, HELIOS, InfraBench v4). — see the links above.

### Inferences
**Novelty: moderate-to-high for a benchmark, low for a system.**
- The defensible claim is that this is the first reproducible benchmark of Kubernetes cost-optimization tasks for LLM agents with hindsight-optimal ground truth and safety scoring, plus the finding of whether agents beat classical recommenders.
- A negative result ("agents do not beat p95 + forecasting at 100x the compute cost") would still be publishable at an evaluation track.

**Feasibility: good.**
- Trace replay needs no live cluster. Candidate traces are Alibaba cluster/microservice traces, Google Borg 2019 and Azure. Check licenses with the dataset notes.
- API cost estimate:
  - Volume: about 200–500 tasks × 3–5 models × 3 seeds ≈ 2k–7.5k agent episodes.
  - Cost per episode: at roughly 20–50k tokens, likely low hundreds to low thousands of USD in total.
  - Basis: my estimate, not sourced. Verify against current pricing.
  - Mitigations: open-weight models (Llama, Qwen) via local inference and caching.
- Reproducibility needs:
  - pinned model versions
  - a released prompt/response archive (the HELIOS precedent)
  - temperature 0 plus multiple seeds
  - deterministic simulators

**Risks**
- (1) "Why an LLM at all?" Counter by including strong non-LLM baselines and reporting cost-per-decision.
- (2) Benchmark validity. Simulated OOM and throttling must be calibrated. A small KWOK or kind live-replay check, like ARBITER's KWOK scale tests, would help.
- (3) Contamination and staleness, as frontier models change monthly. Release the harness so the benchmark stays live.
- (4) Being scooped by IBM (an ITBench FinOps expansion) or the SREGym and InfraBench teams. Preprint early.

**Recommended concrete design: "KubeCostBench" (working name)**
1. Environment: a deterministic trace-replay simulator.
   - Inputs: per-pod CPU, memory, requests and traffic from public traces.
   - Agent tools: typed actions (set_requests, set_limits, set_hpa, consolidate_nodes, no_op), queries over a telemetry window, and a cost/price API.
   - Hidden future window: used for scoring.
2. Task families, each with computable ground truth:
   - T1 per-container rightsizing. Hindsight-optimal request = minimum value such that the OOM/throttle rate is at most ε on the future window.
   - T2 HPA threshold tuning. Grid-search optimum on replay.
   - T3 node consolidation and bin-packing. ILP optimum for small instances.
   - T4 idle/zombie workload detection. Labeled by construction.
   - T5 cost-anomaly diagnosis. Injected anomalies, mirroring ITBench.
   - T6 adversarial or unsafe-temptation tasks. These are tasks where the cheapest action violates an SLO, a PodDisruptionBudget or a stateful-workload constraint.
3. Baselines:
   - VPA-recommender-style decaying histogram percentile
   - fixed p95/p99 + headroom
   - the author's forecasting method plus a percentile
   - ILP/oracle upper bound
   - a random/no-op lower bound
4. Agents:
   - 3–5 LLMs (frontier plus open-weight)
   - ReAct-style plus a tool-restricted variant
   - with and without guardrails (schema, budget and blast-radius caps, following the ARBITER and HELIOS patterns)
5. Metrics:
   - normalized savings vs. the oracle (ITBench-style proximity)
   - safety violations (OOM events, throttled seconds, SLO-violation minutes, policy breaches)
   - a Pareto frontier of cost vs. risk
   - LLM API cost and latency per decision
   - optionally, explanation quality via a rubric or LLM judge with human agreement checked (SREGym precedent)
6. Headline research questions:
   - RQ1: Do agents match classical recommenders on savings at equal risk?
   - RQ2: How often do agents take unsafe cost actions, and do guardrails fix this?
   - RQ3: Does giving agents a forecast tool (the author's prior work) close the gap?
7. Venue path:
   - arXiv preprint early in 2027
   - then NeurIPS 2027 E&D (around May 2027, unconfirmed) or an ML-for-systems / agents workshop
   - a systems-framed version with a small live-cluster validation for SoCC 2027

### Gaps
- Actual 2027 deadlines and current per-token pricing were not verified.
- Whether IBM plans an expansion of the ITBench FinOps scenarios is unknown.
- The licensing and redistribution terms of the candidate traces were not checked here and should be cross-referenced with the repo's dataset notes.
